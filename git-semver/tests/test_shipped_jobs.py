"""The git-cicd jobs git-semver ships (templates/jobs.json, installed as
.vendored/pkg/git-semver/jobs.json): check-version and release, which a
repository takes with an include line (gcd-56ee.6).

Each test builds its world in a scratch repository of its own (rule 13):
git init, this checkout's git-cicd copied in as the installer puts it, a stub
step file where git-semver installs its tool, and a config. Nothing of
this repository's .vendored/ is run; the job definitions are read from the
files (the shipped jobs.json, and this repository's own config, which takes
them with the include line), never restated here.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import adapter_cases
import pytest

PACKAGE = Path(__file__).resolve().parent.parent       # git-semver/
REPO_ROOT = PACKAGE.parent                              # the repository
JOBS = PACKAGE / "templates" / "jobs.json"
GIT_CICD = REPO_ROOT / "git-cicd"                       # the package git-cicd
OWN_CONFIG = REPO_ROOT / ".vendored" / "configs" / "git-cicd.json"
INSTALLED = ".vendored/pkg/git-semver/jobs.json"
# The limit to copy into a repository's include line (docs/jobs.md, "The jobs
# git-semver ships").
LIMIT = {name: {"secrets": ["CICD_WRITE_TOKEN"]}
         for name in ("check-version", "release")}
INCLUDE = {"path": INSTALLED, "jobs": LIMIT}


def shipped():
    return json.loads(JOBS.read_text())["jobs"]


def _git(cwd, *args):
    result = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t",
         "-c", "commit.gpgsign=false", *args],
        cwd=str(cwd), capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


class Scratch:
    """A scratch repository with git-cicd installed and git-semver's tool
    as a stub step file."""

    def __init__(self, path):
        self.path = path
        path.mkdir()
        _git(path, "init", "-q", "-b", "main")
        tool_dir = path / ".vendored" / "pkg" / "git-cicd"
        for adapters in ("runners", "facts"):
            shutil.copytree(GIT_CICD / adapters, tool_dir / adapters)
        (tool_dir / "templates").mkdir()
        for rel in ("git-cicd", "templates/config.schema"):
            shutil.copy2(GIT_CICD / rel, tool_dir / rel)
        adapter_cases.copy_shared(tool_dir, "hosts")
        self.tool = tool_dir / "git-cicd"
        stub = path / ".vendored" / "pkg" / "git-semver" / "git-semver"
        stub.parent.mkdir(parents=True, exist_ok=True)
        stub.write_text("#!/bin/sh\nexit 0\n")
        stub.chmod(0o755)
        self.stub = stub
        (path / INSTALLED).write_text(JOBS.read_text())

    def config(self, data):
        target = self.path / ".vendored" / "configs" / "git-cicd.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(data, indent=2) + "\n")

    def run(self, *args, **variables):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("GITHUB_", "CICD_"))}
        env.update(variables)
        return subprocess.run([sys.executable, str(self.tool), *args],
                              cwd=self.path, capture_output=True, text=True,
                              env=env)

    def workflows(self):
        """{file name: text} of what generate wrote."""
        result = self.run("generate")
        assert result.returncode == 0, result.stdout + result.stderr
        folder = self.path / ".github" / "workflows"
        return {p.name: p.read_text() for p in sorted(folder.iterdir())}


@pytest.fixture
def scratch(tmp_path):
    return Scratch(tmp_path / "scratch")


def test_the_file_holds_check_version_and_release():
    data = json.loads(JOBS.read_text())
    assert list(data) == ["source", "jobs"]
    # the rows of its jobs name git-semver: <name> / git-semver:<job>
    assert data["source"] == "git-semver"
    assert list(data["jobs"]) == ["check-version", "release"]
    # both steps are commands of the one tool
    assert [job["steps"] for job in data["jobs"].values()] == [
        [[".vendored/pkg/git-semver/git-semver", command]]
        for command in ("check-bump", "release")]
    # both run only on main, what a private repository wants
    for job in data["jobs"].values():
        assert job["branches"] == ["main"]
        assert "secrets_optional_locally" not in job
    # the version question is the pull request's: no local check runs the job
    assert data["jobs"]["check-version"]["local"] is False
    assert "local" not in data["jobs"]["release"]


def test_included_it_validates(scratch):
    scratch.config({"jobs": {}, "include": [INCLUDE]})
    _git(scratch.path, "add", "-A")
    result = scratch.run("validate")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "config ok: 2 jobs" in result.stdout


def test_a_limit_without_the_write_token_is_refused(scratch):
    scratch.config({"jobs": {}, "include": [
        {"path": INSTALLED, "jobs": {"check-version": {}, "release": {}}}]})
    result = scratch.run("validate")
    assert result.returncode == 2
    for job in ("check-version", "release"):
        assert (f"include {INSTALLED}: job {job}: secret CICD_WRITE_TOKEN is "
                "not in the include line's limit") in result.stderr


def test_this_repository_takes_the_shipped_jobs_by_the_include_line():
    """This repository takes both jobs with docs/jobs.md's include line (the
    limit is what each declares) and writes neither by hand (gcd-f993.6)."""
    config = json.loads(OWN_CONFIG.read_text())
    assert INCLUDE in config["include"]
    assert not set(shipped()) & set(config["jobs"])


def test_included_generates_the_same_workflows_as_hand_written(tmp_path):
    """A config taking both jobs from the shipped file with the include line
    generates the same workflows (steps, secrets, triggers, every byte) as
    one holding the same check-version and release written by hand, as this
    repository held them before it took them by include, but for the rows:
    a taken job's row names its source, git-semver, where a job of the
    repository's own names the repository."""
    by_hand = Scratch(tmp_path / "by-hand")
    by_hand.config({"repository": "repo", "jobs": shipped()})
    included = Scratch(tmp_path / "included")
    included.config({"repository": "repo", "jobs": {},
                     "include": [INCLUDE]})
    hand_written = by_hand.workflows()
    taken = included.workflows()
    assert set(taken) == {"git-cicd-open.yml", "git-cicd-merge.yml",
                          "git-cicd-manual-release.yml"}
    assert {name: text.replace(" / git-semver:", " / repo:")
            for name, text in taken.items()} == hand_written
    assert '    name: "Check Version / git-semver:check-version"\n' \
        in taken["git-cicd-open.yml"]
    assert '\nname: "Release / git-semver:release"\n' \
        in taken["git-cicd-manual-release.yml"]
    assert '    name: "Check Version / repo:check-version"\n' \
        in hand_written["git-cicd-open.yml"]
    assert "CICD_WRITE_TOKEN: ${{ secrets.CICD_WRITE_TOKEN }}" \
        in taken["git-cicd-open.yml"]
    # the run's own token only reads: the release has the one it declares
    assert taken["git-cicd-merge.yml"].count("secrets.") == 1
    assert "contents: write" not in taken["git-cicd-merge.yml"]
    _git(included.path, "add", "-A")
    _git(included.path, "commit", "-qm", "generate")
    verify = included.run("verify")
    assert verify.returncode == 0, verify.stdout + verify.stderr


@pytest.mark.parametrize("named", [[], ["--job", "check-version"]])
@pytest.mark.parametrize("token", [None, "a-token"])
def test_a_local_check_never_runs_check_version(scratch, token, named):
    """`git-cicd check` leaves check-version to the runner, with and without
    CICD_WRITE_TOKEN, and passes unless the job was asked for by name. The
    step fails here, so a run of it would show."""
    scratch.stub.write_text("#!/bin/sh\nexit 1\n")
    scratch.config({"jobs": {}, "include": [INCLUDE]})
    scratch.workflows()
    _git(scratch.path, "add", "-A")
    _git(scratch.path, "commit", "-q", "-m", "jobs")
    _git(scratch.path, "checkout", "-q", "-b", "topic")
    _git(scratch.path, "commit", "-q", "--allow-empty", "-m", "change")
    result = scratch.run("check", "--target", "main", "--base", "main",
                         "--force", *named,
                         **({"CICD_WRITE_TOKEN": token} if token else {}))
    assert result.returncode == (1 if named else 0), \
        result.stdout + result.stderr
    assert ("not run locally, the job is the runner's: check-version"
            in result.stdout)
    last = result.stdout.splitlines()[-1]
    assert last.startswith("FAILED - " if named else "PASSED - ")
    assert "1 of 2 jobs needed, 1 not run locally" in last
