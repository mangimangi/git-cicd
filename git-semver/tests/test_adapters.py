"""Where the repository lives is behind one adapter: a marked section of
git-semver, registered in HOSTS, that the rest calls through the functions
listed above it (gcd-feb1). The form is git-vendored's and git-cicd's.

Nothing outside the section names the host (a scan with one allowlist), the
section reads nothing of the core, and a stand-in host carries a bump pushed
by check-bump and a release.
"""

import ast
import base64
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import git_semver as gs
from tests.test_default_branch import commit, g, remote_tags, write

SCRIPT = Path(__file__).resolve().parent.parent / "git-semver"
SECTION = "host adapter: GitHub"
SOURCE = SCRIPT.read_text()
_BEGIN = SOURCE.index(f"# ═══ BEGIN {SECTION} ═")
_END = SOURCE.index("\n", SOURCE.index(f"# ═══ END {SECTION} ═")) + 1
CORE = SOURCE[:_BEGIN] + SOURCE[_END:]


def test_one_section():
    assert re.findall(r"(?m)^# ═══ (BEGIN|END) (.*?) ═", SOURCE) == [
        ("BEGIN", SECTION), ("END", SECTION)]
    assert list(gs.HOSTS) == ["github.com"]


# ── The line: nothing outside the section names the host ──────────────────

FORBIDDEN = re.compile(
    r"github|GH_TOKEN|\bgh (?:pr|api|auth|run|release|repo)\b|[\"']gh[\"' ]|"
    r"\bwith gh\b|x-access-token|::(?:error|warning|notice)::|actions/", re.I)

# section "# ── Name ──" -> why the scan leaves it out. None needs to be.
ALLOWED = {}


def named(text, allowed):
    """(section, line) of every line, not in an allowed section, that names
    the host."""
    found, at = [], None
    for line in text.splitlines():
        heading = re.match(r"# ── (.*?) ─", line)
        if heading:
            at = heading.group(1)
        if at not in allowed and FORBIDDEN.search(line):
            found.append((at, line.strip()))
    return found


def unneeded(text, allowed):
    """The entries of an allowlist without a reason, or that excuse
    nothing."""
    needed = {at for at, _ in named(text, {})}
    return [entry for entry, why in allowed.items()
            if entry not in needed or not why.strip()]


def test_nothing_outside_the_section_names_the_host():
    assert named(CORE, ALLOWED) == []


def test_every_exception_is_needed_and_has_a_reason():
    assert unneeded(CORE, ALLOWED) == []


@pytest.mark.parametrize("line", [
    "# on GitHub", 'os.environ.get("GITHUB_SHA")', 'env["GH_TOKEN"] = t',
    '["gh", "release", "create"]', 'print("  gh release create v1")',
    '"""Made with gh."""', 'f"x-access-token:{t}"', 'print("::error::x")',
    'print(f"::warning::{x}")', '"::notice::x"',
    "# actions/checkout leaves one", '"a@users.noreply.github.com"'])
def test_the_scan_finds_each_word(line):
    text = CORE + "\n# ── More ───\n" + line
    assert named(text, ALLOWED) == [("More", line)]
    # an exception is one section, with a reason
    assert named(text, {"More": "why"}) == []
    assert unneeded(text, {"More": "why"}) == []
    assert unneeded(text, {"More": " "}) == ["More"]
    assert unneeded(CORE, {"More": "why"}) == ["More"]


# ── The interface ─────────────────────────────────────────────────────────

def test_the_comment_lists_the_functions_and_the_core_calls_each():
    block = CORE[CORE.index("# ── Adapters: the host"):
                 CORE.index("\nHOSTS = {}")]
    (adapter,) = gs.HOSTS.values()
    assert re.findall(r"(?m)^#   ([a-z_]+)  +(?:given|returns)\b", block) == \
        list(adapter)
    for name, function in adapter.items():
        assert callable(function)
        assert f'["{name}"]' in CORE, name


def test_the_section_reads_nothing_of_the_core():
    """Of the file's own names the section uses its own and the registry;
    the core uses none of the section's."""
    first = SOURCE[:_BEGIN].count("\n") + 1
    last = SOURCE[:_END].count("\n")
    home, body = {}, ast.parse(SOURCE).body

    def inside(node):
        return first <= node.lineno <= last

    for node in body:
        names = [node.name] if isinstance(
            node, (ast.FunctionDef, ast.ClassDef)) else [
            t.id for t in getattr(node, "targets", [])
            if isinstance(t, ast.Name)]
        for name in names:
            assert name not in home, name
            home[name] = inside(node)
    crossed = {(inside(node), use.id) for node in body
               for use in ast.walk(node)
               if isinstance(use, ast.Name) and use.id in home
               and home[use.id] != inside(node)}
    assert crossed == {(True, "HOSTS")}


def git_calls(word):
    """The functions of the file that hand `word` to git as its command, and
    the calls themselves."""
    found = []
    for function in ast.parse(SOURCE).body:
        for call in ast.walk(function):
            if isinstance(call, ast.Call) and \
                    getattr(call.func, "id", "") == "git" and \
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
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "version"], cwd=tmp_path,
        env={**os.environ, "GITHUB_ACTIONS": "true"}, capture_output=True,
        text=True)
    assert (result.returncode, result.stderr) == (1, "")
    assert result.stdout == \
        "::error::Config not found: .vendored/configs/git-semver.json\n"


# ── GitHub's own ──────────────────────────────────────────────────────────

def test_the_host_of_an_address(monkeypatch):
    (github,) = gs.HOSTS.values()
    other = dict(github)
    monkeypatch.setitem(gs.HOSTS, "forge.example", other)
    for address in ("https://forge.example/o/r.git",
                    "https://u:p@forge.example:8443/o/r",
                    "ssh://git@forge.example/o/r",
                    "git@forge.example:o/r.git",
                    "HTTPS://Forge.Example/o/r"):
        assert gs.host_adapter(address) is other, address
    for address in ("https://github.com/o/r", "", "/srv/r", "file:///srv/r",
                    "https://unknown.example/o/r"):
        assert gs.host_adapter(address) is github, address


@pytest.mark.parametrize("address, server", [
    ("https://github.com/o/r", "github.com"),
    ("https://u:p@GitHub.com/o/r.git", "github.com"),
    ("https://forge.example:8443/o/r", "forge.example:8443"),
    ("git@forge.example:o/r.git", "github.com"),
    ("/srv/r.git", "github.com"), ("", "github.com")])
def test_the_header_key_follows_the_address(address, server):
    assert gs.HOSTS["github.com"]["header_key"](address) == \
        f"http.https://{server}/.extraheader"


@pytest.mark.parametrize("address", [
    "https://github.com/o/r", "https://github.com/o/r.git",
    "https://github.com/o/r/", "https://github.com:pass@github.com/o/r",
    "ssh://git@github.com:22/o/r.git", "git@github.com:o/r.git",
    "github.com:o/r"])
def test_the_page_is_looked_up_in_the_repository_of_the_address(
        address, monkeypatch):
    calls = []
    monkeypatch.setattr(gs.subprocess, "run", lambda command, **_: (
        calls.append(command), subprocess.CompletedProcess(command, 0))[1])
    assert gs.HOSTS["github.com"]["has_page"](address, "v1.0.0") == \
        (True, None)
    assert calls == [["gh", "release", "view", "v1.0.0", "--repo", "o/r"]]


# ── A stand-in host ───────────────────────────────────────────────────────

FORGE = "https://forge.example/team/r.git"


@pytest.fixture
def forge(tmp_path, monkeypatch):
    """A repository on a host that is not GitHub, the only one the tool
    knows; nothing of the section is used."""
    log = []
    monkeypatch.setattr(gs, "HOSTS", {"forge.example": {
        "credentials": lambda token: f"robot:{token}",
        "tokens": lambda: ("", ""),
        "header_key": lambda address: f"http.{address}.extraHeader",
        "identity": lambda: ("robot", "robot@forge.example"),
        "has_page": lambda address, tag: (False, None),
        "make_page": lambda *args: log.append(args),
        "in_run": lambda: bool(os.environ.get("FORGE_RUN")),
        "annotation": lambda level, text: f"[{level}] {text}"}})
    for name in list(os.environ):
        if name.startswith(("GITHUB_", "CICD_", "GIT_CONFIG")):
            monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    origin, repo = tmp_path / "origin.git", tmp_path / "repo"
    g(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    g(tmp_path, "init", "-q", "-b", "main", str(repo))
    g(repo, "remote", "add", "origin", FORGE)
    g(repo, "config", f"url.{origin}.insteadOf", FORGE)
    write(repo, gs.CONFIG_PATH, '{"files": ["src/**"]}')
    write(repo, "VERSION", "1.0.0\n")
    commit(repo, "initial")
    g(repo, "push", "-q", "origin", "main")
    monkeypatch.chdir(repo)
    return repo, origin, log


def _main(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["git-semver", *args])
    with pytest.raises(SystemExit) as exc:
        gs.main()
    return exc.value.code


def test_a_stand_in_carries_a_pushed_bump_and_a_release(forge, monkeypatch,
                                                        capsys):
    repo, origin, log = forge
    env = gs.push_env("fake-token")
    assert env["GIT_CONFIG_KEY_1"] == env["GIT_CONFIG_KEY_2"] == \
        f"http.{FORGE}.extraHeader"
    assert env["GIT_CONFIG_VALUE_1"] == ""
    assert env["GIT_CONFIG_VALUE_2"].split()[-1] == \
        base64.b64encode(b"robot:fake-token").decode()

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
    assert _main(monkeypatch, "release") == 0
    assert remote_tags(origin) == ["v1.0.1"]
    assert log == [(FORGE, "v1.0.1")]

    monkeypatch.setenv("FORGE_RUN", "1")
    monkeypatch.setenv("CICD_TRIGGER", "cron")
    capsys.readouterr()
    assert _main(monkeypatch, "release") == 1
    assert capsys.readouterr().out.startswith("[error] release runs on a ")
