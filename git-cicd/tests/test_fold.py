"""Tests for the fold: the needed jobs that hold nothing (no secret, no
permission beyond the trigger's default) run in the runner job that decides
and reports, one after another; a job that declares a secret or a
permission keeps a runner job of its own, and then a last job reports."""

import json

import pytest

from tests.conftest import git_cicd
from tests.test_workflow import job_blocks

OPEN = ".github/workflows/git-cicd-open.yml"
MERGE = ".github/workflows/git-cicd-merge.yml"
CRON = ".github/workflows/git-cicd-cron.yml"
# the manual workflows are one per job: the one of the job of its own when
# there is one, else the first job's
PATHS = {"open": OPEN, "merge": MERGE, "cron": CRON, "manual": None}


def manual_path(name):
    return f".github/workflows/git-cicd-manual-{name}.yml"
LOG_STEP = 'echo "$CICD_JOB $CICD_TARGET_BRANCH" >> "$LOG"\n'


@pytest.fixture
def tool_repo(repo):
    repo.script("ci/a.sh", LOG_STEP)
    repo.script("ci/b.sh", LOG_STEP)
    repo.script("ci/fail.sh", LOG_STEP + "exit 3\n")
    repo.install_tool()
    return repo


def job(**fields):
    base = {"on": ["open", "merge", "cron"], "branches": ["main"],
            "cron": "0 3 * * *", "steps": ["ci/a.sh"]}
    base.update(fields)
    return base


CONFIGS = {
    # (a) only jobs that hold nothing
    "nothing": {"lint": job(), "unit": job(steps=["ci/b.sh"])},
    # (b) one job with a secret
    "secret": {"lint": job(), "deploy": job(secrets=["CICD_WRITE_TOKEN"])},
    # (c) one job with a permission
    "permission": {"lint": job(),
                   "pkg": job(permissions={"packages": "read"})},
}
OWN = {"nothing": [], "secret": ["deploy"], "permission": ["pkg"]}


def generated(repo, jobs):
    repo.config({"jobs": jobs})
    result = repo.run("generate")
    assert result.returncode == 0, result.stderr
    own = [n for kind, names in OWN.items() for n in names if n in jobs]
    paths = dict(PATHS, manual=manual_path((own or list(jobs))[0]))
    return {t: (repo.path / p).read_text() for t, p in paths.items()}


@pytest.mark.parametrize("trigger", list(PATHS))
@pytest.mark.parametrize("kind", list(CONFIGS))
def test_runner_jobs_of_each_kind_of_config(tool_repo, trigger, kind):
    """The runner jobs each workflow holds and the config jobs each runs:
    decide runs every job that holds nothing (`run-jobs`); a job with a
    secret or a permission is the one job of `run-<job>`, and then the
    report job needs decide and each of them."""
    text = generated(tool_repo, CONFIGS[kind])[trigger]
    jobs = job_blocks(text)
    own = OWN[kind]
    expected = {"decide"} | {f"run-{n}" for n in own}
    if own:
        expected.add("verdict")
    assert set(jobs) == expected
    assert "run-jobs" in jobs["decide"]
    for name in own:
        block = jobs[f"run-{name}"]
        assert f"run-job {name} --trigger={trigger}" in block
        assert f"contains(needs.decide.outputs.own, '\"{name}\"')" in block
        assert block.count("run-job ") == 1
        assert "run-jobs" not in block
    if own:
        assert ("    needs: [decide, " + ", ".join(f"run-{n}" for n in own)
                + "]\n") in jobs["verdict"]
    # the jobs that hold nothing are never named in the file: decide runs
    # them from its decisions (a manual workflow names its one job)
    body = text.split("\njobs:\n", 1)[1]
    if trigger != "manual":
        assert "lint" not in body and "unit" not in body
    else:
        names = [n for n in CONFIGS[kind] if f"--job={n} " in body]
        assert names == [(own or list(CONFIGS[kind]))[0]]


@pytest.mark.parametrize("kind", list(CONFIGS))
def test_each_manual_workflow_holds_its_own_jobs_runner(tool_repo, kind):
    """A manual workflow is one job's: a job that holds nothing is decide
    alone, one that declares a secret or permission gets `run-<job>` and
    the report job; no workflow has a runner job of another job."""
    generated(tool_repo, CONFIGS[kind])
    for name in CONFIGS[kind]:
        jobs = job_blocks((tool_repo.path / manual_path(name)).read_text())
        expected = {"decide"}
        if name in OWN[kind]:
            expected |= {f"run-{name}", "verdict"}
        assert set(jobs) == expected


def decide_outputs(repo, trigger, tmp_path, job_name=None, change=True):
    """decide's outputs and its decisions for a change on main."""
    base = repo.commit("base")
    repo.write("src/x" if change else "README.md", "x\n")
    head = repo.commit("change")
    repo.git("update-ref", "refs/remotes/origin/main", head)
    out = tmp_path / "out"
    out.write_text("")
    args = {"cron": ["--cron=0 3 * * *"],
            "manual": [f"--job={job_name}", "--target=main", "--source=main",
                       f"--base={head}", f"--head={head}"]}.get(
        trigger, ["--target=main", "--source=main", f"--base={base}",
                  f"--head={head}"])
    result = repo.run("decide", f"--trigger={trigger}", *args, "--json",
                      env={"GITHUB_OUTPUT": str(out),
                           "CICD_ACTOR_ROLE": "admin"})
    assert result.returncode == 0, result.stderr
    values = dict(line.split("=", 1) for line in out.read_text().splitlines())
    return values, json.loads(result.stdout)


@pytest.mark.parametrize("trigger", ["open", "merge", "cron"])
@pytest.mark.parametrize("kind", list(CONFIGS))
def test_decide_hands_each_needed_job_to_its_runner_job(tool_repo, tmp_path,
                                                        trigger, kind):
    tool_repo.config({"jobs": CONFIGS[kind]})
    values, decision = decide_outputs(tool_repo, trigger, tmp_path)
    config = git_cicd.load_config(str(tool_repo.path))
    assert json.loads(values["own"]) == OWN[kind]
    assert values["own_any"] == ("true" if OWN[kind] else "false")
    shared = [name for _, name, _ in git_cicd.shared_runs(config, decision)]
    assert shared == [n for n in CONFIGS[kind] if n not in OWN[kind]]


@pytest.mark.parametrize("trigger", list(PATHS))
@pytest.mark.parametrize("kind", list(CONFIGS))
def test_a_run_that_needs_nothing_is_decide_alone(tool_repo, tmp_path,
                                                  trigger, kind):
    """(d) nothing needed: no job of its own runs and decide reports, so the
    run is one runner job, whatever the config holds."""
    jobs = {n: dict(j, paths=["src/**"], branches=["main"])
            for n, j in CONFIGS[kind].items()}
    if trigger == "cron":
        jobs = {n: dict(j, cron="0 4 * * *") for n, j in jobs.items()}
    if trigger == "manual":
        jobs["off"] = job(branches=["dev"])
    tool_repo.config({"jobs": jobs, "needs_nothing": ["*.md"]})
    values, decision = decide_outputs(tool_repo, trigger, tmp_path,
                                      job_name="off", change=False)
    assert values["own"] == "[]" and values["own_any"] == "false"
    config = git_cicd.load_config(str(tool_repo.path))
    assert git_cicd.shared_runs(config, decision) == []


def run_jobs(repo, decisions, results, *extra, env=None):
    return repo.run("run-jobs", f"--decisions={decisions}",
                    f"--results={results}", *extra, env=env)


def test_a_failing_shared_job_does_not_stop_the_jobs_after_it(tool_repo,
                                                              tmp_path):
    """Each job runs with its own result; a failing job does not stop the
    ones after it, run-jobs still exits 0, and the report covers them all."""
    log = tmp_path / "log"
    tool_repo.config({"jobs": {
        "first": job(steps=["ci/fail.sh"], setup="ci/b.sh"),
        "second": job(),
        "third": job(steps=["ci/b.sh"]),
        "deploy": job(secrets=["CICD_WRITE_TOKEN"])}})
    _, decision = decide_outputs(tool_repo, "open", tmp_path)
    decisions = tmp_path / "decisions.json"
    decisions.write_text(json.dumps(decision))
    results = tmp_path / "results"
    result = run_jobs(tool_repo, decisions, results, "--setup",
                      env={"LOG": str(log)})
    assert result.returncode == 0, result.stdout + result.stderr
    # setup then step for first, then the others; deploy is not run here
    assert log.read_text().splitlines() == [
        "first main", "first main", "second main", "third main"]
    assert "==> git-cicd: job first: failed (step ci/fail.sh, exit 3)" in \
        result.stdout
    assert "==> git-cicd: job third: passed" in result.stdout
    states = {name: json.loads((results / f"git-cicd-result-{name}" /
                                "result.json").read_text())["state"]
              for name in ("first", "second", "third")}
    assert states == {"first": "failed", "second": "passed",
                      "third": "passed"}
    assert not (results / "git-cicd-result-deploy").exists()
    # the report job's view: the shared results and the job of its own's
    own = tmp_path / "artifacts" / "git-cicd-result-deploy"
    own.mkdir(parents=True)
    (own / "result.json").write_text(json.dumps(dict(
        git_cicd.not_run_result("deploy", {"target": "main", "head": "x"},
                                None), state="passed")))
    report = tool_repo.run("report", f"--decisions={decisions}",
                           f"--results={tmp_path}")
    assert report.returncode == 1
    lines = report.stdout
    assert "First / repo:first" in lines and "failed" in lines
    for name in ("Second / repo:second", "Third / repo:third",
                 "Deploy / repo:deploy"):
        row = [line for line in lines.splitlines() if name in line]
        assert row and "passed" in row[0], (name, lines)
    assert lines.splitlines()[-1].startswith("FAILED")


def test_run_jobs_records_a_job_that_cannot_start(tool_repo, tmp_path):
    """A manual run whose job is refused at run time, or a job the config
    no longer has, is recorded as could not run, and the next job runs."""
    tool_repo.config({"jobs": {"a": {"on": ["merge"], "branches": ["main"],
                                     "steps": ["ci/a.sh"]}}})
    sha = tool_repo.commit("base")
    decision = {"trigger": "merge", "target": "main", "source": "main",
                "base": sha, "head": sha, "changed_files": [],
                "jobs": [{"name": "gone", "needed": True, "reason": "x"},
                         {"name": "a", "needed": True, "reason": "x"}]}
    decisions = tmp_path / "decisions.json"
    decisions.write_text(json.dumps(decision))
    results = tmp_path / "results"
    result = run_jobs(tool_repo, decisions, results,
                      env={"LOG": str(tmp_path / "log")})
    assert result.returncode == 0, result.stdout + result.stderr
    gone = json.loads((results / "git-cicd-result-gone" /
                       "result.json").read_text())
    assert gone["state"] == "could not run"
    assert gone["error"].startswith("unknown job 'gone'")
    assert json.loads((results / "git-cicd-result-a" /
                       "result.json").read_text())["state"] == "passed"
    config = git_cicd.load_config(str(tool_repo.path))
    rows = git_cicd.job_rows(config, dict(decision, jobs=decision["jobs"][1:]
                                          + [decision["jobs"][0]]),
                             {"a": gone}, repo="repo")
    assert rows[0]["detail"].startswith("unknown job 'gone'")


def test_run_jobs_refuses_unreadable_decisions(tool_repo, tmp_path):
    tool_repo.config({"jobs": {"a": job()}})
    result = run_jobs(tool_repo, tmp_path / "missing.json", tmp_path / "r")
    assert result.returncode == 2
    assert "cannot read the decisions in" in result.stderr


def test_cron_runs_a_job_on_another_branch_in_a_worktree(tool_repo,
                                                         tmp_path):
    """On cron, a job that holds nothing on a branch whose head is not the
    checkout's runs in a worktree of that head, with that commit's tool and
    config; on the checkout's own head it runs in place."""
    log = tmp_path / "log"
    tool_repo.config({"jobs": {"n": job(branches=["main", "dev"])}})
    main = tool_repo.commit("main")
    tool_repo.git("update-ref", "refs/remotes/origin/main", main)
    tool_repo.git("checkout", "-q", "-b", "dev")
    tool_repo.write("dev.txt", "dev\n")
    dev = tool_repo.commit("dev")
    tool_repo.git("update-ref", "refs/remotes/origin/dev", dev)
    tool_repo.git("checkout", "-q", "main")
    result = tool_repo.run("decide", "--trigger=cron", "--cron=0 3 * * *",
                           "--json")
    assert result.returncode == 0, result.stderr
    decisions = tmp_path / "decisions.json"
    decisions.write_text(result.stdout)
    results = tmp_path / "results"
    result = run_jobs(tool_repo, decisions, results, "--setup",
                      env={"LOG": str(log)})
    assert result.returncode == 0, result.stdout + result.stderr
    assert log.read_text().splitlines() == ["n main", "n dev"]
    by_key = {p.parent.name: json.loads(p.read_text())
              for p in results.glob("*/result.json")}
    assert by_key["git-cicd-result-n-1"]["head"] == main
    assert by_key["git-cicd-result-n-2"]["head"] == dev
    assert by_key["git-cicd-result-n-2"]["state"] == "passed"
    # the worktree is gone again
    assert "dev" not in tool_repo.git("worktree", "list")


TOOL = ".vendored/pkg/git-cicd/git-cicd"


def test_cron_worktree_failures_are_could_not_run(tool_repo, tmp_path,
                                                  monkeypatch):
    monkeypatch.setattr(git_cicd, "tool_path", lambda root: TOOL)
    tool_repo.config({"jobs": {"n": job(branches=["main", "dev"])}})
    main = tool_repo.commit("main")
    config = git_cicd.load_config(str(tool_repo.path))
    facts = {"trigger": "cron", "target": "dev", "source": "dev",
             "base": "0" * 40, "head": "0" * 40}
    result = git_cicd._run_in_worktree(str(tool_repo.path), "n", facts,
                                       False, str(tmp_path / "r.json"))
    assert result["state"] == "could not run"
    assert result["error"].startswith(f"cannot check out {'0' * 40}")
    # a commit without the tool
    tool_repo.git("checkout", "-q", "--orphan", "bare")
    tool_repo.git("rm", "-rq", "--cached", ".")
    tool_repo.write("only.txt", "x\n")
    tool_repo.git("add", "only.txt")
    tool_repo.git("commit", "-qm", "bare")
    bare = tool_repo.git("rev-parse", "HEAD")
    tool_repo.git("checkout", "-qf", "main")
    facts.update(base=bare, head=bare)
    result = git_cicd._run_in_worktree(str(tool_repo.path), "n", facts,
                                       True, str(tmp_path / "r.json"))
    assert result["state"] == "could not run"
    assert "is not on dev at" in result["error"]
    assert config["jobs"]["n"]


def test_cron_worktree_without_a_result(tool_repo, tmp_path, monkeypatch):
    """A run-job in the worktree that writes no result is could not run."""
    tool_repo.config({"jobs": {"n": job(branches=["main"])}})
    sha = tool_repo.commit("main")
    facts = {"trigger": "cron", "target": "main", "source": "main",
             "base": sha, "head": sha}
    monkeypatch.setattr(git_cicd, "tool_path", lambda root: TOOL)
    real = git_cicd.subprocess.run
    monkeypatch.setattr(git_cicd.subprocess, "run", lambda argv, **k: (
        real(argv, **k) if argv[0] == "git" else None))
    result = git_cicd._run_in_worktree(str(tool_repo.path), "n", facts,
                                       False, str(tmp_path / "none.json"))
    assert result["error"] == "run-job wrote no result"


def test_a_job_of_its_own_name_must_not_hold_an_expression(tool_repo):
    tool_repo.config({"jobs": {"d": job(name="D ${{ x }}", manual=False,
                                        secrets=["CICD_WRITE_TOKEN"])}})
    result = tool_repo.run("validate")
    assert result.returncode == 2
    assert ("job d: the name contains ${{, which GitHub would evaluate in "
            "the row name of the job's own runner job (it declares secrets "
            "or permissions); remove ${{") in result.stderr
    # a job that holds nothing is never written: its name may hold it
    tool_repo.config({"jobs": {"d": job(name="D ${{ x }}", manual=False)}})
    tool_repo.git("add", "-A")
    assert tool_repo.run("validate").returncode == 0


def test_run_jobs_puts_each_job_in_its_log_group(tool_repo, tmp_path):
    tool_repo.config({"jobs": {"a": job(name="Aa"), "b": job()}})
    _, decision = decide_outputs(tool_repo, "open", tmp_path)
    decisions = tmp_path / "decisions.json"
    decisions.write_text(json.dumps(decision))
    result = run_jobs(tool_repo, decisions, tmp_path / "r", "--log-groups",
                      env={"LOG": str(tmp_path / "log")})
    lines = result.stdout.splitlines()
    assert lines[0] == "::group::Aa / repo:a"
    assert [l for l in lines if l.startswith("::")] == [
        "::group::Aa / repo:a", "::endgroup::",
        "::group::B / repo:b", "::endgroup::"]
    # each group closes on the job's result line (result and time), which
    # is printed once more after the group so a collapsed group shows it
    end = lines.index("::endgroup::")
    assert lines[end - 1] == lines[end + 1]
    assert lines[end + 1].startswith("==> git-cicd: job a: passed in ")
    assert lines[end + 1].endswith("s")
