"""The setting `runner_jobs`: `single` (the default: the jobs that hold
nothing run in the runner job that decides) or `per-job` (a runner job for
each job).

`single` must generate, byte for byte, what git-cicd RECORDED generates for
the same config. That output is recorded in tests/fixtures/, with the configs
it came from and the files they include, so the test needs neither tags nor
network. When a later release changes a template on purpose, record it again
from that release's tag: set RECORDED to its version, remove the old fixture
and run, from the package directory of a checkout with the tag,

    WORKFLOWS_RECORD=1 python3 -m pytest tests/test_runner_jobs.py -k recorded

The workflows' behaviour on the host is not proved here: these tests read the
generated files and run the tool as their steps do.
"""

import io
import itertools
import json
import os
import subprocess
import tarfile
from pathlib import Path

import pytest
import yaml

from tests.conftest import REPO_ROOT, git_cicd

RECORDED = "0.13.2"
FIXTURE = Path(__file__).parent / "fixtures" / f"workflows-{RECORDED}.json"
CONFIG = ".vendored/configs/git-cicd.json"
INSTALLED = ".vendored/pkg/git-cicd"
FOLDER = ".github/workflows"
CRON = "0 3 * * *"


def job(**fields):
    base = {"on": ["open", "merge"], "branches": ["main"],
            "steps": ["ci/a.sh"]}
    base.update(fields)
    return base


# plain, secret, extra-permission, cron and manual jobs; two of them in one
# group
MIXED = {"jobs": {
    "plain": job(setup="ci/setup.sh"),
    "secret": job(name="With a Secret", secrets=["CICD_WRITE_TOKEN"]),
    "same": job(secrets=["CICD_WRITE_TOKEN"], manual=False),
    "allowed": job(permissions={"packages": "read"}),
    "nightly": job(on=["cron"], cron=CRON, branches=["main", "next"]),
    "nightly-read": job(on=["cron"], cron=CRON, secrets=["CICD_READ_TOKEN"]),
    "by-hand": job(on=[], inputs={"level": {"choices": ["a", "b"],
                                            "default": "a"}}),
}}


# ── single: what 0.13.2 generates ───────────────────────────────────────────

def tag_file(path):
    return subprocess.run(["git", "show", f"git-cicd/v{RECORDED}:{path}"],
                          cwd=REPO_ROOT, capture_output=True, text=True,
                          check=True).stdout


def named_scripts(config, included):
    """Every setup and step file a config and its included files name."""
    jobs = list(config["jobs"].values())
    for text in included.values():
        jobs += json.loads(text)["jobs"].values()
    steps = [s for j in jobs for s in j["steps"]]
    steps += config.get("docs", {}).get("steps", [])
    files = {s if isinstance(s, str) else s[0] for s in steps}
    return sorted(files | {j["setup"] for j in jobs if j.get("setup")})


def workflows(repo):
    folder = repo.path / FOLDER
    return {p.name: p.read_text() for p in sorted(folder.glob("*.yml"))}


def lay_out(repo, case, config):
    """The case's files: the scripts and included files its config names."""
    for rel in named_scripts(case["config"], case["included"]):
        if rel != f"{INSTALLED}/git-cicd":
            repo.script(rel)
    for rel, text in case["included"].items():
        repo.write(rel, text)
    (repo.path / FOLDER).mkdir(parents=True, exist_ok=True)
    repo.config(config)


def record(repo):
    """Write the fixture with the tool of the tag RECORDED."""
    own = json.loads(tag_file(CONFIG))
    cases = {
        "this-repository": {"config": own, "included": {
            line["path"]: tag_file(line["path"]) for line in own["include"]}},
        "template": {"config": json.loads(
            tag_file("git-cicd/templates/config.json")), "included": {}},
        "mixed": {"config": MIXED, "included": {}}}
    archive = subprocess.run(
        ["git", "archive", f"git-cicd/v{RECORDED}:git-cicd", "git-cicd",
         "templates/workflows"], cwd=REPO_ROOT, capture_output=True,
        check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(repo.path / INSTALLED, filter="data")
    repo.tool = repo.path / INSTALLED / "git-cicd"
    for case in cases.values():
        lay_out(repo, case, case["config"])
        result = repo.run("generate")
        assert result.returncode == 0, result.stderr
        case["workflows"] = workflows(repo)
    FIXTURE.write_text(json.dumps(cases, indent=1) + "\n")


@pytest.mark.parametrize("setting", [{}, {"runner_jobs": "single"}],
                         ids=["absent", "single"])
@pytest.mark.parametrize("name", ["this-repository", "template", "mixed"])
def test_single_generates_the_recorded_bytes(repo, name, setting):
    if os.environ.get("WORKFLOWS_RECORD") and not FIXTURE.exists():
        record(repo)
    case = json.loads(FIXTURE.read_text())[name]
    repo.install_tool()
    lay_out(repo, case, dict(case["config"], **setting))
    result = repo.run("generate")
    assert result.returncode == 0, result.stderr
    made = workflows(repo)
    assert list(made) == list(case["workflows"])
    for file, text in case["workflows"].items():
        assert made[file] == text, file


def test_the_recorded_cases_cover_every_workflow():
    cases = json.loads(FIXTURE.read_text())
    assert cases["mixed"]["config"] == MIXED
    assert cases["template"]["workflows"] == {}   # it declares no job
    assert {"git-cicd-open.yml", "git-cicd-merge.yml", "git-cicd-cron.yml",
            "git-cicd-manual-by-hand.yml", "git-cicd-manual-plain.yml",
            "git-cicd-manual-secret.yml"} <= set(cases["mixed"]["workflows"])
    assert "  run-secret-same:\n" in \
        cases["mixed"]["workflows"]["git-cicd-open.yml"]


# ── the field ───────────────────────────────────────────────────────────────

@pytest.fixture
def scratch(repo):
    repo.script("ci/a.sh")
    repo.script("ci/setup.sh")
    repo.install_tool()
    return repo


def per_job(jobs=None, **top):
    return {"jobs": jobs or MIXED["jobs"], "runner_jobs": "per-job", **top}


def test_the_setting_is_validated(scratch):
    for value in ("single", "per-job"):
        scratch.config(dict(MIXED, runner_jobs=value))
        assert scratch.run("validate").returncode == 0
        assert git_cicd.load_config(
            str(scratch.path))["runner_jobs"] == value
    scratch.config(MIXED)
    assert git_cicd.load_config(str(scratch.path))["runner_jobs"] == "single"


@pytest.mark.parametrize("value", ["per_job", "", None, 2, True, ["single"]])
def test_another_value_is_refused(scratch, value):
    scratch.config(dict(MIXED, runner_jobs=value))
    result = scratch.run("validate")
    assert result.returncode == 2
    assert result.stderr.startswith("config: runner_jobs must be single (")
    assert " or per-job (" in result.stderr


def test_the_schema_describes_the_setting():
    schema = json.loads((Path(git_cicd.__file__).parent / "templates" /
                         "config.schema").read_text())["fields"]
    field = schema["runner_jobs"]
    assert field["enum"] == list(git_cicd.RUNNER_JOBS)
    assert field["default"] == git_cicd.DEFAULT_RUNNER_JOBS
    assert field["required"] is False


def test_an_expression_in_any_name_is_refused_in_per_job(scratch):
    """Every job's row is written into a workflow, a plain job's too."""
    jobs = {"plain": job(name="A ${{ x }}", manual=False)}
    scratch.config({"jobs": jobs})
    assert scratch.run("validate").returncode == 0
    scratch.config(per_job(jobs))
    result = scratch.run("validate")
    assert result.returncode == 2
    assert result.stderr == (
        "job plain: the name contains ${{, which GitHub would evaluate in "
        "the row name of the job's own runner job (runner_jobs is per-job); "
        "remove ${{\n")


def test_ids_that_clash_only_as_groups_are_accepted_in_per_job(scratch):
    """Two groups of `single` can get one id; a runner job per job cannot."""
    token, read = {"secrets": ["CICD_WRITE_TOKEN"]}, {
        "secrets": ["CICD_READ_TOKEN"]}
    jobs = {"a": job(**token), "b": job(**token), "a-b": job(**read)}
    scratch.config({"jobs": jobs})
    assert "would both have the id run-a-b" in scratch.run("validate").stderr
    scratch.config(per_job(jobs))
    assert scratch.run("validate").returncode == 0


# ── the generated workflows ─────────────────────────────────────────────────

ON_CHANGE = ["plain", "secret", "same", "allowed"]
JOBS_OF = {"open": ON_CHANGE, "merge": ON_CHANGE,
           "cron": ["nightly", "nightly-read"],
           "manual-plain": ["plain"], "manual-secret": ["secret"],
           "manual-allowed": ["allowed"], "manual-nightly": ["nightly"],
           "manual-nightly-read": ["nightly-read"],
           "manual-by-hand": ["by-hand"]}
ROWS = {"plain": "Plain", "secret": "With a Secret", "same": "Same",
        "allowed": "Allowed", "nightly": "Nightly",
        "nightly-read": "Nightly Read", "by-hand": "By Hand"}


def generated(repo, config):
    """{workflow: parsed YAML} and {workflow: text}, by trigger (manual ones
    manual-<job>)."""
    repo.config(config)
    result = repo.run("generate")
    assert result.returncode == 0, result.stderr
    texts = {name[len("git-cicd-"):-len(".yml")]: text
             for name, text in workflows(repo).items()}
    return {t: yaml.safe_load(text) for t, text in texts.items()}, texts


def runner_jobs(workflow):
    """{config job: runner job} of a workflow's `run-<job>` runner jobs."""
    return {rid[len("run-"):]: body for rid, body in workflow["jobs"].items()
            if rid.startswith("run-")}


def condition(name):
    return f"contains(needs.decide.outputs.own, '\"{name}\"')"


def test_each_job_has_its_own_runner_job(scratch):
    parsed, _ = generated(scratch, per_job())
    assert set(parsed) == set(JOBS_OF)
    for workflow, names in JOBS_OF.items():
        trigger = workflow.split("-")[0]
        jobs = parsed[workflow]["jobs"]
        assert list(jobs) == ["decide", *[f"run-{n}" for n in names],
                              "verdict"]
        assert jobs["verdict"]["needs"] == [
            "decide", *[f"run-{n}" for n in names]]
        for name, body in runner_jobs(parsed[workflow]).items():
            declared = MIXED["jobs"][name]
            assert body["name"] == f"{ROWS[name]} / repo:{name}"
            assert body["permissions"] == {
                **git_cicd.TRIGGER_PERMISSIONS[trigger],
                **declared.get("permissions", {})}
            assert [s["name"] for s in body["steps"]] == [
                "Check out the commit", f"Run {name} (its own log group)",
                "Upload its result"]
            run = body["steps"][1]
            assert {v for v in run["env"].values() if "secrets." in v} == {
                "${{ secrets.%s }}" % s for s in declared.get("secrets", [])}
            assert f" run-job {name} --trigger={trigger} " in run["run"]
            assert body["steps"][2]["with"]["name"].startswith(
                f"git-cicd-result-{name}")


def test_each_runner_job_waits_only_for_the_decision(scratch):
    parsed, texts = generated(scratch, per_job())
    for workflow, content in parsed.items():
        for name, body in runner_jobs(content).items():
            assert body["needs"] == "decide"
            assert body["if"] == condition(name)
        # deciding runs no job of the config
        assert "run-jobs" not in texts[workflow]
        assert not any("config's jobs" in step["name"]
                       for step in content["jobs"]["decide"]["steps"])
    pull = "git-cicd-open-${{ github.event.pull_request.number }}"
    assert {n: b["concurrency"] for n, b in
            runner_jobs(parsed["open"]).items()} == {
        n: {"group": f"{pull}-{n}", "cancel-in-progress": True}
        for n in ON_CHANGE}


# ── max_parallel: lanes ─────────────────────────────────────────────────────

FIVE = {"a": job(), "b": job(secrets=["CICD_WRITE_TOKEN"]), "c": job(),
        "elsewhere": job(on=[]), "d": job(permissions={"issues": "read"}),
        "e": job()}
LANES = {1: ["abcde"], 2: ["ace", "bd"], 3: ["ad", "be", "c"],
         5: list("abcde"), 9: list("abcde")}


def needs_of(body):
    needs = body["needs"]
    return [needs] if isinstance(needs, str) else needs


@pytest.mark.parametrize("trigger", ["open", "merge"])
@pytest.mark.parametrize("bound", LANES)
def test_lanes_bound_how_many_run_at_once(scratch, bound, trigger):
    parsed, _ = generated(scratch, per_job(FIVE, max_parallel=bound))
    jobs = runner_jobs(parsed[trigger])
    assert list(jobs) == list("abcde")
    for lane in LANES[bound]:
        for i, name in enumerate(lane):
            assert needs_of(jobs[name]) == [
                "decide", *[f"run-{n}" for n in lane[:i]]]
    # two jobs can run at once when neither needs the other: every set of
    # jobs that can has at most `bound`
    needs = {n: {x[len("run-"):] for x in needs_of(b)} for n, b in
             jobs.items()}
    together = [group for size in range(1, 6)
                for group in itertools.combinations(jobs, size)
                if not any(a in needs[b] for a in group for b in group)]
    assert max(map(len, together)) == min(bound, 5)
    assert parsed[trigger]["jobs"]["verdict"]["needs"] == [
        "decide", *[f"run-{n}" for n in "abcde"]]


def runs(body, own, results, run_cancelled=False):
    """What a runner job's `if` says, given decide's `own` output and the
    results of the jobs it needs. Without a status function the host adds
    success(): every needed job succeeded."""
    text = body["if"]
    needed = [results[n] for n in needs_of(body)]
    if not text.startswith("${{"):
        text = f"success() && {text}"
    terms = {
        "success()": not run_cancelled and set(needed) == {"success"},
        "!cancelled()": not run_cancelled,
        "needs.decide.result == 'success'": results["decide"] == "success",
        "!contains(needs.*.result, 'cancelled')": "cancelled" not in needed,
        **{condition(n): f'"{n}"' in own for n in FIVE}}
    return all(terms[t] for t in
               text.removeprefix("${{ ").removesuffix(" }}").split(" && "))


@pytest.mark.parametrize("trigger", ["open", "merge"])
def test_when_a_job_of_a_lane_runs(scratch, trigger):
    parsed, _ = generated(scratch, per_job(FIVE, max_parallel=2))
    jobs = runner_jobs(parsed[trigger])
    own = json.dumps(["a", "c", "e"])
    good = {"decide": "success", "run-a": "success", "run-c": "success"}
    assert "!cancelled()" in jobs["e"]["if"]
    assert runs(jobs["e"], own, good)
    for result in ("failure", "skipped"):
        for earlier in ("run-a", "run-c"):
            assert runs(jobs["e"], own, {**good, earlier: result})
    assert not runs(jobs["e"], json.dumps(["a", "c"]), good)
    assert not runs(jobs["e"], own, good, run_cancelled=True)
    for decided in ("failure", "skipped", "cancelled"):
        assert not runs(jobs["e"], own, {**good, "decide": decided})
        assert not runs(jobs["a"], own, {"decide": decided})
    # a cancelled job behind a skipped one still stops the lane
    assert not runs(jobs["e"], own, {**good, "run-a": "cancelled",
                                     "run-c": "skipped"})
    # the first job of a lane waits for decide alone
    assert jobs["a"]["if"] == condition("a")
    assert runs(jobs["a"], own, good)


def test_a_lane_has_one_concurrency_group_on_open(scratch):
    parsed, _ = generated(scratch, per_job(FIVE, max_parallel=2))
    pull = "git-cicd-open-${{ github.event.pull_request.number }}"
    assert {n: b["concurrency"] for n, b in
            runner_jobs(parsed["open"]).items()} == {
        n: {"group": f"{pull}-lane-{lane}", "cancel-in-progress": True}
        for n, lane in zip("abcde", [1, 2, 1, 2, 1])}
    assert not any("concurrency" in b for b in
                   runner_jobs(parsed["merge"]).values())


def test_unset_max_parallel_bounds_cron_only(scratch, tmp_path):
    """Every job waits for decide alone on open and merge
    (test_each_runner_job_waits_only_for_the_decision); on cron the matrix's
    bound is decide's output, 3 without the field, and lanes never apply."""
    config = git_cicd.validate_config(per_job(), str(scratch.path))
    assert config["max_parallel_set"] is False
    for trigger in git_cicd.ALL_TRIGGERS:
        assert git_cicd.job_lanes(config, trigger) == {}
    for top, bound in (({}, 3), ({"max_parallel": 1}, 1)):
        parsed, _ = generated(scratch, per_job(**top))
        for body in runner_jobs(parsed["cron"]).values():
            assert body["needs"] == "decide"
            assert body["strategy"]["max-parallel"] == \
                "${{ fromJSON(needs.decide.outputs.max_parallel) }}"
        assert runner_jobs(parsed["manual-plain"])["plain"]["needs"] == \
            "decide"
        head = scratch.commit("cron")
        scratch.git("update-ref", "refs/remotes/origin/main", head)
        out = tmp_path / f"output-{bound}"
        assert scratch.run("decide", "--trigger=cron", f"--cron={CRON}",
                           env={"GITHUB_OUTPUT": str(out)}).returncode == 0
        assert f"max_parallel={bound}\n" in out.read_text()


def test_single_ignores_max_parallel_on_open_and_merge(scratch):
    _, without = generated(scratch, MIXED)
    for config in (dict(MIXED, max_parallel=1),
                   dict(MIXED, max_parallel=2, runner_jobs="single")):
        _, texts = generated(scratch, config)
        assert texts == without


def test_a_change_of_max_parallel_in_per_job_is_verified(scratch):
    generated(scratch, per_job(max_parallel=2))
    scratch.config(per_job(max_parallel=1))
    assert scratch.run("verify").returncode == 1
    assert scratch.run("generate").returncode == 0
    assert scratch.run("verify").returncode == 0


def test_on_cron_a_job_keeps_its_matrix_over_its_branches(scratch):
    parsed, _ = generated(scratch, per_job())
    for name, body in runner_jobs(parsed["cron"]).items():
        assert body["strategy"]["matrix"] == {
            "branch": "${{ fromJSON(needs.decide.outputs.own_branches)"
                      f"['{name}'] }}}}"}


def test_the_header_describes_per_job(scratch):
    _, texts = generated(scratch, per_job())
    _, single = generated(scratch, MIXED)
    for workflow, text in texts.items():
        assert "This is a rule, not a switch" in single[workflow]
        header = text[:text.index("\nname: ")]
        flat = " ".join(line.lstrip("# ") for line in header.splitlines())
        for gone in ("This is a rule", "HOLDS NOTHING", "hold nothing",
                     "holds nothing", "One runner job where it can be",
                     "one group", "share a runner job"):
            assert gone not in flat, (workflow, gone)
        assert "One runner job per job (`runner_jobs` is `per-job`" in flat
        for marker in ("__SINGLE__", "__PER_JOB__", "__END__"):
            assert marker not in text and marker not in single[workflow]


def test_a_change_of_the_setting_is_verified(scratch):
    generated(scratch, MIXED)
    for config in (per_job(), MIXED):
        scratch.config(config)
        result = scratch.run("verify")
        assert result.returncode == 1
        assert f"run: {INSTALLED}/git-cicd generate" in result.stdout
        assert scratch.run("generate").returncode == 0
        assert scratch.run("verify").returncode == 0


# ── a run ───────────────────────────────────────────────────────────────────

JOBS = {"plain": job(paths=["src/**"], steps=["ci/plain.sh"]),
        "secret": job(secrets=["CICD_WRITE_TOKEN"]),
        "quiet": job(paths=["docs/**"]),
        "loose": job(blocking=False, steps=["ci/fails.sh"])}


@pytest.fixture
def run(scratch, tmp_path):
    """decide on open for a change to src/, in per-job; its outputs and the
    decisions file."""
    scratch.script("ci/plain.sh", "echo plain ran\n")
    scratch.script("ci/fails.sh", "exit 4\n")
    generated(scratch, per_job(JOBS))
    base = scratch.commit("base")
    scratch.write("src/a", "a\n")
    head = scratch.commit("change")
    change = ["--trigger=open", "--target=main", "--source=topic",
              f"--base={base}", f"--head={head}"]
    out = tmp_path / "output"
    decided = scratch.run("decide", *change, "--json",
                          env={"GITHUB_OUTPUT": str(out)})
    assert decided.returncode == 0, decided.stderr
    decisions = tmp_path / "decisions.json"
    decisions.write_text(decided.stdout)
    outputs = dict(line.split("=", 1) for line in
                   out.read_text().splitlines())
    return change, outputs, decisions


def test_the_decision_names_every_needed_job(scratch, run):
    _, outputs, _ = run
    needed = json.loads(outputs["own"])
    assert needed == ["plain", "secret", "loose"]
    assert outputs["own_any"] == "true"
    # what each runner job's condition reads: contains() on the output's text
    conditions = {name: body["if"] for name, body in runner_jobs(
        yaml.safe_load(workflows(scratch)["git-cicd-open.yml"])).items()}
    assert conditions == {name: condition(name) for name in JOBS}
    assert {name for name in JOBS if f'"{name}"' in outputs["own"]} == \
        set(needed)


def results_of(scratch, change, names, folder):
    """Each job run as its own runner job runs it, with its own result."""
    for name in names:
        result = folder / f"git-cicd-result-{name}" / "result.json"
        result.parent.mkdir(parents=True)
        scratch.run("run-job", name, *change, "--setup",
                    f"--result={result}")
        assert result.is_file()


def test_the_report_joins_the_separate_results(scratch, run, tmp_path):
    change, outputs, decisions = run
    results = tmp_path / "results"
    results_of(scratch, change, json.loads(outputs["own"]), results)
    summary, verdict = tmp_path / "summary.md", tmp_path / "verdict"
    result = scratch.run(
        "report", f"--decisions={decisions}", f"--results={results}",
        f"--verdict-out={verdict}", env={"GITHUB_STEP_SUMMARY": str(summary)})
    assert result.returncode == 0, result.stdout + result.stderr
    assert verdict.read_text().splitlines() == [
        "success", "PASSED - failed: loose; 3 of 4 jobs needed, 2 passed, "
        "1 failed (1 non-blocking)"]
    rows = [line.split(" | ") for line in summary.read_text().splitlines()
            if line.startswith("| `")]
    assert [(r[0], r[1], r[3]) for r in rows] == [
        ("| `Plain / repo:plain`", "passed", "its own runner job"),
        ("| `Secret / repo:secret`", "passed", "its own runner job"),
        ("| `Quiet / repo:quiet`", "not needed", ""),
        ("| `Loose / repo:loose`", "failed (non-blocking)",
         "its own runner job")]


def test_a_missing_result_fails_the_verdict(scratch, run, tmp_path):
    change, _, decisions = run
    results = tmp_path / "results"
    results_of(scratch, change, ["secret", "loose"], results)
    result = scratch.run("report", f"--decisions={decisions}",
                         f"--results={results}")
    assert result.returncode == 1
    assert "FAILED - 3 of 4 jobs needed" in result.stdout
    assert "Plain / repo:plain" in result.stdout
    assert "could not run (no result)" in result.stdout


def test_run_jobs_has_nothing_to_run(scratch, run, tmp_path):
    _, _, decisions = run
    results = tmp_path / "shared"
    result = scratch.run("run-jobs", f"--decisions={decisions}",
                         f"--results={results}")
    assert (result.returncode, result.stdout) == (0, "")
    assert not results.exists()


def test_a_run_that_needs_nothing_reports_in_decide(scratch, tmp_path):
    generated(scratch, per_job({"quiet": JOBS["quiet"]},
                               needs_nothing=["*.md"]))
    base = scratch.commit("base")
    scratch.write("a.md", "a\n")
    head = scratch.commit("change")
    out = tmp_path / "output"
    assert scratch.run("decide", "--trigger=open", "--target=main",
                       "--source=topic", f"--base={base}", f"--head={head}",
                       env={"GITHUB_OUTPUT": str(out)}).returncode == 0
    assert out.read_text() == "own=[]\nown_any=false\n"
    decide = yaml.safe_load(workflows(scratch)["git-cicd-open.yml"])[
        "jobs"]["decide"]
    assert [s["name"] for s in decide["steps"]
            if "own_any != 'true'" in s.get("if", "")] == [
        "Check the workflows match the config", "Write the report",
        "Post the verdict"]
