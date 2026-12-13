"""An include line's limit may narrow a taken job's triggers (`on`).

A limit's `on` keeps a subset of the job's own triggers (possibly none);
absent, the job keeps all of them. The narrowed job is the one the
normalized config holds, so decide, generate, verify, check and the report
all see it. Each test builds its scratch repository itself (rule 13).
"""

import json

import pytest

from tests.conftest import REPO_ROOT, git_cicd

CONFIG_FILE = ".vendored/configs/git-cicd.json"
SHARED = ".vendored/pkg/shared/jobs.json"
CRON = ".github/workflows/git-cicd-cron.yml"
OPEN = ".github/workflows/git-cicd-open.yml"


def manual_path(job):
    return f".github/workflows/git-cicd-manual-{job}.yml"


NIGHTLY = {"name": "Nightly", "on": ["cron", "open"], "branches": ["main"],
           "cron": "0 3 * * *", "steps": ["ci/test.sh"]}
WEEKLY = {"on": ["cron"], "branches": ["main"], "cron": "0 6 * * 1",
          "secrets": ["CICD_READ_TOKEN"], "steps": ["ci/test.sh"]}
STRICT = {"on": ["open"], "branches": ["**"], "manual": False,
          "steps": ["ci/test.sh"]}


@pytest.fixture
def shared(repo):
    """A scratch repository with git-cicd installed, a step script and an
    included file of three jobs."""
    repo.script("ci/test.sh")
    repo.install_tool()
    repo.write(SHARED, json.dumps({"jobs": {
        "nightly": NIGHTLY, "weekly": WEEKLY, "strict": STRICT}}) + "\n")
    return repo


def taking(**limits):
    """A config with no job of its own that takes the named jobs."""
    return {"jobs": {}, "include": [{"path": SHARED, "jobs": limits}]}


def jobs_of(repo, config):
    repo.config(config)
    return git_cicd.load_config(str(repo.path))["jobs"]


def refused(repo, config):
    repo.config(config)
    result = repo.run("validate")
    assert result.returncode == 2, result.stdout + result.stderr
    return result.stderr.strip().splitlines()


# ── validation ──────────────────────────────────────────────────────────────

def test_absent_keeps_the_job_as_declared(shared):
    jobs = jobs_of(shared, taking(nightly={}))
    assert jobs["nightly"]["on"] == ["cron", "open"]
    assert jobs["nightly"]["cron"] == "0 3 * * *"


def test_a_subset_narrows_in_the_jobs_own_order(shared):
    narrowed = jobs_of(shared, taking(nightly={"on": ["open"]}))["nightly"]
    assert narrowed["on"] == ["open"]
    assert narrowed["cron"] is None
    kept = jobs_of(shared, taking(nightly={"on": ["open", "cron"]}))
    assert kept["nightly"]["on"] == ["cron", "open"]
    assert kept["nightly"]["cron"] == "0 3 * * *"


def test_empty_makes_the_job_manual_only(shared):
    weekly = jobs_of(shared, taking(weekly={"secrets": ["CICD_READ_TOKEN"],
                                            "on": []}))["weekly"]
    assert weekly["on"] == [] and weekly["cron"] is None
    assert weekly["manual"] is True
    assert shared.run("validate").returncode == 0


def test_a_trigger_the_job_does_not_declare_is_refused_in_one_line(shared):
    lines = refused(shared, taking(weekly={"secrets": ["CICD_READ_TOKEN"],
                                           "on": ["open"]}))
    hits = [l for l in lines if "trigger" in l]
    assert len(hits) == 1, lines
    assert hits[0].endswith(
        f"{CONFIG_FILE}: include {SHARED}: job weekly: trigger open is not "
        "in the job's on (it declares: cron); an include line can only "
        "narrow a job's triggers")


def test_empty_on_a_job_without_manual_runs_is_refused(shared):
    lines = refused(shared, taking(strict={"on": []}))
    hits = [l for l in lines if "never run" in l]
    assert len(hits) == 1
    assert (f"{CONFIG_FILE}: include {SHARED}: job strict: the limit's on "
            "is empty and the job allows no manual run (manual: false), so "
            "it could never run") in hits[0]
    # keeping a trigger it declares is fine
    shared.config(taking(strict={"on": ["open"]}))
    assert shared.run("validate").returncode == 0


@pytest.mark.parametrize("value", ["cron", {"cron": 1}, [1], ["manual"],
                                   ["nightly"], ["open", "open"], None])
def test_a_malformed_on_is_refused(shared, value):
    lines = refused(shared, taking(nightly={"on": value}))
    assert any(f"include {SHARED}: job nightly: the limit's on must be an "
               "array of distinct triggers (open, merge, cron)" in l
               for l in lines), lines


def test_the_limit_object_names_on_when_it_is_not_an_object(shared):
    lines = refused(shared, taking(nightly=[]))
    assert any("the limit must be an object (secrets, permissions, on)" in l
               for l in lines), lines


def test_medici_dev_line_validates_against_git_vendoreds_jobs(repo):
    """medici-dev's line against the real git-vendored/templates/jobs.json:
    update-vendored-workspace kept, started by hand only."""
    shipped = REPO_ROOT / "git-vendored" / "templates" / "jobs.json"
    installed = ".vendored/pkg/git-vendored/jobs.json"
    repo.write(installed, shipped.read_text())
    job = json.loads(shipped.read_text())["jobs"]["update-vendored-workspace"]
    assert job["on"] == ["cron"]
    for step in job["steps"]:
        repo.script(step[0] if isinstance(step, list) else step)
    if job.get("setup"):
        repo.script(job["setup"])
    repo.config({"jobs": {}, "include": [{"path": installed, "jobs": {
        "update-vendored-workspace": {
            "secrets": ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"],
            "on": []}}}]})
    result = repo.run("validate")
    assert result.returncode == 0, result.stderr
    narrowed = git_cicd.load_config(str(repo.path))["jobs"][
        "update-vendored-workspace"]
    assert narrowed["on"] == [] and narrowed["cron"] is None


# ── decide ──────────────────────────────────────────────────────────────────

def decide(repo, *args):
    result = repo.run("decide", "--json", *args)
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    return data, {j["name"]: j for j in data["jobs"]}


def test_decide_cron_does_not_run_a_job_narrowed_off_cron(shared):
    shared.config(taking(nightly={"on": ["open"]}))
    head = shared.commit()
    shared.git("update-ref", "refs/remotes/origin/main", head)
    data, jobs = decide(shared, "--trigger=cron", "--cron=0 3 * * *")
    assert jobs["nightly"]["needed"] is False
    assert jobs["nightly"]["reason"] == "not a cron job"
    assert data["runs"] == []
    # the same job, not narrowed, runs on its schedule
    shared.config(taking(nightly={}))
    shared.commit("all triggers")
    data, jobs = decide(shared, "--trigger=cron", "--cron=0 3 * * *")
    assert jobs["nightly"]["needed"] is True


def test_decide_open_does_not_need_a_job_narrowed_off_open(shared):
    shared.config(taking(nightly={"on": ["cron"]}))
    base = shared.commit("base")
    shared.write("src/x", "x")
    head = shared.commit("change")
    _, jobs = decide(shared, "--trigger=open", "--target=main",
                     "--source=feature", f"--base={base}", f"--head={head}")
    assert jobs["nightly"]["needed"] is False
    assert jobs["nightly"]["reason"] == "not an open job"


# ── generate, verify, check and the report ─────────────────────────────────

def test_generate_writes_no_cron_workflow_without_a_cron_job(shared):
    shared.config(taking(weekly={"secrets": ["CICD_READ_TOKEN"]}))
    assert shared.run("generate").returncode == 0
    assert (shared.path / CRON).is_file()
    # narrowed away: generate removes the cron workflow it wrote
    shared.config(taking(weekly={"secrets": ["CICD_READ_TOKEN"], "on": []}))
    result = shared.run("verify")
    assert result.returncode == 1
    assert f"and the removal of {CRON}" in result.stdout
    result = shared.run("generate")
    assert result.returncode == 0, result.stderr
    assert f"removed {CRON}" in result.stdout
    assert not (shared.path / CRON).exists()
    # the job is still there, as a manual job
    manual = (shared.path / manual_path("weekly")).read_text()
    assert "workflow_dispatch" in manual
    assert "Weekly / " in manual
    assert "schedule:" not in (shared.path / OPEN).read_text()
    result = shared.run("verify")
    assert result.returncode == 0, result.stdout + result.stderr


def test_generate_keeps_only_the_kept_cron_schedule(shared):
    shared.config(taking(nightly={"on": ["open"]},
                         weekly={"secrets": ["CICD_READ_TOKEN"]}))
    assert shared.run("generate").returncode == 0
    cron = (shared.path / CRON).read_text()
    assert '"0 6 * * 1"' in cron
    assert '"0 3 * * *"' not in cron
    assert shared.run("verify").returncode == 0


def test_check_and_its_report_show_the_narrowed_job(shared):
    shared.config({"jobs": {"own": {"on": ["open"], "branches": ["main"],
                                    "steps": ["ci/test.sh"]}},
                   "include": [{"path": SHARED,
                                "jobs": {"nightly": {"on": ["cron"]}}}]})
    assert shared.run("generate").returncode == 0
    shared.commit("base")
    shared.git("checkout", "-q", "-b", "feature")
    shared.write("src/x", "x")
    shared.commit("change")
    result = shared.run("check")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "git-cicd report" in result.stdout
    assert "nightly: not needed (not an open job)" in result.stdout
    line = next(l for l in result.stdout.splitlines()
                if l.strip().startswith("Nightly /"))
    assert "not needed" in line
