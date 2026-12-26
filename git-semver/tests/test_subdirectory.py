"""git-semver started in a directory below the repository's root: the config
and the paths in it are the root's, a path on the command line is the caller's."""

import json
import os
import subprocess
import sys

import pytest

from tests.conftest import ROOT

CONFIG = {
    "files": ["src/**"], "updates": {"src/version.txt": "file"},
    "changelog": {}, "push_bump": False,
    "web": {"version_file": "web/VERSION", "files": ["web/**"]}}


def git(repo, *args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@e", *args], cwd=repo,
        check=True, capture_output=True, text=True).stdout.strip()


def run(cwd, *args, **env):
    return subprocess.run(
        [sys.executable, str(ROOT / "git-semver"), *args], cwd=cwd, env={
            "PATH": os.environ["PATH"], "HOME": str(cwd), **env},
        capture_output=True, text=True, check=False)


@pytest.fixture
def repo(tmp_path):
    repo = tmp_path / "repo"
    for path, text in {
            ".vendored/configs/git-semver.json": json.dumps(CONFIG),
            "VERSION": "1.0.0\n", "src/version.txt": "1.0.0\n",
            "CHANGELOG.md": "# Changelog\n", "src/deep/a.py": "a\n",
            "web/VERSION": "0.2.0\n"}.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
    git(tmp_path, "init", "-q", "-b", "main", str(repo))
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "first")
    return repo


def test_the_config_and_its_paths_are_the_roots(repo):
    below = repo / "src" / "deep"
    assert run(below, "version").stdout == "1.0.0\n"
    assert run(below, "version", "--subdir", "web").stdout == "0.2.0\n"
    assert run(below, "bump", "minor").returncode == 0
    assert (repo / "VERSION").read_text() == "1.1.0\n"
    assert (repo / "src/version.txt").read_text() == "1.1.0\n"
    assert "## [1.1.0]" in (repo / "CHANGELOG.md").read_text()
    assert git(repo, "status", "--porcelain", "-uall").split() == [
        "M", "CHANGELOG.md", "M", "VERSION", "M", "src/version.txt"]


def test_check_bump_answers_as_from_the_root(repo):
    (repo / "src/deep/a.py").write_text("b\n")
    git(repo, "commit", "-qam", "change")
    below, root = (run(cwd, "check-bump", "--base", "HEAD~1")
                   for cwd in (repo / "src" / "deep", repo))
    assert below.returncode == root.returncode == 1
    assert below.stdout == root.stdout
    assert "root: FAIL: configured files changed (src/deep/a.py)" \
        in below.stdout


def test_a_path_on_the_command_line_starts_where_it_is_typed(repo):
    (repo / "src/other.json").write_text('{"version_file": "web/VERSION"}')
    for cwd, path in ((repo, "src/other.json"), (repo / "src", "other.json"),
                      (repo / "web", "../src/other.json"),
                      (repo / "web", str(repo / "src/other.json"))):
        assert run(cwd, "--config", path, "version").stdout == "0.2.0\n"
    said = run(repo / "web", "--config", "src/other.json", "version")
    assert said.returncode == 1
    assert said.stderr == ("error: config: cannot read web/src/other.json: "
                           "No such file or directory\n")
    assert run(repo / "web", "docs", "out").returncode == 0
    assert (repo / "web/out/git-semver-commands.md").is_file()


def test_outside_a_repository(tmp_path):
    said = run(tmp_path, "version", GIT_CEILING_DIRECTORIES=str(tmp_path))
    assert said.returncode == 2 and said.stdout == ""
    assert said.stderr.startswith(
        "git-semver: not inside a git repository: ")
    assert run(tmp_path, "docs", "out").returncode == 0
