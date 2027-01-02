"""How the programs come by shared/common.py: each package installs its copy,
one loader reads it, and nothing in it is written a second time."""

import ast
import json
import shutil
import subprocess
import sys

import pytest

from tests.conftest import COMMON, REPO_ROOT, common

PACKAGES = sorted(p.parent.name for p in REPO_ROOT.glob("git-*/install.json"))
MANIFESTS = {package: json.loads(
    (REPO_ROOT / package / "install.json").read_text())["files"]
    for package in PACKAGES}


def programs():
    """{path: its syntax tree} of the Python programs and adapters."""
    found = {}
    for directory in ("ci", *PACKAGES, *(f"{p}/templates" for p in PACKAGES),
                      "git-cicd/runners", "git-cicd/facts", "shared/hosts",
                      "shared/runners"):
        for path in sorted((REPO_ROOT / directory).glob("*")):
            if path.is_file() and (path.suffix == ".py" or path.read_bytes()
                                   .startswith(b"#!/usr/bin/env python3\n")):
                text = path.read_text()
                found[str(path.relative_to(REPO_ROOT))] = (
                    text, ast.parse(text))
    return found


PROGRAMS = programs()
LOADERS = {path: ast.get_source_segment(text, node)
           for path, (text, tree) in PROGRAMS.items() for node in tree.body
           if isinstance(node, ast.FunctionDef) and node.name == "load_common"}
# ci/check-upgrade is this repository's own and is not installed
INSTALLED = [path for path in LOADERS if not path.startswith("ci/")]


def test_the_loader_is_the_same_in_every_program_that_has_one():
    assert {"git-cicd/git-cicd", "git-docs/git-docs", "git-semver/git-semver",
            "git-vendored/templates/install"} <= set(LOADERS)
    assert len(set(LOADERS.values())) == 1


def test_one_way_to_load_the_installer():
    """git-vendored's other programs read it with the same lines, and none
    in another way."""
    loaders = {path: ast.get_source_segment(text, node)
               for path, (text, tree) in PROGRAMS.items()
               for node in tree.body if isinstance(node, ast.FunctionDef)
               and node.name == "load_installer"}
    assert set(loaders) == {f"git-vendored/templates/{name}" for name in (
        "check", "remove", "update-vendored-workspace")}
    assert len(set(loaders.values())) == 1
    for path in loaders:
        assert "importlib" not in PROGRAMS[path][0], path


def test_no_helper_is_written_twice():
    """A function or class with the same body in two programs belongs in
    shared/common.py, and nothing that is there is in a program."""
    written = {}
    trees = {**{path: tree for path, (_, tree) in PROGRAMS.items()},
             "shared/common.py": ast.parse(COMMON.read_text())}
    for path, tree in trees.items():
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                continue
            body = node.body[1:] if ast.get_docstring(node) else node.body
            if body:    # an exception with only a docstring is its name
                key = (node.name.lstrip("_"), ast.dump(node.args) if
                       isinstance(node, ast.FunctionDef) else "",
                       *map(ast.dump, body))
                written.setdefault(key, []).append((path, node.name))
    twice = {places[0][1] for places in written.values() if len(places) > 1}
    assert twice == {"load_common", "load_installer"}


# A name that several programs define, each with a body of its own, and why
# that is right. Any other is one helper written twice, and goes to common.py.
SAME_NAME = {
    "main": "each program's own start",
    "build_parser": "each program's own command line",
    "run": "each program's own work, after its command line is read",
    "cmd_docs": "each tool's own reference, written with write_document",
    "cmd_state": "each tool's own records, written with write_state",
    "load_config": "each tool's own fields, read with read_config",
    "hide": "redact with the tokens that this program may hold",
    "host_adapter": "Adapters with this tool's config and its own error",
    "say": "the workspace step's lines begin with its name, git-semver's and "
           "the installer's differ in whose runner they ask",
    "default_branch": "each asks its own config first, and with its own token",
    "help_epilog": "the installer's names the options of its other commands",
    "github_words": "a file of each of two interfaces, git-cicd's runner and "
                    "the shared one",
    "parse_labels": "git-semver writes the file and refuses more; check-upgrade "
                    "never takes its expectation from the tool it checks",
    "ruling_labels": "as parse_labels: check-upgrade reads labels itself",
    "read_registry": "check reads the file at a commit too, and goes on when "
                     "it is broken",
    "read_manifest": "check reads the file at a commit too",
    "read_text": "check reads at a commit too; git-semver raises its error",
    "read_json": "git-docs says what is wrong, the installer only that it is",
    "read_version": "each tool's own answer to a version that is not one",
    "run_git": "check-upgrade joins the output and has a timeout, git-semver "
               "raises its error",
    "run_command": "git-docs runs a package's, the installer one of its own",
    "refuse": "the installer refuses a vendor, remove a pull request",
    "result_line": "of a baseline, and of a job",
    "same": "of two statements, and of two files",
    "tracked_files": "check reads them at a commit too, git-cicd in the index",
}


def test_one_name_is_one_helper():
    """The same name with another body is how a second way to do one thing
    stays unseen."""
    bodies = {}
    for path, tree in {**{path: tree for path, (_, tree) in PROGRAMS.items()},
                       "shared/common.py": ast.parse(COMMON.read_text())
                       }.items():
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                code = node.body[bool(ast.get_docstring(node)):]
                bodies.setdefault(node.name.lstrip("_"), {}).setdefault(
                    (ast.dump(node.args), *map(ast.dump, code)),
                    []).append(path)
    several = {name: sorted(sum(found.values(), []))
               for name, found in bodies.items() if len(found) > 1}
    assert {name: paths for name, paths in several.items()
            if name not in SAME_NAME} == {}
    assert set(SAME_NAME) == set(several) and all(SAME_NAME.values())


@pytest.mark.parametrize("package", PACKAGES)
def test_every_package_installs_its_copy(package):
    """And the adapters it loads: the directories, so that a new host or
    runner is a file there and no change of a manifest."""
    kinds = {"git-cicd": ["hosts"], "git-docs": ["hosts"],
             "git-semver": ["hosts", "runners"],
             "git-vendored": ["hosts", "runners"]}[package]
    assert [f for f in MANIFESTS[package] if "shared" in f["from"]] == [
        {"from": f"../shared/{name}", "to": f".vendored/pkg/{package}/{name}"}
        for name in ("common.py", *kinds)]


def lay_out(root, program):
    """The program where its package's install puts it under `root`, without
    its helpers; returns (it, where the helpers' copy goes)."""
    package, _, rel = program.partition("/")
    to, = [f["to"] for f in MANIFESTS[package] if f["from"] == rel]
    tool = root / to
    tool.parent.mkdir(parents=True)
    shutil.copy(REPO_ROOT / program, tool)
    copy = root / f".vendored/pkg/{package}/common.py"
    copy.parent.mkdir(parents=True, exist_ok=True)
    return tool, copy


def run(tool, **options):
    return subprocess.run([sys.executable, str(tool), "--help"],
                          capture_output=True, text=True, **options)


@pytest.mark.parametrize("program", INSTALLED)
def test_an_installed_program_reads_its_own_copy_only(program, tmp_path):
    root = tmp_path / "repository"
    tool, copy = lay_out(root, program)
    # what another place has is not taken: beside the repository and in it,
    # beside the packages, in another package and where the program is started
    for place in (tmp_path / "shared", root / "shared", root,
                  root / ".vendored/shared", root / ".vendored/pkg/shared",
                  root / ".vendored", root / ".vendored/pkg/other"):
        place.mkdir(exist_ok=True)
        (place / "common.py").write_text("raise SystemExit('a stranger')\n")
    result = run(tool, cwd=root)
    assert (result.returncode, result.stdout) == (2, "")
    line, = result.stderr.splitlines()
    assert line.startswith(f"error: {tool.name} cannot read its shared "
                           "helpers: ")
    assert str(copy) in line

    copy.write_text("raise SystemExit('its own copy')\n")
    assert run(tool, cwd=root).stderr == "its own copy\n"
    copy.write_text("def broken(\n")
    result = run(tool, cwd=root)
    assert result.returncode == 2 and len(result.stderr.splitlines()) == 1
    assert not list(root.rglob("__pycache__"))


@pytest.mark.parametrize("program", LOADERS)
def test_in_the_source_a_program_reads_the_one_file(program, tmp_path):
    tool = tmp_path / program
    tool.parent.mkdir(parents=True)
    shutil.copy(REPO_ROOT / program, tool)
    (tmp_path / "shared").mkdir()
    (tmp_path / "shared/common.py").write_text("raise SystemExit('source')\n")
    assert run(tool, cwd=tmp_path).stderr == "source\n"


def test_the_file_is_no_program():
    assert not COMMON.read_text().startswith("#!")
    assert common.__doc__
