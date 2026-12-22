"""The git-cicd jobs git-vendored ships (gv-2792).

templates/jobs.json is installed as .vendored/pkg/git-vendored/jobs.json
with its step scripts, templates/update-vendored.sh,
templates/remove-vendored.sh and templates/update-vendored-workspace
(gcd-f993.1). A repository takes the jobs with an include
line in its own git-cicd config. These tests run git-cicd's own validation
(`git-cicd validate`, the command of the git-cicd package beside this one in
mangimangi/git-cicd, which runs this repository's checks) on a scratch
repository that does so, so git-vendored's file and git-cicd's format cannot
drift unnoticed.
git-vendored itself never runs git-cicd.
"""

import copy
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import GIT_ISOLATION_ENV, REPO_ROOT, with_coverage_env

ROOT = Path(__file__).resolve().parent.parent
GIT_CICD = REPO_ROOT / "git-cicd" / "git-cicd"
JOBS = ROOT / "templates" / "jobs.json"
PKG = ".vendored/pkg/git-vendored"
SCRIPTS = ("update-vendored.sh", "remove-vendored.sh",
           "update-vendored-workspace")
# The include line the README gives: update-vendored reads private vendors
# with CICD_READ_TOKEN (gcd-56ee.7); both propose with CICD_WRITE_TOKEN.
# update-vendored-workspace reads the workspace's repositories and their
# vendors' sources with CICD_READ_TOKEN and starts update-vendored in them
# with CICD_WRITE_TOKEN: exactly those two.
LIMIT = {"update-vendored": {"secrets": ["CICD_WRITE_TOKEN",
                                         "CICD_READ_TOKEN"]},
         "remove-vendored": {"secrets": ["CICD_WRITE_TOKEN"]},
         "update-vendored-workspace": {"secrets": ["CICD_READ_TOKEN",
                                                   "CICD_WRITE_TOKEN"]}}
INCLUDE = [{"path": f"{PKG}/jobs.json", "jobs": LIMIT}]


def _jobs():
    with JOBS.open() as f:
        return json.load(f)


def _scratch(tmp_path, jobs, include=INCLUDE):
    """A git repository with the shipped files installed as install.sh
    installs them and a config that includes jobs.json."""
    repo = tmp_path / "repo"
    (repo / PKG).mkdir(parents=True)
    (repo / ".vendored" / "configs").mkdir(parents=True)
    for script in SCRIPTS:
        shutil.copy(ROOT / "templates" / script, repo / PKG / script)
        os.chmod(repo / PKG / script, 0o755)
    (repo / PKG / "jobs.json").write_text(json.dumps(jobs))
    (repo / ".vendored" / "configs" / "git-cicd.json").write_text(json.dumps(
        {"jobs": {}, "include": include}))
    env = with_coverage_env({**os.environ, **GIT_ISOLATION_ENV})
    subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
    return repo


def _validate(repo):
    env = with_coverage_env({**os.environ, **GIT_ISOLATION_ENV})
    return subprocess.run([sys.executable, str(GIT_CICD), "validate"],
                          cwd=repo, capture_output=True, text=True, env=env)


def test_jobs_json_passes_git_cicd_validation(tmp_path):
    result = _validate(_scratch(tmp_path, _jobs()))
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "config ok: 3 jobs"


@pytest.mark.parametrize("job", sorted(LIMIT))
def test_a_job_asking_for_another_secret_fails(tmp_path, job):
    """A jobs.json asking for a secret its limit does not give is refused:
    each job's limit here is the write token alone, and the job asks for the
    read token too."""
    jobs = _jobs()
    jobs["jobs"][job]["secrets"] = ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]
    include = copy.deepcopy(INCLUDE)
    include[0]["jobs"][job] = {"secrets": ["CICD_WRITE_TOKEN"]}
    result = _validate(_scratch(tmp_path, jobs, include))
    assert result.returncode != 0
    assert f"job {job}: secret CICD_READ_TOKEN is not in the include " \
        "line's limit" in result.stderr


@pytest.mark.parametrize("job", sorted(LIMIT))
def test_a_job_asking_for_a_permission_fails(tmp_path, job):
    jobs = _jobs()
    jobs["jobs"][job]["permissions"] = {"contents": "write"}
    result = _validate(_scratch(tmp_path, jobs))
    assert result.returncode != 0
    assert f"job {job}: permission contents is not in the include line's " \
        "limit" in result.stderr


def test_a_narrower_limit_than_the_readme_gives_fails(tmp_path):
    include = copy.deepcopy(INCLUDE)
    include[0]["jobs"]["update-vendored"] = {}
    result = _validate(_scratch(tmp_path, _jobs(), include))
    assert result.returncode != 0
    assert "job update-vendored: secret CICD_WRITE_TOKEN is not in the " \
        "include line's limit" in result.stderr


@pytest.mark.parametrize("secret", ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"])
def test_the_workspace_job_needs_both_secrets(tmp_path, secret):
    """The limit of update-vendored-workspace is exactly its two secrets:
    a limit without either one is refused."""
    include = copy.deepcopy(INCLUDE)
    include[0]["jobs"]["update-vendored-workspace"] = {
        "secrets": [s for s in ("CICD_READ_TOKEN", "CICD_WRITE_TOKEN")
                    if s != secret]}
    result = _validate(_scratch(tmp_path, _jobs(), include))
    assert result.returncode != 0
    assert (f"job update-vendored-workspace: secret {secret} is not in the "
            "include line's limit") in result.stderr


def test_a_workspace_takes_only_the_workspace_job(tmp_path):
    """A workspace may take update-vendored-workspace alone, limited to
    exactly its two secrets."""
    include = [{"path": f"{PKG}/jobs.json", "jobs": {
        "update-vendored-workspace": LIMIT["update-vendored-workspace"]}}]
    result = _validate(_scratch(tmp_path, _jobs(), include))
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "config ok: 1 jobs"


def test_the_workspace_job():
    job = _jobs()["jobs"]["update-vendored-workspace"]
    assert job["name"] == "Update Vendored Workspace"
    # roll-out's schedule; manual runs allowed (the default)
    assert job["on"] == ["cron"]
    assert job["cron"] == "23 7 * * *"
    assert job.get("manual", True) is True
    assert job["branches"] == ["main"]
    assert job["secrets"] == ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"]
    assert job["steps"] == [f"{PKG}/update-vendored-workspace"]
    assert "permissions" not in job
    assert job["inputs"] == {
        "vendor": {
            "description": "Vendor to update in each repository, or all",
            "default": "all"},
        "mode": {
            "description": "outdated: only repositories with a vendor "
                           "behind; everywhere: every repository",
            "choices": ["outdated", "everywhere"],
            "default": "outdated"},
    }


def test_the_two_jobs():
    jobs = _jobs()
    assert set(jobs) == {"source", "jobs"}
    update = jobs["jobs"]["update-vendored"]
    remove = jobs["jobs"]["remove-vendored"]
    assert set(jobs["jobs"]) == {"update-vendored", "remove-vendored",
                                 "update-vendored-workspace"}

    assert update["name"] == "Update Vendored"
    assert update["on"] == []
    assert update["branches"] == ["main"]
    # the read token reads private vendors and their dependencies
    assert update["secrets"] == ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]
    assert update["steps"] == [f"{PKG}/update-vendored.sh"]
    inputs = update["inputs"]
    assert set(inputs) == {"vendor", "version", "private"}
    assert inputs["vendor"]["default"] == "all"
    assert inputs["version"]["default"] == "latest"
    assert inputs["private"]["choices"] == ["false", "true"]
    assert inputs["private"]["default"] == "false"

    assert remove["name"] == "Remove Vendored"
    assert remove["on"] == []
    assert remove["branches"] == ["main"]
    assert remove["secrets"] == ["CICD_WRITE_TOKEN"]
    assert remove["steps"] == [f"{PKG}/remove-vendored.sh"]
    assert set(remove["inputs"]) == {"vendor"}
    assert remove["inputs"]["vendor"]["required"] is True

    for job in (update, remove):
        assert "permissions" not in job
        assert "cron" not in job


@pytest.mark.parametrize("script", SCRIPTS)
def test_the_scripts_are_executable(script):
    assert os.access(ROOT / "templates" / script, os.X_OK)


def test_no_git_vendored_command_reads_them():
    """The tools are not married: nothing in the commands git-vendored
    installs names the shipped jobs or their scripts."""
    for name in ("install", "remove", "check", "audit", "feedback"):
        text = (ROOT / "templates" / name).read_text()
        for shipped in ("jobs.json",) + SCRIPTS:
            assert shipped not in text, f"templates/{name} names {shipped}"


def test_readme_gives_the_include_line():
    readme = (ROOT / "README.md").read_text()
    assert "## The jobs git-vendored ships" in readme
    line = ('"include": [{"path": ".vendored/pkg/git-vendored/jobs.json", '
            '"jobs": {"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", '
            '"CICD_READ_TOKEN"]}, '
            '"remove-vendored": {"secrets": ["CICD_WRITE_TOKEN"]}}}]')
    assert line in readme


def test_readme_gives_the_workspace_include_line():
    """The README's section on update-vendored-workspace gives the line a
    workspace writes: the three jobs, the workspace job limited to exactly
    its two secrets, and that line is valid for git-cicd."""
    readme = (ROOT / "README.md").read_text()
    assert "### `update-vendored-workspace`" in readme
    line = json.dumps({"path": f"{PKG}/jobs.json", "jobs": LIMIT})
    assert f'"include": [{line}]' in readme
    for needed in ("git-cicd.workspace.json", "git-cicd workspace list",
                   "`<package>/vX.Y.Z`", "`defect` or `eol`",
                   "CICD_READ_TOKEN", "CICD_WRITE_TOKEN", "`everywhere`",
                   "`23 7 * * *`"):
        assert needed in readme, needed


def test_the_file_names_its_source():
    """The rows of its jobs name git-vendored, <name> / git-vendored:<job>,
    in every repository that takes them (git-cicd 0.9.0)."""
    assert _jobs()["source"] == "git-vendored"


def _generated(tmp_path, include=INCLUDE):
    """{file name: text} that this checkout's git-cicd generates for a
    scratch repository taking the jobs, the tool copied in as git-cicd's
    installer puts it (generate writes the copy's own path)."""
    repo = _scratch(tmp_path, _jobs(), include)
    tool = repo / ".vendored" / "pkg" / "git-cicd"
    shutil.copytree(GIT_CICD.parent / "templates" / "workflows",
                    tool / "templates" / "workflows")
    shutil.copy2(GIT_CICD, tool / "git-cicd")
    (repo / ".vendored" / "configs" / "git-cicd.json").write_text(json.dumps(
        {"repository": "medici", "jobs": {}, "include": include}))
    env = with_coverage_env({**os.environ, **GIT_ISOLATION_ENV})
    result = subprocess.run([sys.executable, str(tool / "git-cicd"),
                             "generate"], cwd=repo, capture_output=True,
                            text=True, env=env)
    assert result.returncode == 0, result.stdout + result.stderr
    folder = repo / ".github" / "workflows"
    return {p.name: p.read_text() for p in sorted(folder.iterdir())}


def test_the_rows_of_its_jobs_name_git_vendored(tmp_path):
    texts = _generated(tmp_path)
    for job, title in (("update-vendored", "Update Vendored"),
                       ("remove-vendored", "Remove Vendored"),
                       ("update-vendored-workspace",
                        "Update Vendored Workspace")):
        manual = texts[f"git-cicd-manual-{job}.yml"]
        assert f'\nname: "{title} / git-vendored:{job}"\n' in manual
        assert f'    name: "{title} / git-vendored:{job}"\n' in manual
    assert ('    name: "Update Vendored Workspace / '
            'git-vendored:update-vendored-workspace"\n'
            ) in texts["git-cicd-cron.yml"]
    assert "medici:" not in "".join(texts.values()).replace(
        "git-cicd:", "")


def test_a_workspace_can_take_the_workspace_job_by_hand_only(tmp_path):
    """medici-dev's line (git-cicd 0.9.0's limit `on`): the job without its
    daily schedule, a manual job only."""
    include = [{"path": f"{PKG}/jobs.json", "jobs": {
        "update-vendored-workspace": {
            "secrets": ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"], "on": []}}}]
    result = _validate(_scratch(tmp_path, _jobs(), include))
    assert result.returncode == 0, result.stderr
    texts = _generated(tmp_path / "gen", include)
    assert "git-cicd-cron.yml" not in texts
    assert "git-cicd-manual-update-vendored-workspace.yml" in texts


def test_readme_gives_the_by_hand_only_line():
    readme = (ROOT / "README.md").read_text()
    assert ('"update-vendored-workspace": {"secrets": ["CICD_READ_TOKEN", '
            '"CICD_WRITE_TOKEN"], "on": []}') in readme
    assert "<name> / git-vendored:<job>" in readme


WEEKLY = {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"], "on": ["cron"],
          "cron": "17 6 * * 1"}


def test_readme_gives_the_weekly_line():
    """The README's weekly update-vendored line (git-cicd 0.10.0's limit
    on and cron), as written."""
    readme = (ROOT / "README.md").read_text()
    assert ('"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", '
            '"CICD_READ_TOKEN"], "on": ["cron"], "cron": "17 6 * * 1"}'
            ) in readme


def test_the_weekly_line_schedules_update_vendored(tmp_path):
    """The weekly line validates against the shipped jobs.json, and
    generate writes update-vendored into the cron workflow at 17 6 * * 1
    while keeping its manual workflow."""
    include = [{"path": f"{PKG}/jobs.json",
                "jobs": {"update-vendored": WEEKLY}}]
    result = _validate(_scratch(tmp_path, _jobs(), include))
    assert result.returncode == 0, result.stderr
    texts = _generated(tmp_path / "gen", include)
    assert '"17 6 * * 1"' in texts["git-cicd-cron.yml"]
    assert ("Update Vendored / git-vendored:update-vendored"
            in texts["git-cicd-cron.yml"])
    assert "git-cicd-manual-update-vendored.yml" in texts
