"""Where the repository lives and what runs the jobs are each behind one
adapter: a file of hosts/ or runners/ beside common.py, which git-semver loads
by the host of the remote's address and calls through the functions of
HOST_NEEDS and RUNNER_NEEDS.

The program names neither (a scan with one allowlist), a file that lacks a
function is refused by its name, a host without a file is an error in every
command that needs one, and a stand-in (shared/tests/stand_ins/) carries a bump
pushed by check-bump and a release.
"""

import ast
import base64
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import adapter_cases
import pytest

import git_semver as gs
from tests.test_default_branch import commit, g, remote_tags, write

SCRIPT = Path(__file__).resolve().parent.parent / "git-semver"
SOURCE = SCRIPT.read_text()
SCANNED = {"git-semver": SOURCE}
UNKNOWN = "https://nowhere.example/team/r.git"


# ── The line: the program names neither ───────────────────────────────────

# (file, line) -> why it stays. None does.
ALLOWED = {}


def test_the_program_names_no_host_and_no_runner():
    assert adapter_cases.named(SCANNED, ALLOWED) == []
    assert adapter_cases.unneeded(SCANNED, ALLOWED) == []


@pytest.mark.parametrize("line", adapter_cases.LINES)
def test_the_scan_finds_each_word(line):
    sources = {"git-semver": SOURCE + line}
    assert adapter_cases.named(sources, ALLOWED) == [("git-semver", line)]
    entry = {("git-semver", line): "why"}
    assert adapter_cases.named(sources, entry) == [] == \
        adapter_cases.unneeded(sources, entry)
    assert adapter_cases.unneeded(SCANNED, entry) == [("git-semver", line)]


# ── The interface ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("adapters, needs", [
    (gs.HOSTS, gs.HOST_NEEDS), (gs.RUNNERS, gs.RUNNER_NEEDS)],
    ids=["host", "runner"])
def test_it_declares_what_it_calls_and_nothing_else(adapters, needs):
    assert adapters.needs == tuple(needs) and all(needs.values())
    called = set(re.findall(r'\b(?:host|runner)\["(\w+)"\]', SOURCE))
    assert set(needs) <= called <= {*gs.HOST_NEEDS, *gs.RUNNER_NEEDS}
    assert adapters.every()     # the shipped files have them


def git_calls(word):
    """The functions of the file that hand `word` to git as its command, and
    the calls themselves."""
    found = []
    for function in ast.parse(SOURCE).body:
        for call in ast.walk(function):
            if isinstance(call, ast.Call) and \
                    getattr(call.func, "id", "") == "run_git" and \
                    next((a.value for a in call.args
                          if isinstance(a, ast.Constant)), None) == word:
                found.append((function.name, ast.unparse(call)))
    return found


def test_release_alone_tags_and_check_bump_alone_commits():
    makes = [name for name, call in git_calls("tag")
             if "'-l'" not in call and "'--points-at'" not in call]
    assert makes == ["cmd_release"]
    assert [name for name, _ in git_calls("push")] == [
        "push_fix", "cmd_release"]
    assert [name for name, _ in git_calls("commit")] == ["fix_missing_bumps"]


# ── The one way to say a problem ──────────────────────────────────────────

@pytest.mark.parametrize("level", ["error", "warning", "notice"])
def test_say(level, capsys, monkeypatch):
    print("before")
    gs.say(level, "x: y")
    assert capsys.readouterr() == ("before\n", f"{level}: x: y\n")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    gs.say(level, "x: y")
    assert capsys.readouterr() == (f"::{level}::x: y\n", "")


def test_a_failed_command_is_an_annotation_in_a_run(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "version"], cwd=tmp_path,
        env={**os.environ, "GITHUB_ACTIONS": "true"}, capture_output=True,
        text=True)
    assert (result.returncode, result.stderr) == (1, "")
    assert result.stdout == \
        "::error::config: cannot read .vendored/configs/git-semver.json: " \
        "No such file or directory\n"


# ── Whose adapter ──────────────────────────────────────────────────────────

def test_the_host_is_the_one_in_the_address():
    github = gs.HOSTS.load("github.com")
    for address in ("https://github.com/o/r", "git@github.com:o/r.git",
                    "HTTPS://GitHub.com/o/r", "ssh://git@github.com:22/o/r"):
        assert gs.host_adapter(address, {}) is github, address
    for address in ("", "/srv/r", "file:///srv/r"):     # names no host
        assert gs.host_adapter(address, {}) is None, address


def test_a_host_without_an_adapter_is_an_error_that_names_the_file():
    with pytest.raises(gs.SemverError) as e:
        gs.host_adapter(UNKNOWN, {})
    path = Path(gs.common.__file__).parent / "hosts" / "nowhere.example.py"
    assert str(e.value) == (
        f"no host adapter for nowhere.example: {path} does not exist "
        '(installed: github.com); "host" in .vendored/configs/git-semver.json '
        "names the adapter of the platform it is an instance of")


def test_the_config_says_what_the_host_is_an_instance_of():
    adapter = gs.host_adapter(UNKNOWN, {"host": "github.com"})
    assert adapter["header_key"]("git@nowhere.example:o/r") == \
        "http.https://nowhere.example/.extraheader"
    assert gs.HOSTS.load("github.com")["header_key"]("") == \
        "http.https://github.com/.extraheader"


@pytest.mark.parametrize("stated", ["nowhere.example", "", 5, None, ["a"]])
def test_a_config_that_names_no_adapter_is_refused(tmp_path, stated):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"host": stated}))
    with pytest.raises(gs.SemverError, match=(
            r"c\.json: host must be the name of a host adapter that is "
            r"installed \(github\.com\), not ")):
        gs.load_config(path)


@pytest.mark.parametrize("kind, needs", [
    ("host", gs.HOST_NEEDS), ("runner", gs.RUNNER_NEEDS)])
def test_a_file_that_lacks_a_function_is_refused_by_its_name(
        kind, needs, monkeypatch, tmp_path, capsys):
    adapters = gs.HOSTS if kind == "host" else gs.RUNNERS
    for name in needs:
        file = adapter_cases.stand_in(
            monkeypatch, tmp_path / name, adapters,
            after=f'\ndel ADAPTER["{name}"]\n')[kind]
        with pytest.raises(gs.common.UsageError) as e:
            adapters.every()
        assert str(e.value) == f"the {kind} adapter {file} lacks {name}"
    monkeypatch.chdir(tmp_path)
    if kind == "runner":    # no command runs with it
        assert _main(monkeypatch, "version") == 2
        assert capsys.readouterr() == (
            "", f"error: the runner adapter {file} lacks {name}\n")
    else:                   # nor one that needs the host
        with pytest.raises(gs.SemverError, match=f"lacks {name}"):
            gs.host_adapter("https://forge.example/o/r", {})


# ── A stand-in host ───────────────────────────────────────────────────────

FORGE = "https://forge.example/team/r.git"


@pytest.fixture
def hosted(tmp_path, monkeypatch):
    """A repository whose origin is at the address it is given, which git's
    config sends to a local bare one; nobody is configured to commit."""
    for name in list(os.environ):
        if name.startswith(("GITHUB_", "CICD_", "GIT_CONFIG")):
            monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    origin, repo = tmp_path / "origin.git", tmp_path / "repo"

    def make(address, **config):
        g(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
        g(tmp_path, "init", "-q", "-b", "main", str(repo))
        g(repo, "remote", "add", "origin", address)
        g(repo, "config", f"url.{origin}.insteadOf", address)
        write(repo, gs.CONFIG_PATH, json.dumps({"files": ["src/**"],
                                                **config}))
        write(repo, "VERSION", "1.0.0\n")
        commit(repo, "initial")
        g(repo, "push", "-q", "origin", "main")
        monkeypatch.chdir(repo)
        return repo, origin
    return make


def _main(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["git-semver", *args])
    with pytest.raises(SystemExit) as exc:
        gs.main()
    return exc.value.code


def test_a_stand_in_carries_a_pushed_bump_and_a_release(
        hosted, monkeypatch, capsys, tmp_path):
    adapter_cases.stand_in(monkeypatch, tmp_path, gs.HOSTS, gs.RUNNERS)
    log = tmp_path / "log"
    monkeypatch.setenv("STAND_IN_LOG", str(log))
    repo, origin = hosted(FORGE)
    env = gs.push_env("fake-token", {})
    assert env["GIT_CONFIG_KEY_1"] == env["GIT_CONFIG_KEY_2"] == \
        f"http.{FORGE}.extraHeader"
    assert env["GIT_CONFIG_VALUE_1"] == ""
    assert env["GIT_CONFIG_VALUE_2"].split()[-1] == \
        base64.b64encode(b"me:fake-token").decode()

    g(repo, "checkout", "-q", "-b", "feature")
    write(repo, "src/app.py", "a\n")
    commit(repo, "feat: a change")
    g(repo, "push", "-q", "origin", "feature")
    monkeypatch.setenv("CICD_WRITE_TOKEN", "fake-token")
    assert _main(monkeypatch, "check-bump", "--base", "main",
                 "--source-branch", "feature", "--target-branch", "main") == 1
    assert g(origin, "log", "-1", "--format=%an <%ae> %s", "feature") == (
        "robot <robot@forge.example> "
        "chore: bump version (root 1.0.0 -> 1.0.1)")

    g(repo, "checkout", "-q", "main")
    g(repo, "merge", "-q", "feature")
    g(repo, "push", "-q", "origin", "main")
    monkeypatch.setenv("CICD_TRIGGER", "merge")
    monkeypatch.setenv("FORGE_TOKEN", "the-runs")
    pushed, run_git = [], gs.run_git
    monkeypatch.setattr(gs, "run_git", lambda *args, **given: (
        pushed.append(given.get("env")) if args[0] == "push" else None,
        run_git(*args, **given))[1])
    assert _main(monkeypatch, "release") == 0
    assert remote_tags(origin) == ["v1.0.1"]
    # the tag and the page with the token the job declares, not the run's own
    assert [push["GIT_CONFIG_VALUE_2"] for push in pushed] == [
        env["GIT_CONFIG_VALUE_2"]]
    assert json.loads(log.read_text()) == ["page", FORGE, "v1.0.1",
                                           "fake-token"]

    monkeypatch.setenv("FORGE_RUN", "1")
    monkeypatch.setenv("CICD_TRIGGER", "cron")
    capsys.readouterr()
    assert _main(monkeypatch, "release") == 1
    assert capsys.readouterr().out.startswith("[error] release runs on a ")


def land(repo):
    write(repo, "VERSION", "1.1.0\n")
    commit(repo, "feat: a change")
    g(repo, "push", "-q", "origin", "main")


def test_a_host_without_an_adapter_stops_what_needs_one(hosted, monkeypatch,
                                                        capsys):
    """And nothing else: the version is told, a bump that is there passes, and
    a release without a page is made."""
    repo, origin = hosted(UNKNOWN)
    monkeypatch.setenv("CICD_TRIGGER", "merge")
    land(repo)
    said = "error: no host adapter for nowhere.example: "
    assert _main(monkeypatch, "release") == 1
    out, err = capsys.readouterr()
    assert err.startswith(said) and "nowhere.example.py does not exist" in err
    assert "Tagged" not in out and remote_tags(origin) == []

    g(repo, "checkout", "-q", "-b", "feature")
    write(repo, "src/app.py", "a\n")
    commit(repo, "feat: a change without a bump")
    monkeypatch.setenv("CICD_WRITE_TOKEN", "fake-token")
    assert _main(monkeypatch, "check-bump", "--base", "main",
                 "--source-branch", "feature", "--target-branch", "main") == 1
    assert capsys.readouterr().err.startswith(said)
    monkeypatch.delenv("CICD_WRITE_TOKEN")
    assert _main(monkeypatch, "check-bump", "--base", "main", "--fix") == 1
    assert g(repo, "status", "--porcelain") == ""
    assert capsys.readouterr().err.startswith(said)     # who commits?

    g(repo, "checkout", "-q", "main")
    monkeypatch.setattr(sys, "argv", ["git-semver", "version"])
    gs.main()
    assert capsys.readouterr().out == "1.1.0\n"
    assert _main(monkeypatch, "check-bump", "--base", "main") == 0
    write(repo, gs.CONFIG_PATH, '{"release_page": false}')
    g(repo, "config", "user.name", "Someone")
    g(repo, "config", "user.email", "someone@example.com")
    assert _main(monkeypatch, "release") == 0
    assert remote_tags(origin) == ["v1.1.0"]


def test_a_repository_without_a_host_is_released_by_git_semver_itself(
        hosted, monkeypatch, capsys):
    """An origin that is a path: nothing has a form or a page there."""
    repo, origin = hosted(UNKNOWN)
    g(repo, "remote", "set-url", "origin", str(origin))
    land(repo)
    monkeypatch.setenv("CICD_TRIGGER", "merge")
    assert gs.push_env("fake-token", {}) is None
    assert _main(monkeypatch, "release") == 0
    assert "No release page: origin names no host" in capsys.readouterr().out
    assert g(origin, "for-each-ref", "refs/tags/v1.1.0",
             "--format=%(taggername) %(taggeremail)") == \
        "git-semver <git-semver@invalid>"


def test_the_default_branch_beside_a_branch_named_like_a_remotes(hosted):
    """The short form of origin/HEAD is another name then, which git-cicd and
    git-docs took for no answer; the ref itself is read."""
    repo, _ = hosted(UNKNOWN)
    g(repo, "remote", "set-head", "origin", "main")
    g(repo, "branch", "origin/main")
    assert g(repo, "symbolic-ref", "--short",
             "refs/remotes/origin/HEAD") != "origin/main"
    g(repo, "remote", "set-url", "origin", "/nowhere")
    assert gs.default_branch({}) == "main"
    assert gs.default_branch({"default_branch": "trunk"}) == "trunk"
