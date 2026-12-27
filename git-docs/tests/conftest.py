"""Shared fixtures for git-docs tests."""

import importlib.machinery
import importlib.util
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

# ROOT is the package directory; REPO_ROOT the repository that holds it.
ROOT = Path(__file__).parent.parent
REPO_ROOT = ROOT.parent
SCRIPT = ROOT / "git-docs"

# The marker installed_tools and its guard: a test that reads the tools
# installed under this repository's .vendored/ unmarked fails.
sys.path.insert(0, str(REPO_ROOT / "ci" / "pytest-plugins"))
import installed_tools  # noqa: E402, F401 - first, to see what is read below
import clean_environment  # noqa: E402, F401 - and before the programs
pytest_plugins = ["installed_tools", "clean_environment"]


def _import_script():
    loader = importlib.machinery.SourceFileLoader("git_docs", str(SCRIPT))
    spec = importlib.util.spec_from_loader("git_docs", loader,
                                           origin=str(SCRIPT))
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(SCRIPT)
    sys.modules["git_docs"] = module
    loader.exec_module(module)
    return module


git_docs = _import_script()


def git(repo, *args):
    """Run git in repo, raise on failure, return stdout."""
    result = subprocess.run(["git", *args], cwd=repo, capture_output=True,
                            text=True)
    if result.returncode != 0:
        raise AssertionError(f"git {args} failed: {result.stderr}")
    return result.stdout.strip()


class Repo:
    """A temporary git repository with helpers to write files and commit."""

    def __init__(self, path):
        self.path = path
        path.mkdir(parents=True, exist_ok=True)
        git(path, "init", "-q", "-b", "main")
        git(path, "config", "user.email", "test@example.com")
        git(path, "config", "user.name", "Test")
        git(path, "config", "commit.gpgsign", "false")

    def write(self, rel, content="", executable=False):
        p = self.path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        if executable:
            p.chmod(0o755)
        return p

    def script(self, rel, body="exit 0\n"):
        """Write an executable shell script."""
        return self.write(rel, "#!/bin/sh\n" + body, executable=True)

    def config(self, data):
        return self.write(".vendored/configs/git-docs.json",
                          json.dumps(data, indent=2) + "\n")

    def commit(self, message="commit"):
        git(self.path, "add", "-A")
        git(self.path, "commit", "-q", "--allow-empty", "-m", message)
        return git(self.path, "rev-parse", "HEAD")

    def git(self, *args):
        return git(self.path, *args)

    def run(self, *args, env=None):
        """Run git-docs as a subprocess in the repository."""
        return subprocess.run([sys.executable, str(SCRIPT), *args],
                              cwd=self.path, capture_output=True, text=True,
                              env={**os.environ, **(env or {})})


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Every IP connection made in the pytest process fails the test."""
    def refuse(self, address):
        raise AssertionError(f"a test tried to connect to {address!r}")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    made = Repo(tmp_path / "repo")
    monkeypatch.chdir(made.path)
    return made
