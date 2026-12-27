"""Shared fixtures for the tests of what the tools share."""

import os
import sys
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
COMMON = REPO_ROOT / "shared" / "common.py"

# The marker installed_tools and its guard: a test that reads the tools
# installed under this repository's .vendored/ unmarked fails.
sys.path.insert(0, str(REPO_ROOT / "ci" / "pytest-plugins"))
import installed_tools  # noqa: E402, F401 - first, to see what is read below
import clean_environment  # noqa: E402, F401 - and before the programs
pytest_plugins = ["installed_tools", "clean_environment"]

common = types.ModuleType("common")
common.__file__ = str(COMMON)
exec(compile(COMMON.read_text(), str(COMMON), "exec"), common.__dict__)


@pytest.fixture(autouse=True)
def git_alone(monkeypatch):
    """No git variable or config of the caller's reaches a test."""
    for name in list(os.environ):
        if name.startswith("GIT_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
