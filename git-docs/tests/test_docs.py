"""`git-docs docs`: the document of the tool's commands, from the --help they print,
in the form a site takes; and `git-docs state`: its config, for the state site."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
TOOL = ROOT / "git-docs"
EXIT_ERROR = 2


def run(*args, cwd, **env):
    kept = {k: v for k, v in os.environ.items() if k != "LINES"}
    return subprocess.run([sys.executable, str(TOOL), *args], cwd=cwd,
                          env={**kept, "COLUMNS": "80", **env},
                          capture_output=True, text=True, timeout=60)


def written(tmp_path, **env):
    """The one page, written outside any repository."""
    result = run("docs", "out", cwd=tmp_path, **env)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    page, = (tmp_path / "out").iterdir()
    assert page.name == "git-docs-commands.md"
    return page.read_text()


def test_the_page_holds_every_commands_help(tmp_path):
    page = written(tmp_path)
    assert re.match(r"---\nname: (\S.*)\ndescription: \S.*\n---\n# \1\n", page)
    shown = re.findall(r"(?ms)^## ([^\n]+)\n\n```text\n(.*?)\n```$", page)
    # argparse's error for no such command names each there is
    names = re.findall(r"'?([\w-]+)'?", run(
        "nope", cwd=tmp_path).stderr.split("(choose from ")[1])
    assert [name for name, _ in shown] == [
        "git-docs", *(f"git-docs {name}" for name in names)]
    for name, text in shown:
        printed = run(*name.split()[1:], "--help", cwd=tmp_path).stdout
        assert printed.rstrip() == text, name
        files, exits = text.find("\nFILES\n"), text.find("\nEXIT STATUS\n")
        assert 0 < files < exits, name
        tail = text[exits + 1:].splitlines()[1:]
        assert tail and all(line.startswith("  ") for line in tail if line)


def test_the_page_is_the_same_every_time_and_on_every_terminal(tmp_path):
    first = written(tmp_path)
    assert written(tmp_path) == first
    assert written(tmp_path, COLUMNS="40", FORCE_COLOR="1") == first


def test_a_directory_that_cannot_be_written_is_an_error(tmp_path):
    (tmp_path / "file").write_text("")
    result = run("docs", "file", cwd=tmp_path)
    assert result.returncode == EXIT_ERROR
    assert "cannot write file/git-docs-commands.md" in result.stderr


def test_state_hands_over_the_config_as_it_is(tmp_path):
    repo, out = tmp_path / "repo", tmp_path / "out"
    config = repo / ".vendored/configs/git-docs.json"
    config.parent.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", repo], check=True)
    result = run("state", str(out), cwd=repo)
    assert result.returncode == EXIT_ERROR and not out.exists()
    assert "config: cannot read" in result.stderr
    # a setting the schema refuses is shown by build-state, not hidden here
    config.write_text('{"title": 5, "unknown": true}')
    (repo / "below").mkdir()
    for _ in range(2):
        result = run("state", str(out), cwd=repo / "below")
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
        assert sorted(p.name for p in out.iterdir()) == [
            "config.json", "config.schema"]
    assert json.loads((out / "config.json").read_text()) == {
        "title": 5, "unknown": True}
    assert (out / "config.schema").read_bytes() == (
        ROOT / "templates/config.schema").read_bytes()
    result = run("state", str(config), cwd=repo)
    assert result.returncode == EXIT_ERROR
    assert f"cannot write the state: {config}: File exists" in result.stderr


def test_the_page_is_not_committed():
    assert not (ROOT / "docs" / "cli.md").exists()
    assert not list((ROOT / "docs").glob("*-commands.md"))
