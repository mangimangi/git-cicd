"""Tests for git-cicd check: decide, run and report locally."""

import json

import pytest

from tests.conftest import git_cicd

LOG = 'echo "$CICD_JOB $(basename "$0")" >> "$LOG"\n'


@pytest.fixture
def project(repo, tmp_path):
    """main with two jobs; a feature branch that changes src/."""
    repo.script("ci/setup.sh", LOG)
    repo.script("ci/a.sh", LOG)
    repo.script("ci/b.sh", LOG)
    repo.script("ci/fail.sh", LOG + "exit 1\n")
    repo.write("src/app.py", "x\n")
    repo.write("docs/x.md", "x\n")
    repo.config({"jobs": {
        "first": {"on": ["open"], "branches": ["main"], "paths": ["src/**"],
                  "setup": "ci/setup.sh", "steps": ["ci/a.sh", "ci/b.sh"]},
        "second": {"on": ["open"], "branches": ["main"], "paths": ["src/**"],
                   "steps": ["ci/b.sh"]},
        "docs": {"on": ["open"], "branches": ["main"], "paths": ["docs/**"],
                 "steps": ["ci/a.sh"]},
        "release": {"on": ["merge"], "branches": ["main"],
                    "steps": ["ci/a.sh"]},
    }, "needs_nothing": ["*.md"]})
    repo.install_tool()
    assert repo.run("generate").returncode == 0
    repo.commit("base")
    repo.git("checkout", "-q", "-b", "feature")
    repo.write("src/app.py", "y\n")
    repo.commit("feature change")
    repo.log = tmp_path / "log.txt"
    return repo


def check(repo, *args, **env):
    run_env = {"LOG": str(repo.log)}
    run_env.update(env)
    return repo.run("check", *args, env=run_env)


def logged(repo):
    return repo.log.read_text().splitlines() if repo.log.exists() else []


def test_defaults_decide_and_run_sequentially(project):
    result = check(project)
    assert result.returncode == 0, result.stdout + result.stderr
    # no upstream, no origin: target main, base main
    assert "target main, source feature" in result.stdout
    assert logged(project) == ["first a.sh", "first b.sh", "second b.sh"]
    out = result.stdout
    assert "git-cicd report" in out
    assert "docs: not needed (no changed file matches paths)" in out
    assert "release: not needed (not an open job)" in out
    assert out.strip().splitlines()[-1] == \
        "PASSED - 2 of 4 jobs needed, 2 passed"


def test_setup_not_run_without_flag(project):
    result = check(project)
    assert "first setup.sh" not in logged(project)
    assert "setup skipped (pass --setup to run it)" in result.stdout


def test_setup_run_with_flag(project):
    result = check(project, "--setup")
    assert result.returncode == 0
    assert logged(project)[:2] == ["first setup.sh", "first a.sh"]
    assert "setup skipped" not in result.stdout


def test_exit_1_when_blocking_job_fails(project):
    cfg = git_cicd.json.loads(
        (project.path / ".vendored/configs/git-cicd.json").read_text())
    cfg["jobs"]["second"]["steps"] = ["ci/fail.sh"]
    project.config(cfg)
    result = check(project)
    assert result.returncode == 1
    assert "failed (step ci/fail.sh, exit 1)" in result.stdout
    assert result.stdout.strip().splitlines()[-1].startswith("FAILED")


def test_non_blocking_failure_exit_0(project):
    cfg = git_cicd.json.loads(
        (project.path / ".vendored/configs/git-cicd.json").read_text())
    cfg["jobs"]["second"].update(steps=["ci/fail.sh"], blocking=False)
    project.config(cfg)
    result = check(project)
    assert result.returncode == 0, result.stdout


def test_single_job(project):
    result = check(project, "--job", "second")
    assert result.returncode == 0, result.stdout
    assert logged(project) == ["second b.sh"]
    assert "first: not needed (not selected (--job second))" in result.stdout


def test_single_job_not_needed_is_reported(project):
    result = check(project, "--job", "docs")
    assert result.returncode == 0
    assert logged(project) == []
    assert "docs: not needed (no changed file matches paths)" in result.stdout


def test_single_job_force_ignores_paths(project):
    result = check(project, "--job", "docs", "--force")
    assert result.returncode == 0
    assert logged(project) == ["docs a.sh"]
    assert "docs: needed (forced with --force (branches and paths not " \
        "applied))" in result.stdout


FORCE_NOTE = ("--force: branches and paths were not applied, so this "
              "verdict is not the one the host would compute")


def test_without_force_branches_and_paths_bind(project):
    """No flag, no change: a job whose branches do not match the target, or
    whose paths match no changed file, stays not needed."""
    result = check(project, "--target", "plan/x", "--base", "main")
    assert result.returncode == 0
    assert logged(project) == []
    assert "first: not needed (target plan/x does not match branches)" \
        in result.stdout
    assert FORCE_NOTE not in result.stdout
    result = check(project)
    assert "docs: not needed (no changed file matches paths)" in result.stdout
    assert FORCE_NOTE not in result.stdout


def test_force_runs_every_open_job_whatever_branches_and_paths(project):
    result = check(project, "--force", "--target", "plan/x", "--base", "main")
    assert result.returncode == 0, result.stdout + result.stderr
    # first and second: branches main; docs: also its paths do not match
    assert logged(project) == ["first a.sh", "first b.sh", "second b.sh",
                               "docs a.sh"]
    assert "release: not needed (not an open job)" in result.stdout
    lines = result.stdout.splitlines()
    report = lines[lines.index(next(x for x in lines
                                    if x.startswith("git-cicd report"))):]
    assert f"  {FORCE_NOTE}" in report
    assert lines[-1] == "PASSED - 3 of 4 jobs needed, 3 passed"


def test_force_runs_a_job_whose_paths_do_not_match(project):
    result = check(project, "--force")
    assert result.returncode == 0
    assert "docs a.sh" in logged(project)
    assert FORCE_NOTE in result.stdout


def test_force_with_several_jobs_runs_exactly_those(project):
    result = check(project, "--force", "--job", "first", "--job", "docs",
                   "--target", "plan/x", "--base", "main")
    assert result.returncode == 0, result.stdout
    assert logged(project) == ["first a.sh", "first b.sh", "docs a.sh"]
    assert "second: not needed (not selected (--job first, --job docs))" \
        in result.stdout
    assert result.stdout.strip().splitlines()[-1] == \
        "PASSED - 2 of 4 jobs needed, 2 passed"


def test_several_jobs_without_force(project):
    result = check(project, "--job", "first", "--job", "docs", "--job",
                   "first")
    assert logged(project) == ["first a.sh", "first b.sh"]
    assert "docs: not needed (no changed file matches paths)" in result.stdout
    assert "second: not needed (not selected (--job first, --job docs))" \
        in result.stdout


def test_job_without_force_is_bound_by_branches(project):
    result = check(project, "--job", "docs", "--target", "dev",
                   "--base", "main")
    assert result.returncode == 0
    assert logged(project) == []
    assert "docs: not needed (target dev does not match branches)" \
        in result.stdout
    assert result.stdout.strip().splitlines()[-1] == (
        "PASSED - nothing was run: no job is for target dev (run with "
        "--force to run them anyway)")


def test_job_with_force_runs_whatever_its_branches(project):
    result = check(project, "--job", "docs", "--force", "--target", "dev",
                   "--base", "main")
    assert result.returncode == 0
    assert logged(project) == ["docs a.sh"]


def test_nothing_run_because_of_branches_names_the_flag(project):
    result = check(project, "--target", "plan/x", "--base", "main")
    assert result.returncode == 0
    assert result.stdout.strip().splitlines()[-1] == (
        "PASSED - nothing was run: no job is for target plan/x (run with "
        "--force to run them anyway)")


def test_nothing_run_because_of_paths_says_so(project):
    project.git("checkout", "-q", "-b", "notes", "main")
    project.write("notes.md", "x\n")
    project.commit("only needs_nothing")
    result = check(project)
    assert result.returncode == 0
    assert logged(project) == []
    assert result.stdout.strip().splitlines()[-1] == (
        "PASSED - nothing was run: only needs_nothing files changed (run "
        "with --force to run them anyway)")


def test_nothing_run_because_no_selected_job_matches_paths(project):
    result = check(project, "--job", "docs")
    assert result.stdout.strip().splitlines()[-1] == (
        "PASSED - nothing was run: no changed file matches a job's paths "
        "(run with --force to run them anyway)")


def test_nothing_run_when_no_selected_job_is_an_open_job(project):
    for flags in ([], ["--force"]):
        result = check(project, "--job", "release", *flags)
        assert result.returncode == 0
        assert logged(project) == []
        assert result.stdout.strip().splitlines()[-1] == \
            "PASSED - nothing was run: no selected job runs on open"


def test_nothing_run_when_no_job_is_an_open_job(repo, tmp_path):
    repo.script("ci/a.sh", LOG)
    repo.config({"jobs": {"release": {"on": ["merge"], "branches": ["main"],
                                      "steps": ["ci/a.sh"]}}})
    repo.install_tool()
    assert repo.run("generate").returncode == 0
    repo.commit("base")
    repo.log = tmp_path / "log.txt"
    result = check(repo, "--force")
    assert result.stdout.strip().splitlines()[-1] == \
        "PASSED - nothing was run: no job runs on open"


def test_nothing_run_when_no_job_is_declared(repo, tmp_path):
    repo.config({"jobs": {}})
    repo.install_tool()
    assert repo.run("generate").returncode == 0
    repo.commit("base")
    repo.log = tmp_path / "log.txt"
    result = check(repo)
    assert result.returncode == 0
    assert result.stdout.strip().splitlines()[-1] == \
        "PASSED - nothing was run: no jobs are declared"


def test_mixed_reasons_name_the_paths_reason(project):
    """One job is left out by its branches, another by its paths: the
    reason named is the paths one, with the flag."""
    cfg = json.loads((project.path / git_cicd.CONFIG_PATH).read_text())
    cfg["jobs"]["first"]["branches"] = ["plan/*"]
    project.config(cfg)
    assert project.run("generate").returncode == 0
    project.commit("first is for plan branches")
    project.git("checkout", "-q", "-b", "notes", "feature")
    project.write("notes.md", "x\n")
    project.commit("notes")
    result = check(project, "--base", "feature", "--job", "first",
                   "--job", "docs")
    assert "first: not needed (target main does not match branches)" \
        in result.stdout
    assert result.stdout.strip().splitlines()[-1] == (
        "PASSED - nothing was run: only needs_nothing files changed (run "
        "with --force to run them anyway)")


def test_force_leaves_the_generated_workflows_as_they_were(project):
    """--force is a local flag only: the generated workflows are byte for
    byte what they were, and verify agrees."""
    workflows = project.path / ".github/workflows"
    before = {p.name: p.read_bytes() for p in workflows.iterdir()}
    result = check(project, "--force", "--target", "plan/x", "--base",
                   "main")
    assert "workflows match config" in result.stdout
    assert project.run("generate").returncode == 0
    after = {p.name: p.read_bytes() for p in workflows.iterdir()}
    assert after == before
    assert project.run("verify").returncode == 0


def test_unknown_job(project):
    result = check(project, "--job", "nope")
    assert result.returncode == 2
    assert "unknown job 'nope'" in result.stderr


def test_explicit_base_and_head(project):
    first = project.git("rev-parse", "HEAD")
    project.write("docs/x.md", "changed\n")
    project.commit("docs")
    # Only the docs commit: base = first feature commit, head = HEAD
    result = check(project, "--base", first, "--head", "HEAD")
    assert result.returncode == 0
    assert logged(project) == ["docs a.sh"]
    # Only the src commit
    project.log.unlink()
    result = check(project, "--base", "main", "--head", first)
    assert logged(project) == ["first a.sh", "first b.sh", "second b.sh"]


def test_target_from_origin_head(project, tmp_path):
    # the remote's last path component names the repository (repo_name):
    # the one the workflows were generated for
    (tmp_path / "remote").mkdir()
    remote = tmp_path / "remote" / "repo.git"
    project.git("init", "-q", "--bare", str(remote))
    project.git("remote", "add", "origin", str(remote))
    project.git("push", "-q", "origin", "main")
    project.git("checkout", "-q", "main")
    project.write("src/app.py", "main moved\n")
    project.commit("main moved locally only")
    project.git("checkout", "-q", "feature")
    project.git("remote", "set-head", "origin", "main")
    project.git("push", "-q", "-u", "origin", "feature")  # own upstream
    assert git_cicd.default_target(str(project.path), "feature") == "main"
    assert git_cicd.default_base(str(project.path), "main") == "origin/main"
    result = check(project)
    assert result.returncode == 0
    assert "target main, source feature" in result.stdout


def test_target_from_upstream(project):
    project.git("checkout", "-q", "-b", "plan/x", "main")
    project.git("checkout", "-q", "-b", "unit", "--track", "plan/x")
    assert git_cicd.default_target(str(project.path), "unit") == "plan/x"
    assert git_cicd.default_base(str(project.path), "plan/x") == "plan/x"


def test_works_without_github_env(project):
    # Repo.run strips every GITHUB_* variable from the environment.
    result = check(project)
    assert result.returncode == 0
    assert not list(project.path.glob("*summary*"))


SECRETS_ECHO = ('echo "$GITHUB_TOKEN/${CICD_WRITE_TOKEN-unset}/'
                '${CICD_READ_TOKEN-unset}" >> "$LOG"\n')
ALL_SECRETS = {"GITHUB_TOKEN": "t", "CICD_WRITE_TOKEN": "w",
               "CICD_READ_TOKEN": "r"}


def test_token_passthrough(project):
    """check removes every documented secret a job does not declare from the
    caller's environment; GITHUB_TOKEN reaches the script."""
    project.script("ci/a.sh", SECRETS_ECHO)
    project.commit("script")
    check(project, "--job", "docs", "--force", **ALL_SECRETS)
    assert logged(project) == ["t/unset/unset"]


def test_check_gives_a_declared_secret(project):
    """A job that declares CICD_READ_TOKEN gets it in a local check, and no
    other documented secret."""
    project.script("ci/a.sh", SECRETS_ECHO)
    config = json.loads((project.path / git_cicd.CONFIG_PATH).read_text())
    config["jobs"]["docs"]["secrets"] = ["CICD_READ_TOKEN"]
    project.config(config)
    project.commit("declare")
    result = check(project, "--job", "docs", "--force", **ALL_SECRETS)
    assert logged(project) == ["t/unset/r"]
    assert "declared secret" not in result.stdout


def test_check_without_a_declared_secret_runs_the_job_and_names_it_at_the_failure(
        project):
    """gcd-2354.3: a local check without the secret a job declares runs the
    job as before (it goes on); when the job fails, the run-job line and
    the report row name the secret that was not set."""
    project.script("ci/a.sh", SECRETS_ECHO + 'exit 128\n')
    config = json.loads((project.path / git_cicd.CONFIG_PATH).read_text())
    config["jobs"]["docs"]["secrets"] = ["CICD_READ_TOKEN"]
    project.config(config)
    project.commit("declare")
    result = check(project, "--job", "docs", "--force", GITHUB_TOKEN="t")
    assert result.returncode == 1
    assert logged(project) == ["t/unset/unset"]  # the step ran
    assert ("job docs: step 1/1 ci/a.sh failed; declared secret "
            "CICD_READ_TOKEN is not set (not set in the repository, or not "
            "passed to this run)") in result.stdout
    assert "; declared secret CICD_READ_TOKEN is not set)" in result.stdout


def test_stale_workflow_fails_verdict(project):
    (project.path / ".github/workflows/git-cicd-open.yml").write_text("stale\n")
    result = check(project)
    assert result.returncode == 1
    assert "workflows do not match config: run " \
        ".vendored/pkg/git-cicd/git-cicd generate" in result.stdout


def test_display_name_with_metacharacters_reaches_report_and_runs_nothing(
        repo, tmp_path):
    """A display name is data: shown literally, never run."""
    marker = tmp_path / "pwned"
    name = (f"It's \"$(touch {marker})\" `touch {marker}` $HOME; "
            f"touch {marker} | &")
    repo.script("ci/a.sh")
    repo.config({"jobs": {"unit": {"name": name, "on": ["open"],
                                   "branches": ["main"],
                                   "steps": ["ci/a.sh"]}}})
    repo.install_tool()
    assert repo.run("generate").returncode == 0
    repo.commit("base")
    repo.git("checkout", "-q", "-b", "feature")
    repo.write("src/x", "y\n")
    repo.commit("change")
    summary = tmp_path / "summary.md"
    result = repo.run("check", env={"GITHUB_STEP_SUMMARY": str(summary)})
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"  {name} / {repo.path.name}:unit  passed" in result.stdout
    assert f"    {name} / {repo.path.name}:unit:a.sh  passed" in result.stdout
    assert not marker.exists()
    assert "$HOME" in summary.read_text()


def test_check_job_runs_an_included_job(project):
    project.git("checkout", "-q", "main")
    project.write("shared/jobs.json", json.dumps({"jobs": {"inc": {
        "on": ["open"], "branches": ["main"], "paths": ["src/**"],
        "steps": ["ci/a.sh"]}}}))
    cfg = json.loads((project.path / git_cicd.CONFIG_PATH).read_text())
    cfg["include"] = [{"path": "shared/jobs.json", "jobs": {"inc": {}}}]
    project.config(cfg)
    assert project.run("generate").returncode == 0
    project.commit("include")
    project.git("checkout", "-q", "feature")
    project.git("rebase", "-q", "main")
    result = check(project, "--job", "inc")
    assert result.returncode == 0, result.stdout + result.stderr
    assert logged(project) == ["inc a.sh"]
    assert "PASSED - 1 of 5 jobs needed" in result.stdout


def test_check_prints_the_table_the_job_summary_shows(project, tmp_path):
    """Locally, check prints the same rows as the job summary of a host
    run: every job by `<name> / <repo>:<job>` with its result and time, and
    for a failed job the lines of its output that carry the failure and its
    last lines."""
    project.script("ci/fail.sh", LOG + 'echo "it broke here"\nexit 1\n')
    cfg = git_cicd.json.loads(
        (project.path / ".vendored/configs/git-cicd.json").read_text())
    cfg["jobs"]["second"]["steps"] = ["ci/fail.sh"]
    project.config(cfg)
    summary = tmp_path / "summary.md"
    result = check(project, GITHUB_STEP_SUMMARY=str(summary))
    assert result.returncode == 1
    report = result.stdout.split("git-cicd report:", 1)[1]
    md = summary.read_text()
    rows = [line for line in md.splitlines() if line.startswith("| `")]
    assert len(rows) == 4
    for line in rows:
        cells = [c.strip() for c in line.strip("|").split("|")]
        name, state, seconds = cells[0].strip("`"), cells[1], cells[2]
        text = [l for l in report.splitlines()
                if l.strip().startswith(name)]
        assert text, name
        assert state.split(" (")[0] in text[0] and seconds in text[0]
    assert "### `Second / repo:second` failed" in md
    assert "it broke here" in md.split("### `Second / repo:second`", 1)[1]
    assert ("    the lines of its output that carry the failure, and its last "
            "lines:\n    | it broke here\n") in report


# ── the target check reads ──────────────────────────────────────────────────

def test_the_target_argument_wins_over_the_variable(project):
    project.git("branch", "plan/x", "main")
    result = check(project, "--target", "plan/x",
                   CICD_TARGET_BRANCH="other")
    assert result.returncode == 0, result.stdout + result.stderr
    assert ("git-cicd check: target plan/x (from the --target argument; "
            "pass --target or set CICD_TARGET_BRANCH to name another)"
            in result.stdout)
    assert "target plan/x, source feature" in result.stdout


def test_the_variable_wins_over_the_guess(project):
    project.git("branch", "plan/x", "main")
    project.git("branch", "--set-upstream-to=main")  # the guess: main
    result = check(project, CICD_TARGET_BRANCH="plan/x")
    assert result.returncode == 0, result.stdout + result.stderr
    assert ("git-cicd check: target plan/x (from CICD_TARGET_BRANCH;"
            in result.stdout)
    assert "target plan/x, source feature" in result.stdout
    # first and second name only main: on plan/x nothing is needed
    assert logged(project) == []


def test_an_empty_variable_is_ignored(project):
    result = check(project, CICD_TARGET_BRANCH="")
    assert result.returncode == 0, result.stdout + result.stderr
    assert ("git-cicd check: target main (from neither an upstream nor "
            "origin/HEAD is set, so main;" in result.stdout)
    assert logged(project) == ["first a.sh", "first b.sh", "second b.sh"]


def test_the_printed_line_names_the_guessed_source(project, tmp_path,
                                                   monkeypatch):
    root = str(project.path)
    project.git("checkout", "-q", "-b", "plan/x", "main")
    project.git("checkout", "-q", "-b", "unit", "--track", "plan/x")
    assert git_cicd.check_target(root, "unit") == ("plan/x",
                                                   "the upstream of unit")
    assert git_cicd.check_target(root, "unit", "t") == (
        "t", "the --target argument")
    monkeypatch.setenv("CICD_TARGET_BRANCH", "v")
    assert git_cicd.check_target(root, "unit") == ("v", "CICD_TARGET_BRANCH")
    monkeypatch.setenv("CICD_TARGET_BRANCH", "")
    assert git_cicd.check_target(root, "unit")[0] == "plan/x"
    (tmp_path / "remote").mkdir()
    remote = tmp_path / "remote" / "repo.git"
    project.git("init", "-q", "--bare", str(remote))
    project.git("remote", "add", "origin", str(remote))
    project.git("push", "-q", "origin", "main")
    project.git("remote", "set-head", "origin", "main")
    project.git("checkout", "-q", "feature")
    assert git_cicd.check_target(root, "feature") == (
        "main", "the remote default branch (origin/HEAD)")
