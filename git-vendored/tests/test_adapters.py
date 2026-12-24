"""Where the repository lives is behind one adapter: a marked section of
templates/install, registered in HOSTS, that the rest calls through the
functions listed above it (gcd-bdaf).

Nothing outside the section names the host (a scan of install, remove, check
and audit with one allowlist), the section reads nothing of the core, and a
stand-in host carries an update and a removal with their change requests.
"""

import ast
import importlib.machinery
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import printed

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
SECTION = "host adapter: GitHub"
SOURCE = (TEMPLATES / "install").read_text()


def _load(name):
    loader = importlib.machinery.SourceFileLoader(
        f"vendored_{name}_adapters", str(TEMPLATES / name))
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


inst, rem, check = _load("install"), _load("remove"), _load("check")

_BEGIN = SOURCE.index(f"# ═══ BEGIN {SECTION} ═")
_END = SOURCE.index("\n", SOURCE.index(f"# ═══ END {SECTION} ═")) + 1
CORE = SOURCE[:_BEGIN] + SOURCE[_END:]
SCANNED = {"install": CORE,
           **{name: (TEMPLATES / name).read_text()
              for name in ("remove", "check", "audit")}}


def test_one_section():
    assert re.findall(r"(?m)^# ═══ (BEGIN|END) (.*?) ═", SOURCE) == [
        ("BEGIN", SECTION), ("END", SECTION)]
    assert list(inst.HOSTS) == ["github.com"]


# ── The line: nothing outside the section names the host ──────────────────

FORBIDDEN = re.compile(
    r"github|GH_TOKEN|\bgh (?:pr|api|auth|run|release|repo)\b|[\"']gh[\"' ]|"
    r"\bwith gh\b|x-access-token|::(?:error|warning|notice)::|actions/", re.I)

# (file, section "# ── Name ──") -> why the scan leaves it out. None needs to
# be: the handover too calls the adapter and say(), which are in the same
# file, so it still runs whole inside an older release.
ALLOWED = {}


def named(sources, allowed):
    """(file, section, line) of every line, not in an allowed section, that
    names the host."""
    found = []
    for name, text in sources.items():
        at = None
        for line in text.splitlines():
            heading = re.match(r"# ── (.*?) ─", line)
            if heading:
                at = heading.group(1)
            if (name, at) not in allowed and FORBIDDEN.search(line):
                found.append((name, at, line.strip()))
    return found


def unneeded(sources, allowed):
    """The entries of an allowlist without a reason, or that excuse
    nothing."""
    needed = {(name, at) for name, at, _ in named(sources, {})}
    return [entry for entry, why in allowed.items()
            if entry not in needed or not why.strip()]


def test_nothing_outside_the_section_names_the_host():
    assert named(SCANNED, ALLOWED) == []


def test_every_exception_is_needed_and_has_a_reason():
    assert unneeded(SCANNED, ALLOWED) == []


@pytest.mark.parametrize("name", SCANNED)
@pytest.mark.parametrize("line", [
    "# on GitHub", 'os.environ.get("GITHUB_TOKEN")', 'env["GH_TOKEN"] = t',
    '["gh", "pr", "create"]', 'print("  gh pr create --fill")',
    "'gh api x'", '"""Open it with gh."""', 'f"x-access-token:{t}"',
    'print("::error::x")', 'print(f"::warning::{x}")', '"::notice::x"',
    "# actions/checkout leaves one", 'DIR = ".github/workflows/"'])
def test_the_scan_finds_each_word_in_each_file(name, line):
    sources = {**SCANNED, name: SCANNED[name] + "\n# ── More ───\n" + line}
    assert named(sources, ALLOWED) == [(name, "More", line)]
    # an exception is one section of one file, with a reason
    entry = {(name, "More"): "why"}
    assert named(sources, entry) == [] == unneeded(sources, entry)
    assert unneeded(sources, {(name, "More"): " "}) == [(name, "More")]
    assert unneeded(SCANNED, entry) == [(name, "More")]


# ── The interface ─────────────────────────────────────────────────────────

def test_the_comment_lists_the_functions_and_the_core_calls_each():
    block = CORE[CORE.index("# ── Adapters: the host"):
                 CORE.index("\nHOSTS = {}")]
    (adapter,) = inst.HOSTS.values()
    assert re.findall(r"(?m)^#   ([a-z_]+)  +(?:given|returns)\b", block) == \
        list(adapter)
    assert all(callable(f) for f in adapter.values())
    for name in adapter:
        assert any(f'["{name}"]' in text for text in SCANNED.values()), name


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


# ── The one way to say a problem ──────────────────────────────────────────

@pytest.mark.parametrize("level", ["error", "warning", "notice"])
def test_say(level, capsys, monkeypatch):
    print("before")
    inst.say(level, "x: y")
    assert capsys.readouterr() == ("before\n", f"{level}: x: y\n")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    inst.say(level, "x: y")
    assert capsys.readouterr() == (f"::{level}::x: y\n", "")


def test_a_local_problem_comes_after_what_was_printed_before_it(tmp_path):
    """stdout and stderr to one pipe, where stdout is buffered."""
    script = (f"import importlib.machinery as m\n"
              f"i = m.SourceFileLoader('i', {str(TEMPLATES / 'install')!r})"
              f".load_module()\nprint('first')\ni.say('error', 'second')\n"
              "print('third')\n")
    result = subprocess.run([sys.executable, "-W", "ignore", "-c", script],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True)
    assert result.stdout == "first\nerror: second\nthird\n"


# ── GitHub's own ──────────────────────────────────────────────────────────

def test_the_host_of_an_address():
    (github,) = inst.HOSTS.values()
    other = dict(github)
    hosts = {"github.com": github, "forge.example": other}
    try:
        inst.HOSTS.update(hosts)
        for address in ("https://forge.example/o/r.git",
                        "https://u:p@forge.example:8443/o/r",
                        "ssh://git@forge.example/o/r", "forge.example",
                        "git@forge.example:o/r.git",
                        "HTTPS://Forge.Example/o/r"):
            assert inst.host_adapter(address) is other, address
        for address in ("https://github.com/o/r", "o/r", "", None,
                        "file:///srv/r", "https://unknown.example/o/r"):
            assert inst.host_adapter(address) is github, address
    finally:
        del inst.HOSTS["forge.example"]


# ── A stand-in host ───────────────────────────────────────────────────────

def stand_in_host(log):
    """A host that is not GitHub: nothing of the section is used."""
    return {
        "repository_url": lambda name: f"https://forge.example/{name}",
        "repository_name": lambda address: address,
        "credentials": lambda token: f"robot:{token}",
        "tokens": lambda: ("", ""),
        "token_env": lambda token: {"FORGE_TOKEN": token},
        "identity": lambda: ("robot", "robot@forge.example"),
        "open_request": lambda title, text, branch, into, token: (
            log.append(("open", title, branch, into, token)),
            ("https://forge.example/team/r/7", None))[1],
        "update_request": lambda *args: log.append(("update", *args)),
        "merge_request": lambda *args: log.append(("merge", *args)),
        "in_run": lambda: bool(os.environ.get("FORGE_RUN")),
        "change": lambda: (os.environ.get("FORGE_FROM", ""), "main"),
        "annotation": lambda level, text: f"[{level}] {text}",
        "output": lambda values: log.append(("output", values["changed"])),
        "words": lambda: {
            "runner": "Forge", "workflows": ".forge/",
            "workflows_refused": "pipeline", "open_by_hand": "forge open",
            "update_by_hand": "forge update"},
    }


def _git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True,
                          check=True).stdout.strip()


@pytest.fixture
def forge(vendor_repo, tmp_path, monkeypatch):
    """A repository whose installer knows only the stand-in, with a bare
    origin; and a vendor to install."""
    log = []
    host = stand_in_host(log)
    for module in (inst, rem.install, check.installer()):
        monkeypatch.setattr(module, "HOSTS", {"forge.example": host})
        module._LABELS_READ.clear()
    for name in list(os.environ):
        if name.startswith(("GITHUB_", "GH_", "CICD_", "VENDORED_")):
            monkeypatch.delenv(name)
    monkeypatch.setenv("CICD_WRITE_TOKEN", "fake-forge-token")
    tool = vendor_repo("tool")
    tool.write("install.sh", (
        "mkdir -p \"$VENDOR_INSTALL_DIR\"\n"
        "echo \"$FORGE_TOKEN\" > \"$VENDOR_INSTALL_DIR/run\"\n"
        "echo \"$VENDOR_INSTALL_DIR/run\" > \"$VENDOR_MANIFEST\"\n"))
    tool.commit()
    tool.tag("v1.0.0")
    work = tmp_path / "work"
    _git("init", "-q", "--bare", str(tmp_path / "origin.git"))
    _git("init", "-q", "-b", "main", str(work))
    monkeypatch.chdir(work)
    _git("remote", "add", "origin", str(tmp_path / "origin.git"))
    _git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
         "--allow-empty", "-m", "start")
    _git("push", "-q", "origin", "main")
    return tool, log


def _main(monkeypatch, module, *args):
    monkeypatch.setattr(sys, "argv", ["x", *args])
    module.main()


def test_a_stand_in_carries_an_update_the_check_and_a_removal(
        forge, monkeypatch, capsys):
    tool, log = forge
    _main(monkeypatch, inst, tool.url, "--pr")
    assert "Created PR: https://forge.example/team/r/7" in printed(capsys)
    branch = "chore/install-tool-v1.0.0"
    assert log == [("output", "true"),
                   ("open", "chore: install tool v1.0.0", branch, "main",
                    "fake-forge-token")]
    assert _git("log", "-1", "--format=%an <%ae>", f"origin/{branch}") == \
        "robot <robot@forge.example>"
    assert Path(".vendored/pkg/tool/run").is_file()

    # the check: the change's branches as the host gives them
    monkeypatch.setenv("FORGE_FROM", branch)
    with pytest.raises(SystemExit) as exc:
        _main(monkeypatch, check)
    assert exc.value.code == 0
    monkeypatch.setenv("FORGE_FROM", "feature/x")
    Path(".vendored/pkg/tool/run").write_text("changed\n")
    _git("commit", "-qam", "edit")
    monkeypatch.setenv("FORGE_RUN", "1")
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        _main(monkeypatch, check, "--base", f"origin/{branch}")
    assert exc.value.code == 1
    assert "[error] Protected vendor files were modified!" in \
        capsys.readouterr().out

    del log[:]
    _main(monkeypatch, rem, "tool", "--pr")
    assert log == [("open", "chore: remove tool", "chore/remove-tool",
                    branch, "fake-forge-token")]
    assert "Created PR: https://forge.example/team/r/7" in printed(capsys)


def test_a_stand_in_is_asked_to_merge_and_to_update(forge, monkeypatch,
                                                    capsys):
    tool, log = forge
    registry = Path(".vendored/manifests/tool.registry")
    _main(monkeypatch, inst, tool.url)
    registry.write_text(json.dumps(
        {**json.loads(registry.read_text()), "automerge": True}))
    _git("add", "-A")
    _git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "add")
    tool.commit("next")
    tool.tag("v1.1.0")
    inst.HOSTS["forge.example"]["merge_request"] = (
        lambda address, token: f"not here, {token}")
    del log[:]
    inst._LABELS_READ.clear()
    Path(".vendored/manifests/tool.version").write_text("0.9.0\n")
    _main(monkeypatch, inst, "tool", "--pr")
    out = printed(capsys)
    assert ("Auto-merge could not be requested for "
            "https://forge.example/team/r/7") in out
    assert "not here, ***" in out and "fake-forge-token" not in out
