"""A config that is not valid JSON is one named error, never a traceback.

Every command of git-semver that reads .vendored/configs/git-semver.json,
and release, run as a subprocess the way CI runs them against a config with
a typo: each exits non-zero with one line naming the file and the parse
error (gcd-86ca.3).
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
GIT_SEMVER = str(ROOT / "git-semver")
RELEASE = str(ROOT / "release")
CONFIG = ".vendored/configs/git-semver.json"
PARSE_ERROR = "Expecting value: line 2 column 1 (char 12)"


@pytest.fixture
def repo(tmp_path):
    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@e",
                        *args], cwd=tmp_path, check=True,
                       capture_output=True)
    git("init", "-q", "-b", "main")
    (tmp_path / ".vendored" / "configs").mkdir(parents=True)
    (tmp_path / CONFIG).write_text('{"files": [\n')
    (tmp_path / "VERSION").write_text("1.0.0\n")
    git("add", "-A")
    git("commit", "-qm", "initial")
    return tmp_path


def _run(cwd, *cmd, **env):
    clean = {k: v for k, v in os.environ.items()
             if not k.startswith(("CICD_", "GITHUB_", "INPUT_"))}
    clean.update(env)
    return subprocess.run([sys.executable, *cmd], cwd=cwd, env=clean,
                          capture_output=True, text=True, check=False)


@pytest.mark.parametrize("command", [
    ["version"],
    ["check"],
    ["check-bump", "--base", "HEAD"],
    ["bump", "patch", "--no-push"],
    ["bump-all", "--since", "HEAD", "--no-push"],
    ["tag"],
    ["releasable"],
])
def test_git_semver_names_the_file_and_the_error(repo, command):
    result = _run(repo, GIT_SEMVER, *command)
    assert result.returncode == 1
    assert "Traceback" not in result.stderr
    assert result.stderr == (
        f"Error: {CONFIG}: invalid JSON: {PARSE_ERROR}\n")


def test_git_semver_names_a_config_given_with_config(repo):
    (repo / "other.json").write_text('{"files": [\n')
    result = _run(repo, GIT_SEMVER, "--config", "other.json", "version")
    assert result.returncode == 1
    assert result.stderr == f"Error: other.json: invalid JSON: {PARSE_ERROR}\n"


@pytest.mark.parametrize("trigger", ["merge", "manual"])
def test_release_names_the_file_and_the_error(repo, trigger):
    result = _run(repo, RELEASE, CICD_TRIGGER=trigger)
    assert result.returncode == 1
    assert "Traceback" not in result.stderr
    assert result.stderr == (
        f"Error: {CONFIG} is not valid JSON: {PARSE_ERROR}\n")
