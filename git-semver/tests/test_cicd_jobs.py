"""The jobs of the repository holding this package (mangimangi/git-tools, whose
root is the package's parent), git-semver's two among them: the git-cicd that is
installed there takes the config, and the committed workflows match it. What
must be true of the jobs themselves is in git-cicd's tests/test_own_jobs.py."""

import subprocess
import sys
from pathlib import Path

import pytest

# The installed git-cicd and the jobs files the config takes jobs from.
pytestmark = pytest.mark.installed_tools

PACKAGE = Path(__file__).resolve().parent.parent
ROOT = PACKAGE.parent
# Where git-vendored installs git-cicd in a repository.
INSTALLED_GIT_CICD = ROOT / ".vendored" / "pkg" / "git-cicd" / "git-cicd"


def _own_git_cicd() -> Path:
    """The copy of git-cicd this repository runs, found as git-cicd's tests
    find it (git-cicd/tests/conftest.py, own_tool_path): the installed
    release when there is one (rule 7), the package's script otherwise. The
    committed workflows carry that copy's path, so verify passes only with
    it; which of the two it is, is not this test's business."""
    if INSTALLED_GIT_CICD.is_file():
        return INSTALLED_GIT_CICD
    return ROOT / "git-cicd" / "git-cicd"


def _git_cicd(*args):
    return subprocess.run([sys.executable, str(_own_git_cicd()), *args],
                          cwd=ROOT, capture_output=True, text=True)


def test_config_is_valid_and_workflows_match():
    validate = _git_cicd("validate")
    assert validate.returncode == 0, validate.stdout + validate.stderr
    verify = _git_cicd("verify")
    assert verify.returncode == 0, verify.stdout + verify.stderr
