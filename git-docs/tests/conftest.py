"""Shared fixtures for git-docs tests."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

# ROOT is the package directory; REPO_ROOT the repository that holds it.
ROOT = Path(__file__).parent.parent
REPO_ROOT = ROOT.parent
SCRIPT = ROOT / "git-docs"

# What the suites share, the guards of every suite first.
sys.path.insert(0, str(REPO_ROOT / "ci" / "pytest-plugins"))
from suite import (  # noqa: E402, F401
    Repo as BaseRepo, git, load_script, no_network, pytest_plugins)


git_docs = load_script("git_docs", SCRIPT)


class Repo(BaseRepo):
    """A repository that git-docs runs in."""

    CONFIG = ".vendored/configs/git-docs.json"

    def run(self, *args, env=None):
        """Run git-docs as a subprocess in the repository."""
        return subprocess.run([sys.executable, str(SCRIPT), *args],
                              cwd=self.path, capture_output=True, text=True,
                              env={**os.environ, **(env or {})})


@pytest.fixture
def repo(tmp_path, monkeypatch):
    made = Repo(tmp_path / "repo")
    monkeypatch.chdir(made.path)
    return made
