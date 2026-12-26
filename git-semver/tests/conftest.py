"""Shared fixtures for git-semver tests."""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# ── Import git-semver as a module ───────────────────────────────────────────

ROOT = Path(__file__).parent.parent

# The marker installed_tools and its guard: a test that reads the tools
# installed under this repository's .vendored/ unmarked fails.
sys.path.insert(0, str(ROOT.parent / "ci" / "pytest-plugins"))
import installed_tools  # noqa: E402, F401 - first, to see what is read below
pytest_plugins = ["installed_tools"]


def _import_extensionless(name, filename):
    """Import a script without .py extension as a Python module."""
    filepath = str(ROOT / filename)
    loader = importlib.machinery.SourceFileLoader(name, filepath)
    spec = importlib.util.spec_from_loader(name, loader, origin=filepath)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = filepath
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_import_extensionless("git_semver", "git-semver")


# ── Dependency overrides ────────────────────────────────────────────────────

# No test inherits a dependency override from the environment the suite runs
# in (cleared once, for every test and every subprocess a test starts); a
# test of the refusal sets it itself.
os.environ.pop("VENDORED_OVERRIDES", None)

# Nor does one take itself for a run of the host's CI, where a problem is an
# annotation on stdout; test_adapters.py tests that form.
os.environ.pop("GITHUB_ACTIONS", None)


# ── Token guard ─────────────────────────────────────────────────────────────

# Tokens no test may read from the runner. A test that needs one sets a fake
# value with monkeypatch; test_token_guard.py fails without this fixture.
TOKENS = ("CICD_WRITE_TOKEN", "CICD_READ_TOKEN", "VENDOR_PAT", "GH_TOKEN",
          "GITHUB_TOKEN")


@pytest.fixture(autouse=True)
def _no_real_tokens(monkeypatch):
    """Remove every token from the environment before each test."""
    for name in TOKENS:
        monkeypatch.delenv(name, raising=False)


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
