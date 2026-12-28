"""What the suites' conftest.py files have in common. Each imports this module
first, and `pytest_plugins` from it, which loads the two guards of every suite
in the order they need: installed_tools sees what is read after it, and
clean_environment is done before a program is loaded."""

import importlib.machinery
import importlib.util
import json
import os
import socket
import subprocess
import sys

import installed_tools  # noqa: F401
import clean_environment  # noqa: F401
import pytest

pytest_plugins = ["installed_tools", "clean_environment"]


def load_script(name, path):
    """Import a script without .py extension as the Python module `name`."""
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader, origin=str(path))
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(path)
    sys.modules[name] = module
    loader.exec_module(module)
    return module


# git reads no global or system config of the machine.
GIT_ISOLATION_ENV = {"GIT_CONFIG_GLOBAL": os.devnull,
                     "GIT_CONFIG_NOSYSTEM": "1"}


def git_env():
    """The environment, with no git variable or config of the caller's."""
    return {**{name: value for name, value in os.environ.items()
               if not name.startswith("GIT_")}, **GIT_ISOLATION_ENV}


def scratch_git(cwd, *args):
    """Run git in cwd with no host config and a test identity, raise on
    failure, return stdout."""
    result = subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
        cwd=cwd, capture_output=True, text=True, env=git_env())
    assert result.returncode == 0, f"git {args} failed: {result.stderr}"
    return result.stdout.strip()


def git(repo, *args):
    """Run git in repo as the test's environment has it, raise on failure,
    return stdout."""
    result = subprocess.run(["git", *args], cwd=repo, capture_output=True,
                            text=True)
    assert result.returncode == 0, f"git {args} failed: {result.stderr}"
    return result.stdout.strip()


class Repo:
    """A temporary git repository with helpers to write files and commit.
    CONFIG is where the tool of the suite has its config."""

    CONFIG = None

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
        return self.write(self.CONFIG, json.dumps(data, indent=2) + "\n")

    def commit(self, message="commit"):
        git(self.path, "add", "-A")
        git(self.path, "commit", "-q", "--allow-empty", "-m", message)
        return git(self.path, "rev-parse", "HEAD")

    def git(self, *args):
        return git(self.path, *args)


class ConnectionRefusedByTests(AssertionError):
    """A test tried to open a network connection."""


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """In a suite whose conftest.py imports this, no test reaches the network:
    every IP connection made in the pytest process fails the test. Local
    sockets (AF_UNIX) still work."""
    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex

    def refuse(self, address, real):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            raise ConnectionRefusedByTests(
                f"a test tried to connect to {address!r}")
        return real(self, address)

    monkeypatch.setattr(socket.socket, "connect",
                        lambda self, a: refuse(self, a, real_connect))
    monkeypatch.setattr(socket.socket, "connect_ex",
                        lambda self, a: refuse(self, a, real_connect_ex))
