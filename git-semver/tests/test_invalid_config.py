"""A config that is not valid JSON is one named error, never a traceback.

Every command of git-semver that reads .vendored/configs/git-semver.json,
release among them, run as a subprocess the way CI runs them against a config with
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
    ["check-bump", "--base", "HEAD"],
    ["bump", "patch"],
    ["releasable"],
])
def test_git_semver_names_the_file_and_the_error(repo, command):
    result = _run(repo, GIT_SEMVER, *command)
    assert result.returncode == 1
    assert "Traceback" not in result.stderr
    assert result.stderr == (
        f"error: config: {CONFIG} is not valid JSON: {PARSE_ERROR}\n")


def test_git_semver_names_a_config_given_with_config(repo):
    (repo / "other.json").write_text('{"files": [\n')
    result = _run(repo, GIT_SEMVER, "--config", "other.json", "version")
    assert result.returncode == 1
    assert result.stderr == (
        f"error: config: other.json is not valid JSON: {PARSE_ERROR}\n")


@pytest.mark.parametrize("trigger", ["merge", "manual"])
def test_release_names_the_file_and_the_error(repo, trigger):
    result = _run(repo, GIT_SEMVER, "release", CICD_TRIGGER=trigger)
    assert result.returncode == 1
    assert "Traceback" not in result.stderr
    assert result.stderr == (
        f"error: config: {CONFIG} is not valid JSON: {PARSE_ERROR}\n")


NOT_TEXT = b'{"version_file": "caf\xe9"}\n'


@pytest.mark.parametrize("command", [
    ["version"], ["bump", "patch"], ["check-bump", "--base", "HEAD"]])
def test_a_config_that_is_not_utf_8_is_named(repo, command):
    (repo / CONFIG).write_bytes(NOT_TEXT)
    result = _run(repo, GIT_SEMVER, *command)
    assert (result.returncode, result.stderr) == (
        1, f"error: config: {CONFIG} is not UTF-8 text\n")


@pytest.mark.parametrize("file,command", [
    ("VERSION", ["version"]), ("CHANGELOG.md", ["bump", "patch"]),
    ("setup.cfg", ["bump", "patch"]), ("release-labels.json", ["labels"])])
def test_a_file_that_is_not_utf_8_is_named(repo, file, command):
    (repo / CONFIG).write_text(
        '{"changelog": {}, "updates": {"setup.cfg": ["version = "]}}\n')
    for name, text in (("VERSION", "1.2.3\n"), ("CHANGELOG.md", "# C\n"),
                       ("setup.cfg", "version = 1.2.3\n")):
        (repo / name).write_text(text)
    (repo / file).write_bytes(NOT_TEXT)
    result = _run(repo, GIT_SEMVER, *command)
    assert result.returncode == 1
    assert result.stderr.startswith("error: ")
    assert result.stderr.endswith(f"{file} is not UTF-8 text\n")
    assert len(result.stderr.splitlines()) == 1


def test_a_bump_keeps_the_text_of_a_file_whatever_the_locale(repo):
    (repo / CONFIG).write_text(
        '{"changelog": {}, "updates": {"setup.cfg": ["version = "]}}\n')
    for name, text in (("CHANGELOG.md", "# Caf\u00e9\n"),
                       ("setup.cfg", "# caf\u00e9\nversion = 1.0.0\n")):
        (repo / name).write_text(text, encoding="utf-8")
    result = _run(repo, "-X", "utf8=0", GIT_SEMVER, "bump", "patch",
                  LC_ALL="C", PYTHONCOERCECLOCALE="0")
    assert result.returncode == 0, result.stderr
    assert (repo / "setup.cfg").read_text(encoding="utf-8") == \
        "# caf\u00e9\nversion = 1.0.1\n"
    assert (repo / "CHANGELOG.md").read_text(encoding="utf-8").startswith(
        "# Caf\u00e9\n")
