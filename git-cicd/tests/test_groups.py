"""Jobs that declare the same secrets and permissions share one runner job;
nothing that holds less ever shares with something that holds more."""

import json
import os
import re
import subprocess

import pytest

from tests.conftest import git_cicd, github_actions
from tests.test_permissions import job_block, permissions_of
from tests.test_workflow import TOOL

PATHS = {"open": ".github/workflows/git-cicd-open.yml",
         "merge": ".github/workflows/git-cicd-merge.yml",
         "cron": ".github/workflows/git-cicd-cron.yml"}
# The triggers of one workflow for all jobs, where jobs are grouped; on
# manual every job has a workflow of its own (test below).
TRIGGERS = tuple(PATHS)
CRON_EXPR = "0 3 * * *"


@pytest.fixture
def tool_repo(repo):
    repo.script("ci/a.sh")
    repo.install_tool()
    return repo


def job(**fields):
    """A job on every trigger (open, merge, cron and manual runs)."""
    base = {"on": ["open", "merge", "cron"], "cron": CRON_EXPR,
            "branches": ["main"], "steps": ["ci/a.sh"]}
    base.update(fields)
    if "cron" not in base["on"]:
        del base["cron"]
    return base


def generated(repo, jobs, **top):
    repo.config({"jobs": jobs, **top})
    result = repo.run("generate")
    assert result.returncode == 0, result.stderr
    return {t: (repo.path / p).read_text() for t, p in PATHS.items()
            if (repo.path / p).exists()}


def runner_jobs(text):
    """{runner job id: block} for every runner job of a job that declares
    something, in file order."""
    ids = re.findall(r"(?m)^  (run-[A-Za-z0-9_-]+):\n", text)
    return {i: job_block(text, i) for i in ids}


def jobs_run(block):
    """The config jobs a runner job runs, in order."""
    return re.findall(r"run-job (\S+) --trigger=", block)


def secret_lines(block):
    """The secret env lines of a runner job, per config job it runs."""
    out = {}
    for name, step in re.findall(
            r"(?ms)^      - name: Run (\S+) \(its own log group\)\n(.*?)(?=^      - |\Z)",
            block):
        out[name] = re.findall(
            r"(?m)^          ([A-Z_]+): \$\{\{ secrets\.\1 \}\}$", step)
    return out


def shape(text):
    """{runner job id: (jobs, permissions, secrets per job)}."""
    return {i: (jobs_run(b), permissions_of(b), secret_lines(b))
            for i, b in runner_jobs(text).items()}


DEFAULTS = {"open": {"contents": "read"},
            "merge": {"contents": "write", "pull-requests": "write"},
            "cron": {"contents": "write", "pull-requests": "write"},
            "manual": {"contents": "write", "pull-requests": "write"}}


def perms(trigger, **extra):
    return dict(DEFAULTS[trigger], **extra)


# ── rendering ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("trigger", TRIGGERS)
def test_two_jobs_declaring_the_same_secret_share_one_runner_job(
        tool_repo, trigger):
    text = generated(tool_repo, {
        "vc": job(name="Check Version", secrets=["CICD_WRITE_TOKEN"]),
        "ri": job(name="Check Install", secrets=["CICD_WRITE_TOKEN"]),
        "plain": job()})[trigger]
    assert shape(text) == {"run-vc-ri": (
        ["vc", "ri"], perms(trigger),
        {"vc": ["CICD_WRITE_TOKEN"], "ri": ["CICD_WRITE_TOKEN"]})}
    block = runner_jobs(text)["run-vc-ri"]
    assert ('    name: "Check Version + Check Install / repo:vc+ri"\n'
            in block)
    assert ("    if: contains(needs.decide.outputs.own, '\"vc\"') || "
            "contains(needs.decide.outputs.own, '\"ri\"')\n") in block
    assert "    needs: [decide, run-vc-ri]\n" in text
    # each job has its own result file and artifact
    for name in ("vc", "ri"):
        assert f'--result="$RUNNER_TEMP/git-cicd/result-{name}.json"' in block
        assert f"git-cicd/result-{name}.json\n" in block
        assert f"name: git-cicd-result-{name}" in block
    if trigger == "open":
        assert "group: git-cicd-open-${{ github.event.pull_request.number }}" \
               "-vc-ri\n" in block
    if trigger == "cron":
        assert ("branch: ${{ fromJSON(needs.decide.outputs.group_branches)"
                "['run-vc-ri'] }}\n") in block
        assert ("if: ${{ !cancelled() && contains(fromJSON(needs.decide."
                "outputs.own_branches)['ri'], matrix.branch) }}\n") in block
    else:
        assert ("if: ${{ !cancelled() && contains(needs.decide.outputs.own, "
                "'\"ri\"') }}\n") in block


@pytest.mark.parametrize("trigger", TRIGGERS)
def test_the_same_secret_with_different_permissions_stays_apart(
        tool_repo, trigger):
    text = generated(tool_repo, {
        "a": job(secrets=["CICD_WRITE_TOKEN"]),
        "b": job(secrets=["CICD_WRITE_TOKEN"],
                 permissions={"issues": "read"})})[trigger]
    assert shape(text) == {
        "run-a": (["a"], perms(trigger), {"a": ["CICD_WRITE_TOKEN"]}),
        "run-b": (["b"], perms(trigger, issues="read"),
                  {"b": ["CICD_WRITE_TOKEN"]})}
    # a group of one is written exactly as a job of its own always was
    block = runner_jobs(text)["run-a"]
    assert '    name: "A / repo:a"\n' in block
    assert "      - name: Run a (its own log group)\n        env:\n" in block
    assert "      - name: Upload its result\n        if: always()\n" in block
    assert "result-a.json" not in block


@pytest.mark.parametrize("trigger", TRIGGERS)
def test_the_same_permissions_with_different_secrets_stay_apart(
        tool_repo, trigger):
    text = generated(tool_repo, {
        "a": job(secrets=["CICD_WRITE_TOKEN"],
                 permissions={"issues": "read"}),
        "b": job(secrets=["CICD_READ_TOKEN"],
                 permissions={"issues": "read"}),
        "c": job(secrets=["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"],
                 permissions={"issues": "read"})})[trigger]
    assert shape(text) == {
        "run-a": (["a"], perms(trigger, issues="read"),
                  {"a": ["CICD_WRITE_TOKEN"]}),
        "run-b": (["b"], perms(trigger, issues="read"),
                  {"b": ["CICD_READ_TOKEN"]}),
        "run-c": (["c"], perms(trigger, issues="read"),
                  {"c": ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"]})}


@pytest.mark.parametrize("trigger", TRIGGERS)
def test_jobs_holding_nothing_stay_in_the_first_runner_job(tool_repo,
                                                           trigger):
    text = generated(tool_repo, {
        "x": job(), "s": job(secrets=["CICD_READ_TOKEN"]), "y": job()})[trigger]
    assert shape(text) == {"run-s": (["s"], perms(trigger),
                                     {"s": ["CICD_READ_TOKEN"]})}
    # x and y run in decide (run-jobs), which no runner job of a group is
    assert "run-jobs" in job_block(text, "decide")


@pytest.mark.parametrize("trigger", TRIGGERS)
def test_three_jobs_in_two_groups(tool_repo, trigger):
    text = generated(tool_repo, {
        "a": job(secrets=["CICD_WRITE_TOKEN"]),
        "b": job(secrets=["CICD_READ_TOKEN"]),
        "c": job(secrets=["CICD_WRITE_TOKEN"])})[trigger]
    assert shape(text) == {
        "run-a-c": (["a", "c"], perms(trigger),
                    {"a": ["CICD_WRITE_TOKEN"], "c": ["CICD_WRITE_TOKEN"]}),
        "run-b": (["b"], perms(trigger), {"b": ["CICD_READ_TOKEN"]})}
    assert list(runner_jobs(text)) == ["run-a-c", "run-b"]
    assert "    needs: [decide, run-a-c, run-b]\n" in text


@pytest.mark.parametrize("trigger", TRIGGERS)
def test_an_included_job_is_grouped_by_what_it_declares(tool_repo, trigger):
    tool_repo.write("shared/jobs.json", json.dumps({"jobs": {
        "inc": job(secrets=["CICD_WRITE_TOKEN"], permissions={
            "issues": "read"}),
        "low": job(secrets=["CICD_WRITE_TOKEN"])}}))
    text = generated(tool_repo, {
        "own": job(secrets=["CICD_WRITE_TOKEN"],
                   permissions={"issues": "read"})},
        include=[{"path": "shared/jobs.json", "jobs": {
            "inc": {"secrets": ["CICD_WRITE_TOKEN"],
                    "permissions": {"issues": "read"}},
            "low": {"secrets": ["CICD_WRITE_TOKEN"]}}}])[trigger]
    assert shape(text) == {
        "run-own-inc": (["own", "inc"], perms(trigger, issues="read"),
                        {"own": ["CICD_WRITE_TOKEN"],
                         "inc": ["CICD_WRITE_TOKEN"]}),
        "run-low": (["low"], perms(trigger), {"low": ["CICD_WRITE_TOKEN"]})}


def test_each_manual_workflow_runs_its_one_job_alone(tool_repo):
    """On manual each job has a workflow of its own, so jobs that declare
    the same secrets are never grouped: each is `run-<job>` alone in its own
    file, with its own secrets; a job that holds nothing is decide alone."""
    generated(tool_repo, {
        "vc": job(name="Check Version", secrets=["CICD_WRITE_TOKEN"]),
        "ri": job(name="Check Install", secrets=["CICD_WRITE_TOKEN"]),
        "plain": job()})
    texts = {n: (tool_repo.path /
                 f".github/workflows/git-cicd-manual-{n}.yml").read_text()
             for n in ("vc", "ri", "plain")}
    assert shape(texts["vc"]) == {"run-vc": (
        ["vc"], perms("manual"), {"vc": ["CICD_WRITE_TOKEN"]})}
    assert shape(texts["ri"]) == {"run-ri": (
        ["ri"], perms("manual"), {"ri": ["CICD_WRITE_TOKEN"]})}
    assert '    name: "Check Install / repo:ri"\n' in texts["ri"]
    assert shape(texts["plain"]) == {}
    config = git_cicd.load_config(str(tool_repo.path))
    assert github_actions.runner_groups(config, "manual") == [
        ("run-vc", ["vc"]), ("run-ri", ["ri"])]
    assert git_cicd._runner_of(config, "r", "manual", "ri") == "own"


def test_a_permission_the_trigger_already_grants_groups_with_none(tool_repo):
    """Effective permissions decide: on merge `contents: write` is the
    default, so declaring it holds the same as declaring nothing more."""
    text = generated(tool_repo, {
        "a": job(on=["merge"], secrets=["CICD_WRITE_TOKEN"]),
        "b": job(on=["merge"], secrets=["CICD_WRITE_TOKEN"],
                 permissions={"pull-requests": "read"})})["merge"]
    assert list(runner_jobs(text)) == ["run-a-b"]


def test_runner_groups_and_rows(tool_repo):
    tool_repo.config({"jobs": {
        "a": job(name="Alpha",
                 secrets=["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]),
        "b": job(secrets=["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"]),
        "c": job()}})
    config = git_cicd.load_config(str(tool_repo.path))
    # the secrets are a set: their order does not split a group
    assert github_actions.runner_groups(config, "merge") == [("run-a-b",
                                                              ["a", "b"])]
    assert git_cicd.group_of(config, "merge", "b") == ["a", "b"]
    assert git_cicd.group_of(config, "merge", "c") is None
    assert git_cicd.group_row(config, "r", ["a", "b"]) == "Alpha + B / r:a+b"
    assert git_cicd.group_row(config, "r", ["a"]) == "Alpha / r:a"


# ── validate and verify ─────────────────────────────────────────────────────

def test_two_runner_jobs_with_one_id_are_refused(tool_repo):
    tool_repo.config({"jobs": {
        "a-b": job(on=["merge"], secrets=["CICD_WRITE_TOKEN"]),
        "a": job(on=["merge"], secrets=["CICD_READ_TOKEN"]),
        "b": job(on=["merge"], secrets=["CICD_READ_TOKEN"])}})
    result = tool_repo.run("validate")
    assert result.returncode == 2
    assert ("jobs a-b, a, b: their runner jobs on merge would both have the "
            "id run-a-b; rename one of the jobs") in result.stderr


def test_verify_reports_a_change_in_grouping(tool_repo):
    generated(tool_repo, {"a": job(secrets=["CICD_WRITE_TOKEN"]),
                          "b": job(secrets=["CICD_READ_TOKEN"])})
    assert tool_repo.run("verify").returncode == 0
    tool_repo.config({"jobs": {"a": job(secrets=["CICD_WRITE_TOKEN"]),
                               "b": job(secrets=["CICD_WRITE_TOKEN"])}})
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert f"run: {TOOL} generate" in result.stdout
    assert tool_repo.run("generate").returncode == 0
    assert tool_repo.run("verify").returncode == 0
    assert "run-a-b:" in (tool_repo.path / PATHS["open"]).read_text()


def test_generate_is_byte_for_byte_what_verify_expects(tool_repo):
    jobs = {"a": job(secrets=["CICD_WRITE_TOKEN"]),
            "b": job(secrets=["CICD_WRITE_TOKEN"])}
    first = generated(tool_repo, jobs)
    assert generated(tool_repo, jobs) == first
    assert tool_repo.run("verify").returncode == 0


# ── decide ──────────────────────────────────────────────────────────────────

def outputs(path):
    return dict(line.split("=", 1) for line in path.read_text().splitlines())


def test_cron_decide_gives_a_group_the_union_of_its_branches(tool_repo,
                                                            tmp_path):
    tool_repo.config({"jobs": {
        "a": job(secrets=["CICD_WRITE_TOKEN"], branches=["main"]),
        "b": job(secrets=["CICD_WRITE_TOKEN"], branches=["dev", "main"]),
        "solo": job(secrets=["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]),
        "idle": job(secrets=["CICD_READ_TOKEN"], cron="0 4 * * *"),
        "idle2": job(secrets=["CICD_READ_TOKEN"], cron="0 4 * * *")}})
    sha = tool_repo.commit("base")
    tool_repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
    tool_repo.git("update-ref", "refs/remotes/origin/dev", "HEAD")
    out = tmp_path / "out"
    result = tool_repo.run("decide", "--trigger=cron", f"--cron={CRON_EXPR}",
                           env={"GITHUB_OUTPUT": str(out)})
    assert result.returncode == 0, result.stderr
    values = outputs(out)
    assert json.loads(values["own"]) == ["a", "b", "solo"]
    assert json.loads(values["own_branches"]) == {
        "a": ["main"], "b": ["dev", "main"], "solo": ["main"]}
    # only groups of several with a needed job; the branches in decision
    # order, each once
    assert json.loads(values["group_branches"]) == {
        "run-a-b": ["main", "dev"]}
    assert json.loads(values["heads"]) == {"main": sha, "dev": sha}


# ── a group's run ───────────────────────────────────────────────────────────

def run_steps(block):
    """[(job, if, env names, run body)] of each job's `Run <job> (its own log group)` step."""
    steps = []
    for name, step in re.findall(
            r"(?ms)^      - name: Run (\S+) \(its own log group\)\n(.*?)(?=^      - |\Z)",
            block):
        cond = re.search(r"(?m)^        if: (.*)$", step).group(1)
        body = re.search(r"(?ms)^        run: \|\n(.*?)(?=^\s*$|\Z)",
                         step).group(1)
        steps.append((name, cond, "\n".join(
            line[10:] for line in body.splitlines())))
    return steps


def test_a_failed_job_in_a_group_does_not_stop_the_next(tool_repo,
                                                        tmp_path):
    """The group's steps, run as the runner would: every job's step runs
    unless the run was cancelled (`!cancelled()`), so a failed job before it
    does not skip it; the report names every job and the runner job it ran
    in."""
    tool_repo.script("ci/fail.sh", "echo broken\nexit 3\n")
    tool_repo.script("ci/ok.sh", "echo fine\n")
    jobs = {"first": job(on=["open"], name="First", steps=["ci/fail.sh"],
                         secrets=["CICD_WRITE_TOKEN"]),
            "second": job(on=["open"], name="Second", steps=["ci/ok.sh"],
                          secrets=["CICD_WRITE_TOKEN"]),
            "plain": job(on=["open"], name="Plain", steps=["ci/ok.sh"])}
    text = generated(tool_repo, jobs)["open"]
    block = runner_jobs(text)["run-first-second"]
    steps = run_steps(block)
    assert [s[0] for s in steps] == ["first", "second"]
    for name, cond, _ in steps:
        assert cond.startswith("${{ !cancelled() && ")
        assert "success()" not in cond
    base = tool_repo.commit("base")
    tool_repo.git("checkout", "-q", "-b", "feature")
    tool_repo.write("src/x", "x\n")
    head = tool_repo.commit("change")

    temp = tmp_path / "runner"
    shared = temp / "artifacts" / "git-cicd-shared"
    shared.mkdir(parents=True)
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITHUB_", "CICD_"))}
    env.update(TARGET="main", SOURCE="feature", BASE=base, HEAD_SHA=head,
               RUNNER_TEMP=str(temp), CICD_WRITE_TOKEN="w")
    decisions = subprocess.run(
        ["python3", TOOL, "decide", "--trigger=open", "--target=main",
         "--source=feature", f"--base={base}", f"--head={head}", "--json"],
        cwd=tool_repo.path, env=env, capture_output=True, text=True)
    assert decisions.returncode == 0, decisions.stderr
    (shared / "decisions.json").write_text(decisions.stdout)
    codes = {}
    for name, _, body in steps:
        done = subprocess.run(["bash", "-e", "-c", body], cwd=tool_repo.path,
                              env=env, capture_output=True, text=True)
        codes[name] = done.returncode
        # the upload step: the job's own result file, as its own artifact
        result = temp / "git-cicd" / f"result-{name}.json"
        assert result.is_file(), done.stdout + done.stderr
        art = temp / "artifacts" / f"git-cicd-result-{name}"
        art.mkdir()
        (art / "result.json").write_text(result.read_text())
    assert codes["first"] != 0 and codes["second"] == 0
    summary = tmp_path / "summary.md"
    report = tool_repo.run(
        "report", "--trigger=open",
        f"--decisions={shared / 'decisions.json'}",
        f"--results={temp / 'artifacts'}",
        env={"GITHUB_STEP_SUMMARY": str(summary)})
    assert report.returncode == 1
    assert "First / repo:first" in report.stdout
    assert "Second / repo:second" in report.stdout
    md = summary.read_text()
    group = "`First + Second / repo:first+second`"
    assert re.search(r"\| `First / repo:first` \| failed \| [^|]* \| "
                     + re.escape(group) + r" \|", md), md
    assert re.search(r"\| `Second / repo:second` \| passed \| [^|]* \| "
                     + re.escape(group) + r" \|", md), md
    # plain holds nothing: it ran in decide (no result here: could not run)
    assert "| `Plain / repo:plain` | could not run |" in md
    assert "| Checks / git-cicd:run |" in md


def test_the_report_names_each_jobs_runner_job(tool_repo):
    tool_repo.config({"jobs": {
        "a": job(name="A", secrets=["CICD_WRITE_TOKEN"]),
        "b": job(name="B", secrets=["CICD_WRITE_TOKEN"]),
        "s": job(name="S", secrets=["CICD_READ_TOKEN"]),
        "n": job(name="N")}})
    config = git_cicd.load_config(str(tool_repo.path))
    runner = {n: git_cicd._runner_of(config, "r", "merge", n)
              for n in config["jobs"]}
    assert runner == {"a": "A + B / r:a+b", "b": "A + B / r:a+b",
                      "s": "own", "n": "decide"}
    assert git_cicd._runner_of(config, "r", None, "a") is None


def run_group(tool_repo, tmp_path, steps, trigger, base, head, source,
              result_name):
    """Run each `Run <job>` step body of a runner job as the runner would
    (`bash -e -c`, the step's env, the secret set), upload each result file
    as its artifact, then write the report: (codes per job, report,
    summary)."""
    temp = tmp_path / "runner"
    shared = temp / "artifacts" / "git-cicd-shared"
    shared.mkdir(parents=True)
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITHUB_", "CICD_"))}
    env.update(TARGET="main", SOURCE=source, BASE=base, HEAD_SHA=head,
               BRANCH="main", RUNNER_TEMP=str(temp), CICD_WRITE_TOKEN="w",
               CICD_ACTOR_ROLE="admin")
    argv = ["python3", TOOL, "decide", f"--trigger={trigger}",
            "--target=main", f"--source={source}", f"--base={base}",
            f"--head={head}", "--json"]
    if trigger == "manual":
        argv.append(f"--job={steps[0][0]}")
    decisions = subprocess.run(argv, cwd=tool_repo.path, env=env,
                               capture_output=True, text=True)
    assert decisions.returncode == 0, decisions.stderr
    (shared / "decisions.json").write_text(decisions.stdout)
    codes = {}
    for name, body in steps:
        done = subprocess.run(["bash", "-e", "-c", body], cwd=tool_repo.path,
                              env=env, capture_output=True, text=True)
        codes[name] = done.returncode
        result = temp / "git-cicd" / result_name(name)
        assert result.is_file(), done.stdout + done.stderr
        art = temp / "artifacts" / f"git-cicd-result-{name}"
        art.mkdir()
        (art / "result.json").write_text(result.read_text())
    summary = tmp_path / "summary.md"
    report = tool_repo.run(
        "report", f"--trigger={trigger}",
        f"--decisions={shared / 'decisions.json'}",
        f"--results={temp / 'artifacts'}",
        env={"GITHUB_STEP_SUMMARY": str(summary)})
    return codes, report, summary.read_text()


def test_a_failed_non_blocking_job_leaves_its_group_green(tool_repo,
                                                          tmp_path):
    """A group of a failing non-blocking job and a passing blocking one:
    every runner step exits 0 (the runner job stays green), the later job
    still runs, the verdict is PASSED and the report names the failure as
    failed (non-blocking), ran in the group."""
    tool_repo.script("ci/fail.sh", "echo broken\nexit 3\n")
    tool_repo.script("ci/ok.sh", "echo fine\n")
    jobs = {"latest": job(on=["open"], name="Latest", steps=["ci/fail.sh"],
                          secrets=["CICD_WRITE_TOKEN"], blocking=False),
            "test": job(on=["open"], name="Test", steps=["ci/ok.sh"],
                        secrets=["CICD_WRITE_TOKEN"])}
    text = generated(tool_repo, jobs)["open"]
    steps = run_steps(runner_jobs(text)["run-latest-test"])
    assert [s[0] for s in steps] == ["latest", "test"]
    base = tool_repo.commit("base")
    tool_repo.git("checkout", "-q", "-b", "feature")
    tool_repo.write("src/x", "x\n")
    head = tool_repo.commit("change")
    codes, report, md = run_group(
        tool_repo, tmp_path, [(n, b) for n, _, b in steps], "open",
        base, head, "feature", lambda n: f"result-{n}.json")
    assert codes == {"latest": 0, "test": 0}
    assert report.returncode == 0, report.stdout + report.stderr
    assert "PASSED" in report.stdout
    group = "`Latest + Test / repo:latest+test`"
    assert re.search(r"\| `Latest / repo:latest` \| failed \(non-blocking\) "
                     r"\| [^|]* \| " + re.escape(group) + r" \|", md), md
    assert re.search(r"\| `Test / repo:test` \| passed \| [^|]* \| "
                     + re.escape(group) + r" \|", md), md


def test_a_failed_non_blocking_manual_job_shows_in_its_summary(tool_repo,
                                                               tmp_path):
    """Manual exits 0 too: the failure still shows where a person looks,
    the report's summary row `failed (non-blocking)`."""
    tool_repo.script("ci/fail.sh", "echo broken\nexit 3\n")
    generated(tool_repo, {"latest": job(
        name="Latest", steps=["ci/fail.sh"], secrets=["CICD_WRITE_TOKEN"],
        blocking=False)})
    text = (tool_repo.path /
            ".github/workflows/git-cicd-manual-latest.yml").read_text()
    block = runner_jobs(text)["run-latest"]
    body = re.search(
        r"(?ms)^      - name: Run latest \(its own log group\)\n.*?"
        r"^        run: \|\n(.*?)(?=^\s*$|\Z)", block).group(1)
    body = "\n".join(line[10:] for line in body.splitlines())
    sha = tool_repo.commit("base")
    codes, report, md = run_group(
        tool_repo, tmp_path, [("latest", body)], "manual", sha, sha,
        "main", lambda n: "result.json")
    assert codes == {"latest": 0}
    assert report.returncode == 0, report.stdout + report.stderr
    assert "PASSED" in report.stdout
    assert re.search(r"\| `Latest / repo:latest` \| failed \(non-blocking\) "
                     r"\|", md), md
