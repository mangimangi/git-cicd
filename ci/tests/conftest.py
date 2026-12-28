"""Shared fixtures for the tests of ci/check-upgrade."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

CI = Path(__file__).parent.parent
CHECK = CI / "check-upgrade"

# What the suites share, the guards of every suite first.
sys.path.insert(0, str(CI / "pytest-plugins"))
from suite import (  # noqa: E402, F401
    git_env, load_script, pytest_plugins, scratch_git as git)


check_upgrade = load_script("check_upgrade", CHECK)


# git run by the tests sees no global or system config of the machine.
GIT_ENV = git_env()


def run_check(*args, cwd=None, env=None, timeout=600):
    """Run ci/check-upgrade as a subprocess (measured by coverage)."""
    full = dict(os.environ)
    full.update(env or {})
    return subprocess.run([sys.executable, str(CHECK), *args], cwd=cwd,
                          env=full, capture_output=True, text=True,
                          timeout=timeout)


@pytest.fixture
def tmpdir_env(tmp_path):
    """A temporary directory of the test's own, so the check's scratch
    directory can be shown to be removed."""
    path = tmp_path / "tmp"
    path.mkdir()
    return path
