"""Guard the jobs in .vendored/configs/git-cicd.json (gv-05c2.5).

git-vendored is the package git-vendored/ of mangimangi/git-cicd: the config
read is that repository's, which holds git-vendored's own jobs (`test-git-vendored`
runs its suite; `check-install` and `check-vendor-contract` run its scripts
under git-vendored/ci/) beside the repository's.

The repository's own CI, release, vendor update and vendor validation run as
git-cicd jobs; these tests keep their triggers, inputs and steps from
drifting, and check that the steps they name exist and are executable.
update-vendored and remove-vendored are not written here: they are taken
with an include line from the installed git-vendored's
.vendored/pkg/git-vendored/jobs.json (gv-7078), which git-vendored tests;
check-version and release likewise from the installed git-semver's
.vendored/pkg/git-semver/jobs.json.
"""

import json
import os
from pathlib import Path

import pytest

from conftest import REPO_ROOT

# The include lines read the installed jobs files.
pytestmark = pytest.mark.installed_tools

ROOT = REPO_ROOT
PACKAGE = "git-vendored"
CONFIG_PATH = ROOT / ".vendored" / "configs" / "git-cicd.json"
SHIPPED_JOBS = ".vendored/pkg/git-vendored/jobs.json"
SEMVER_JOBS = ".vendored/pkg/git-semver/jobs.json"
SEMVER_CONFIG_PATH = ROOT / ".vendored" / "configs" / "git-semver.json"


def _config():
    with CONFIG_PATH.open() as f:
        return json.load(f)


def _jobs():
    return _config()["jobs"]


def _include_line(path):
    lines = [line for line in _config()["include"] if line["path"] == path]
    assert len(lines) == 1, path
    return lines[0]


def _included_jobs():
    """The jobs the config takes from the installed git-vendored."""
    with (ROOT / SHIPPED_JOBS).open() as f:
        shipped = json.load(f)["jobs"]
    return {name: shipped[name] for name in _include_line(SHIPPED_JOBS)["jobs"]}


def _semver_jobs():
    """The jobs the config takes from the installed git-semver."""
    with (ROOT / SEMVER_JOBS).open() as f:
        shipped = json.load(f)["jobs"]
    return {name: shipped[name] for name in _include_line(SEMVER_JOBS)["jobs"]}


def test_job_set():
    assert set(_jobs()) == {"test-git-cicd", "test-git-vendored",
                            "test-git-semver", "test-git-docs", "test-ci", "check-install", "check-vendored",
                            "check-vendor-contract", "check-upgrade"}
    assert set(_semver_jobs()) == {"check-version", "release"}
    assert _include_line(SEMVER_JOBS)["jobs"] == {
        "check-version": {"secrets": ["CICD_WRITE_TOKEN"]}, "release": {}}


def test_update_and_remove_jobs_are_included_from_git_vendored():
    """The two jobs come from the installed git-vendored, each limited to
    CICD_WRITE_TOKEN, update-vendored also to CICD_READ_TOKEN (private
    vendors, gcd-56ee.7); no include line takes git-dev's jobs."""
    line = _include_line(SHIPPED_JOBS)
    assert line["jobs"] == {
        "update-vendored": {"secrets": ["CICD_WRITE_TOKEN",
                                        "CICD_READ_TOKEN"]},
        "remove-vendored": {"secrets": ["CICD_WRITE_TOKEN"]},
    }
    assert not any("git-dev" in line["path"]
                   for line in _config()["include"])
    for name, job in _included_jobs().items():
        assert job["on"] == [], name
        assert "cron" not in job, name
        assert job.get("manual", True) is True, name
        assert job["branches"] == ["main"], name
        # what the installed file asks for, within the line's limit
        assert "CICD_WRITE_TOKEN" in job["secrets"], name
        assert set(job["secrets"]) <= set(line["jobs"][name]["secrets"]), name
        assert "permissions" not in job, name
        for step in job["steps"]:
            path = ROOT / (step if isinstance(step, str) else step[0])
            assert path.is_file(), f"job {name}: {path} is missing"
            assert os.access(path, os.X_OK), f"job {name}: {path} is not executable"


def test_no_ci_script_for_the_included_jobs():
    for name in ("update-vendored", "remove-vendored"):
        assert not (ROOT / "ci" / f"{name}.sh").exists(), name


def test_every_step_is_an_executable_file():
    for name, job in _jobs().items():
        for step in [job.get("setup")] + job["steps"]:
            if step is None:
                continue
            path = ROOT / (step if isinstance(step, str) else step[0])
            assert path.is_file(), f"job {name}: {path} is missing"
            assert os.access(path, os.X_OK), f"job {name}: {path} is not executable"


def test_check_install_job():
    """A real install through git inside the CI checkout runs on every pull
    request that changes git-vendored or the repository's ci/, each a change
    the unit tests run on too, before anything is released (gv-deff.3)."""
    jobs = _jobs()
    job = jobs["check-install"]
    assert job["name"] == "Check Install"
    assert job["on"] == ["open"]
    assert job["branches"] == ["**"]
    assert job["paths"] == [f"{PACKAGE}/**", "shared/common.py",
                            "shared/hosts/**", "shared/runners/**", "ci/**"]
    assert f"{PACKAGE}/**" in jobs["test-git-vendored"]["paths"]
    assert "ci/**" in jobs["test-ci"]["paths"]
    assert job["manual"] is False
    assert job["steps"] == [f"{PACKAGE}/ci/check-install.sh"]
    assert "setup" not in job


def test_test_job_runs_on_a_change_to_the_package():
    """`test-git-vendored` runs git-vendored's suite (ci/test.sh hands it to
    git-vendored/ci/test.sh), so a change under git-vendored/ runs it."""
    job = _jobs()["test-git-vendored"]
    assert f"{PACKAGE}/**" in job["paths"]
    assert job["steps"] == [["ci/test.sh", PACKAGE]]
    assert job["setup"] == "ci/setup-git-vendored.sh"
    assert PACKAGE in (ROOT / "ci" / "test.sh").read_text()


def test_check_version_job():
    """Pull requests into main must raise the version when they change a
    file git-semver watches."""
    job = _semver_jobs()["check-version"]
    assert job["on"] == ["open"]
    assert job["branches"] == ["main"]
    # no paths: every change (git-cicd's default, the old ["**"])
    assert job.get("paths", ["**"]) == ["**"]
    assert job["steps"] == [[".vendored/pkg/git-semver/git-semver", "check-bump"]]


def test_release_job():
    """release tags the landed commit and takes no inputs."""
    job = _semver_jobs()["release"]
    assert job["on"] == ["merge"]
    assert job["branches"] == ["main"]
    assert job.get("manual", True) is True
    # a command of the tool since git-semver 0.9.0, a script before
    assert job["steps"] in (
        [[".vendored/pkg/git-semver/git-semver", "release"]],
        [".vendored/pkg/git-semver/release"])
    assert "inputs" not in job


def test_semver_files_are_not_needs_nothing():
    """A change to only a file git-semver watches still runs check-version."""
    with CONFIG_PATH.open() as f:
        needs_nothing = json.load(f)["needs_nothing"]
    with SEMVER_CONFIG_PATH.open() as f:
        semver = json.load(f)
    for pattern in semver[PACKAGE]["files"]:
        assert pattern not in needs_nothing
    # The package's README and docs are among those files and its tests read
    # them: no needs_nothing pattern covers them (*.md is the root's only).
    for pattern in needs_nothing:
        assert not pattern.startswith(f"{PACKAGE}/"), pattern
        assert not pattern.startswith("**"), pattern


def test_update_vendored_job():
    """Started, never scheduled (gv-e1e6): the workspace's roll-out starts
    it where a newer release exists, or a person does by hand."""
    job = _included_jobs()["update-vendored"]
    assert job["name"] == "Update Vendored"
    assert job["steps"] == [".vendored/pkg/git-vendored/update-vendored.sh"]
    inputs = job["inputs"]
    assert set(inputs) == {"vendor", "version", "private"}
    assert inputs["vendor"]["default"] == "all"
    assert inputs["version"]["default"] == "latest"
    assert inputs["private"]["choices"] == ["false", "true"]
    assert inputs["private"]["default"] == "false"


def test_no_job_is_scheduled():
    for name, job in {**_jobs(), **_included_jobs(),
                      **_semver_jobs()}.items():
        assert "cron" not in job.get("on", []), name
        assert "cron" not in job, name


def test_remove_vendored_job_is_manual_only():
    job = _included_jobs()["remove-vendored"]
    assert job["name"] == "Remove Vendored"
    assert job["steps"] == [".vendored/pkg/git-vendored/remove-vendored.sh"]
    assert job["inputs"] == {"vendor": {"description": "Vendor to remove",
                                        "required": True}}


def test_check_vendor_contract_job_is_manual_only():
    job = _jobs()["check-vendor-contract"]
    assert job["on"] == []
    assert job.get("manual", True) is True
    assert job["steps"] == [f"{PACKAGE}/ci/check-vendor-contract.sh"]
    inputs = job["inputs"]
    assert set(inputs) == {"repo", "version"}
    assert inputs["repo"]["required"] is True
    assert "default" not in inputs["repo"]
    assert inputs["version"]["default"] == "latest"


def test_declared_secrets():
    """git-cicd 0.2.0 hands a job only the secrets it declares (gv-a509):
    check-version needs the write token to push a missing bump and
    check-install for its token run (the included update-vendored and
    remove-vendored declare only it too); no other job gets a secret, and
    no job declares permissions."""
    jobs = {**_jobs(), **_semver_jobs()}
    assert jobs["check-version"]["secrets"] == ["CICD_WRITE_TOKEN"]
    assert jobs["check-install"]["secrets"] == ["CICD_WRITE_TOKEN"]
    for name in ("test-git-cicd", "test-git-vendored", "test-git-semver",
                 "test-ci", "check-vendored", "release",
                 "check-vendor-contract"):
        assert "secrets" not in jobs[name], name
    for name, job in jobs.items():
        assert "permissions" not in job, name


def test_check_only_jobs_are_not_manual():
    """The open jobs only check a pull request, so the Manual form does not
    offer them, except check-upgrade, which is also run by hand (as the
    upgrade check was); release, check-vendor-contract and the included
    update-vendored and remove-vendored stay manual."""
    jobs = {**_jobs(), **_included_jobs(), **_semver_jobs()}
    for name, job in jobs.items():
        if "open" in job["on"] and name != "check-upgrade":
            assert job["manual"] is False, name
    for name in ("release", "update-vendored", "remove-vendored",
                 "check-vendor-contract", "check-upgrade"):
        assert jobs[name].get("manual", True) is True, name
