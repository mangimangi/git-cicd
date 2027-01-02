"""An include line's limit states a taken job's triggers (`on`), schedule
(`cron`), branches (`branches`) and paths (`paths`), and may add a setup script
(`setup`).

A limit's `on` replaces the job's own triggers (any distinct ones, or
none), its `cron` the schedule, its `branches` the branches and its `paths`
the paths; absent, the job keeps the file's. Every check of a repository's own job applies to the
resulting job, which is the one the normalized config holds, so decide,
generate, verify, check and the report all see it. Each test builds its
scratch repository itself (rule 13).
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
    repo.git("add", "-A")   # validate asks git for a job's steps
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


def test_a_subset_replaces_the_jobs_triggers(shared):
    narrowed = jobs_of(shared, taking(nightly={"on": ["open"]}))["nightly"]
    assert narrowed["on"] == ["open"]
    assert narrowed["cron"] is None
    kept = jobs_of(shared, taking(nightly={"on": ["open", "cron"]}))
    assert kept["nightly"]["on"] == ["open", "cron"]
    assert kept["nightly"]["cron"] == "0 3 * * *"


def test_empty_makes_the_job_manual_only(shared):
    weekly = jobs_of(shared, taking(weekly={"secrets": ["CICD_READ_TOKEN"],
                                            "on": []}))["weekly"]
    assert weekly["on"] == [] and weekly["cron"] is None
    assert weekly["manual"] is True
    assert shared.run("validate").returncode == 0


def test_a_trigger_the_job_does_not_declare_is_taken(shared):
    weekly = jobs_of(shared, taking(weekly={"secrets": ["CICD_READ_TOKEN"],
                                            "on": ["open"]}))["weekly"]
    assert weekly["on"] == ["open"]
    assert weekly["cron"] is None
    assert shared.run("validate").returncode == 0
    base = shared.commit("base")
    shared.write("src/x", "x")
    head = shared.commit("change")
    _, jobs = decide(shared, "--trigger=open", "--target=main",
                     "--source=feature", f"--base={base}", f"--head={head}")
    assert jobs["weekly"]["needed"] is True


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


@pytest.mark.parametrize("key,value,said", [
    *(("on", value, said) for value, said in [
        ("cron", ': expected array, got "cron"'),
        ({"cron": 1}, ': expected array, got {"cron": 1}'),
        (["manual"], '[0]: expected "open" or "merge" or "cron", got '
         '"manual"'),
        (["open", "open"], '[1]: "open" is there already, at [0]'),
        (None, ": expected array, got null")]),
    *((key, value, said) for key in ("branches", "paths")
      for value, said in [
        ([], ": expected at least 1 item, got []"),
        ("main", ': expected array, got "main"'),
        ([1], "[0]: expected string, got 1"),
        ([""], '[0]: expected at least 1 character, got ""')]),
    ("cron", 5, ": expected string, got 5"),
    ("cron", "0 3 * *", ": expected text that matches "
     '^\\s*\\S+(\\s+\\S+){4}\\s*$ (A schedule), got "0 3 * *"'),
    ("setup", ["ci/more.sh"], ': expected string, got ["ci/more.sh"]'),
    ("setup", "ci/more.sh --x", ": expected text that matches ^\\S+$ "
     '(A script), got "ci/more.sh --x"')])
def test_a_malformed_field_of_a_limit_is_refused(shared, key, value, said):
    assert refused(shared, taking(nightly={key: value})) == [
        f"config: include[0].jobs.nightly.{key}{said}"]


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
    repo.git("add", "-A")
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
    # and the Open workflow: no job is on open either
    assert not (shared.path / OPEN).exists()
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


# ── the limit's cron and branches ───────────────────────────────────────────

WEEKLY_LINE = {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"],
               "on": ["cron"], "cron": "17 6 * * 1"}


def test_weekly_update_vendored_line_against_git_vendoreds_jobs(repo):
    """The planning doc's weekly line, against the real
    git-vendored/templates/jobs.json: update-vendored on cron at 17 6 * * 1
    on main, and still by hand."""
    shipped = REPO_ROOT / "git-vendored" / "templates" / "jobs.json"
    installed = ".vendored/pkg/git-vendored/jobs.json"
    repo.write(installed, shipped.read_text())
    job = json.loads(shipped.read_text())["jobs"]["update-vendored"]
    assert job["on"] == [] and "cron" not in job
    for step in job["steps"]:
        repo.script(step[0] if isinstance(step, list) else step)
    repo.install_tool()
    repo.config({"jobs": {}, "include": [{"path": installed, "jobs": {
        "update-vendored": WEEKLY_LINE}}]})
    repo.git("add", "-A")
    result = repo.run("validate")
    assert result.returncode == 0, result.stderr
    taken = git_cicd.load_config(str(repo.path))["jobs"]["update-vendored"]
    assert taken["on"] == ["cron"] and taken["cron"] == "17 6 * * 1"
    assert taken["branches"] == ["main"] and taken["manual"] is True
    result = repo.run("generate")
    assert result.returncode == 0, result.stderr
    assert '"17 6 * * 1"' in (repo.path / CRON).read_text()
    assert "workflow_dispatch" in (
        repo.path / manual_path("update-vendored")).read_text()
    assert repo.run("verify").returncode == 0
    head = repo.commit()
    repo.git("update-ref", "refs/remotes/origin/main", head)
    _, jobs = decide(repo, "--trigger=cron", "--cron=17 6 * * 1")
    assert jobs["update-vendored"]["needed"] is True, jobs


def test_a_limit_cron_without_cron_in_on_is_refused(shared):
    lines = refused(shared, taking(nightly={"on": ["open"],
                                            "cron": "0 4 * * *"}))
    assert any(l.endswith(f"{CONFIG_FILE}: include {SHARED}: job nightly: "
                          "cron is set but on does not contain cron")
               for l in lines), lines
    # strict has no cron in its own on and the limit keeps it
    lines = refused(shared, taking(strict={"cron": "0 4 * * *"}))
    assert any(f"include {SHARED}: job strict: cron is set but on does not "
               "contain cron" in l for l in lines), lines


def test_cron_with_no_schedule_anywhere_is_refused(shared):
    lines = refused(shared, taking(strict={"on": ["cron"],
                                           "branches": ["main"]}))
    assert any(l.endswith(f"{CONFIG_FILE}: include {SHARED}: job strict: on "
                          "contains cron but no cron expression is given; "
                          "give cron in the include line's limit")
               for l in lines), lines


def test_the_files_schedule_stays_when_the_limit_gives_none(shared):
    nightly = jobs_of(shared, taking(nightly={"on": ["cron"]}))["nightly"]
    assert nightly["on"] == ["cron"] and nightly["cron"] == "0 3 * * *"


def test_a_limit_cron_replaces_the_files(shared):
    nightly = jobs_of(shared, taking(nightly={"cron": "5 1 * * *"}))[
        "nightly"]
    assert nightly["on"] == ["cron", "open"]
    assert nightly["cron"] == "5 1 * * *"
    assert shared.run("generate").returncode == 0
    cron = (shared.path / CRON).read_text()
    assert '"5 1 * * *"' in cron and '"0 3 * * *"' not in cron


def test_limit_branches_replace_the_jobs(shared):
    strict = jobs_of(shared, taking(strict={"branches": ["release/*"]}))[
        "strict"]
    assert strict["branches"] == ["release/*"]
    base = shared.commit("base")
    shared.write("src/x", "x")
    head = shared.commit("change")
    common = ["--trigger=open", "--source=feature", f"--base={base}",
              f"--head={head}"]
    _, jobs = decide(shared, "--target=release/1", *common)
    assert jobs["strict"]["needed"] is True
    _, jobs = decide(shared, "--target=main", *common)
    assert jobs["strict"]["needed"] is False


def test_a_glob_branch_on_a_cron_job_is_refused(shared):
    lines = refused(shared, taking(nightly={"branches": ["release/*"]}))
    assert any(l.endswith(f"{CONFIG_FILE}: include {SHARED}: job nightly: a "
                          "cron job's branches are literal names; "
                          "'release/*' is a pattern") for l in lines), lines


def test_an_expression_in_merge_branches_is_refused(shared):
    lines = refused(shared, taking(strict={"on": ["merge"],
                                           "branches": ["${{ x }}"]}))
    assert any("job strict: branches "
               "pattern '${{ x }}' contains ${{ or a control character" in l
               for l in lines), lines


def test_an_expression_in_open_branches_is_refused(shared):
    lines = refused(shared, taking(strict={"branches": ["${{ x }}"]}))
    assert any("job strict: branches "
               "pattern '${{ x }}' contains ${{ or a control character, "
               "which cannot be written into the Open workflow's trigger"
               in l for l in lines), lines


# ── paths ───────────────────────────────────────────────────────────────────

def decide_paths(repo, limit, changed, **top):
    """The decisions on open for a change to the files `changed`, in a config
    that takes `sited` (paths docs/**) and `strict` (no paths) with the same
    limit and has a job of its own with paths."""
    file = json.loads((repo.path / SHARED).read_text())
    file["jobs"]["sited"] = dict(STRICT, paths=["docs/**"])
    repo.write(SHARED, json.dumps(file) + "\n")
    config = taking(sited=limit, strict=limit)
    config["jobs"]["own"] = {"on": ["open"], "branches": ["**"],
                             "paths": ["src/**"], "steps": ["ci/test.sh"]}
    config.update(top)
    repo.config(config)
    base = repo.commit("base")
    for rel in changed:
        repo.write(rel, "changed\n")
    head = repo.commit("change")
    _, jobs = decide(repo, "--trigger=open", "--target=main",
                     "--source=feature", f"--base={base}", f"--head={head}")
    return {n: j["needed"] for n, j in jobs.items()}, jobs


def test_limit_paths_replace_the_jobs(shared):
    """Both when the file's job has paths and when it has none; the file they
    match is in no other job's paths and is covered all the same."""
    needed, jobs = decide_paths(shared, {"paths": ["site/**"]}, ["site/a"])
    assert needed == {"own": False, "sited": True, "strict": True}
    assert jobs["strict"]["reason"] == "1 changed file matches paths"
    assert jobs["own"]["reason"] == "no changed file matches paths"


def test_limit_paths_leave_out_what_they_do_not_match(shared):
    needed, _ = decide_paths(shared, {"paths": ["site/**"]}, ["src/a"])
    assert needed == {"own": True, "sited": False, "strict": False}
    # the file's own paths are gone: docs/** covers nothing any more
    shared.git("reset", "-q", "--hard")
    needed, jobs = decide_paths(shared, {"paths": ["site/**"]}, ["docs/a"])
    assert needed == {"own": True, "sited": True, "strict": True}
    assert "docs/a is in no job's paths" in jobs["sited"]["reason"]


def test_without_limit_paths_the_files_stay(shared):
    needed, _ = decide_paths(shared, {}, ["docs/a"])
    assert needed == {"own": False, "sited": True, "strict": True}
    needed, _ = decide_paths(shared, {}, ["src/a"])
    assert needed == {"own": True, "sited": False, "strict": True}


@pytest.mark.parametrize("field,value", [
    ("steps", ["ci/test.sh"]), ("inputs", {}), ("name", "Other"),
    ("local", True)])
def test_what_a_limit_still_cannot_change(shared, field, value):
    assert refused(shared, taking(strict={"paths": ["a"], field: value})) == [
        f"config: include[0].jobs.strict: unknown field {field} (allowed: "
        "secrets, on, cron, branches, paths, setup)"]


def test_limit_paths_widen_nothing(shared):
    lines = refused(shared, taking(weekly={"paths": ["docs/**"]}))
    assert any("job weekly: secret CICD_READ_TOKEN is not in the include "
               "line's limit (allowed: none)" in l for l in lines), lines


# ── setup ───────────────────────────────────────────────────────────────────

ADDED = "ci/more.sh"


@pytest.fixture
def adding(shared):
    """The included file has `both`, with a setup of its own, beside `strict`,
    without one; every script writes its name, and the variables it is given,
    to the file `ran`."""
    for name in ("own", "more", "test"):
        shared.script(f"ci/{name}.sh", f'echo "{name} $CICD_JOB '
                      '${CICD_READ_TOKEN-none}" >> "$RAN"\n')
    shared.write(SHARED, json.dumps({"jobs": {
        "both": dict(STRICT, setup="ci/own.sh", manual=True,
                     secrets=["CICD_READ_TOKEN"]),
        "strict": STRICT}}) + "\n")
    return shared


BOTH = {"secrets": ["CICD_READ_TOKEN"], "setup": ADDED}


def run_job(repo, tmp_path, job, *args):
    """(the record of a run, what its scripts wrote)."""
    out, ran = tmp_path / "result.json", tmp_path / "ran"
    ran.unlink(missing_ok=True)
    head = repo.commit("run")
    repo.run("run-job", job, "--trigger=open", "--target=main",
             "--source=x", f"--base={head}", f"--head={head}",
             f"--result={out}", *args,
             env={"RAN": str(ran), "CICD_READ_TOKEN": "t"})
    return json.loads(out.read_text()), \
        ran.read_text().splitlines() if ran.exists() else []


def test_an_added_setup_is_kept_beside_the_jobs_own(adding):
    jobs = jobs_of(adding, taking(both=BOTH, strict={"setup": ADDED}))
    assert [(j["setup"], j["added_setup"]) for j in jobs.values()] == [
        ("ci/own.sh", ADDED), (None, ADDED)]
    jobs = jobs_of(adding, taking(strict={}))
    assert jobs["strict"]["added_setup"] is None


@pytest.mark.parametrize("value,said", [
    ("ci/none.sh", ": ci/none.sh is not a file in the repository"),
    ("../x.sh", ": ../x.sh contains a '..' segment"),
    ("notes.txt", ": notes.txt is not executable (chmod +x it)")])
def test_an_added_setup_is_checked_as_a_jobs_own(adding, value, said):
    adding.write("notes.txt")
    lines = refused(adding, taking(strict={"setup": value}))
    start = f"{CONFIG_FILE}: include {SHARED}: job strict: the limit's setup"
    assert len(lines) == 1 and lines[0].startswith(start)
    assert lines[0].removeprefix(start).strip().startswith(said)


def test_validate_refuses_an_added_setup_git_does_not_track(adding):
    adding.config(taking(strict={"setup": ADDED}))
    adding.git("add", "-A")
    assert adding.run("validate").returncode == 0
    adding.git("rm", "-q", "--cached", ADDED)
    assert refused(adding, taking(strict={"setup": ADDED})) == [
        f"job strict: the setup {ADDED} its include line adds is not tracked "
        "by git (git add it)"]


def test_an_added_setup_runs_after_the_jobs_own_with_its_environment(
        adding, tmp_path):
    adding.config(taking(both=BOTH, strict={"setup": ADDED}))
    record, ran = run_job(adding, tmp_path, "both", "--setup")
    assert ran == ["own both t", "more both t", "test both t"]
    assert record["state"] == git_cicd.PASSED
    assert record["setup"]["script"] == "ci/own.sh"
    assert record["added_setup"]["script"] == ADDED
    # it widens nothing: a job that declares no secret has none in it either
    record, ran = run_job(adding, tmp_path, "strict", "--setup")
    assert ran == ["more strict none", "test strict none"]
    assert record["setup"] is None


def test_an_added_setup_is_left_out_with_the_jobs_own(adding, tmp_path):
    adding.config(taking(strict={"setup": ADDED}))
    record, ran = run_job(adding, tmp_path, "strict")
    assert ran == ["test strict none"]
    assert record["setup_skipped"] is True and record["added_setup"] is None


@pytest.mark.parametrize("broken,ran", [
    ("own", []), ("more", ["own both t"])])
def test_a_setup_that_fails_ends_the_job(adding, tmp_path, broken, ran):
    adding.script(f"ci/{broken}.sh", "echo no luck\nexit 4\n")
    adding.config(taking(both=BOTH))
    record, wrote = run_job(adding, tmp_path, "both", "--setup")
    assert wrote == ran
    assert (record["state"], record["exit_code"]) == (
        git_cicd.COULD_NOT_RUN, 4)
    key = "setup" if broken == "own" else "added_setup"
    assert record[key]["output"] == ["no luck"] and record["steps"] == []


def test_the_report_has_a_line_for_each_setup(adding, tmp_path):
    adding.config(taking(both=BOTH))
    assert adding.run("generate").returncode == 0
    adding.commit("base")
    adding.git("switch", "-q", "-c", "topic")
    adding.write("src/a", "x")
    adding.commit("change")
    result = adding.run("check", "--target", "main", "--setup", env={
        "RAN": str(tmp_path / "ran"), "CICD_READ_TOKEN": "t"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert [line.split()[2] for line in result.stdout.splitlines()
            if line.startswith("    Both / ")] == [
        f"repo:both:{name}.sh" for name in ("own", "more", "test")]


def test_a_change_to_an_added_setup_makes_its_job_needed(adding):
    """And no other, though the file is in no job's paths of theirs."""
    adding.config({**taking(both=dict(BOTH, paths=["a/**"]),
                            strict={"paths": ["ci/**"]}),
                   "jobs": {"own": {"on": ["open"], "branches": ["**"],
                                    "paths": ["src/**"],
                                    "steps": ["ci/test.sh"]}}})
    base = adding.commit("base")
    adding.script(ADDED, "exit 0\n")
    head = adding.commit("change")
    _, jobs = decide(adding, "--trigger=open", "--target=main",
                     "--source=x", f"--base={base}", f"--head={head}")
    assert (jobs["both"]["needed"], jobs["both"]["reason"]) == (
        True, f"its script changed: {ADDED}")
    assert jobs["own"]["needed"] is False


@pytest.mark.parametrize("runner_jobs", ["single", "per-job"])
def test_an_added_setup_changes_no_workflow(adding, runner_jobs):
    """Each runs the job with --setup, and the scripts are read from the
    config of the commit; so an edit of the line needs no generate."""
    def generated(limit):
        adding.config({**taking(both=limit), "runner_jobs": runner_jobs})
        result = adding.run("generate")
        assert result.returncode == 0, result.stdout + result.stderr
        return {p.name: p.read_text() for p in
                (adding.path / ".github/workflows").iterdir()}
    without = generated({"secrets": ["CICD_READ_TOKEN"]})
    assert generated(BOTH) == without and len(without) == 2
    for text in without.values():
        assert text.count(" run-job ") == text.count(
            '--setup --log-groups --result=') >= 1
        assert ADDED not in text


# ── secrets_optional_locally ────────────────────────────────────────────────

OPTIONAL = {"secrets_optional_locally": ["CICD_READ_TOKEN"]}


def share(repo, **fields):
    """Write the included file with these fields added to `weekly`."""
    repo.write(SHARED, json.dumps({"jobs": {
        "weekly": dict(WEEKLY, **fields)}}) + "\n")


def test_what_is_optional_locally_comes_with_the_file(shared):
    share(shared, **OPTIONAL)
    jobs = jobs_of(shared, taking(weekly={"secrets": ["CICD_READ_TOKEN"]}))
    assert jobs["weekly"]["secrets"] == ["CICD_READ_TOKEN"]
    assert jobs["weekly"]["secrets_optional_locally"] == ["CICD_READ_TOKEN"]


def test_the_limit_still_bounds_a_secret_that_is_optional_locally(shared):
    share(shared, **OPTIONAL)
    assert ("secret CICD_READ_TOKEN is not in the include line's limit"
            in "\n".join(refused(shared, taking(weekly={}))))


def test_an_undeclared_secret_optional_locally_is_refused_in_a_file(shared):
    share(shared, secrets_optional_locally=["CICD_WRITE_TOKEN"])
    errors = refused(shared, taking(
        weekly={"secrets": ["CICD_READ_TOKEN"]}))
    assert ("job weekly: secret 'CICD_WRITE_TOKEN' in "
            "secrets_optional_locally is not one the job declares in "
            "secrets") in "\n".join(errors)


# ── secrets_optional ────────────────────────────────────────────────────────

TWO = ["CICD_READ_TOKEN", "KEY"]


def test_an_optional_secret_that_is_not_granted_is_not_the_jobs(shared):
    """Each limit, and what the job is then given of the two."""
    share(shared, secrets=TWO, secrets_optional=TWO)
    for granted in ([], ["KEY"], ["CICD_READ_TOKEN"], TWO):
        shared.config(taking(weekly={"secrets": granted}))
        config = git_cicd.load_config(str(shared.path))
        assert config["jobs"]["weekly"]["secrets"] == granted
        # what a script is kept from, whether a line grants it or not
        assert {*TWO} <= {*config["secrets"]}
        assert {*TWO} <= git_cicd.HIDDEN_NAMES


def test_a_secret_that_is_not_optional_is_refused_beside_one_that_is(shared):
    share(shared, secrets=TWO, secrets_optional=["KEY"])
    assert refused(shared, taking(weekly={})) == [
        f"{CONFIG_FILE}: include {SHARED}: job weekly: secret "
        "CICD_READ_TOKEN is not in the include line's limit (allowed: none); "
        "widening it is an edit to the include line"]


def test_an_undeclared_secret_called_optional_is_refused(shared):
    share(shared, secrets_optional=["KEY"])
    error = "secret 'KEY' in secrets_optional is not one the job declares in " \
        "secrets"
    assert error in "\n".join(refused(shared, taking(
        weekly={"secrets": ["CICD_READ_TOKEN"]})))
    assert error in "\n".join(refused(shared, {"jobs": {
        "own": dict(WEEKLY, secrets_optional=["KEY"])}}))


@pytest.mark.parametrize("runner_jobs", ["single", "per-job"])
@pytest.mark.parametrize("granted", [[], ["KEY"], TWO])
def test_the_workflows_are_those_of_a_job_that_declares_what_is_granted(
        shared, runner_jobs, granted):
    def generated(**fields):
        share(shared, on=["open", "merge", "cron"], **fields)
        shared.config(dict(taking(weekly={"secrets": granted}),
                           runner_jobs=runner_jobs))
        result = shared.run("generate")
        assert result.returncode == 0, result.stdout + result.stderr
        return {p.name: p.read_text() for p in
                (shared.path / ".github/workflows").iterdir()}
    taken = generated(secrets=TWO, secrets_optional=TWO)
    assert len(taken) == 4
    assert taken == generated(secrets=granted)
    for text in taken.values():
        for name in TWO:
            assert (f"secrets.{name} " in text) == (name in granted)


def checked(repo, granted, env, **fields):
    """What a local check says, and what the job's step found of TWO."""
    log = repo.path.parent / "log"
    log.write_text("")
    repo.script("ci/test.sh", 'echo "${CICD_READ_TOKEN-unset} '
                f'${{KEY-unset}}" >> {log}\n')
    share(repo, on=["open", "cron"], secrets=TWO, **fields)
    repo.config(taking(weekly={"secrets": granted}))
    assert repo.run("generate").returncode == 0
    repo.commit("take")
    result = repo.run("check", "--target=main", "--base=HEAD", "--force",
                      env=env)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout + result.stderr, log.read_text().strip()


def test_a_step_is_not_given_what_the_line_does_not_grant(shared):
    """Also where the shell has it; where it has not, nobody is told."""
    said, found = checked(shared, ["CICD_READ_TOKEN"],
                          {"CICD_READ_TOKEN": "r", "KEY": "k"},
                          secrets_optional=["KEY"])
    assert found == "r unset"
    said, found = checked(shared, [], {}, secrets_optional=TWO)
    assert found == "unset unset"
    assert "KEY" not in said and "CICD_READ_TOKEN" not in said


@pytest.mark.parametrize("optional,locally,granted,found,said", [
    # optional for a line only: granted and not set, a check leaves it out
    (["KEY"], [], TWO, "", "not run locally, a declared secret is not set: "
     "weekly (KEY)"),
    (["KEY"], [], ["CICD_READ_TOKEN"], "r unset", None),
    # in both: it runs either way, and says so where it was granted
    (["KEY"], ["KEY"], TWO, "r unset", "run without a secret that is "
     "optional locally: weekly (KEY)"),
    (["KEY"], ["KEY"], ["CICD_READ_TOKEN"], "r unset", None)])
def test_optional_for_a_line_and_optional_locally(
        shared, optional, locally, granted, found, said):
    """KEY is not set here. One that is optional locally only must be granted:
    test_the_limit_still_bounds_a_secret_that_is_optional_locally."""
    report, log = checked(shared, granted, {"CICD_READ_TOKEN": "r"},
                          secrets_optional=optional,
                          secrets_optional_locally=locally)
    assert log == found
    assert said in report if said else "KEY" not in report


def test_an_own_job_receives_what_it_calls_optional(shared):
    own = dict(WEEKLY, secrets=TWO)
    jobs = jobs_of(shared, {"jobs": {
        "own": own, "calls": dict(own, secrets_optional=TWO)}})
    assert jobs["own"]["secrets"] == jobs["calls"]["secrets"] == TWO


# ── local ───────────────────────────────────────────────────────────────────

def test_local_comes_with_the_file(shared):
    share(shared, local=False)
    jobs = jobs_of(shared, taking(weekly={"secrets": ["CICD_READ_TOKEN"]}))
    assert jobs["weekly"]["local"] is False


@pytest.mark.parametrize("fields", [
    OPTIONAL, {"local": False}, {"secrets_optional": ["CICD_READ_TOKEN"]}])
@pytest.mark.parametrize("runner_jobs", ["single", "per-job"])
def test_a_field_no_workflow_shows_leaves_every_workflow_byte_identical(
        shared, runner_jobs, fields):
    """An included and an own job, on every trigger, with and without."""
    def generated(fields):
        share(shared, on=["open", "merge", "cron"], **fields)
        config = taking(weekly={"secrets": ["CICD_READ_TOKEN"]})
        config["runner_jobs"] = runner_jobs
        config["jobs"] = {"own": dict(
            NIGHTLY, on=["open", "merge", "cron"],
            secrets=["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"], **fields)}
        shared.config(config)
        result = shared.run("generate")
        assert result.returncode == 0, result.stdout + result.stderr
        return {p.name: p.read_bytes() for p in
                (shared.path / ".github/workflows").iterdir()}
    without = generated({})
    assert len(without) == 5  # open, merge, cron and two manual ones
    assert generated(fields) == without
