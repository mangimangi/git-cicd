"""Tests for git-cicd check: decide, run and report locally."""

import json
import re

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
              "verdict is not the one the runner would compute")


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
        "--any-target to leave only branches unapplied, or with --force to "
        "run them anyway)")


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
        "--any-target to leave only branches unapplied, or with --force to "
        "run them anyway)")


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


def test_base_checks_only_what_changed_since_that_commit(project):
    """docs/check-locally.md, "Checking only what changed since a commit that
    passed": the branch has a real change, then a commit that needs nothing,
    then one in the paths of one job."""
    passed = project.git("rev-parse", "HEAD")
    project.write("notes.md", "x\n")
    project.commit("only needs_nothing")
    result = check(project, "--base", passed)
    assert result.returncode == 0, result.stdout + result.stderr
    assert logged(project) == []
    assert result.stdout.splitlines()[-1] == (
        "PASSED - nothing was run: only needs_nothing files changed (run "
        "with --force to run them anyway)")

    # No record is kept: without --base the same jobs run, each time.
    for _ in range(2):
        assert check(project).returncode == 0
        assert logged(project) == ["first a.sh", "first b.sh", "second b.sh"]
        project.log.unlink()

    passed = project.git("rev-parse", "HEAD")
    project.write("docs/x.txt", "x\n")
    project.commit("one job's paths")
    result = check(project, "--base", passed)
    assert result.returncode == 0, result.stdout + result.stderr
    assert logged(project) == ["docs a.sh"]
    assert result.stdout.splitlines()[-1] == \
        "PASSED - 1 of 4 jobs needed, 1 passed"


def test_base_does_not_see_a_failure_from_before_it(project):
    project.git("checkout", "-q", "main")
    project.script("ci/b.sh", LOG + "test ! -e src/broken\n")
    project.commit("b.sh fails on src/broken")
    project.git("checkout", "-q", "-b", "broken")
    project.write("src/broken", "x\n")
    project.commit("breaks first and second")
    assert check(project).returncode == 1
    failed = project.git("rev-parse", "HEAD")
    project.write("notes.md", "x\n")
    project.commit("only needs_nothing")
    assert check(project, "--base", failed).returncode == 0
    assert check(project).returncode == 1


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
    assert git_cicd.guess_target(str(project.path), "feature")[0] == \
        "main"
    assert git_cicd.default_base(str(project.path), "main") == "origin/main"
    result = check(project)
    assert result.returncode == 0
    assert "target main, source feature" in result.stdout


def test_target_from_upstream(project):
    project.git("checkout", "-q", "-b", "plan/x", "main")
    project.git("checkout", "-q", "-b", "unit", "--track", "plan/x")
    assert git_cicd.guess_target(str(project.path), "unit")[0] == \
        "plan/x"
    assert git_cicd.default_base(str(project.path), "plan/x") == "plan/x"


def test_works_without_github_env(project):
    # Repo.run strips every GITHUB_* variable from the environment.
    result = check(project)
    assert result.returncode == 0
    assert not list(project.path.glob("*summary*"))


ANY_TARGET_NOTE = ("--any-target: branches were not applied, so this verdict "
                   "is not the runner's for target plan/x")
PLAN = ["--target", "plan/x", "--base", "main"]


def test_any_target_leaves_only_branches_unapplied(project):
    """gcd-1396: jobs limited to main run for a plan target with the switch
    when their paths match, and not without it; the trigger and paths
    bind."""
    result = check(project, *PLAN)
    assert logged(project) == []
    assert ANY_TARGET_NOTE not in result.stdout

    result = check(project, "--any-target", *PLAN)
    assert result.returncode == 0, result.stdout + result.stderr
    assert logged(project) == ["first a.sh", "first b.sh", "second b.sh"]
    assert "docs: not needed (no changed file matches paths)" in result.stdout
    assert "release: not needed (not an open job)" in result.stdout
    # on a line of its own, in the decision and in the report
    assert result.stdout.splitlines().count(f"  {ANY_TARGET_NOTE}") == 2
    assert f"  {ANY_TARGET_NOTE}" in report_lines(result)


def test_any_target_applies_paths_and_force_does_not(project):
    result = check(project, "--any-target", "--job", "docs", *PLAN)
    assert logged(project) == []
    assert result.stdout.splitlines()[-1] == (
        "PASSED - nothing was run: no changed file matches a job's paths "
        "(run with --force to run them anyway)")
    check(project, "--force", "--job", "docs", *PLAN)
    assert logged(project) == ["docs a.sh"]


def test_any_target_with_force_and_job(project):
    """--force decides beside --any-target; --job narrows either."""
    result = check(project, "--any-target", "--force", "--job", "docs", *PLAN)
    assert logged(project) == ["docs a.sh"]
    assert ANY_TARGET_NOTE in result.stdout
    assert FORCE_NOTE in result.stdout
    project.log.unlink()
    check(project, "--any-target", "--job", "second", *PLAN)
    assert logged(project) == ["second b.sh"]


def test_any_target_applies_needs_nothing(project):
    project.git("checkout", "-q", "-b", "notes", "main")
    project.write("notes.md", "x\n")
    project.commit("only needs_nothing")
    result = check(project, "--any-target", *PLAN)
    assert logged(project) == []
    assert "first: not needed (only needs_nothing files changed)" \
        in result.stdout


def test_any_target_a_changed_job_script_forces_only_its_job(project):
    """ci/** is covered by needs_nothing, so only the forcing rule can make
    a job needed: ci/setup.sh is the setup of `first` alone."""
    config = json.loads((project.path / git_cicd.CONFIG_PATH).read_text())
    config["needs_nothing"].append("ci/**")
    project.git("checkout", "-q", "main")
    project.config(config)
    project.commit("cover ci")
    project.git("checkout", "-q", "-b", "script")
    project.script("ci/setup.sh", LOG + "true\n")
    project.commit("setup changed")
    result = check(project, "--any-target", *PLAN)
    assert result.returncode == 0, result.stdout + result.stderr
    assert logged(project) == ["first a.sh", "first b.sh"]
    assert "first: needed (its script changed: ci/setup.sh)" in result.stdout
    assert "second: not needed (only needs_nothing files changed)" \
        in result.stdout


SECRETS_ECHO = ('echo "$GITHUB_TOKEN/${CICD_WRITE_TOKEN-unset}/'
                '${CICD_READ_TOKEN-unset}" >> "$LOG"\n')
ALL_SECRETS = {"GITHUB_TOKEN": "t", "CICD_WRITE_TOKEN": "w",
               "CICD_READ_TOKEN": "r"}


# ── the note for an increment ───────────────────────────────────────────────

def notes_of(output):
    """The lines of the report between its rows and the workflows' line that
    begin with a flag."""
    report = output.split("git-cicd report:", 1)[1]
    return [line.strip() for line in report.splitlines()
            if line.startswith("  --")]


def base_note(project, base, target="main"):
    short = project.git("rev-parse", "--short", base)
    return (f"--base: this verdict covers only the changes from {short}, so "
            f"it is not the runner's for target {target}")


@pytest.fixture
def increment(project):
    """A second commit on the branch; returns the first, which passed."""
    passed = project.git("rev-parse", "HEAD")
    project.write("docs/x.txt", "x\n")
    project.commit("docs")
    return passed


def test_base_is_noted_in_decision_report_and_summary(project, increment,
                                                      tmp_path):
    summary = tmp_path / "summary.md"
    result = check(project, "--base", increment,
                   GITHUB_STEP_SUMMARY=str(summary))
    note = base_note(project, increment)
    assert result.returncode == 0, result.stdout + result.stderr
    assert notes_of(result.stdout) == [note]
    decision = result.stdout.split("git-cicd report:", 1)[0]
    assert decision.splitlines().count(f"  {note}") == 1
    assert summary.read_text().splitlines().count(f"- {note}") == 1


@pytest.mark.parametrize("args", [
    [], ["--base", "main"], ["--base", "main", "--head", "HEAD"],
    ["--head", "feature"]])
def test_no_note_at_the_default_base_and_head(project, args):
    result = check(project, *args)
    assert result.returncode == 0, result.stdout + result.stderr
    assert notes_of(result.stdout) == []


def test_no_note_when_the_commit_given_is_the_default_base(project):
    result = check(project, "--base", project.git("rev-parse", "main"))
    assert notes_of(result.stdout) == []


@pytest.mark.parametrize("flags", [
    ["--base"], ["--any-target"], ["--force"],
    ["--base", "--any-target"], ["--base", "--force"],
    ["--any-target", "--force"], ["--base", "--any-target", "--force"]])
@pytest.mark.parametrize("backwards", [False, True])
def test_the_notes_compose_in_a_fixed_order(project, increment, flags,
                                            backwards):
    project.git("branch", "plan/x", "main")
    notes = {"--base": base_note(project, increment, "plan/x"),
             "--any-target": ANY_TARGET_NOTE, "--force": FORCE_NOTE}
    args = [["--base", increment] if f == "--base" else [f] for f in flags]
    if backwards:
        args.reverse()
    result = check(project, "--target", "plan/x",
                   *[word for arg in args for word in arg])
    assert notes_of(result.stdout) == [notes[f] for f in flags]


def test_a_base_that_is_not_an_ancestor_names_where_the_comparison_starts(
        project):
    """The commit that passed was dropped from the branch: what is compared
    starts where the two parted, and what only that commit had is not seen."""
    parted = project.git("rev-parse", "HEAD")
    project.git("checkout", "-q", "-b", "dropped")
    project.write("docs/y.txt", "y\n")
    dropped = project.commit("passed, then dropped")
    project.git("checkout", "-q", "feature")
    project.write("docs/z.txt", "z\n")
    head = project.commit("instead of it")
    short = [project.git("rev-parse", "--short", c)
             for c in (dropped, parted, head)]
    result = check(project, "--base", dropped)
    assert result.returncode == 0, result.stdout + result.stderr
    assert notes_of(result.stdout) == [
        f"--base: {short[0]} is not an ancestor of the head, so this verdict "
        f"covers the changes from their common ancestor {short[1]} and is "
        "not the runner's for target main"]
    assert "  1 changed file\n" in result.stdout
    project.commit("later")
    result = check(project, "--base", dropped, "--head", head)
    assert notes_of(result.stdout) == [
        f"--base and --head: {short[0]} is not an ancestor of the head, so "
        f"this verdict covers the changes from their common ancestor "
        f"{short[1]} to {short[2]} and is not the runner's for target main"]


def move_main_on(project):
    """main gets a commit the branch does not have; returns where they
    parted."""
    parted = project.git("rev-parse", "main")
    project.git("checkout", "-q", "main")
    project.write("docs/main.txt", "x\n")
    project.commit("main moved on")
    project.git("checkout", "-q", "feature")
    return parted


def test_no_note_at_a_default_base_that_is_not_an_ancestor(project):
    move_main_on(project)
    for base in ([], ["--base", "main"],
                 ["--base", project.git("rev-parse", "main")]):
        result = check(project, *base)
        assert result.returncode == 0, result.stdout + result.stderr
        assert notes_of(result.stdout) == []


def test_another_head_names_where_the_comparison_starts(project, increment):
    parted = move_main_on(project)
    short = [project.git("rev-parse", "--short", c)
             for c in (parted, increment)]
    result = check(project, "--head", increment)
    assert notes_of(result.stdout) == [
        f"--head: this verdict covers only the changes from {short[0]} to "
        f"{short[1]}, so it is not the runner's for target main"]


def no_diff_note(flag, why):
    return (f"{flag}: {why}, so every job for target main was needed and "
            "this verdict is not the runner's")


@pytest.mark.parametrize("flag, revision, why", [
    ("--base", "nope", "base 'nope' is not a commit in this repository"),
    ("--base", "1" * 40,
     f"base '{'1' * 40}' is not a commit in this repository"),
    ("--head", "nope", "head 'nope' is not a commit in this repository")])
def test_a_revision_that_is_not_a_commit_is_noted(project, flag, revision,
                                                  why):
    result = check(project, flag, revision)
    assert result.returncode == 0, result.stdout + result.stderr
    assert notes_of(result.stdout) == [no_diff_note(flag, why)]
    decision = result.stdout.split("==> ", 1)[0].splitlines()
    assert f"  changed files not known: {why}" in decision
    for name in ("first", "second", "docs"):
        assert f"  {name}: needed (cannot compute the diff)" in decision
    assert "0 changed files" not in result.stdout
    assert "PASSED - 3 of 4 jobs needed, 3 passed" in result.stdout


def test_a_base_without_a_common_ancestor_is_noted(project):
    """A commit, but nothing to compare from: git's own reason is given."""
    project.git("checkout", "-q", "--orphan", "unrelated")
    base = project.commit("unrelated")
    project.git("checkout", "-q", "feature")
    head = project.git("rev-parse", "HEAD")
    result = check(project, "--base", base)
    assert result.returncode == 0, result.stdout + result.stderr
    why = f"git diff failed: fatal: {base}...{head}: no merge base"
    assert notes_of(result.stdout) == [no_diff_note("--base", why)]
    assert f"  changed files not known: {why}\n" in result.stdout


def test_another_head_is_noted(project, increment):
    short = [project.git("rev-parse", "--short", c)
             for c in ("main", increment)]
    result = check(project, "--head", increment)
    assert notes_of(result.stdout) == [
        f"--head: this verdict covers only the changes from {short[0]} to "
        f"{short[1]}, so it is not the runner's for target main"]


def test_another_base_and_head_share_one_note(project, increment):
    project.write("docs/x.txt", "y\n")
    project.commit("more docs")
    short = [project.git("rev-parse", "--short", c)
             for c in (increment, "HEAD~1")]
    result = check(project, "--base", increment, "--head", "HEAD~1")
    assert notes_of(result.stdout) == [
        f"--base and --head: this verdict covers only the changes from "
        f"{short[0]} to {short[1]}, so it is not the runner's for target "
        "main"]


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


def declare(project, **secrets):
    """Commit, on the feature branch, the secrets each named job declares."""
    config = json.loads((project.path / git_cicd.CONFIG_PATH).read_text())
    for name, names in secrets.items():
        config["jobs"][name]["secrets"] = names
    project.config(config)
    assert project.run("generate").returncode == 0
    project.commit("declare")


def report_lines(result):
    """The report part of a check's output."""
    lines = result.stdout.splitlines()
    return lines[next(i for i, line in enumerate(lines)
                      if line.startswith("git-cicd report")):]


@pytest.mark.parametrize("env", [{}, {"CICD_READ_TOKEN": ""}])
@pytest.mark.parametrize("flags", [
    [], ["--any-target", "--target", "plan/x", "--base", "main"],
    ["--force"]])
def test_a_needed_job_without_its_secret_is_not_run_locally(
        project, tmp_path, flags, env):
    """gcd-1396: with a declared secret unset or empty the job is not run,
    with and without the switches: its row and a summary line name the
    missing secrets only, and the verdict does not fail."""
    declare(project, second=["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"])
    summary = tmp_path / "summary.md"
    result = check(project, "--setup", *flags, CICD_WRITE_TOKEN="w",
                   GITHUB_STEP_SUMMARY=str(summary), **env)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "first a.sh" in logged(project)
    assert not [x for x in logged(project) if x.startswith("second")]
    report = report_lines(result)
    row = next(x for x in report if x.startswith("  Second / "))
    assert row.endswith("  not run locally (declared secret CICD_READ_TOKEN "
                        "is not set)")
    note = ("  not run locally, a declared secret is not set: second "
            "(CICD_READ_TOKEN)")
    assert note in report
    assert result.stdout.splitlines().count(note) == 2  # decision and report
    assert report[-1].startswith("PASSED - ")
    assert report[-1].endswith(" passed, 1 not run locally")
    # the job summary: no runner job ran it
    assert ("| not run locally |  |  | declared secret CICD_READ_TOKEN is "
            "not set |") in summary.read_text()


def test_a_needed_job_with_its_secrets_set_runs_locally(project):
    declare(project, second=["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"])
    for flags in ([], ["--any-target", "--target", "plan/x", "--base",
                       "main"]):
        project.log.unlink(missing_ok=True)
        result = check(project, *flags, **ALL_SECRETS)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "second b.sh" in logged(project)
        assert "not run locally" not in result.stdout


def test_every_needed_job_without_its_secret_says_nothing_was_run(project):
    declare(project, first=["CICD_READ_TOKEN"],
            second=["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"],
            docs=["CICD_READ_TOKEN"])  # needed too: the config changed
    result = check(project)
    assert result.returncode == 0
    assert logged(project) == []
    assert ("  not run locally, a declared secret is not set: first "
            "(CICD_READ_TOKEN); second (CICD_READ_TOKEN, CICD_WRITE_TOKEN); "
            "docs (CICD_READ_TOKEN)") in report_lines(result)
    assert result.stdout.splitlines()[-1] == (
        "PASSED - nothing was run: 3 of 4 jobs needed, 3 not run locally")


OPTIONAL_LINE = ("  run without a secret that is optional locally: second "
                 "(CICD_READ_TOKEN)")


def declare_optional(project, secrets, optional, **fields):
    """Commit `second` with these secrets, `optional` of them optional
    locally, and a step that logs which secrets it sees."""
    project.script("ci/b.sh", SECRETS_ECHO)
    config = json.loads((project.path / git_cicd.CONFIG_PATH).read_text())
    config["jobs"]["second"].update(
        secrets=secrets, secrets_optional_locally=optional, **fields)
    project.config(config)
    assert project.run("generate").returncode == 0
    project.commit("declare optional")


@pytest.mark.parametrize("env", [{}, {"CICD_READ_TOKEN": ""}])
@pytest.mark.parametrize("flags", [[], ["--job", "second"]])
def test_a_job_runs_without_a_secret_it_can_do_without(
        project, tmp_path, flags, env):
    """gcd-711a: the job runs without the variable, named or not; its row
    and a summary line say which secret it ran without."""
    declare_optional(project, ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"],
                     ["CICD_READ_TOKEN"])
    summary = tmp_path / "summary.md"
    result = check(project, *flags, GITHUB_TOKEN="t", CICD_WRITE_TOKEN="w",
                   GITHUB_STEP_SUMMARY=str(summary), **env)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "t/w/unset" in logged(project)
    report = report_lines(result)
    row = next(x for x in report if x.startswith("  Second / "))
    assert "  passed (run without CICD_READ_TOKEN, optional locally)" in row
    assert OPTIONAL_LINE in report
    assert report[-1].startswith("PASSED - ")
    assert "not run locally" not in result.stdout
    text = summary.read_text()
    assert "| run without CICD_READ_TOKEN, optional locally |" in text
    assert "- " + OPTIONAL_LINE.strip() in text


def test_a_job_with_its_optional_secret_set_is_given_it(project):
    declare_optional(project, ["CICD_READ_TOKEN"], ["CICD_READ_TOKEN"])
    result = check(project, "--job", "second", **ALL_SECRETS)
    assert result.returncode == 0, result.stdout + result.stderr
    assert logged(project) == ["t/unset/r"]
    assert "optional locally" not in result.stdout


def test_another_unset_secret_still_leaves_the_job_out(project):
    """Only the secret that keeps the job from running is named."""
    declare_optional(project, ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"],
                     ["CICD_READ_TOKEN"])
    result = check(project)
    assert result.returncode == 0, result.stdout + result.stderr
    # first's two steps and docs' (needed: the config changed), not second's
    assert logged(project) == ["first a.sh", "/unset/unset", "docs a.sh"]
    report = report_lines(result)
    row = next(x for x in report if x.startswith("  Second / "))
    assert row.endswith("  not run locally (declared secret CICD_WRITE_TOKEN "
                        "is not set)")
    assert ("  not run locally, a declared secret is not set: second "
            "(CICD_WRITE_TOKEN)") in report
    assert "optional locally" not in result.stdout


def test_a_failure_without_an_optional_secret_names_it(project):
    declare_optional(project, ["CICD_READ_TOKEN"], ["CICD_READ_TOKEN"],
                     steps=["ci/fail.sh"])
    result = check(project, "--job", "second")
    assert result.returncode == 1
    assert ("failed (step ci/fail.sh, exit 1; run without CICD_READ_TOKEN, "
            "optional locally)") in result.stdout


@pytest.mark.parametrize("blocking", [True, False])
@pytest.mark.parametrize("flags", [[], ["--force"], ["--any-target"]])
def test_a_named_job_not_run_for_a_secret_fails_the_verdict(
        project, flags, blocking):
    """gcd-711a: asked for by name and left out is no pass, whatever else
    passed and whether or not the job is blocking."""
    config = json.loads((project.path / git_cicd.CONFIG_PATH).read_text())
    config["jobs"]["second"]["blocking"] = blocking
    project.config(config)
    declare(project, second=["CICD_READ_TOKEN"])
    result = check(project, "--job", "first", "--job", "second", *flags)
    assert result.returncode == 1, result.stdout + result.stderr
    assert logged(project) == ["first a.sh", "first b.sh"]
    assert result.stdout.splitlines()[-1] == (
        "FAILED - 2 of 4 jobs needed, 1 passed, 1 not run locally; named "
        "with --job and not run, a declared secret is not set: second "
        "(CICD_READ_TOKEN)")


def test_an_unnamed_job_not_run_for_a_secret_does_not_fail(project):
    declare(project, second=["CICD_READ_TOKEN"])
    result = check(project, "--any-target", "--target", "plan/x", "--base",
                   "main")
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines()[-1] == (
        "PASSED - 3 of 4 jobs needed, 2 passed, 1 not run locally")


def declare_runners(project, *names, **fields):
    """Commit that the named jobs are the runner's."""
    config = json.loads((project.path / git_cicd.CONFIG_PATH).read_text())
    for name in names:
        config["jobs"][name].update(local=False, **fields)
    project.config(config)
    assert project.run("generate").returncode == 0
    project.commit("the runner's")


@pytest.mark.parametrize("env", [{}, ALL_SECRETS])
@pytest.mark.parametrize("fields", [
    {}, {"secrets": ["CICD_READ_TOKEN"]},
    {"secrets": ["CICD_READ_TOKEN"],
     "secrets_optional_locally": ["CICD_READ_TOKEN"]}])
@pytest.mark.parametrize("flags", [
    [], ["--force"], ["--any-target", "--target", "plan/x", "--base",
                      "main"]])
def test_a_job_of_the_runner_is_never_run_locally(
        project, tmp_path, flags, fields, env):
    """gcd-1247: whatever the options and the secrets; the reason is that
    the job is the runner's, never a secret, and the verdict passes."""
    declare_runners(project, "second", **fields)
    summary = tmp_path / "summary.md"
    result = check(project, "--setup", *flags,
                   GITHUB_STEP_SUMMARY=str(summary), **env)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "first a.sh" in logged(project)
    assert not [x for x in logged(project) if x.startswith("second")]
    report = report_lines(result)
    row = next(x for x in report if x.startswith("  Second / "))
    assert row.endswith("  not run locally (the job is the runner's)")
    note = "  not run locally, the job is the runner's: second"
    assert result.stdout.splitlines().count(note) == 2  # decision and report
    assert "secret" not in result.stdout
    assert report[-1].startswith("PASSED - ")
    assert report[-1].endswith(" passed, 1 not run locally")
    assert "| not run locally |  |  | the job is the runner's |" in \
        summary.read_text()


@pytest.mark.parametrize("blocking", [True, False])
@pytest.mark.parametrize("flags", [[], ["--force"]])
def test_a_named_job_of_the_runner_fails_the_verdict(project, flags,
                                                     blocking):
    declare_runners(project, "second", blocking=blocking)
    result = check(project, "--job", "first", "--job", "second", *flags)
    assert result.returncode == 1, result.stdout + result.stderr
    assert logged(project) == ["first a.sh", "first b.sh"]
    assert result.stdout.splitlines()[-1] == (
        "FAILED - 2 of 4 jobs needed, 1 passed, 1 not run locally; named "
        "with --job and not run, the job is the runner's: second")


def test_both_reasons_are_told_apart(project):
    """A line for each reason, in the report and in the verdict."""
    declare(project, first=["CICD_READ_TOKEN"])
    declare_runners(project, "second", "docs")
    names = ["--job", "first", "--job", "second", "--job", "docs"]
    result = check(project, *names)
    assert result.returncode == 1
    assert logged(project) == []
    report = report_lines(result)
    assert "  not run locally, the job is the runner's: second, docs" \
        in report
    assert ("  not run locally, a declared secret is not set: first "
            "(CICD_READ_TOKEN)") in report
    assert report[-1] == (
        "FAILED - nothing was run: 3 of 4 jobs needed, 3 not run locally; "
        "named with --job and not run, the job is the runner's: second, "
        "docs; named with --job and not run, a declared secret is not set: "
        "first (CICD_READ_TOKEN)")


def test_a_job_of_the_runner_that_is_not_needed_is_not_reported(project):
    project.git("checkout", "-q", "main")
    declare_runners(project, "docs")
    project.git("checkout", "-q", "-b", "other")
    project.write("src/app.py", "z\n")
    project.commit("src")
    result = check(project, "--job", "docs")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "docs: not needed (no changed file matches paths)" in result.stdout
    assert "not run locally" not in result.stdout


def test_the_runner_runs_its_job(project):
    """run-job, which the workflows call, ignores the field."""
    declare_runners(project, "second")
    result = project.run("run-job", "second", "--trigger", "open",
                         "--target", "main", "--source", "feature",
                         "--base", "main", "--head", "HEAD",
                         env={"LOG": str(project.log)})
    assert result.returncode == 0, result.stdout + result.stderr
    assert logged(project) == ["second b.sh"]


def test_a_named_job_the_change_does_not_need_does_not_fail(project):
    declare(project, docs=["CICD_READ_TOKEN"])
    project.git("checkout", "-q", "-b", "other")
    project.write("src/app.py", "z\n")
    project.commit("src")
    result = check(project, "--job", "docs", "--base", "feature")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "named with --job" not in result.stdout


def test_check_help_states_both_rules(project):
    text = " ".join(project.run("check", "--help").stdout.split())
    assert ("A job named here that is needed and not run, because it is the "
            "runner's (\"local\": false) or a declared secret is not set, "
            "fails the verdict") in text
    assert "lists the secret in secrets_optional_locally" in text


def test_an_included_job_runs_without_its_optional_secret(project):
    """The file's declaration travels: the include line only bounds the
    secrets, it does not repeat what is optional."""
    project.git("checkout", "-q", "main")
    project.script("ci/a.sh", SECRETS_ECHO)
    project.write("shared/jobs.json", json.dumps({"jobs": {"inc": {
        "on": ["open"], "branches": ["main"], "paths": ["src/**"],
        "secrets": ["CICD_READ_TOKEN"],
        "secrets_optional_locally": ["CICD_READ_TOKEN"],
        "steps": ["ci/a.sh"]}}}))
    cfg = json.loads((project.path / git_cicd.CONFIG_PATH).read_text())
    cfg["include"] = [{"path": "shared/jobs.json", "jobs": {
        "inc": {"secrets": ["CICD_READ_TOKEN"]}}}]
    project.config(cfg)
    assert project.run("generate").returncode == 0
    project.commit("include")
    project.git("checkout", "-q", "feature")
    project.git("rebase", "-q", "main")
    result = check(project, "--job", "inc", GITHUB_TOKEN="t")
    assert result.returncode == 0, result.stdout + result.stderr
    assert logged(project) == ["t/unset/unset"]
    assert ("  run without a secret that is optional locally: inc "
            "(CICD_READ_TOKEN)") in report_lines(result)


def test_a_job_left_out_does_not_hide_another_jobs_failure(project):
    declare(project, second=["CICD_READ_TOKEN"])
    project.script("ci/a.sh", LOG + "exit 1\n")
    project.commit("a.sh fails")
    result = check(project)
    assert result.returncode == 1
    assert result.stdout.splitlines()[-1].startswith("FAILED - ")


def test_a_job_that_is_not_needed_is_not_reported_for_its_secret(project):
    config = json.loads((project.path / git_cicd.CONFIG_PATH).read_text())
    config["jobs"]["docs"]["secrets"] = ["CICD_READ_TOKEN"]
    project.git("checkout", "-q", "main")
    project.config(config)
    assert project.run("generate").returncode == 0
    project.commit("declare on main")
    project.git("checkout", "-q", "-b", "other")
    project.write("src/app.py", "z\n")
    project.commit("src")
    result = check(project)
    assert "docs: not needed (no changed file matches paths)" in result.stdout
    assert "not run locally" not in result.stdout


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


# --result: the check's result as JSON, for a program (gcd-e266).

def result_of(project, tmp_path, *args, **env):
    """(the completed check, the JSON it wrote)."""
    path = tmp_path / "result.json"
    path.unlink(missing_ok=True)
    result = check(project, "--result", str(path), *args, **env)
    assert path.is_file(), result.stdout + result.stderr
    return result, json.loads(path.read_text())


def outcomes(data):
    return {j["name"]: j["outcome"] for j in data["jobs"]}


def test_result_of_a_pass(project, tmp_path):
    result, data = result_of(project, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    ran = data["jobs"][:2]
    assert all(isinstance(j.pop("seconds"), float) for j in ran)
    needed = {"needed": True, "reason": "1 changed file matches paths",
              "outcome": "passed", "blocking": True}
    left = {"needed": False, "outcome": "not needed", "blocking": True,
            "seconds": None}
    assert data == {
        "verdict": "passed",
        "line": "PASSED - 2 of 4 jobs needed, 2 passed",
        "target": "main",
        "base": project.git("rev-parse", "main"),
        "head": project.git("rev-parse", "HEAD"),
        "notes": [],
        "jobs": [
            {"name": "first", **needed},
            {"name": "second", **needed},
            {"name": "docs", "reason": "no changed file matches paths",
             **left},
            {"name": "release", "reason": "not an open job", **left}]}
    assert result.stdout.splitlines()[-1] == data["line"]


def test_result_changes_nothing_else(project, tmp_path):
    def text(result):
        return re.sub(r"\d+\.\d+s", "TIME", result.stdout)

    before = check(project)
    after, _ = result_of(project, tmp_path)
    assert text(after) == text(before)
    assert (after.returncode, after.stderr) == (before.returncode,
                                                before.stderr)


@pytest.mark.parametrize("blocking", [True, False])
def test_result_of_a_failure(project, tmp_path, blocking):
    """A job whose setup fails could not run: a failure to a program too."""
    path = project.path / ".vendored/configs/git-cicd.json"
    config = json.loads(path.read_text())
    config["jobs"]["first"].update(setup="ci/fail.sh", blocking=blocking)
    config["jobs"]["second"].update(steps=["ci/fail.sh"], blocking=blocking)
    project.config(config)
    project.run("generate")
    project.commit("failing jobs")
    result, data = result_of(project, tmp_path, "--setup")
    assert result.returncode == (1 if blocking else 0), result.stdout
    assert data["verdict"] == ("failed" if blocking else "passed")
    assert data["line"] == result.stdout.splitlines()[-1]
    assert "1 failed, 1 could not run" in data["line"]
    assert outcomes(data) == {"first": "failed", "second": "failed",
                              "docs": "passed", "release": "not needed"}
    assert [j["blocking"] for j in data["jobs"]] == [blocking, blocking,
                                                     True, True]


def test_result_of_a_job_not_run_locally(project, tmp_path):
    """It is told from a full pass; so is a job run without a secret."""
    declare(project, second=["CICD_READ_TOKEN"])
    result, data = result_of(project, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert data["verdict"] == "passed"
    assert data["notes"] == ["not run locally, a declared secret is not set: "
                             "second (CICD_READ_TOKEN)"]
    second = data["jobs"][1]
    assert second["needed"] is True
    assert second["outcome"] == "not run locally"
    assert second["not_run_reason"] == \
        "declared secret CICD_READ_TOKEN is not set"
    assert second["seconds"] is None
    assert not any("not_run_reason" in j for j in data["jobs"]
                   if j["name"] != "second")
    result, data = result_of(project, tmp_path, "--job", "second")
    assert result.returncode == 1
    assert data["verdict"] == "failed"
    assert outcomes(data)["second"] == "not run locally"


def test_result_of_a_job_of_the_runner(project, tmp_path):
    declare_runners(project, "second")
    result, data = result_of(project, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert data["verdict"] == "passed"
    assert data["notes"] == ["not run locally, the job is the runner's: "
                             "second"]
    second = data["jobs"][1]
    assert second["needed"] is True
    assert second["outcome"] == "not run locally"
    assert second["not_run_reason"] == "the job is the runner's"
    assert second["seconds"] is None


def test_result_holds_the_note_of_a_base(project, increment, tmp_path):
    result, data = result_of(project, tmp_path, "--base", increment)
    assert result.returncode == 0, result.stdout + result.stderr
    assert data["base"] == project.git("rev-parse", increment)
    assert data["notes"] == notes_of(result.stdout)
    assert data["notes"][0].startswith(
        "--base: this verdict covers only the changes from ")


def test_result_of_a_base_that_is_not_a_commit(project, tmp_path):
    """base is a commit or null; the note says what was given."""
    _, data = result_of(project, tmp_path, "--base", "nowhere")
    assert data["base"] is None
    assert data["head"] == project.git("rev-parse", "HEAD")
    assert "base 'nowhere' is not a commit" in data["notes"][0]


def test_result_when_nothing_was_run(project, tmp_path):
    project.git("checkout", "-q", "-b", "notes", "main")
    project.write("notes.md", "x\n")
    project.commit("only needs_nothing")
    result, data = result_of(project, tmp_path)
    assert result.returncode == 0
    assert logged(project) == []
    assert data["verdict"] == "passed"
    assert data["line"].startswith("PASSED - nothing was run: only ")
    assert set(outcomes(data).values()) == {"not needed"}


def test_no_result_without_a_verdict(project, tmp_path):
    path = tmp_path / "result.json"
    result = check(project, "--result", str(path), "--job", "nothing")
    assert result.returncode == 2
    assert not path.exists()


def test_a_result_that_cannot_be_written_is_an_error(project, tmp_path):
    path = tmp_path / "missing" / "result.json"
    result = check(project, "--result", str(path))
    assert result.returncode == 2
    assert result.stderr == (f"git-cicd: cannot write the result to {path}: "
                             "No such file or directory\n")
