"""Shared fixtures for the tests of ci/check-upgrade."""

import importlib.machinery
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

CI = Path(__file__).parent.parent
CHECK = CI / "check-upgrade"

# The marker installed_tools and its guard: a test that reads the tools
# installed under this repository's .vendored/ unmarked fails.
sys.path.insert(0, str(CI / "pytest-plugins"))
import installed_tools  # noqa: E402, F401 - first, to see what is read below
pytest_plugins = ["installed_tools"]


def _import_extensionless(name, path):
    """Import a script without .py extension as a Python module."""
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader, origin=str(path))
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(path)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


check_upgrade = _import_extensionless("check_upgrade", CHECK)


# ── Environment guards ──────────────────────────────────────────────────────

# The token names no test may read from the runner. ci/test.sh sets each to a
# sentinel value; the autouse fixture below removes them before every test,
# and tests/test_token_guard.py fails while one is set. A test that needs one
# sets a fake value itself.
TOKEN_NAMES = ("CICD_WRITE_TOKEN", "CICD_READ_TOKEN", "GH_TOKEN",
               "GITHUB_TOKEN")


@pytest.fixture(autouse=True)
def _clean_environment(monkeypatch):
    """No token, override, CI fact or check option of the runner's
    environment reaches a test; a test that wants one sets it."""
    for name in list(os.environ):
        if _guarded(name):
            monkeypatch.delenv(name, raising=False)


def _guarded(name):
    return (name in TOKEN_NAMES
            or name.startswith(("CICD_", "GITHUB_", "VENDORED_", "VENDOR_",
                                "CHECK_UPGRADE_"))
            or name in ("GIT_DEPS_OVERRIDES", "CI"))


# git run by the tests sees no global or system config of the machine, and
# no token or CI fact of the runner.
GIT_ENV = {k: v for k, v in os.environ.items()
           if not k.startswith("GIT_") and not _guarded(k)}
GIT_ENV.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def git(cwd, *args):
    """Run git in cwd with no host config and a test identity."""
    result = subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
        cwd=cwd, capture_output=True, text=True, check=True, env=GIT_ENV)
    return result.stdout.strip()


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
