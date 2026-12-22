"""docs/cli.md: every command's --help, verbatim, generated and kept current.

Each command git-semver installs ends its --help in man-style FILES and EXIT
STATUS sections, and docs/cli.md holds each --help in a fixed order (the
renderer, git-cicd docs build, reads the file and never runs a tool).

Regenerate, from the package directory, on the floor Python of
pyproject.toml (requires-python):

    CLI_MD_WRITE=1 python3 -m pytest tests/test_cli_md.py

argparse lays out help differently across Python minors, so the comparison
(and the write) runs on the floor only and is skipped elsewhere, naming it.
"""

import difflib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
CLI_MD = ROOT / "docs" / "cli.md"
REGENERATE = "CLI_MD_WRITE=1 python3 -m pytest tests/test_cli_md.py"

# (heading, script relative to the package, arguments before --help), in
# the order docs/cli.md shows them.
COMMANDS = [
    ('git-semver', 'git-semver', []),
    ('git-semver version', 'git-semver', ['version']),
    ('git-semver check', 'git-semver', ['check']),
    ('git-semver bump', 'git-semver', ['bump']),
    ('git-semver bump-all', 'git-semver', ['bump-all']),
    ('git-semver tag', 'git-semver', ['tag']),
    ('git-semver released', 'git-semver', ['released']),
    ('git-semver releasable', 'git-semver', ['releasable']),
    ('git-semver build-name', 'git-semver', ['build-name']),
    ('git-semver label', 'git-semver', ['label']),
    ('git-semver unlabel', 'git-semver', ['unlabel']),
    ('git-semver labels', 'git-semver', ['labels']),
    ('git-semver check-bump', 'git-semver', ['check-bump']),
    ('release', 'release', []),
]


def floor():
    """(major, minor) of requires-python in pyproject.toml."""
    text = (ROOT / "pyproject.toml").read_text()
    major, minor = re.search(r'requires-python = ">=(\d+)\.(\d+)"',
                             text).groups()
    return int(major), int(minor)


def help_text(script, args, cwd):
    env = dict(os.environ, COLUMNS="80")
    env.pop("LINES", None)
    result = subprocess.run(
        [sys.executable, str(ROOT / script), *args, "--help"],
        cwd=str(cwd), env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    return result.stdout


def render(cwd):
    parts = [
        "# git-semver commands\n",
        "Generated from each command's `--help` by `tests/test_cli_md.py`; "
        "do not edit. Regenerate from the package directory on Python "
        "%d.%d: `%s`.\n" % (*floor(), REGENERATE),
    ]
    for heading, script, args in COMMANDS:
        text = help_text(script, args, cwd).rstrip("\n")
        parts.append(f"## {heading}\n\n```text\n{text}\n```\n")
    return "\n".join(parts)


@pytest.mark.parametrize("heading,script,args", COMMANDS,
                         ids=[c[0] for c in COMMANDS])
def test_help_ends_in_files_and_exit_status(heading, script, args, tmp_path):
    text = help_text(script, args, tmp_path)
    files = text.find("\nFILES\n")
    exit_status = text.find("\nEXIT STATUS\n")
    assert 0 < files < exit_status, heading
    # EXIT STATUS is the last section: nothing but its lines after it.
    tail = text[exit_status + 1:].splitlines()[1:]
    assert tail and all(line.startswith("  ") for line in tail if line), \
        heading


def test_cli_md_is_current(tmp_path):
    want = floor()
    if sys.version_info[:2] != want:
        pytest.skip("argparse's help layout differs across Python minors: "
                    "docs/cli.md is compared on the floor of "
                    "requires-python, Python %d.%d" % want)
    text = render(tmp_path)
    if os.environ.get("CLI_MD_WRITE"):
        CLI_MD.write_text(text)
    current = CLI_MD.read_text() if CLI_MD.is_file() else ""
    if current != text:
        diff = "".join(difflib.unified_diff(
            current.splitlines(keepends=True), text.splitlines(keepends=True),
            "docs/cli.md (committed)", "docs/cli.md (from --help)"))
        pytest.fail(f"docs/cli.md is not current; regenerate it from the "
                    f"package directory with: {REGENERATE}\n{diff}")


def test_cli_md_names_every_command_of_the_contract():
    contract = json.loads((ROOT / "contract.json").read_text())
    names = [c["name"] for c in contract["commands"]]
    headings = [c[0] for c in COMMANDS]
    assert [n for n in names if n not in headings] == []
    assert all(c["help"] == "docs/cli.md" for c in contract["commands"])


@pytest.mark.parametrize("flag", ["-h", "--help"])
def test_release_help_exits_0(flag, tmp_path):
    result = subprocess.run([sys.executable, str(ROOT / "release"), flag],
                            cwd=str(tmp_path), capture_output=True,
                            text=True, timeout=60)
    assert result.returncode == 0
    assert result.stdout.startswith("usage: release [-h]\n")


def test_release_any_other_argument_still_fails(tmp_path):
    result = subprocess.run([sys.executable, str(ROOT / "release"), "foo"],
                            cwd=str(tmp_path), capture_output=True,
                            text=True, timeout=60)
    assert result.returncode == 1
    assert "release takes no subcommand (given 'foo')" in result.stderr
