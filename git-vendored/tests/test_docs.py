"""`audit docs`: the document of git-vendored's commands, from the --help each
prints, in the form git-docs takes."""

import os
import re
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
AUDIT = ROOT / "templates" / "audit"
COMMANDS = {**{name: ROOT / "templates" / name for name in (
    "install", "check", "remove", "audit", "update-vendored-workspace")},
    "check-vendor-contract": ROOT / "check-vendor-contract"}


def run(script, *args, cwd, **env):
    kept = {k: v for k, v in os.environ.items() if k != "LINES"}
    return subprocess.run([sys.executable, str(script), *args], cwd=cwd,
                          env={**kept, "COLUMNS": "80", **env},
                          capture_output=True, text=True, timeout=60)


def written(tmp_path, audit=AUDIT, **env):
    result = run(audit, "docs", "out", cwd=tmp_path, **env)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    page, = (tmp_path / "out").iterdir()
    assert page.name == "git-vendored-commands.md"
    return page.read_text()


def sections(page):
    return dict(re.findall(r"(?ms)^## ([^\n]+)\n\n```text\n(.*?)\n```$", page))


def test_the_page_holds_every_commands_help(tmp_path):
    page = written(tmp_path)
    assert re.match(r"---\nname: (\S.*)\ndescription: \S.*\n---\n# \1\n", page)
    shown = sections(page)
    assert list(shown) == list(COMMANDS)
    for name, text in shown.items():
        printed = run(COMMANDS[name], "--help", cwd=tmp_path).stdout
        assert printed.rstrip() == text, name
        files, exits = text.find("\nFILES\n"), text.find("\nEXIT STATUS\n")
        assert 0 < files < exits, name
        tail = text[exits + 1:].splitlines()[1:]
        assert tail and all(line.startswith("  ") for line in tail if line)


def test_the_page_is_the_same_every_time_and_on_every_terminal(tmp_path):
    first = written(tmp_path)
    assert written(tmp_path) == first
    assert written(tmp_path, COLUMNS="40", FORCE_COLOR="1") == first


@pytest.fixture
def installed(tmp_path):
    """The commands where install.sh puts them."""
    root = tmp_path / ".vendored"
    package = root / "pkg" / "git-vendored"
    package.mkdir(parents=True)
    (root / "lib").mkdir()
    for name in ("install", "check", "remove", "audit"):
        shutil.copy2(COMMANDS[name], root / name)
    shutil.copy2(COMMANDS["update-vendored-workspace"], package)
    return root


def load(path):
    """The audit at `path`, as a module: in this process, so that what an
    install does is measured too."""
    module = types.ModuleType("audit_docs")
    module.__file__ = str(path)
    exec(compile(AUDIT.read_text(), str(AUDIT), "exec"), module.__dict__)
    return module


def test_an_install_writes_the_commands_it_has(installed, tmp_path):
    page = written(tmp_path, installed / "audit")
    shown = {k: v for k, v in COMMANDS.items() if k != "check-vendor-contract"}
    assert list(sections(page)) == list(shown)
    load(installed / "audit").write_docs(str(tmp_path / "here"))
    assert (tmp_path / "here/git-vendored-commands.md").read_text() == page


def test_a_command_that_is_broken_is_an_error(installed, tmp_path, capsys):
    (installed / "check").write_text("raise SystemExit('no good')\n")
    with pytest.raises(SystemExit) as stopped:
        load(installed / "audit").write_docs(str(tmp_path / "out"))
    assert stopped.value.code == 2
    assert "check --help failed: no good" in capsys.readouterr().err


@pytest.mark.parametrize("args,said", [
    (["pages", "out"], "usage: audit docs DIRECTORY"),
    (["docs"], "usage: audit docs DIRECTORY"),
    (["docs", "--help"], "usage: audit docs DIRECTORY"),
    (["docs", "a", "b"], "usage: audit docs DIRECTORY"),
    (["docs", "file"], "cannot write file/git-vendored-commands.md"),
])
def test_what_cannot_be_done_is_refused(tmp_path, args, said):
    (tmp_path / "file").write_text("")
    result = run(AUDIT, *args, cwd=tmp_path)
    assert result.returncode == 2 and said in result.stderr


def test_the_page_is_not_committed():
    assert not (ROOT / "docs" / "cli.md").exists()
    assert not list((ROOT / "docs").glob("*-commands.md"))
