"""git-cicd needs Python and git, no package."""

import subprocess
import sys


def test_the_tool_runs_with_the_standard_library_alone(repo):
    """-S leaves site-packages out, -I the user's and PYTHONPATH's: what this
    suite's own virtualenv holds (pytest) cannot be imported there."""
    alone = [sys.executable, "-I", "-S"]
    assert subprocess.run([*alone, "-c", "import pytest"],
                          capture_output=True).returncode == 1
    tool = repo.install_tool()
    repo.script("ci/test.sh")
    repo.config({"jobs": {"test": {"on": ["open"], "branches": ["**"],
                                   "steps": ["ci/test.sh"]}}})
    repo.git("add", "-A")
    for args in (["validate"], ["generate"], ["verify"], ["--help"],
                 ["workspace", "list", "--help"]):
        result = subprocess.run([*alone, tool, *args], cwd=repo.path,
                                capture_output=True, text=True)
        assert result.returncode == 0, (args, result.stderr)
