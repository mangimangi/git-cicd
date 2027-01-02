"""`install docs`: the document of git-vendored's commands, from the --help each
prints, in the form git-docs takes."""

import os
import re
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

from conftest import install_common, install_json

ROOT = Path(__file__).parent.parent
TEMPLATES = ROOT / "templates"
INSTALL = TEMPLATES / "install"
# the page's sections, in order: the program and its command
COMMANDS = {
    "install": ("install",), "install docs": ("install", "docs"),
    "install install-doc": ("install", "install-doc"),
    "install state": ("install", "state"),
    "install check-vendor-contract": ("install", "check-vendor-contract"),
    "check": ("check",), "remove": ("remove",),
    "update-vendored-workspace": ("update-vendored-workspace",)}


def run(script, *args, cwd, **env):
    kept = {k: v for k, v in os.environ.items() if k != "LINES"}
    return subprocess.run([sys.executable, str(script), *args], cwd=cwd,
                          env={**kept, "COLUMNS": "80", **env},
                          capture_output=True, text=True, timeout=60)


def written(tmp_path, install=INSTALL, **env):
    result = run(install, "docs", "out", cwd=tmp_path, **env)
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
        program, *command = COMMANDS[name]
        printed = run(TEMPLATES / program, *command, "--help",
                      cwd=tmp_path).stdout
        assert printed.rstrip() == text, name
        files, exits = text.find("\nFILES\n"), text.find("\nEXIT STATUS\n")
        assert 0 < files < exits, name
        tail = text[exits + 1:].splitlines()[1:]
        assert tail and all(line.startswith("  ") for line in tail if line)


def test_the_page_has_every_program_that_is_installed():
    programs = {path.name for path in TEMPLATES.iterdir()
                if path.is_file() and path.read_bytes().startswith(
                    b"#!/usr/bin/env python3\n")}
    assert programs == {program for program, *_ in COMMANDS.values()}


def test_the_page_is_the_same_every_time_and_on_every_terminal(tmp_path):
    first = written(tmp_path)
    assert written(tmp_path) == first
    assert written(tmp_path, COLUMNS="40", FORCE_COLOR="1") == first


@pytest.fixture
def installed(tmp_path):
    """The commands where an install puts them."""
    root = tmp_path / ".vendored"
    package = root / "pkg" / "git-vendored"
    package.mkdir(parents=True)
    for name in ("install", "check", "remove"):
        shutil.copy2(TEMPLATES / name, root / name)
    shutil.copy2(TEMPLATES / "update-vendored-workspace", package)
    install_common(tmp_path)
    return root


def load(path):
    """The installer at `path`, as a module: in this process, so that what an
    install does is measured too."""
    module = types.ModuleType("install_docs")
    module.__file__ = str(path)
    exec(compile(INSTALL.read_text(), str(INSTALL), "exec"), module.__dict__)
    return module


def test_an_install_writes_the_commands_it_has(installed, tmp_path):
    page = written(tmp_path, installed / "install")
    assert page == written(tmp_path)
    load(installed / "install").write_docs(str(tmp_path / "here"))
    assert (tmp_path / "here/git-vendored-commands.md").read_text() == page


def test_a_command_that_is_broken_is_an_error(installed, tmp_path, capsys):
    (installed / "check").write_text("raise SystemExit('no good')\n")
    with pytest.raises(SystemExit) as stopped:
        load(installed / "install").run_command(
            ["docs", str(tmp_path / "out")])
    assert stopped.value.code == 2
    assert "check --help failed: no good" in capsys.readouterr().err


@pytest.mark.parametrize("args,said", [
    (["docs"], "usage: install docs [-h] DIRECTORY"),
    (["docs", "a", "b"], "usage: install docs [-h] DIRECTORY"),
    (["install-doc", "file"], "usage: install install-doc [-h] FILE"),
    (["check-vendor-contract"], "usage: install check-vendor-contract [-h]"),
    (["docs", "file"], "cannot write file/git-vendored-commands.md"),
])
def test_what_cannot_be_done_is_refused(tmp_path, args, said):
    (tmp_path / "file").write_text("")
    result = run(INSTALL, *args, cwd=tmp_path)
    assert result.returncode == 2 and said in result.stderr


# ── install-doc: what one install.json installs ───────────────────────────

def install_doc(tmp_path, shipped, vendor="tool"):
    """The document of an install.json, by the command, with nothing else
    beside the file."""
    path = tmp_path / vendor / "install.json"
    path.parent.mkdir()
    path.write_text(shipped)
    result = run(INSTALL, "install-doc", str(path), "out/docs", cwd=tmp_path)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    written, = (tmp_path / "out/docs").iterdir()
    assert written.name == f"{vendor}-install.md"
    return written.read_text()


def test_install_doc_says_all_the_file_says(tmp_path):
    text = install_doc(tmp_path, install_json(
        ("src/a|b", ".vendored/pkg/tool/a"), ("run", ".vendored/x", True),
        config={"template": "c.json", "schema": "c.schema"},
        registry={"install_branch": "chore/get-tool",
                  "allowed": ["one", "two`"]},
        generates={"paths": ["one"], "command": [".vendored/x", "make it"]}))
    assert text.startswith("---\nname: What tool installs\ndescription: ")
    for row in ("| `src/a\\|b` | `.vendored/pkg/tool/a` | no |",
                "| `run` | `.vendored/x` | yes |",
                "| Made when there is none | `.vendored/configs/tool.json` |",
                "| From | `c.json` |", "| Its schema | `c.schema` |",
                "| Install branch | `chore/get-tool` |",
                "| The repository may edit | `one`, `` two` `` |",
                "| Paths | `one` |", "| Command | `.vendored/x 'make it'` |"):
        assert row in text.splitlines(), row


def test_install_doc_leaves_out_what_is_ignored(tmp_path):
    allowed = {"allowed": ["docs/*.md"]}
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    new.mkdir()
    assert install_doc(old, install_json(
        registry={**allowed, "protected": ["own/**"]})) == \
        install_doc(new, install_json(registry=allowed))


def test_install_doc_of_the_least_file(tmp_path):
    text = install_doc(tmp_path, install_json(registry={"allowed": []}))
    for row in ("| From | nothing: it is `{}` |", "| Its schema | none |",
                "| Install branch | the default of the format |",
                "| The repository may edit | none |"):
        assert row in text.splitlines(), row
    assert text.endswith("## Generated files\n\nNone.\n")


@pytest.mark.parametrize("shipped,said", [
    (None, "cannot read tool/install.json"), ("{", "cannot read tool/install"),
    ("[]", "tool/install.json is no install.json"),
    ('{"files": [{}]}', "tool/install.json is no install.json")])
def test_install_doc_of_another_file_is_refused(tmp_path, shipped, said):
    if shipped is not None:
        (tmp_path / "tool").mkdir()
        (tmp_path / "tool/install.json").write_text(shipped)
    result = run(INSTALL, "install-doc", "tool/install.json", "out", cwd=tmp_path)
    assert result.returncode == 2 and said in result.stderr
    assert not (tmp_path / "out").exists()


def test_the_page_is_not_committed():
    assert not (ROOT / "docs" / "cli.md").exists()
    assert not list((ROOT / "docs").glob("*-commands.md"))


def test_install_doc_of_values_that_would_break_the_page(tmp_path):
    """A bar, a line break and backticks are in the cell, not of the table."""
    text = install_doc(tmp_path, install_json(
        ("a|b\nc", ".vendored/pkg/tool/a"),
        registry={"allowed": ["one``two", "`"]}))
    rows = text.splitlines()
    assert "| `a\\|b c` | `.vendored/pkg/tool/a` | no |" in rows
    assert "| The repository may edit | ```one``two```, `` ` `` |" in rows
