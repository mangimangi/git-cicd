"""An included file may name its `source`; the rows of the jobs taken from
it are `<name> / <source>:<job>` everywhere a row is written.

A file without `source`, and the repository's own jobs, keep `<repo>`. Job
keys, `--job`, runner job ids, artifact names and result paths do not
change: only the shown row. One test per place a row is written. Each test
builds its scratch repository itself (rule 13).
"""

import io
import json
import re

import pytest

from tests.conftest import git_cicd

CONFIG_FILE = ".vendored/configs/git-cicd.json"
SOURCED = "pkg/semver/jobs.json"     # names its source: git-semver
VENDORED = "pkg/vendored/jobs.json"  # names its source: git-vendored
PLAIN = "pkg/plain/jobs.json"        # names no source
WORKFLOWS = {"open": ".github/workflows/git-cicd-open.yml",
             "merge": ".github/workflows/git-cicd-merge.yml",
             "cron": ".github/workflows/git-cicd-cron.yml"}
CRON_EXPR = "0 3 * * *"


def job(**fields):
    """A job on every trigger (open, merge, cron and manual runs)."""
    base = {"on": ["open", "merge", "cron"], "cron": CRON_EXPR,
            "branches": ["main"], "steps": ["ci/a.sh"]}
    base.update(fields)
    if "cron" not in base["on"]:
        del base["cron"]
    return base


W = ["CICD_WRITE_TOKEN"]
R = ["CICD_READ_TOKEN"]


@pytest.fixture
def world(repo):
    """A repository named medici with git-cicd installed and three included
    files: git-semver's (check-version and release, both holding the write
    token, and plain-sv, holding nothing), git-vendored's (update-vendored,
    holding the write token) and one without a source (bare, holding the
    write token; lone, holding the read token)."""
    repo.script("ci/a.sh", "echo ran\n")
    repo.install_tool()
    repo.write(SOURCED, json.dumps({"source": "git-semver", "jobs": {
        "check-version": job(name="Check Version", secrets=W),
        "release": job(secrets=W),
        "plain-sv": job(on=["open"], branches=["**"]),
        "solo": job(secrets=R, name="Solo")}}))
    repo.write(VENDORED, json.dumps({"source": "git-vendored", "jobs": {
        "update-vendored": job(secrets=W)}}))
    repo.write(PLAIN, json.dumps({"jobs": {"bare": job(secrets=W),
                                           "lone": job(secrets=R)}}))
    return repo


def config_taking(own=None, **files):
    """A config named medici with its own jobs and include lines:
    files maps a path to {job: limit}."""
    return {"repository": "medici", "jobs": own or {},
            "include": [{"path": p, "jobs": jobs}
                        for p, jobs in files.items()]}


def load(repo, config):
    repo.config(config)
    return git_cicd.load_config(str(repo.path))


def generate(repo, config):
    repo.config(config)
    result = repo.run("generate")
    assert result.returncode == 0, result.stderr
    return {t: (repo.path / p).read_text() for t, p in WORKFLOWS.items()
            if (repo.path / p).exists()}


SOLO = {SOURCED: {"solo": {"secrets": R}}}


# ── validation ──────────────────────────────────────────────────────────────

def test_the_source_is_recorded_on_the_jobs_taken(world):
    config = load(world, config_taking(
        {"own": job(on=["open"], branches=["**"])},
        **{SOURCED: {"check-version": {"secrets": W}},
           PLAIN: {"bare": {"secrets": W}}}))
    assert config["jobs"]["check-version"]["source"] == "git-semver"
    assert config["jobs"]["bare"]["source"] is None
    assert config["jobs"]["own"]["source"] is None


@pytest.mark.parametrize("source", [3, None, ["x"], "", "a b", "a/b", "..",
                                    ".", "x${{ y }}"])
def test_an_invalid_source_is_refused_naming_the_include_line(world, source):
    world.write(SOURCED, json.dumps({"source": source, "jobs": {
        "check-version": job(secrets=W)}}))
    world.config(config_taking(**{SOURCED: {"check-version": {
        "secrets": W}}}))
    result = world.run("validate")
    assert result.returncode == 2
    assert (f"{CONFIG_FILE}: include {SOURCED}: source must be a name "
            "(letters, digits, ., - and _; for example git-semver), as the "
            "rows of its jobs show it in <name> / <source>:<job>"
            ) in result.stderr


def test_the_shape_message_names_source(world):
    world.write(SOURCED, json.dumps({"source": "x", "jobs": {}, "y": 1}))
    world.config(config_taking(**{SOURCED: {"check-version": {}}}))
    result = world.run("validate")
    assert result.returncode == 2
    assert ('unknown field y in the file (an included file is {"source": '
            'name (optional), "jobs": {job name -> job}})') in result.stderr


# ── the rows ────────────────────────────────────────────────────────────────

def test_job_row_names_the_source_and_others_keep_the_repo(world):
    config = load(world, config_taking(
        {"own": job(on=["open"], branches=["**"])},
        **{SOURCED: {"check-version": {"secrets": W}},
           PLAIN: {"bare": {"secrets": W}}}))
    assert git_cicd.job_row(config, "medici", "check-version") == \
        "Check Version / git-semver:check-version"
    assert git_cicd.job_row(config, "medici", "bare") == "Bare / medici:bare"
    assert git_cicd.job_row(config, "medici", "own") == "Own / medici:own"


@pytest.mark.parametrize("trigger", list(WORKFLOWS))
def test_runner_job_names_in_the_workflows(world, trigger):
    texts = generate(world, config_taking(**SOLO))
    assert '    name: "Solo / git-semver:solo"\n' in texts[trigger]
    # the runner job id is the job key, unchanged
    assert re.search(r"(?m)^  run-solo:$", texts[trigger])
    assert "git-cicd-result-" in texts[trigger]
    assert "git-semver:solo" not in "".join(
        re.findall(r"git-cicd-result-\S*", texts[trigger]))


def test_a_group_of_one_source_shows_it(world):
    config = load(world, config_taking(**{SOURCED: {
        "check-version": {"secrets": W}, "release": {"secrets": W}}}))
    assert git_cicd.runner_groups(config, "open") == [
        ("run-check-version-release", ["check-version", "release"])]
    assert git_cicd.group_row(config, "medici",
                              ["check-version", "release"]) == \
        "Check Version + Release / git-semver:check-version+release"
    text = generate(world, config_taking(**{SOURCED: {
        "check-version": {"secrets": W}, "release": {"secrets": W}}}))["open"]
    assert ('    name: "Check Version + Release / '
            'git-semver:check-version+release"\n') in text


def test_a_group_of_mixed_sources_shows_the_repo(world):
    config = load(world, config_taking(**{
        SOURCED: {"check-version": {"secrets": W}},
        VENDORED: {"update-vendored": {"secrets": W}}}))
    assert git_cicd.group_row(config, "medici",
                              ["check-version", "update-vendored"]) == \
        "Check Version + Update Vendored / medici:check-version+update-vendored"


def test_a_group_of_a_source_and_an_own_job_shows_the_repo(world):
    config_data = config_taking({"own": job(secrets=W)},
                                **{SOURCED: {"check-version": {"secrets": W}}})
    config = load(world, config_data)
    assert git_cicd.group_row(config, "medici", ["own", "check-version"]) == \
        "Own + Check Version / medici:own+check-version"
    # a job taken from a file without source counts as the repository too
    config = load(world, config_taking(**{
        SOURCED: {"check-version": {"secrets": W}},
        PLAIN: {"bare": {"secrets": W}}}))
    assert git_cicd.group_row(config, "medici", ["check-version", "bare"]) \
        == "Check Version + Bare / medici:check-version+bare"
    text = generate(world, config_data)["merge"]
    assert '    name: "Own + Check Version / medici:own+check-version"\n' \
        in text


def test_runner_of_names_the_group_row(world):
    config = load(world, config_taking(**{SOURCED: {
        "check-version": {"secrets": W}, "release": {"secrets": W}}}))
    assert git_cicd._runner_of(config, "medici", "open", "release") == \
        "Check Version + Release / git-semver:check-version+release"


def test_the_manual_workflow_name(world):
    generate(world, config_taking(**{SOURCED: {
        "check-version": {"secrets": W}}}))
    text = (world.path /
            ".github/workflows/git-cicd-manual-check-version.yml").read_text()
    assert '\nname: "Check Version / git-semver:check-version"\n' in text
    assert world.run("verify").returncode == 0


def test_manual_job_key_takes_the_new_row(world):
    config = load(world, config_taking(**{SOURCED: {
        "check-version": {"secrets": W}}}))
    assert git_cicd.manual_job_key(
        config, "medici", "Check Version / git-semver:check-version") == \
        "check-version"
    assert git_cicd.manual_job_key(config, "medici", "check-version") == \
        "check-version"


def test_the_log_group(world):
    config = load(world, config_taking(**{SOURCED: {
        "plain-sv": {}}}))
    assert git_cicd.log_group(config, str(world.path), "plain-sv") == \
        "::group::Plain Sv / git-semver:plain-sv"


def test_the_report_and_the_summary(world, tmp_path, monkeypatch):
    config = load(world, config_taking(
        {"own": job(on=["open"], branches=["**"])},
        **{SOURCED: {"check-version": {"secrets": W}}}))
    decision = {"trigger": "open", "head": "abc", "jobs": [
        {"name": "own", "needed": False, "reason": "x", "blocking": True},
        {"name": "check-version", "needed": False, "reason": "x",
         "blocking": True}]}
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    out = io.StringIO()
    git_cicd.report(config, str(world.path), decision, {},
                    workflow=(True, "ok"), out=out)
    text = out.getvalue()
    assert "Check Version / git-semver:check-version" in text
    assert "Own / medici:own" in text
    md = summary.read_text()
    assert "`Check Version / git-semver:check-version`" in md
    assert "`Own / medici:own`" in md
    # the one status git-cicd writes does not change
    assert md.startswith("## Verdict / git-cicd:verdict: ")


def test_the_cron_report(world, tmp_path, monkeypatch):
    config = load(world, config_taking(**{SOURCED: {
        "check-version": {"secrets": W}}}))
    decision = {"trigger": "cron", "cron": CRON_EXPR,
                "heads": {"main": None},
                "jobs": [{"name": "check-version", "needed": True,
                          "reason": "scheduled", "blocking": True}],
                "runs": [], "missing": [{"job": "check-version",
                                         "branch": "main", "reason": "gone"}]}
    out = io.StringIO()
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "s.md"))
    git_cicd.report_cron(config, str(world.path), decision, [], True, out)
    assert "Check Version / git-semver:check-version" in out.getvalue()
    assert "`Check Version / git-semver:check-version`" in \
        (tmp_path / "s.md").read_text()


def test_check_output_and_job_keys(world):
    world.config(config_taking(**{SOURCED: {"plain-sv": {}}}))
    assert world.run("generate").returncode == 0
    world.commit("base")
    world.git("checkout", "-q", "-b", "feature")
    world.write("src/x", "x")
    world.commit("change")
    # --job takes the job key, not the row
    result = world.run("check", "--force", "--job", "plain-sv")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Plain Sv / git-semver:plain-sv" in result.stdout
    assert "Plain Sv / medici:plain-sv " not in result.stdout
    # a step's line still names the step's owner (step_owner), unchanged
    assert "Plain Sv / medici:plain-sv:a.sh  passed" in result.stdout
    decided = world.run("decide", "--json", "--trigger=open", "--target=main",
                        "--source=feature", "--base=main", "--head=HEAD")
    assert decided.returncode == 0, decided.stderr
    assert [j["name"] for j in json.loads(decided.stdout)["jobs"]] == [
        "plain-sv"]


def test_the_verdict_status_is_unchanged(world):
    assert git_cicd.VERDICT_STATUS == "Verdict / git-cicd:verdict"
    texts = generate(world, config_taking(**{SOURCED: {
        "check-version": {"secrets": W}}}))
    assert "Report / git-cicd:report" in texts["open"]
    assert "git-semver:report" not in texts["open"]
