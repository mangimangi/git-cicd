"""Shared fixtures for git-semver tests."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# ── Import git-semver as a module ───────────────────────────────────────────

ROOT = Path(__file__).parent.parent

# What the suites share, the guards of every suite first.
sys.path.insert(0, str(ROOT.parent / "ci" / "pytest-plugins"))
from suite import (  # noqa: E402, F401
    load_script, pytest_plugins)


load_script("git_semver", ROOT / "git-semver")


# ── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture
def tmp_repo(tmp_path, monkeypatch):
    """Create a repository and chdir into it."""
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q", "-b", "main"], check=True)
    (tmp_path / ".semver").mkdir()
    return tmp_path


@pytest.fixture
def make_config(tmp_repo):
    """Write a config.json and return its path as a string."""
    def _make(config_dict, path=None):
        config_path = Path(path) if path else (tmp_repo / ".semver" / "config.json")
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(json.dumps(config_dict))
        return str(config_path)
    return _make


@pytest.fixture
def make_version_file(tmp_repo):
    """Write a version file and return its Path."""
    def _make(version="0.1.0", path="VERSION"):
        p = tmp_repo / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(version + "\n")
        return p
    return _make


@pytest.fixture
def mock_git(monkeypatch):
    """Replace git_semver.git with a mock that records calls.

    Returns (calls_list, mock_fn).  The mock returns a successful result
    by default.  Override per-test by setting mock_fn.side_effect or
    mock_fn.return_value.
    """
    import git_semver

    calls = []
    mock = MagicMock()

    def _git(*args, **kwargs):
        calls.append((args, kwargs))
        result = mock(*args, **kwargs)
        if result is None:
            # Default: successful empty result
            r = MagicMock()
            r.stdout = ""
            r.stderr = ""
            r.returncode = 0
            return r
        return result

    monkeypatch.setattr(git_semver, "run_git", _git)
    # A mocked git has no default branch to ask: every commit counts as on
    # it (tests/test_default_branch.py tests the refusal with real repos).
    monkeypatch.setattr(git_semver, "require_on_default_branch",
                        lambda config, rev="HEAD": "main")
    return calls, mock
