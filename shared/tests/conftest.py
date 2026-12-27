"""Shared fixtures for the tests of what the tools share."""

import os
import sys
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
COMMON = REPO_ROOT / "shared" / "common.py"

# What the suites share, the guards of every suite first.
sys.path.insert(0, str(REPO_ROOT / "ci" / "pytest-plugins"))
from suite import (  # noqa: E402, F401
    GIT_ISOLATION_ENV, pytest_plugins)

common = types.ModuleType("common")
common.__file__ = str(COMMON)
exec(compile(COMMON.read_text(), str(COMMON), "exec"), common.__dict__)


@pytest.fixture(autouse=True)
def git_alone(monkeypatch):
    """No git variable or config of the caller's reaches a test."""
    for name in list(os.environ):
        if name.startswith("GIT_"):
            monkeypatch.delenv(name)
    for name, value in GIT_ISOLATION_ENV.items():
        monkeypatch.setenv(name, value)
