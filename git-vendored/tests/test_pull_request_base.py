"""--pr opens its pull request into the branch the run started from.

As `.vendored/remove --pr` does, and not into a fixed `main`: a repository
whose default branch has another name, or a run started from another branch,
gets its pull request there. With HEAD detached there is no such branch, and
the run is refused before anything changes.

The vendor is a local repository (a file:// URL) and git is real; `gh` is a
program on PATH that records its arguments, one a line.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import on_a_host, install_json

INSTALL = Path(__file__).resolve().parent.parent / "templates" / "install"

GH = """#!/bin/bash
printf '%s\\n' "$@" > "$GH_LOG"
[ -z "${GH_REFUSES:-}" ] || { echo "no pull request" >&2; exit 1; }
echo https://github.com/o/r/pull/1
"""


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
    for name in ("VENDORED_OVERRIDES", "VENDORED_VENDOR", "VENDORED_VERSION",
                 "VENDORED_PRIVATE", "GITHUB_ACTIONS", "GITHUB_OUTPUT"):
        monkeypatch.delenv(name, raising=False)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "gh").write_text(GH)
    (bin_dir / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("GH_LOG", str(tmp_path / "gh.log"))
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


def install(*args):
    return subprocess.run([sys.executable, str(INSTALL), *args],
                          capture_output=True, text=True)


def test_into_the_branch_the_run_started_from(tool, adopter, tmp_path):
    result = install(tool.url, "--pr")
    assert result.returncode == 0, result.stdout + result.stderr
    call = (tmp_path / "gh.log").read_text().splitlines()
    assert call[:4] == ["pr", "create", "--repo", "o/r"]
    assert call[call.index("--base") + 1] == "plan/x"
    assert call[call.index("--head") + 1] == "chore/install-tool-v1.0.0"


def test_a_refused_pull_request_names_that_branch(tool, adopter, monkeypatch):
    monkeypatch.setenv("GH_REFUSES", "1")
    result = install(tool.url, "--pr")
    assert result.returncode == 1
    assert ("gh pr create --head chore/install-tool-v1.0.0 --base plan/x "
            "--fill") in result.stdout


def test_a_detached_head_is_refused_with_nothing_changed(tool, adopter,
                                                         tmp_path):
    git("checkout", "-q", "--detach")
    result = install(tool.url, "--pr")
    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr.splitlines() == [
        "error: --pr needs a checked-out branch (HEAD is detached): the "
        "pull request goes into the branch the command starts from. Nothing "
        "was changed."]
    assert git("status", "--porcelain") == ""
    assert not (tmp_path / "gh.log").exists()
