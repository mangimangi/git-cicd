"""The update-vendored and remove-vendored jobs of the repository holding
this package (mangimangi/git-tools, whose root is the package's parent).

Both are taken from git-vendored's jobs.json with an include line in
.vendored/configs/git-cicd.json (git-vendored tests the shipped scripts);
these tests check this repository's use of them: they are included, started
by hand only, and get only the secrets their include limit gives, which
covers what the installed git-vendored and the package git-vendored/ of this
checkout declare (update-vendored also reads private vendors with
CICD_READ_TOKEN since gcd-56ee.7).
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

# The installed git-cicd and git-vendored's installed jobs file.
pytestmark = pytest.mark.installed_tools

PACKAGE = Path(__file__).resolve().parent.parent
ROOT = PACKAGE.parent
CONFIG = ROOT / ".vendored" / "configs" / "git-cicd.json"
GIT_VENDORED_JOBS = ".vendored/pkg/git-vendored/jobs.json"
# The package's own jobs.json, released next.
PACKAGE_JOBS = ROOT / "git-vendored" / "templates" / "jobs.json"
# Where git-vendored installs git-cicd in a repository.
INSTALLED_GIT_CICD = ROOT / ".vendored" / "pkg" / "git-cicd" / "git-cicd"
JOBS = ("update-vendored", "remove-vendored")


def _config() -> dict:
    return json.loads(CONFIG.read_text())


def _shipped() -> dict:
    return json.loads((ROOT / GIT_VENDORED_JOBS).read_text())["jobs"]


def _include() -> dict:
    lines = [i for i in _config().get("include", [])
             if i["path"] == GIT_VENDORED_JOBS]
    assert len(lines) == 1, "one include line for git-vendored's jobs.json"
    return lines[0]


@pytest.mark.parametrize("job", JOBS)
def test_job_is_included_not_written_here(job):
    assert job not in _config()["jobs"]
    limit = _include()["jobs"][job]
    assert set(limit) == {"secrets"}
    # the limit gives what the installed release and the next one ask for
    released = set(_shipped()[job].get("secrets", []))
    upcoming = set(json.loads(PACKAGE_JOBS.read_text())["jobs"][job]
                   .get("secrets", []))
    assert released | upcoming <= set(limit["secrets"])
    assert "CICD_WRITE_TOKEN" in limit["secrets"]


def test_include_takes_only_the_two_jobs():
    assert set(_include()["jobs"]) == set(JOBS)


@pytest.mark.parametrize("job", JOBS)
def test_job_is_started_by_hand_only(job):
    shipped = _shipped()[job]
    assert shipped["on"] == []
    assert shipped.get("manual", True) is not False
    assert (ROOT / ".github" / "workflows"
            / f"git-cicd-manual-{job}.yml").is_file()


@pytest.mark.parametrize("job", JOBS)
def test_job_gets_only_the_secrets_it_declares(job):
    declared = _shipped()[job].get("secrets", [])
    assert "CICD_WRITE_TOKEN" in declared
    workflow = (ROOT / ".github" / "workflows"
                / f"git-cicd-manual-{job}.yml").read_text()
    used = {line.split("secrets.", 1)[1].split()[0].rstrip("}")
            for line in workflow.splitlines() if "${{ secrets." in line}
    assert used == set(declared)


def test_no_own_script_for_either_job():
    for job in JOBS:
        assert not (ROOT / "ci" / f"{job}.sh").exists()
        assert not (PACKAGE / "tests" / "bats" / f"{job}.bats").exists()


def _own_git_cicd() -> Path:
    """The copy of git-cicd this repository runs, found as git-cicd's tests
    find it (git-cicd/tests/conftest.py, own_tool_path): the installed
    release when there is one (rule 7), the package's script otherwise. The
    committed workflows carry that copy's path, so verify passes only with
    it; which of the two it is, is not this test's business."""
    if INSTALLED_GIT_CICD.is_file():
        return INSTALLED_GIT_CICD
    return ROOT / "git-cicd" / "git-cicd"


def _git_cicd(*args, env=None):
    return subprocess.run([sys.executable, str(_own_git_cicd()), *args],
                          cwd=ROOT, capture_output=True, text=True, env=env)


def test_config_is_valid_and_workflows_match():
    validate = _git_cicd("validate")
    assert validate.returncode == 0, validate.stdout + validate.stderr
    verify = _git_cicd("verify")
    assert verify.returncode == 0, verify.stdout + verify.stderr


@pytest.mark.parametrize("job,form", [
    ("update-vendored", "{}"),
    ("remove-vendored", '{"vendor": "git-dev"}'),
])
def test_manual_run_on_main_is_needed(job, form):
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                          capture_output=True, text=True,
                          check=True).stdout.strip()
    env = dict(os.environ, CICD_ACTOR_ROLE="admin", CICD_MANUAL_FORM=form)
    result = _git_cicd("decide", "--trigger", "manual", "--job", job,
                       "--target", "main", "--source", "main",
                       "--base", head, "--head", head, env=env)
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"  {job}: needed (manual run)" in result.stdout + result.stderr
