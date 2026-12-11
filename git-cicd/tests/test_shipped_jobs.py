"""The jobs git-cicd ships (templates/jobs.json, installed as
.vendored/pkg/git-cicd/jobs.json): check-host, which a workspace takes with an
include line.

Each test builds the installed layout in a scratch repository of its own
(the script and the shipped jobs copied under .vendored/pkg/git-cicd/, as
install.sh puts them), never this repository's .vendored/ (rule 13).
"""

import json

import pytest

from tests.conftest import ROOT

JOBS = ROOT / "templates" / "jobs.json"
INSTALLED = ".vendored/pkg/git-cicd/jobs.json"
INCLUDE = {"path": INSTALLED,
           "jobs": {"check-host": {"secrets": ["CICD_READ_TOKEN"]}}}


def shipped():
    return json.loads(JOBS.read_text())


@pytest.fixture
def workspace(repo):
    """A scratch repository with git-cicd installed and the shipped jobs
    next to it, and a config that runs nothing of its own."""
    repo.install_tool()
    repo.write(INSTALLED, JOBS.read_text())
    return repo


def test_the_file_is_one_job_check_host():
    data = shipped()
    assert list(data) == ["jobs"]
    assert list(data["jobs"]) == ["check-host"]
    job = data["jobs"]["check-host"]
    assert job == {
        "name": "Check Host",
        "on": ["cron"],
        "cron": "0 6 * * 1",
        "branches": ["main"],
        "secrets": ["CICD_READ_TOKEN"],
        "steps": [[".vendored/pkg/git-cicd/git-cicd", "workspace", "check"]]}
    # weekly: one day of the week, every week
    minute, hour, day, month, weekday = job["cron"].split()
    assert (day, month) == ("*", "*") and weekday.isdigit()
    assert "manual" not in job   # manual runs are allowed


def test_included_it_is_chosen_on_its_schedule(workspace):
    workspace.config({"jobs": {}, "include": [INCLUDE]})
    head = workspace.commit()
    # a cron run's checkout: the branch as origin/main
    workspace.git("update-ref", "refs/remotes/origin/main", head)
    result = workspace.run("decide", "--trigger", "cron", "--cron",
                           "0 6 * * 1", "--json")
    assert result.returncode == 0, result.stderr
    decision = json.loads(result.stdout)
    assert decision["trigger"] == "cron"
    assert decision["jobs"] == [{
        "name": "check-host", "title": "Check Host", "needed": True,
        "reason": "scheduled 0 6 * * 1", "blocking": True}]
    assert decision["heads"] == {"main": head}
    assert decision["runs"] == [{"key": "check-host-1", "job": "check-host",
                                 "branch": "main", "sha": head}]
    assert decision["missing"] == []
    other = workspace.run("decide", "--trigger", "cron", "--cron",
                          "0 7 * * 1", "--json")
    assert other.returncode == 0, other.stderr
    other = json.loads(other.stdout)
    assert [(j["name"], j["needed"]) for j in other["jobs"]] == [
        ("check-host", False)]
    assert other["runs"] == []


def test_included_it_generates_and_verifies(workspace):
    workspace.config({"jobs": {}, "include": [INCLUDE]})
    workspace.commit()
    result = workspace.run("generate")
    assert result.returncode == 0, result.stdout + result.stderr
    workflows = workspace.path / ".github" / "workflows"
    cron = (workflows / "git-cicd-cron.yml").read_text()
    assert "0 6 * * 1" in cron
    assert "CICD_READ_TOKEN: ${{ secrets.CICD_READ_TOKEN }}" in cron
    manual = workflows / "git-cicd-manual-check-host.yml"
    assert manual.is_file()
    assert "CICD_READ_TOKEN" in manual.read_text()
    workspace.commit("generate")
    verify = workspace.run("verify")
    assert verify.returncode == 0, verify.stdout + verify.stderr


def test_a_limit_without_the_token_is_refused(workspace):
    workspace.config({"jobs": {}, "include": [
        {"path": INSTALLED, "jobs": {"check-host": {}}}]})
    result = workspace.run("validate")
    assert result.returncode == 2
    assert (f"include {INSTALLED}: job check-host: secret CICD_READ_TOKEN "
            "is not in the include line's limit") in result.stderr


def test_without_the_include_nothing_runs_it(workspace):
    workspace.config({"jobs": {}})
    workspace.commit()
    result = workspace.run("decide", "--trigger", "cron", "--cron",
                           "0 6 * * 1", "--json")
    assert result.returncode == 0, result.stderr
    assert "check-host" not in result.stdout
    assert workspace.run("generate").returncode == 0
    assert not (workspace.path / ".github" / "workflows" /
                "git-cicd-manual-check-host.yml").exists()
