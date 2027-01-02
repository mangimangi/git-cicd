"""What each package's `state` command writes is accepted by the source's
`git-docs build-state`, each in a scratch repository of its own. Needs the
Python package markdown (ci/setup.sh installs it)."""

import json
import subprocess
import sys

import pytest

from tests.conftest import CI, GIT_ENV, git, load_script

REPO_ROOT = CI.parent
common = load_script("common", REPO_ROOT / "shared/common.py")
GIT_DOCS = REPO_ROOT / "git-docs/git-docs"


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    path.mkdir()
    git(path, "init", "-q")
    return path


def write(repo, path, content):
    file = repo / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content if isinstance(content, str)
                    else json.dumps(content))


def program(path):
    """The start of a command that runs a program of the source: a config may
    not name one outside the repository by its path alone."""
    return ["env", sys.executable, REPO_ROOT / path]


def built(repo, *command):
    """{page: its text} of the section `tool` that build-state makes of what
    the command, run in the repository, hands over."""
    write(repo, "VERSION", "1.0.0\n")
    write(repo, ".vendored/configs/git-docs.json", {
        "title": "t", "packages": [
            {"name": "p", "summary": "s", "version_file": "VERSION"}],
        "state": {"tools": [
            {"name": "tool", "command": [*map(str, command)]}]}})
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "state")
    result = subprocess.run([sys.executable, GIT_DOCS, "build-state"],
                            cwd=repo, capture_output=True, text=True,
                            env=GIT_ENV)
    assert result.returncode == 0, result.stderr
    return {page.name: page.read_text()
            for page in (repo / "_state/tool").glob("*.html")}


def test_git_docs(repo):
    pages = built(repo, *program("git-docs/git-docs"), "state")
    assert set(pages) == {"index.html", "config.json.html"}


@pytest.mark.parametrize("records", [[{"id": "a"}, {"id": "b"}], []])
def test_a_kind_the_shared_part_wrote(repo, tmp_path, records):
    draft = {"$schema": "https://json-schema.org/draft/2020-12/schema"}
    write(repo, "templates/config.schema", {**draft, "type": "object"})
    write(repo, "templates/things.schema", {**draft,
        "type": "object", "properties": {"id": {"type": "string"}}})
    write(repo, "templates/things.view.json", {"id": "id", "columns": ["id"]})
    common.write_state(repo / "handed", {}, repo / "templates", things=records)
    pages = built(repo, "cp", "-R", "handed/.")
    assert f">{len(records)} records</p>" in pages["things.records.html"]
