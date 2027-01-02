"""What runs the jobs and where the repository lives are each behind one
adapter, a file by its name: runners/<name>.py and facts/<host>.py beside
git-cicd, and hosts/<host>.py beside common.py, which the other tools take too.
The core loads them by name and calls them through the functions INTERFACE
lists.

The core names no platform (a scan of the whole file), an adapter uses nothing
of the core, and a stand-in of each (tests/stand_ins/ and
shared/tests/stand_ins/), copied into a scratch install, carries a whole run.
Inside the host's file there is one client: one function that sends a request
(http_send, the only urlopen) and one failure type (PlatformError); the facts
file has none of its own; one core function reads a token (platform_token).
"""

import ast
import json
import re
import shutil
import sys

import adapter_cases
import pytest

import git_cicd
from tests.conftest import (REPO_ROOT, ROOT, load_script,
                            github_facts, github_host, register_host)

CORE = (ROOT / "git-cicd").read_text()
RUNNER = (ROOT / "runners" / "github-actions.py").read_text()
SHARED_HOSTS = REPO_ROOT / "shared" / "hosts"
HOST = (SHARED_HOSTS / "github.com.py").read_text()
FACTS = (ROOT / "facts" / "github.com.py").read_text()
STAND_INS = ROOT / "tests" / "stand_ins"
FORGE_HOST = adapter_cases.STAND_INS / "hosts" / "forge.example.py"


def test_one_file_each():
    names = {kind: adapters.names()
             for kind, adapters in git_cicd.ADAPTERS.items()}
    assert names == {"runner": ["github-actions"], "host": ["github.com"],
                     "facts": ["github.com"]}
    assert "═══" not in CORE    # no marked section is left


# ── The line: the core names neither ────────────────────────────────────────

# (file, line) -> why it stays. None does.
ALLOWED = {}


def test_the_core_names_neither():
    assert adapter_cases.named({"git-cicd": CORE}, ALLOWED) == []
    assert adapter_cases.unneeded({"git-cicd": CORE}, ALLOWED) == []


@pytest.mark.parametrize("line", adapter_cases.LINES)
def test_the_scan_finds_each_word(line):
    assert adapter_cases.named({"git-cicd": CORE + line}, ALLOWED) == [
        ("git-cicd", line)]


# ── The interface ───────────────────────────────────────────────────────────

def test_the_interface_says_what_a_runners_function_takes_and_returns():
    for name, text in git_cicd.INTERFACE["runner"].items():
        assert text.startswith("given "), name


@pytest.mark.parametrize("kind", list(git_cicd.INTERFACE))
def test_there_is_no_function_that_nothing_calls(kind):
    assert git_cicd.ADAPTERS[kind].needs == tuple(git_cicd.INTERFACE[kind])
    for name in git_cicd.INTERFACE[kind]:
        assert re.search(rf'\["{name}"\]', CORE + FACTS), name


def test_the_facts_files_functions_say_what_they_take_and_return():
    """In their docstrings, as the host's do (shared/tests/test_github.py)."""
    for name, function in github_facts.ADAPTER.items():
        assert function.__doc__.startswith(f"{name}: given "), name


@pytest.mark.parametrize("path", [
    *sorted((ROOT / "runners").glob("*.py")),
    *sorted((ROOT / "facts").glob("*.py")),
    *sorted((REPO_ROOT / "shared").glob("[hr]*s/*.py")), FORGE_HOST,
    *sorted(STAND_INS.glob("*/*.py"))],
    ids=lambda path: f"{path.parent.name}-{path.name}")
def test_an_adapter_file_uses_nothing_of_the_tool(path):
    """It imports the standard library only; and since it is run on its own,
    a name of the core in it would be undefined."""
    imported = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            imported.add(node.module.split(".")[0])
    assert imported <= set(sys.stdlib_module_names)
    assert not imported & {"importlib", "runpy"}


def test_the_core_reaches_an_adapter_through_the_shared_loader_only():
    # load_common, the one exec left, runs shared/common.py and no adapter
    core = CORE.replace(CORE[CORE.index("def load_common("):
                             CORE.index("common = load_common(")], "")
    assert not re.search(r"\bexec\(|importlib|__import__", core)
    assert len(re.findall(r"common\.Adapters\(", core)) == 1


# ── The loader ──────────────────────────────────────────────────────────────

@pytest.fixture
def installed(repo):
    """git-cicd installed in a scratch repository, to change its adapters."""
    repo.install_tool()
    repo.runners = repo.tool.parent / "runners"
    repo.hosts = repo.tool.parent / "hosts"
    repo.facts = repo.tool.parent / "facts"
    repo.config({"jobs": {}})
    return repo


def refusal(result):
    """The one line a refused command prints."""
    assert result.returncode == 2, result.stdout + result.stderr
    assert result.stdout == ""
    line, = result.stderr.splitlines()
    return line


@pytest.mark.parametrize("name", ["gitlab-ci", "../git-cicd", ""])
def test_a_name_without_a_file(name, monkeypatch, capfd):
    """Refused with what is installed, by the loader and by a command."""
    monkeypatch.setattr(git_cicd, "runner_adapter",
                        lambda: git_cicd.ADAPTERS["runner"].load(name))
    assert git_cicd.main(["validate"]) == 2
    assert capfd.readouterr() == ("", (
        f"git-cicd: no runner adapter {name!r} is installed in "
        f"{ROOT / 'runners'} (installed: github-actions)\n"))


def test_no_adapter_is_installed(installed):
    (installed.runners / "github-actions.py").unlink()
    assert refusal(installed.run("validate")) == (
        "git-cicd: one runner adapter must be installed in "
        f"{installed.runners} (installed: none)")
    shutil.rmtree(installed.runners)
    assert "(installed: none)" in refusal(installed.run("--help"))


def test_two_runners_are_refused(installed):
    shutil.copy2(STAND_INS / "runners" / "stand-in.py", installed.runners)
    assert refusal(installed.run("validate")).endswith(
        "(installed: github-actions, stand-in)")


def test_no_host_is_installed(tmp_path, monkeypatch):
    hosts = git_cicd.ADAPTERS["host"]
    monkeypatch.setattr(hosts, "directory", str(tmp_path))
    assert git_cicd.host_adapter("https://github.com/o/r", None) == (
        None, f"no host adapter for github.com: {tmp_path / 'github.com.py'} "
        "does not exist (no host adapter is installed)")


NOT_THERE = "no host adapter for github.com: {} does not exist (no host " \
    "adapter is installed)"
RUN = {"GITHUB_SERVER_URL": "https://github.com", "GITHUB_REPOSITORY": "o/r",
       "GITHUB_RUN_ID": "7", "GITHUB_JOB": "run", "GITHUB_TOKEN": "hidden-value",
       "CICD_ACTOR": "sam"}


@pytest.fixture
def no_host(installed):
    """The scratch install without its host adapter's file; `missing` is
    what a refusal says of it."""
    path = installed.hosts / "github.com.py"
    path.unlink()
    installed.missing = NOT_THERE.format(path)
    return installed


def refused(result, code):
    """The one line on stderr of a command that ends with `code`."""
    assert (result.returncode, result.stdout) == (code, ""), result.stderr
    line, = result.stderr.splitlines()
    assert "None" not in line and ": )" not in line
    return line


def test_start_without_the_hosts_adapter(no_host):
    start = ["start", "test", "--repo", "https://u:pw@github.com/o/r"]
    said = " so git-cicd cannot start a run in https://github.com/o/r"
    assert refused(no_host.run(*start), 1) == \
        f"git-cicd start: {no_host.missing},{said}"
    # with another host's file there, that one is named
    shutil.copy2(FORGE_HOST, no_host.hosts)
    assert refused(no_host.run(*start), 1) == (
        "git-cicd start: no host adapter for github.com: "
        f"{no_host.hosts / 'github.com.py'} does not exist (installed: "
        f"forge.example),{said}")


@pytest.mark.parametrize("command", [
    ["post-status", "--trigger=merge", "--head=abc", "--pending"],
    ["wait-turn", "--branch=main"], ["read-role"]], ids=lambda c: c[0])
def test_a_step_without_the_hosts_adapter(no_host, command):
    assert refused(no_host.run(*command, env=RUN), 1) == \
        f"git-cicd {command[0]}: {no_host.missing}"
    assert refused(no_host.run(*command, env=dict(
        RUN, GITHUB_SERVER_URL="nowhere")), 1) == (
        f"git-cicd {command[0]}: the run's repository nowhere/o/r names no "
        "host (expected https://<host>/<path>)")


@pytest.mark.parametrize("address", ["hosted", "local"])
def test_workspace_check_without_the_hosts_adapter(no_host, address,
                                                   tmp_path_factory):
    """Its facts are unknown, exit 3. The repository is a local one; git
    rewrites the hosted address to it."""
    source = tmp_path_factory.mktemp("source")
    env = {"GIT_CONFIG_COUNT": "1",
           "GIT_CONFIG_KEY_0": f"url.{no_host.path}.insteadOf",
           "GIT_CONFIG_VALUE_0": "https://github.com/o/r"}
    no_host.commit("content")
    url = "https://github.com/o/r" if address == "hosted" else \
        f"file://{no_host.path}"
    file = source / "workspace.json"
    file.write_text(json.dumps({
        "format": 1, "repositories": {"r": {"url": url}}, "policy": [
            {"fact": "ci.schedules_enabled", "is": True, "why": "w"}]}))
    result = no_host.run("workspace", "check", "--json", "--file", str(file),
                         env=env)
    assert result.returncode == 3, result.stdout + result.stderr
    found, = json.loads(result.stdout)["repositories"][0]["results"]
    assert found["reason"] == (
        no_host.missing if address == "hosted" else
        f"{url} names no host, so no host adapter can read its facts")


def report_args(repo):
    """A report's arguments; it needs a host adapter for its verdict file."""
    base = repo.commit("base")
    out = repo.path / ".git" / "out"
    out.mkdir()
    (out / "d.json").write_text(repo.run(
        "decide", "--trigger=open", "--target=main", "--source=main",
        f"--base={base}", f"--head={base}", "--json").stdout)
    return ["report", f"--decisions={out / 'd.json'}", f"--results={out}",
            f"--verdict-out={out / 'verdict'}"]


def test_report_takes_the_form_of_origins_host_alone(no_host):
    """No other host's: until 0.30.1 the first installed gave it."""
    args = report_args(no_host)
    verdict = no_host.path / ".git" / "out" / "verdict"
    # an origin that names no host: nobody takes a status, and none is cut
    result = no_host.run(*args)
    assert result.returncode == 0, result.stderr
    assert verdict.read_text().startswith("success\nPASSED - ")
    verdict.unlink()
    shutil.copy2(FORGE_HOST, no_host.hosts)
    no_host.git("remote", "add", "origin", "https://github.com/o/r")
    result = no_host.run(*args)
    assert result.returncode == 2 and not verdict.exists()
    assert result.stderr == (
        "git-cicd: no host adapter for github.com: "
        f"{no_host.hosts / 'github.com.py'} does not exist (installed: "
        "forge.example)\n")
    # the config says what the host is an instance of
    config = no_host.path / git_cicd.CONFIG_PATH
    config.write_text('{"jobs": {}, "host": "forge.example"}')
    assert no_host.run(*args).returncode == 0
    assert verdict.read_text().startswith("green\n")


def test_plain_status():
    assert git_cicd.plain_status(None, "a\n b", ()) == ("pending", "a b")
    assert git_cicd.plain_status(False, "x" * 300, ["t"]) == (
        "failure", "x" * 300)


def test_a_config_that_names_no_adapter_is_refused(installed):
    installed.config({"jobs": {}, "host": "nowhere.example"})
    assert refusal(installed.run("validate")) == (
        "config: host must be the name of a host adapter that is installed "
        '(github.com), not "nowhere.example"')


def test_a_repository_says_what_its_host_is_an_instance_of(
        installed, monkeypatch):
    """`host` in its config: that adapter, with the instance's own name and
    API, for the addresses on origin's host and for no other."""
    installed.config({"jobs": {}, "host": "github.com"})
    installed.git("remote", "add", "origin", "git@git.corp.example:o/r.git")
    root = str(installed.path)
    adapter, why = git_cicd.host_adapter("https://git.corp.example/o/x", root)
    assert why is None
    module = git_cicd.ADAPTERS["host"].modules["github.com",
                                               "git.corp.example"]
    assert module.ADAPTER is adapter is not github_host.ADAPTER
    sent = []
    monkeypatch.setattr(module, "http_send", lambda method, url, headers, body,
                        timeout: (sent.append(url), (200, "{}"))[1])
    adapter["request"]("GET", "/repos/o/x", "")
    adapter["request"]("POST", "/graphql", "", {})
    assert sent == ["https://git.corp.example/api/v3/repos/o/x",
                    "https://git.corp.example/api/graphql"]
    facts = git_cicd.facts_file("https://git.corp.example/o/x", root)
    assert facts is git_cicd.ADAPTERS["facts"].modules[
        "github.com", "git.corp.example"].ADAPTER
    adapter, why = git_cicd.host_adapter("https://other.example/o/r", root)
    assert adapter is None and why.startswith(
        "no host adapter for other.example: ")


def test_a_host_without_a_facts_file(installed):
    """Its adapter does all but the workspace check, whose facts are
    unknown."""
    shutil.copy2(FORGE_HOST, installed.hosts)
    tool = load_script("git_cicd_no_facts", installed.tool)
    assert tool.host_adapter("https://forge.example/o/r", None)[1] is None
    assert tool.facts_file("https://forge.example/o/r") == tool.Unknown(
        f"no facts adapter for forge.example: "
        f"{installed.facts / 'forge.example.py'} does not exist (installed: "
        "github.com)")


@pytest.mark.parametrize("name", git_cicd.INTERFACE["host"])
def test_a_host_file_that_lacks_a_function_is_refused_by_its_name(
        installed, name):
    (installed.hosts / "github.com.py").unlink()
    path = installed.hosts / "forge.example.py"
    text = FORGE_HOST.read_text()
    path.write_text(text)
    start = ["start", "test", "--repo", "https://forge.example/o/r"]
    assert refused(installed.run(*start), 1).startswith(
        "git-cicd start: no token: ")   # it has more than git-cicd needs
    path.write_text(f'{text}\ndel ADAPTER["{name}"]\n')
    assert refusal(installed.run(*start)) == (
        f"git-cicd: the host adapter {path} lacks {name}")


def test_a_broken_host_adapter_is_a_usage_failure(installed):
    """Exit 2 where a missing one is 1, as its --help says."""
    path = installed.hosts / "github.com.py"
    path.write_text("ADAPTER = None\n")
    said = f"git-cicd: the host adapter {path} has no mapping ADAPTER"
    for command in (["start", "test", "--repo", "https://github.com/o/r"],
                    ["wait-turn", "--branch=main"]):
        assert refusal(installed.run(*command, env=RUN)) == said


BROKEN = [
    ('del ADAPTER["log_group"]', "lacks log_group"),
    ('ADAPTER["colour"] = print',
     "has colour, which the interface does not name"),
    ('ADAPTER["words"] = {}', "has words, which is not a function"),
    ('del ADAPTER["files"]; ADAPTER["file"] = files',
     "lacks files; has file, which the interface does not name"),
    ("del ADAPTER", "has no mapping ADAPTER"),
    ("def (", "cannot be loaded: SyntaxError: "),
    ("repo_root()",
     "cannot be loaded: NameError: name 'repo_root' is not defined"),
]


@pytest.mark.parametrize("line,why", BROKEN, ids=[why for _, why in BROKEN])
def test_a_file_that_breaks_the_interface_is_refused(installed, line, why):
    (installed.runners / "github-actions.py").unlink()
    path = installed.runners / "stand-in.py"
    path.write_text((STAND_INS / "runners" / "stand-in.py").read_text()
                    + line + "\n")
    assert refusal(installed.run("validate")).startswith(
        f"git-cicd: the runner adapter {path} {why}")


def test_loading_leaves_nothing_in_the_repository(installed):
    """No bytecode beside the adapters, which are committed files."""
    before = sorted(installed.path.rglob("*"))
    assert installed.run("validate").returncode == 0
    assert sorted(installed.path.rglob("*")) == before


def test_the_runner_stays_the_one_that_was_loaded(monkeypatch):
    """A job may replace the installed files while the tool runs it."""
    adapter = git_cicd.runner_adapter()
    monkeypatch.setattr(git_cicd.ADAPTERS["runner"], "names", lambda: [])
    assert git_cicd.runner_adapter() is adapter


# ── The host's file: one client ─────────────────────────────────────────────

# The host's API and its words: none of them elsewhere.
API = [r"api\.github\.com", r"/repos/",
       r"/actions/(?:workflows|permissions|secrets|organization)",
       r"/rulesets", r"/branches", r"/protection", r"dispatches",
       r"/graphql", r"X-GitHub-Api-Version", r"return_run_details",
       r"application/vnd\.github", r"Actions: Read and write", r"Bearer ",
       r"urlopen", r"bypass_actors", r"can_approve_pull_request_reviews",
       r"disabled_inactivity"]


@pytest.mark.parametrize("pattern", API)
def test_the_api_occurs_only_in_the_hosts_files(pattern):
    assert re.search(pattern, HOST + FACTS), pattern
    assert not re.search(pattern, CORE + RUNNER), pattern


def test_one_function_reads_a_token():
    """platform_token, in the core; an adapter is given the token it uses."""
    read = re.compile(
        r"(?:environ|env)\s*(?:\.get\(|\[)\s*(?:\"CICD_(?:WRITE|READ)_TOKEN\"|"
        r"START_TOKEN_ENV|READ_TOKEN_ENV)")
    assert not read.search(CORE + RUNNER + HOST + FACTS)
    assert "environ" not in FACTS
    # the host's own tokens: to hide them, and for a tool to choose from
    places = {node.name for node in ast.parse(HOST).body
              if isinstance(node, ast.FunctionDef)
              and "environ" in ast.unparse(node)}
    assert places == {"github_tokens"}
    assert len(re.findall(r"(?m)^def platform_token\(", CORE)) == 1


def test_one_client_and_one_failure_type():
    assert len(re.findall(r"urlopen\(", HOST)) == 1
    assert not re.search(r"urllib\.request|urllib\.error|http_send|Bearer|"
                         r"https://", FACTS)
    assert len(re.findall(r"^def \w+\(method, url", HOST, re.M)) == 1
    # Every failed request becomes a PlatformError, made in http_send
    # (unreachable) and github_failure (an error answer) only.
    made = [m.start() for m in re.finditer(r"PlatformError\(", HOST)]
    places = [HOST.index("def http_send("), HOST.index("def github_failure(")]
    assert len(made) == 3   # the class line, and the two places
    for at in made[1:]:
        assert any(p < at < HOST.index("\ndef ", p + 1) for p in places)


def test_the_reader_only_reads():
    """The host-fact reader's requests are GETs, and one POST: the fixed
    GraphQL query, which is no mutation."""
    assert re.findall(r'access\["request"\]\("(\w+)"', FACTS) == [
        "GET", "POST"]
    assert github_facts.GITHUB_MERGE_QUERY.startswith("query(")
    assert "mutation" not in FACTS
    for verb in ("PUT", "PATCH", "DELETE"):
        assert f'"{verb}"' not in FACTS
        # the host's file changes a pull request's title and text
        assert verb == "PATCH" or f'"{verb}"' not in HOST


def test_the_failure_type():
    unreachable = github_host.PlatformError("h.example", None, "refused")
    assert str(unreachable) == "could not reach h.example: refused"
    assert unreachable.reason == "refused"
    answered = github_host.github_failure(403, '{"message": "Forbidden"}')
    assert (answered.status, answered.message) == (403, "Forbidden")
    assert str(answered) == "github.com answered HTTP 403 (github.com said: " \
        "Forbidden)"
    assert str(github_host.github_failure(500, b"")) == \
        "github.com answered HTTP 500"
    assert github_host.github_failure(502, b"<html>bad</html>").message == \
        "<html>bad</html>"
    assert github_host.github_failure(400, "[1]").message == ""


def test_platform_token_reads_the_name_given(monkeypatch):
    monkeypatch.setenv("CICD_READ_TOKEN", "r")
    assert git_cicd.platform_token("CICD_READ_TOKEN") == "r"
    monkeypatch.delenv("CICD_WRITE_TOKEN", raising=False)
    assert git_cicd.platform_token("CICD_WRITE_TOKEN") == ""


def test_the_host_is_the_one_in_the_address(monkeypatch):
    other = {"status": None}
    register_host(monkeypatch, "forge.example", other)
    for url in ("https://forge.example/o/r.git", "git@forge.example:o/r.git"):
        assert git_cicd.host_adapter(url, None) == (other, None)
    assert git_cicd.host_adapter("https://github.com/o/r", None)[0] is \
        github_host.ADAPTER
    path = SHARED_HOSTS / "else.example.py"
    assert git_cicd.host_adapter("https://else.example/o/r", None) == (
        None, f"no host adapter for else.example: {path} does not exist "
        "(installed: github.com)")
    for url in ("/srv/r.git", ""):
        assert git_cicd.host_adapter(url, None) == (
            None, f"{url} names no host")


# ── A stand-in of each carries a run ────────────────────────────────────────

class StandIn:
    """What a new platform takes (docs/platforms.md, "Adding a runner or a
    host"): git-cicd installed as it is, the runner's file in place of the one
    there, and the host's file beside the others."""

    def __init__(self, repo, tmp_path):
        self.repo = repo
        self.logged = tmp_path / "log"
        repo.own_templates = False
        repo.install_tool("tools/cicd")
        beside = repo.tool.parent
        shutil.rmtree(beside / "runners")
        for kind in ("runners", "facts"):
            shutil.copytree(STAND_INS / kind, beside / kind,
                            dirs_exist_ok=True)
        shutil.copy2(FORGE_HOST, beside / "hosts")
        assert repo.tool.read_bytes() == (ROOT / "git-cicd").read_bytes()

    def cicd(self, *args, code=0, **env):
        result = self.repo.run(*args, env={
            "STAND_IN_LOG": str(self.logged),
            "STAND_IN_TOKEN": "hidden-value", **env})
        assert result.returncode == code, result.stdout + result.stderr
        return result.stdout

    @property
    def log(self):
        return [json.loads(line)
                for line in self.logged.read_text().splitlines()]


@pytest.fixture
def stand_in(repo, tmp_path_factory):
    """A repository on forge.example, whose git-cicd has the two stand-ins."""
    repo.git("remote", "add", "origin", "https://forge.example/team/thing.git")
    repo.script("ci/ok.sh", "echo ran $CICD_JOB $STAND_IN_TOKEN\n")
    repo.script("ci/bad.sh", "echo ERROR $STAND_IN_TOKEN\nexit 3\n")
    step = {"on": ["open"], "branches": ["main"]}
    repo.config({"jobs": {"test": dict(step, steps=["ci/ok.sh"]),
                          "alone": dict(step, steps=["ci/ok.sh"])}})
    repo.git("add", "-A")   # validate asks git for a job's steps
    repo.write("ci/pipeline.old", "x\n")
    return StandIn(repo, tmp_path_factory.mktemp("stand-in"))


def test_a_stand_in_carries_a_run(stand_in, tmp_path_factory):
    cicd, repo = stand_in.cicd, stand_in.repo
    out = tmp_path_factory.mktemp("run")
    stale = "workflows do not match config: run tools/cicd/git-cicd generate\n"
    assert cicd("validate") == "config ok: 2 jobs\n" + stale
    assert cicd("generate") == (
        "wrote ci/pipeline\nnote: one pipeline\n"
        "removed ci/pipeline.old (old; commit the removal)\n")
    assert (repo.path / "ci/pipeline").read_text() == (
        "tools/cicd/git-cicd\nTest / thing:test\nAlone / thing:alone\n")
    assert not (repo.path / ".github").exists()
    assert cicd("verify") == "workflows match config\n"
    base = repo.commit("base")
    repo.git("switch", "-qc", "topic")
    repo.write("a.txt", "a\n")
    head = repo.commit("change")

    # decide
    change = ["--trigger=open", "--target=main", "--source=topic",
              f"--base={base}", f"--head={head}"]
    decisions = out / "decisions.json"
    decisions.write_text(cicd("decide", *change, "--json"))
    assert [j["needed"] for j in json.loads(decisions.read_text())["jobs"]] \
        == [True, True]
    assert stand_in.log == [["own", ["alone"]]]

    # run
    results = out / "results"
    results.mkdir()
    said = cicd("run-jobs", f"--decisions={decisions}",
                f"--results={results}", "--log-groups")
    assert "[Test / thing:test]\n" in said and "[end]\n" in said
    assert "ran alone" not in said   # it has a machine of its own
    said = cicd("run-job", "alone", *change, "--log-groups",
                f"--result={results}/alone.json")
    assert said.startswith("[Alone / thing:alone]\n") and "ran alone" in said

    # report
    verdict = out / "verdict"
    assert "PASSED - 2 of 2 jobs needed, 2 passed" in cicd(
        "report", f"--decisions={decisions}", f"--results={results}",
        f"--verdict-out={verdict}")
    assert verdict.read_text().startswith("green\nPASSED - 2 of 2 jobs")
    assert stand_in.log[-1][0] == "summary"
    assert "Verdict / git-cicd:verdict: PASSED" in stand_in.log[-1][1]

    # status
    cicd("post-status", "--trigger=merge", f"--head={head}",
         f"--verdict={verdict}")
    path, commit, name, state, description, link, token = stand_in.log[-1]
    assert (path, commit, name, state) == (
        "https://forge.example/team/thing", head,
        "Verdict / git-cicd:verdict", "green")
    assert description.startswith("PASSED - 2 of 2 jobs")
    assert (link, token) == ("https://forge.example/runs/7",
                             "hidden-value")

    assert "PASSED" in cicd("check", "--target=main", f"--base={base}")


def test_validate_follows_the_runners_limits_both_ways(stand_in, repo,
                                                       tmp_path_factory):
    """What GitHub Actions cannot write another runner may, and the other way
    round: the tool prints what the adapter in use says, and has no limit of a
    runner's of its own."""
    def config(steps=1, **fields):
        return {"jobs": {"test": {"on": ["open"], "branches": ["main"],
                                  "steps": ["ci/ok.sh"] * steps, **fields}}}

    def actions():
        """The errors with the adapter for GitHub Actions."""
        try:
            git_cicd.load_config(str(repo.path))
        except git_cicd.ConfigError as e:
            return "\n".join(e.errors)
        return ""

    for fields, said in (
            ({"inputs": {f"in{n}": {} for n in range(26)}},
             "job test: its manual workflow's form would have 26 fields"),
            ({"name": "Run ${{ x }}"}, "job test: the name contains ${{"),
            ({"branches": ["${{ x }}"]}, "job test: branches pattern"),
            ({"secrets": ["RUNNER_KEY"]}, "job test: secret RUNNER_KEY:"),
            ({"inputs": {"a": {"default": "${{ x }}"}}},
             "job test: input a: the default contains ${{")):
        repo.config(config(**fields))
        assert stand_in.cicd("validate").startswith("config ok: 1 job\n"), \
            fields
        assert actions().startswith(said), fields
    repo.config(config(steps=3))
    assert actions() == ""
    result = repo.run("validate")
    assert (result.returncode, result.stderr) == (
        2, "job test: steps: at most 2 on this runner\n")
    # and `docs` prints that runner's limits
    out = tmp_path_factory.mktemp("docs")
    stand_in.cicd("docs", str(out))
    page = (out / "git-cicd-runner-limits.md").read_text()
    assert "Stand-in" in page and "- A job has at most 2 `steps`.\n" in page


def test_the_schema_names_no_runner_and_no_limit_of_one():
    """Every description, default and example of the config's schema."""
    schema = (ROOT / "templates" / "config.schema").read_text()
    # `host` names an adapter by the host it is of
    assert adapter_cases.named({"schema": schema}, {}) == [
        ("schema", '"examples": ["github.com"]')]
    assert not re.search(r"ubuntu|self-hosted|\b25\b|permissions", schema)


def test_a_stand_ins_failure_and_its_secret(stand_in, tmp_path_factory):
    """A failed job: the host's state, and the runner's own secret kept out
    of the result."""
    cicd, repo = stand_in.cicd, stand_in.repo
    out = tmp_path_factory.mktemp("run")
    repo.config({"jobs": {"test": {
        "on": ["open"], "branches": ["main"], "steps": ["ci/bad.sh"]}}})
    cicd("generate")
    base = repo.commit("base")
    change = ["--trigger=open", "--target=main", "--source=main",
              f"--base={base}", f"--head={base}"]
    result = out / "results" / "test.json"
    result.parent.mkdir()
    cicd("run-job", "test", *change, f"--result={result}", code=1)
    assert "ERROR ***" in result.read_text()
    assert "hidden-value" not in result.read_text()
    data = json.loads(cicd("decide", *change, "--json"))
    data["jobs"][0]["needed"] = True
    decisions = out / "d.json"
    decisions.write_text(json.dumps(data))
    verdict = out / "verdict"
    cicd("report", f"--decisions={decisions}", f"--results={result.parent}",
         f"--verdict-out={verdict}", code=1)
    assert verdict.read_text().startswith("red\nFAILED")
    assert verdict.read_text().endswith("['test']\n")


def test_a_stand_in_is_asked_what_a_run_asks(stand_in):
    stand_in.cicd("post-status", "--trigger=merge", "--head=abc", "--pending")
    stand_in.cicd("wait-turn", "--branch=main")
    stand_in.cicd("read-role", CICD_ACTOR="sam")
    assert stand_in.log == [
        ["https://forge.example/team/thing", "abc", "Verdict / git-cicd:verdict", "grey",
         "waiting for the verdict []", "https://forge.example/runs/7",
         "hidden-value"],
        ["role", "admin"]]


def test_a_stand_in_starts_a_run_and_reads_a_fact(stand_in, monkeypatch):
    assert stand_in.cicd("start", "test", "--branch=main", "--input=a=b",
                         CICD_WRITE_TOKEN="t") == (
        "started test in forge.example/team/thing on main: "
        "https://forge.example/runs/1\n")
    assert stand_in.log == [[
        "start", "https://forge.example/team/thing.git", "test",
        "ci/manual/test", "main", {"a": "b"}]]
    assert "(no Stand-in needed)" in " ".join(
        stand_in.cicd("--help").split())
    # the same install as a module, for what no command shows alone
    tool = load_script("git_cicd_stand_in", stand_in.repo.tool)
    repository = tool.Repository("thing", "https://forge.example/t/thing")
    assert tool.read_fact(tool.facts_file(repository.url), repository,
                          "ci.schedules_enabled", None) is True
    # and its form of a token is hidden like the value
    monkeypatch.setenv("CICD_WRITE_TOKEN", "a-made-up-token")
    sent = tool.common.basic("me:a-made-up-token")
    assert tool.hide(f"{sent} a-made-up-token") == "*** ***"
