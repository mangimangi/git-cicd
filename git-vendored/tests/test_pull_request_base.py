"""--pr opens its pull request into the branch the run started from.

As `.vendored/remove --pr` does, and not into a fixed `main`: a repository
whose default branch has another name, or a run started from another branch,
gets its pull request there. With HEAD detached there is no such branch, and
the run is refused before anything changes.

The vendor is a local repository (a file:// URL) and git is real; the
host's API is the stand-in of conftest.py.
"""

import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import on_a_host, install_json

INSTALL = Path(__file__).resolve().parent.parent / "templates" / "install"
loader = importlib.machinery.SourceFileLoader("vendored_install_base",
                                              str(INSTALL))
inst = importlib.util.module_from_spec(importlib.util.spec_from_loader(
    loader.name, loader))
loader.exec_module(inst)


def git(*args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t",
         "-c", "commit.gpgsign=false", *args],
        capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def tool(vendor_repo):
    repo = vendor_repo("tool")
    repo.write("install.json", install_json())
    repo.write("tool.sh", "echo tool\n")
    repo.commit("one")
    repo.tag("v1.0.0")
    return repo


@pytest.fixture
def adopter(tmp_path, monkeypatch):
    """cwd: a repository on the branch plan/x of a scratch origin."""
    for name in ("VENDORED_OVERRIDES", "GITHUB_ACTIONS", "GITHUB_OUTPUT"):
        monkeypatch.delenv(name, raising=False)
    path = tmp_path / "adopter"
    path.mkdir()
    monkeypatch.chdir(path)
    git("init", "-q", "-b", "plan/x")
    git("init", "-q", "--bare", str(tmp_path / "origin.git"))
    git("remote", "add", "origin", "https://github.com/o/r.git")
    git("config", f"url.{tmp_path / 'origin.git'}.insteadOf",
        "https://github.com/o/r.git")
    (path / "README").write_text("adopter\n")
    on_a_host(path)
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    git("push", "-q", "origin", "plan/x")
    return path


@pytest.fixture
def install(monkeypatch, capsys):
    """Run the installer; returns (exit code, stdout, stderr)."""
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["install", *args])
        monkeypatch.setenv("CICD_WRITE_TOKEN", "made-up")
        capsys.readouterr()
        try:
            inst.main()
        except SystemExit as e:
            return (e.code, *capsys.readouterr())
        return (0, *capsys.readouterr())
    return run


def test_into_the_branch_the_run_started_from(tool, adopter, install, api):
    code, out, err = install(tool.url, "--pr")
    assert code == 0, out + err
    (create, token), = api.opened()
    assert (create["base"], create["head"], token) == (
        "plan/x", "chore/install-tool-v1.0.0", "made-up")


def test_a_refused_pull_request_names_that_branch(tool, adopter, install,
                                                  api):
    api.refuse("POST", "pulls", 403, "no")
    code, out, _ = install(tool.url, "--pr")
    assert code == 1
    assert ("The branch chore/install-tool-v1.0.0 was pushed but has no pull "
            "request. Open one by hand, into plan/x.") in out


def test_a_detached_head_is_refused_with_nothing_changed(tool, adopter,
                                                         install, api):
    git("checkout", "-q", "--detach")
    code, out, err = install(tool.url, "--pr")
    assert (code, out) == (1, "")
    assert err.splitlines() == [
        "error: --pr needs a checked-out branch (HEAD is detached): the "
        "pull request goes into the branch the command starts from. Nothing "
        "was changed."]
    assert git("status", "--porcelain") == ""
    assert api.asked == []
