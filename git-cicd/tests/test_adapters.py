"""What runs the jobs and where the repository lives are each behind one
adapter: a marked section of git-cicd, registered in RUNNERS or HOSTS, that
the core calls through the functions listed above the registries.

The core names neither (a scan with one allowlist), the sections read nothing
of the core, and a stand-in of each carries a whole run. Inside the host's
section there is one client: one function that sends a request (http_send, the
only urlopen) and one failure type (PlatformError); one core function reads a
token (platform_token).
"""

import ast
import json
import os
import re

import pytest

import git_cicd
from tests.conftest import ROOT

SOURCE = (ROOT / "git-cicd").read_text()
SECTIONS = {"runner": "runner adapter: GitHub Actions",
            "host": "host adapter: GitHub"}


def section(kind):
    begin = SOURCE.index(f"# ═══ BEGIN {SECTIONS[kind]} ═")
    end = SOURCE.index(f"# ═══ END {SECTIONS[kind]} ═")
    assert begin < end
    return SOURCE[begin:SOURCE.index("\n", end) + 1]


RUNNER, HOST = section("runner"), section("host")
CORE = SOURCE.replace(RUNNER, "").replace(HOST, "")


def test_two_sections():
    assert re.findall(r"(?m)^# ═══ BEGIN (.*?) ═", SOURCE) == \
        re.findall(r"(?m)^# ═══ END (.*?) ═", SOURCE) == \
        list(SECTIONS.values())
    assert list(git_cicd.RUNNERS) == ["github-actions"]
    assert list(git_cicd.HOSTS) == ["github.com"]


# ── The line: the core names neither ────────────────────────────────────────

FORBIDDEN = re.compile(
    r"github|\bgh |::(?:end)?group::|::error::|::warning::|::notice::|"
    r"x-access-token|runs-on|\$\{\{|\.nojekyll|actions/", re.I)

# The sections of the core ("# ── Name ──") the scan leaves out.
ALLOWED = {
    # The documentation generator leaves this file in a later unit, whole.
    # Until then its .nojekyll stays here: the file that tells a host that
    # serves a branch as a site to serve the files as they are. Its other
    # section, "Docs build", names neither and needs no exception.
    "Docs publish",
}


def named(text):
    """(section, line) of every line of the core, not in an allowed section,
    that names the runner or the host."""
    found, at = [], None
    for line in text.splitlines():
        heading = re.match(r"# ── (.*?) ─", line)
        if heading:
            at = heading.group(1)
        if at not in ALLOWED and FORBIDDEN.search(line):
            found.append((at, line.strip()))
    return found


def test_the_core_names_neither():
    assert named(CORE) == []


def test_every_exception_is_a_section_that_needs_it():
    parts = re.split(r"(?m)^# ── (.*?) ─.*$", CORE)
    bodies = dict(zip(parts[1::2], parts[2::2]))
    for name in ALLOWED:
        assert FORBIDDEN.search(bodies[name]), name


@pytest.mark.parametrize("line", [
    "# on GitHub", 'os.environ.get("GITHUB_OUTPUT")', 'run("gh api x")',
    'print("::group::x")', 'print("::endgroup::")', 'print("::error::x")',
    'print("::warning::x")', 'print("::notice::x")',
    'f"x-access-token:{t}"', '"runs-on: x"', 'MARK = "${{"',
    'open(".nojekyll")', '"uses: actions/checkout"'])
def test_the_scan_finds_each_word(line):
    assert named(CORE + "\n# ── More ───\n" + line) == [("More", line)]
    assert named(CORE + "\n# ── Docs publish ───\n" + line) == []


# ── The interface ───────────────────────────────────────────────────────────

def test_the_comment_lists_the_functions_of_each_adapter():
    block = CORE[CORE.index("# ── Adapters: "):CORE.index("\nRUNNERS = {}")]
    runner, host = block.split("# The host's (HOSTS")
    listed = r"(?m)^#   ([a-z_]+)  +(?:given|returns)\b"
    adapter, = git_cicd.RUNNERS.values()
    assert re.findall(listed, runner) == list(adapter)
    adapter, = git_cicd.HOSTS.values()
    assert re.findall(listed, host) == list(adapter)
    for registry in (git_cicd.RUNNERS, git_cicd.HOSTS):
        for adapter in registry.values():
            assert all(callable(f) for f in adapter.values())
            for name in adapter:   # and none that nothing calls
                assert re.search(rf'\["{name}"\]', CORE), name


def test_a_section_reads_nothing_of_the_core():
    """Of the file's own names a section uses its own, and its registry; the
    core uses none of a section's."""
    lines = SOURCE.splitlines()
    spans = {kind: (lines.index(next(x for x in lines if x.startswith(
        f"# ═══ BEGIN {name}"))) + 1, lines.index(next(
            x for x in lines if x.startswith(f"# ═══ END {name}"))) + 1)
             for kind, name in SECTIONS.items()}

    def place(node):
        return next((k for k, (a, b) in spans.items()
                     if a < node.lineno < b), "core")

    body = ast.parse(SOURCE).body
    home = {}
    for node in body:
        names = [node.name] if isinstance(
            node, (ast.FunctionDef, ast.ClassDef)) else [
            t.id for t in getattr(node, "targets", [])
            if isinstance(t, ast.Name)]
        for name in names:
            # a name defined twice would replace the other section's
            assert name not in home, name
            home[name] = place(node)
    crossed = {(place(node), use.id) for node in body
               for use in ast.walk(node)
               if isinstance(use, ast.Name) and use.id in home
               and home[use.id] != place(node)}
    assert crossed == {("runner", "RUNNERS"), ("host", "HOSTS")}


# ── The host's section: one client ──────────────────────────────────────────

# The host's API and its words: none of them elsewhere.
API = [r"api\.github\.com", r"/repos/",
       r"/actions/(?:workflows|permissions|secrets|organization)",
       r"/rulesets", r"/branches", r"/protection", r"dispatches",
       r"/graphql", r"X-GitHub-Api-Version", r"return_run_details",
       r"application/vnd\.github", r"Actions: Read and write", r"Bearer ",
       r"urlopen", r"bypass_actors", r"can_approve_pull_request_reviews",
       r"disabled_inactivity"]


@pytest.mark.parametrize("pattern", API)
def test_the_api_occurs_only_in_the_hosts_section(pattern):
    assert re.search(pattern, HOST), pattern
    assert not re.search(pattern, CORE + RUNNER), pattern


def test_one_function_reads_a_token():
    """platform_token, in the core; an adapter is given the token it uses."""
    read = re.compile(
        r"(?:environ|env)\s*(?:\.get\(|\[)\s*(?:\"CICD_(?:WRITE|READ)_TOKEN\"|"
        r"START_TOKEN_ENV|READ_TOKEN_ENV)")
    assert not read.search(SOURCE)
    assert "environ" not in HOST
    assert len(re.findall(r"(?m)^def platform_token\(", CORE)) == 1


def test_one_client_and_one_failure_type():
    assert len(re.findall(r"urlopen\(", HOST)) == 1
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
    reader = HOST[HOST.index("# ── Reading host facts"):]
    assert re.findall(r'http_send\("(\w+)"', reader) == ["GET", "POST"]
    # before it: starting a run; reading for a run, and setting its status
    asks = HOST[:HOST.index("# ── Reading host facts")]
    assert re.findall(r'http_send\(\s*"(\w+)"', asks) == \
        ["POST", "GET", "POST"]
    assert git_cicd.GITHUB_MERGE_QUERY.startswith("query(")
    assert "mutation" not in reader
    for verb in ("PUT", "PATCH", "DELETE"):
        assert f'"{verb}"' not in reader


def test_the_failure_type():
    unreachable = git_cicd.PlatformError("h.example", None, "refused")
    assert str(unreachable) == "could not reach h.example: refused"
    assert unreachable.reason == "refused"
    answered = git_cicd.github_failure(403, '{"message": "Forbidden"}')
    assert (answered.status, answered.message) == (403, "Forbidden")
    assert str(answered) == "github.com answered HTTP 403 (github.com said: " \
        "Forbidden)"
    assert str(git_cicd.github_failure(500, b"")) == \
        "github.com answered HTTP 500"
    assert git_cicd.github_failure(502, b"<html>bad</html>").message == \
        "<html>bad</html>"
    assert git_cicd.github_failure(400, "[1]").message == ""


def test_platform_token_reads_the_name_given(monkeypatch):
    monkeypatch.setenv("CICD_READ_TOKEN", "r")
    assert git_cicd.platform_token("CICD_READ_TOKEN") == "r"
    monkeypatch.delenv("CICD_WRITE_TOKEN", raising=False)
    assert git_cicd.platform_token("CICD_WRITE_TOKEN") == ""


def test_the_host_is_the_one_in_the_address(monkeypatch):
    first, other = git_cicd.HOSTS["github.com"], {"status": None}
    monkeypatch.setitem(git_cicd.HOSTS, "forge.example", other)
    assert git_cicd.host_adapter("https://forge.example/o/r.git") is other
    assert git_cicd.host_adapter("git@forge.example:o/r.git") is other
    # no host, or one nobody registered: the first
    for url in ("https://github.com/o/r", "https://else.example/o/r",
                "/srv/r.git", ""):
        assert git_cicd.host_adapter(url) is first


# ── A stand-in of each carries a run ────────────────────────────────────────

FIELDS = {"branches": None, "permissions": {}, "runner": "any",
          "runner_jobs": "single", "manual_role": "admin"}


def stand_in_runner(log):
    """A runner with one file per trigger, naming its jobs."""
    def files(config, tool, repo, row):
        return [("ci/pipeline", "\n".join(
            [tool, *(row([n]) for n in config["jobs"])]) + "\n",
            "note: one pipeline")]
    return {
        "check_field": lambda field, given, prefix, triggers: (
            [], given.get(field, FIELDS[field])),
        "check_jobs": lambda config: [],
        "job_groups": lambda config, trigger: [("m1", ["alone"])],
        "files": files,
        "stale_files": lambda config, root: [
            (p, "old") for p in ["ci/pipeline.old"]
            if os.path.exists(os.path.join(root, p))],
        "manual_file": lambda job: f"ci/manual/{job}",
        "row_in": lambda text: None,
        "hand_over": lambda config, decision, own: log.append(("own", own)),
        "summary": lambda text: log.append(("summary", text)),
        "log_group": lambda title: f"[{title or 'end'}]",
        "words": lambda: {"secrets": ("STAND_IN_TOKEN",), "roles": ("admin",),
                          "platform": "Stand-in", "files": ("ci/pipeline",
                                                            "the pipeline"),
                          "generated": "ci/pipeline", "templates": "(none)",
                          "outputs": "(none)", "summary": "(none)",
                          "schedule": "(none)", "log_group": "[...]",
                          "token": "STAND_IN_TOKEN", "run": "(the test)"},
        "this_run": lambda: {
            "repository": "https://forge.example/team/thing", "id": 7,
            "link": "https://forge.example/runs/7", "job": "the machine"},
        "earlier_runs": lambda run, branch, read: read(f"queue/{branch}"),
        "output": lambda name, value: log.append((name, value)),
    }


def stand_in_host(log):
    def start(path, job, file, branch, inputs, token):
        log.append(("start", path, job, file, branch, inputs))
        return "https://forge.example/runs/1", None
    return {
        "start": start,
        "read_fact": lambda url, fact, scope, token, matches: (True, None),
        "status": lambda passed, verdict, failed: (
            "grey" if passed is None else "green" if passed else "red",
            f"{verdict} {list(failed)}"),
        "credentials": lambda token: f"me:{token}",
        "read": lambda path, what, token: ([], None),
        "set_status": lambda *args: log.append(args),
        "open_request": lambda path, commit, token: (False, None),
        "role": lambda path, person, token: ("admin", None),
    }


@pytest.fixture
def stand_in(repo, monkeypatch):
    """A repository on forge.example, with stand-ins in place of both
    registries: nothing of the two GitHub sections is registered."""
    log = []
    monkeypatch.setattr(git_cicd, "RUNNERS", {"x": stand_in_runner(log)})
    monkeypatch.setattr(git_cicd, "HOSTS",
                        {"forge.example": stand_in_host(log)})
    monkeypatch.setattr(git_cicd, "tool_path", lambda root: "tools/git-cicd")
    repo.git("remote", "add", "origin", "https://forge.example/team/thing.git")
    repo.script("ci/ok.sh", "echo ran $CICD_JOB $STAND_IN_TOKEN\n")
    repo.script("ci/bad.sh", "echo ERROR $STAND_IN_TOKEN\nexit 3\n")
    step = {"on": ["open"], "branches": ["main"]}
    repo.config({"jobs": {"test": dict(step, steps=["ci/ok.sh"]),
                          "alone": dict(step, steps=["ci/ok.sh"])}})
    repo.write("ci/pipeline.old", "x\n")
    repo.log = log
    return repo


def test_a_stand_in_carries_a_run(stand_in, tmp_path, capfd, monkeypatch):
    assert not [k for k in os.environ if k.startswith("GITHUB_")]
    monkeypatch.setenv("STAND_IN_TOKEN", "hidden-value")

    def cicd(*args, code=0):
        assert git_cicd.main(list(args)) == code
        return capfd.readouterr().out

    assert cicd("validate") == "config ok: 2 jobs\n"
    assert cicd("generate") == (
        "wrote ci/pipeline\nnote: one pipeline\n"
        "removed ci/pipeline.old (old; commit the removal)\n")
    assert (stand_in.path / "ci/pipeline").read_text() == (
        "tools/git-cicd\nTest / thing:test\nAlone / thing:alone\n")
    assert not (stand_in.path / ".github").exists()
    assert cicd("verify") == "workflows match config\n"
    base = stand_in.commit("base")
    stand_in.git("switch", "-qc", "topic")
    stand_in.write("a.txt", "a\n")
    head = stand_in.commit("change")

    change = ["--trigger=open", "--target=main", "--source=topic",
              f"--base={base}", f"--head={head}"]
    decisions = tmp_path / "decisions.json"
    decisions.write_text(cicd("decide", *change, "--json"))
    assert [j["needed"] for j in json.loads(decisions.read_text())["jobs"]] \
        == [True, True]
    assert stand_in.log == [("own", ["alone"])]

    results = tmp_path / "results"
    results.mkdir()
    out = cicd("run-jobs", f"--decisions={decisions}", f"--results={results}",
               "--log-groups")
    assert "[Test / thing:test]\n" in out and "[end]\n" in out
    assert "ran alone" not in out   # it has a machine of its own
    out = cicd("run-job", "alone", *change, "--log-groups",
               f"--result={results}/alone.json")
    assert out.startswith("[Alone / thing:alone]\n") and "ran alone" in out

    verdict = tmp_path / "verdict"
    report = ["report", f"--decisions={decisions}", f"--results={results}",
              f"--verdict-out={verdict}"]
    assert "PASSED - 2 of 2 jobs needed, 2 passed" in cicd(*report)
    assert verdict.read_text().startswith("green\nPASSED - 2 of 2 jobs")
    assert stand_in.log[-1][0] == "summary"
    assert "Verdict / git-cicd:verdict: PASSED" in stand_in.log[-1][1]

    assert "PASSED" in cicd("check", "--target=main", f"--base={base}")


def test_a_stand_ins_failure_and_its_secret(stand_in, tmp_path, capfd,
                                            monkeypatch):
    """A failed job: the host's state, and the runner's own secret kept out
    of the result."""
    monkeypatch.setenv("STAND_IN_TOKEN", "hidden-value")
    stand_in.config({"jobs": {"test": {
        "on": ["open"], "branches": ["main"], "steps": ["ci/bad.sh"]}}})
    assert git_cicd.main(["generate"]) == 0
    base = stand_in.commit("base")
    change = ["--trigger=open", "--target=main", "--source=main",
              f"--base={base}", f"--head={base}"]
    result = tmp_path / "r" / "test.json"
    result.parent.mkdir()
    assert git_cicd.main(["run-job", "test", *change,
                          f"--result={result}"]) == 1
    assert "ERROR ***" in result.read_text()
    assert "hidden-value" not in result.read_text()
    capfd.readouterr()
    assert git_cicd.main(["decide", *change, "--json"]) == 0
    decisions = tmp_path / "d.json"
    data = json.loads(capfd.readouterr().out)
    data["jobs"][0]["needed"] = True
    decisions.write_text(json.dumps(data))
    verdict = tmp_path / "verdict"
    assert git_cicd.main(["report", f"--decisions={decisions}",
                          f"--results={result.parent}",
                          f"--verdict-out={verdict}"]) == 1
    assert verdict.read_text().startswith("red\nFAILED")
    assert verdict.read_text().endswith("['test']\n")


def test_a_stand_in_is_asked_what_a_run_asks(stand_in, capfd, monkeypatch):
    monkeypatch.setenv("STAND_IN_TOKEN", "t")
    monkeypatch.setenv("CICD_ACTOR", "sam")
    assert git_cicd.main(["post-status", "--trigger=merge", "--head=abc",
                          "--pending"]) == 0
    assert git_cicd.main(["wait-turn", "--branch=main"]) == 0
    assert git_cicd.main(["read-role"]) == 0
    assert stand_in.log == [
        ("team/thing", "abc", "Verdict / git-cicd:verdict", "grey",
         "waiting for the verdict []", "https://forge.example/runs/7",
         ("STAND_IN_TOKEN", "t")),
        ("role", "admin")]


def test_a_stand_in_starts_a_run_and_reads_a_fact(stand_in, capfd,
                                                  monkeypatch):
    monkeypatch.setenv("CICD_WRITE_TOKEN", "t")
    assert git_cicd.main(["start", "test", "--branch=main",
                          "--input=a=b"]) == 0
    assert capfd.readouterr().out == (
        "started test in forge.example/team/thing on main: "
        "https://forge.example/runs/1\n")
    assert stand_in.log == [("start", "team/thing", "test", "ci/manual/test",
                             "main", {"a": "b"})]
    repository = git_cicd.Repository("thing", "https://forge.example/t/thing")
    adapter = git_cicd.adapter_for(repository.url)
    assert git_cicd.read_fact(adapter, repository, "ci.schedules_enabled",
                              None) is True
    assert git_cicd._basic(repository.url, "t") == "bWU6dA=="
    assert "(no Stand-in needed)" in " ".join(
        git_cicd.build_parser().format_help().split())
