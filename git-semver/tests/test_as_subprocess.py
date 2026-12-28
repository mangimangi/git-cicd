"""git-semver started as a real process, the way CI runs them.

These run the script as a subprocess, so they cover the
`if __name__ == "__main__"` entry point and show that coverage counts a
script a test starts as a subprocess (`patch = ["subprocess"]` in
pyproject.toml).
"""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
GIT_SEMVER = str(ROOT / "git-semver")


def _env():
    """The test's environment without the CI variables a job gives."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CICD_", "GITHUB_", "INPUT_"))}
    return env


def _run(cwd, *cmd):
    return subprocess.run([sys.executable, *cmd], cwd=cwd, env=_env(),
                          capture_output=True, text=True, check=False)


class TestGitSemverProcess:
    def test_version_prints_version(self, tmp_path):
        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
        (tmp_path / ".semver").mkdir()
        (tmp_path / ".semver" / "config.json").write_text(
            json.dumps({"files": [], "updates": {}}))
        (tmp_path / "VERSION").write_text("1.4.2\n")
        result = _run(tmp_path, GIT_SEMVER, "--config", ".semver/config.json",
                      "version")
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == "1.4.2"

    def test_error_names_the_problem_and_exits_1(self, tmp_path):
        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
        (tmp_path / ".semver").mkdir()
        (tmp_path / ".semver" / "config.json").write_text(
            json.dumps({"files": [], "updates": {}}))
        result = _run(tmp_path, GIT_SEMVER, "--config", ".semver/config.json",
                      "version")
        assert result.returncode == 1
        assert result.stderr.startswith("error: ")
        assert "VERSION" in result.stderr
