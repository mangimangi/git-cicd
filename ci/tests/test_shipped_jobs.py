"""The jobs the four packages ship keep the rules of
git-cicd/docs/shipping-a-job.md, as far as a file shows them. That each package
installs into an empty repository, where a config takes its jobs, is proved by
the package's own tests and by ci/check-upgrade."""

import json
import re

import pytest

from tests.conftest import CI

REPO_ROOT = CI.parent
PACKAGES = ["git-cicd", "git-docs", "git-semver", "git-vendored"]
JOBS = {package: json.loads((REPO_ROOT / package / "templates/jobs.json")
                            .read_text()) for package in PACKAGES}
EACH = [(package, name, job) for package, data in JOBS.items()
        for name, job in data["jobs"].items()]
each_job = pytest.mark.parametrize("package,name,job", EACH,
                                   ids=[name for _, name, _ in EACH])
# The jobs for a workspace, which may ship a schedule.
WORKSPACE = {"check-host", "update-vendored-workspace"}


@pytest.mark.parametrize("package", PACKAGES)
def test_the_source_is_the_package(package):
    assert JOBS[package]["source"] == package


@each_job
def test_its_files_are_the_packages_own(package, name, job):
    files = [step if isinstance(step, str) else step[0]
             for step in job["steps"]] + [job[k] for k in ("setup",)
                                          if k in job]
    assert all(f.startswith(f".vendored/pkg/{package}/") for f in files)


@each_job
def test_only_a_workspaces_job_has_a_schedule(package, name, job):
    assert ("cron" in job["on"]) == ("cron" in job) == (name in WORKSPACE)


@each_job
def test_it_asks_for_no_permission_and_only_for_known_secrets(package, name,
                                                              job):
    assert "permissions" not in job
    assert set(job.get("secrets", [])) <= {"CICD_WRITE_TOKEN",
                                           "CICD_READ_TOKEN"}


def test_the_one_job_on_open_is_left_to_the_runner_without_its_secret():
    """A local check considers the jobs on `open`. check-version asks about
    the pull request, so without its secret only the runner runs it."""
    local = {name: job for _, name, job in EACH if "open" in job["on"]}
    assert list(local) == ["check-version"]
    job = local["check-version"]
    assert job["secrets"] == ["CICD_WRITE_TOKEN"]
    assert "secrets_optional_locally" not in job


@each_job
def test_nothing_of_a_runner_or_a_consumer_is_in_it(package, name, job):
    assert not re.search(r"github|gitlab|\$\{\{|mangimangi",
                         json.dumps(job), re.I)
