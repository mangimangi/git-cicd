"""Tests for deciding which jobs a change needs on the open trigger."""

import json

import pytest

from tests.conftest import git_cicd


def setup_repo(repo, jobs=None, needs_nothing=None, **top):
    """A repo on main with job scripts and a config; a feature branch checked
    out. Return the base sha."""
    repo.script("ci/setup.sh")
    repo.script("ci/test.sh")
    repo.script("ci/lint.sh")
    repo.script("ci/bump.sh")
    repo.write("src/app.py", "x = 1\n")
    repo.write("docs/guide.md", "guide\n")
    repo.write("README.md", "readme\n")
    if jobs is None:
        jobs = {
            "test": {"on": ["open"], "branches": ["**"],
                     "paths": ["src/**", "tests/**"], "setup": "ci/setup.sh",
                     "steps": ["ci/test.sh"]},
            "lint": {"on": ["open"], "branches": ["main"],
                     "paths": ["src/*.py"], "steps": ["ci/lint.sh"]},
            "release": {"on": ["merge"], "branches": ["main"],
                        "steps": ["ci/bump.sh"]},
        }
    config = {"jobs": jobs,
              "needs_nothing": needs_nothing if needs_nothing is not None
              else ["docs/**", "*.md"]}
    config.update(top)
    repo.config(config)
    base = repo.commit("base")
    repo.git("checkout", "-q", "-b", "feature")
    return base


def decide(repo, base, head=None, target="main", source="feature",
           trigger="open"):
    head = head or repo.git("rev-parse", "HEAD")
    result = repo.run("decide", f"--trigger={trigger}", f"--target={target}",
                      f"--source={source}", f"--base={base}",
                      f"--head={head}", "--json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    return data, {j["name"]: j for j in data["jobs"]}


def test_paths_match_needed(repo):
    base = setup_repo(repo)
    repo.write("src/app.py", "x = 2\n")
    repo.commit("change src")
    data, jobs = decide(repo, base)
    assert data["changed_files"] == ["src/app.py"]
    assert jobs["test"]["needed"] is True
    assert jobs["test"]["reason"] == "1 changed file matches paths"
    assert jobs["lint"]["needed"] is True


def test_only_matching_job_needed(repo):
    base = setup_repo(repo)
    repo.write("src/deep/mod.py", "y\n")
    repo.commit("deep")
    _, jobs = decide(repo, base)
    assert jobs["test"]["needed"] is True
    # src/*.py does not cross '/'
    assert jobs["lint"]["needed"] is False
    assert jobs["lint"]["reason"] == "no changed file matches paths"


def test_target_not_matching_branches(repo):
    base = setup_repo(repo)
    repo.write("src/app.py", "x = 2\n")
    repo.commit("change")
    _, jobs = decide(repo, base, target="plan/x")
    assert jobs["test"]["needed"] is True
    assert jobs["lint"]["needed"] is False
    assert jobs["lint"]["reason"] == "target plan/x does not match branches (main)"


def test_target_matches_no_job(repo):
    base = setup_repo(repo, jobs={
        "a": {"on": ["open"], "branches": ["main"], "steps": ["ci/test.sh"]},
        "b": {"on": ["open"], "branches": ["release/*"],
              "steps": ["ci/lint.sh"]},
    })
    repo.write(".vendored/configs/git-cicd.json",
               (repo.path / ".vendored/configs/git-cicd.json").read_text()
               + "\n")
    repo.commit("config change forces, but branches still bind")
    _, jobs = decide(repo, base, target="plan/x")
    for name in ("a", "b"):
        assert jobs[name]["needed"] is False
    assert jobs["a"]["reason"] == "target plan/x does not match branches (main)"
    assert jobs["b"]["reason"] == (
        "target plan/x does not match branches (release/*)")


@pytest.mark.parametrize("branches, target, acts", [
    (["main"], "main", True), (["main"], "plan/x", False),
    (["main", "plan/*"], "plan/x", True), (["plan/*"], "plan/x/y", False),
    (["**"], "plan/x", True)])
def test_the_runner_acts_for_runner_branches_only(repo, branches, target,
                                                  acts):
    """For another target every job of the trigger is left out, for the
    setting; for one of them the jobs' own branches still bind."""
    base = setup_repo(repo, runner_branches=branches)
    repo.write("src/app.py", "x = 2\n")
    repo.commit("change")
    _, jobs = decide(repo, base, target=target)
    _, merged = decide(repo, base, target=target, trigger="merge")
    if acts:
        assert jobs["test"]["needed"] is True
        for job in (jobs["lint"], merged["release"]):
            assert job["needed"] is (target == "main")
            assert target == "main" or job["reason"] == (
                f"target {target} does not match branches (main)")
        return
    for job in (jobs["test"], jobs["lint"], merged["release"]):
        assert (job["needed"], job["reason"]) == (
            False, f"target {target} does not match runner_branches "
                   f"({', '.join(branches)})")


def test_config_changed_forces_all(repo):
    base = setup_repo(repo)
    cfg = repo.path / ".vendored/configs/git-cicd.json"
    cfg.write_text(cfg.read_text() + "\n")
    repo.commit("touch config")
    _, jobs = decide(repo, base)
    for name in ("test", "lint"):
        assert jobs[name]["needed"] is True
        assert jobs[name]["reason"] == (
            "the config changed")
    assert jobs["release"]["needed"] is False


def three_jobs(repo, needs_nothing=("docs/**",)):
    """Three jobs with scripts covered by the cheap job `scripts`, so that a
    changed script forces nothing but the jobs that name it."""
    return setup_repo(repo, jobs={
        "test": {"on": ["open"], "branches": ["**"], "paths": ["src/**"],
                 "setup": "ci/setup.sh", "steps": ["ci/test.sh"]},
        "lint": {"on": ["open"], "branches": ["main"], "paths": ["src/*.py"],
                 "steps": ["ci/lint.sh", ["ci/test.sh", "--fast"]]},
        "scripts": {"on": ["open"], "branches": ["**"], "paths": ["ci/**"],
                    "steps": ["README.sh"]},
        "release": {"on": ["merge"], "branches": ["main"],
                    "paths": ["VERSION"], "steps": ["ci/bump.sh"]},
    }, needs_nothing=list(needs_nothing))


@pytest.fixture
def scripted(repo):
    repo.script("README.sh")
    return repo


@pytest.mark.parametrize("changed,forced", [
    (["ci/lint.sh"], ["lint"]),            # one job's step
    (["ci/setup.sh"], ["test"]),           # a setup file
    (["ci/test.sh"], ["test", "lint"]),    # two jobs name it
    (["ci/lint.sh", "ci/test.sh"], ["test", "lint"]),
])
def test_script_forces_only_the_jobs_that_name_it(scripted, changed, forced):
    base = three_jobs(scripted)
    for rel in changed:
        scripted.script(rel, "echo changed\n")
    scripted.commit("touch")
    _, jobs = decide(scripted, base)
    for name in ("test", "lint"):
        assert jobs[name]["needed"] is (name in forced)
        if name not in forced:
            assert jobs[name]["reason"] == "no changed file matches paths"
    if len(changed) == 1:
        for name in forced:
            assert jobs[name]["reason"] == f"its script changed: {changed[0]}"
    else:
        assert jobs["lint"]["reason"] == (
            "its script changed: ci/lint.sh, ci/test.sh")
    # the ordinary rules, over the forcing file too
    assert jobs["scripts"]["reason"] == (
        "1 changed file matches paths" if len(changed) == 1 else
        f"{len(changed)} changed files match paths")
    # branches still bind
    _, jobs = decide(scripted, base, target="plan/x")
    assert jobs["lint"]["needed"] is False


def test_script_of_a_job_of_another_trigger_forces_nothing(scripted):
    base = three_jobs(scripted)
    scripted.script("ci/bump.sh", "echo changed\n")
    scripted.commit("touch")
    _, jobs = decide(scripted, base)
    assert [n for n, j in jobs.items() if j["needed"]] == ["scripts"]
    assert jobs["release"]["reason"] == "not an open job"
    _, jobs = decide(scripted, base, trigger="merge")
    assert jobs["release"]["needed"] is True
    assert jobs["release"]["reason"] == "its script changed: ci/bump.sh"


def test_uncovered_script_forces_all(repo):
    base = setup_repo(repo)
    repo.script("ci/test.sh", "echo changed\n")  # in no paths
    repo.commit("touch script")
    data, jobs = decide(repo, base)
    assert jobs["test"]["reason"] == "its script changed: ci/test.sh"
    assert jobs["lint"]["needed"] is True
    assert jobs["lint"]["reason"] == (
        "ci/test.sh is in no job's paths and not in needs_nothing")
    assert jobs["release"]["needed"] is False
    assert set(data) == {"trigger", "target", "source", "base", "head",
                         "changed_files", "jobs", "max_parallel"}
    for job in data["jobs"]:
        assert set(job) == {"name", "title", "needed", "reason", "blocking"}


def test_script_in_needs_nothing_forces_only_its_jobs(repo):
    base = setup_repo(repo, needs_nothing=["ci/**"])
    repo.script("ci/test.sh", "echo changed\n")
    repo.commit("touch")
    _, jobs = decide(repo, base)
    assert jobs["test"]["needed"] is True
    assert jobs["test"]["reason"] == "its script changed: ci/test.sh"
    assert jobs["lint"]["needed"] is False
    assert jobs["lint"]["reason"] == "only needs_nothing files changed"


def test_config_comes_before_a_script(repo):
    base = setup_repo(repo)
    cfg = repo.path / ".vendored/configs/git-cicd.json"
    cfg.write_text(cfg.read_text() + "\n")
    repo.script("ci/test.sh", "echo changed\n")
    repo.commit("both")
    _, jobs = decide(repo, base)
    assert jobs["test"]["reason"] == jobs["lint"]["reason"] == (
        "the config changed")


def test_config_path_in_use_and_default_both_force(repo):
    setup_repo(repo, needs_nothing=["**"])
    text = (repo.path / ".vendored/configs/git-cicd.json").read_text()
    repo.write("other.json", text)
    base = repo.commit("a second config")
    for rel in ("other.json", ".vendored/configs/git-cicd.json"):
        repo.write(rel, text + "\n")
        head = repo.commit("touch " + rel)
        result = repo.run("decide", "--config=other.json", "--trigger=open",
                          "--target=main", "--source=feature",
                          f"--base={base}", f"--head={head}", "--json")
        assert result.returncode == 0, result.stderr
        jobs = {j["name"]: j for j in json.loads(result.stdout)["jobs"]}
        for name in ("test", "lint"):
            assert jobs[name]["reason"] == "the config changed"
        assert jobs["release"]["needed"] is False
        repo.git("reset", "-q", "--hard", base)


def test_file_in_no_paths_forces_all(repo):
    base = setup_repo(repo)
    repo.write("Makefile", "all:\n")
    repo.commit("makefile")
    _, jobs = decide(repo, base)
    for name in ("test", "lint"):
        assert jobs[name]["needed"] is True
        assert jobs[name]["reason"] == (
            "Makefile is in no job's paths and not in needs_nothing")


def test_several_files_in_no_paths(repo):
    base = setup_repo(repo)
    for i in range(7):
        repo.write(f"misc/{i}.txt", "x")
    repo.commit("misc")
    _, jobs = decide(repo, base)
    reason = jobs["test"]["reason"]
    assert reason.endswith("are in no job's paths and not in needs_nothing")
    assert "misc/0.txt" in reason and "(and 2 more)" in reason


def test_only_needs_nothing_files(repo):
    base = setup_repo(repo)
    repo.write("docs/guide.md", "new\n")
    repo.write("README.md", "new\n")
    repo.commit("docs")
    _, jobs = decide(repo, base)
    for name in ("test", "lint"):
        assert jobs[name]["needed"] is False
        assert jobs[name]["reason"] == "only needs_nothing files changed"


PATHS_WIN = " also needs_nothing: the job's paths win"


def both_lists(repo):
    """docs/** is in needs_nothing and in the paths of the job docs."""
    return setup_repo(repo, jobs={
        "docs": {"on": ["open", "merge"], "branches": ["**"],
                 "paths": ["docs/**", "site/**"], "steps": ["ci/test.sh"]},
        "test": {"on": ["open", "merge"], "branches": ["**"],
                 "paths": ["src/**"], "steps": ["ci/lint.sh"]},
        "all": {"on": ["open", "merge"], "branches": ["**"],
                "steps": ["ci/bump.sh"]},
    })


@pytest.mark.parametrize("trigger", ["open", "merge"])
def test_a_file_in_both_lists_makes_the_job_with_the_paths_needed(
        repo, trigger):
    """The job's paths win, for that job only."""
    base = both_lists(repo)
    repo.write("docs/guide.md", "new\n")
    repo.commit("docs")
    _, jobs = decide(repo, base, trigger=trigger)
    assert jobs["docs"]["needed"] is True
    assert jobs["docs"]["reason"] == \
        "1 changed file matches paths and" + PATHS_WIN
    for name in ("test", "all"):
        assert jobs[name]["needed"] is False
        assert jobs[name]["reason"] == "only needs_nothing files changed"


def test_files_in_both_lists_are_counted_beside_the_others(repo):
    base = both_lists(repo)
    repo.write("docs/guide.md", "new\n")
    repo.write("site/a.css", "a\n")
    repo.write("site/b.css", "b\n")
    repo.commit("docs and site")
    _, jobs = decide(repo, base)
    assert jobs["docs"]["reason"] == \
        "3 changed files match paths, 1 of them" + PATHS_WIN
    assert jobs["test"]["reason"] == "no changed file matches paths"
    assert jobs["all"]["reason"] == \
        "2 changed files outside needs_nothing (the job has no paths)"


def test_a_file_in_both_lists_does_not_touch_the_uncovered_rule(repo):
    base = both_lists(repo)
    repo.write("docs/guide.md", "new\n")
    repo.write("Makefile", "all:\n")
    repo.commit("docs and an uncovered file")
    _, jobs = decide(repo, base)
    assert {j["reason"] for j in jobs.values()} == {
        "Makefile is in no job's paths and not in needs_nothing"}


def test_bad_base_forces_all(repo):
    setup_repo(repo)
    repo.write("docs/guide.md", "new\n")
    repo.commit("docs only")
    _, jobs = decide(repo, "0" * 40)
    for name in ("test", "lint"):
        assert jobs[name]["needed"] is True
        assert jobs[name]["reason"].startswith("cannot compute the diff: base")


@pytest.mark.parametrize("trigger, job", [("open", "test"),
                                          ("merge", "release")])
def test_an_unknown_diff_is_not_counted_as_no_files(repo, trigger, job):
    """The reason is said once; the JSON has it too, and each job's own."""
    setup_repo(repo)
    args = ["decide", "--trigger", trigger, "--target", "main", "--source",
            "feature", "--base", "1" * 40, "--head", "HEAD"]
    result = repo.run(*args)
    assert result.returncode == 0, result.stdout + result.stderr
    why = f"base '{'1' * 40}' is not a commit in this repository"
    lines = result.stdout.splitlines()
    assert f"  changed files not known: {why}" in lines
    assert f"  {job}: needed (cannot compute the diff)" in lines
    assert result.stdout.count(why) == 1
    assert "0 changed files" not in result.stdout
    data = json.loads(repo.run(*args, "--json").stdout)
    assert data["diff_error"] == why
    assert data["changed_files"] == []
    assert {j["name"]: j["reason"] for j in data["jobs"]}[job] == \
        f"cannot compute the diff: {why}"


def test_bad_head_forces_all(repo):
    base = setup_repo(repo)
    _, jobs = decide(repo, base, head="nope")
    assert jobs["test"]["reason"].startswith("cannot compute the diff: head")


def test_option_like_base_is_not_an_option(repo):
    setup_repo(repo)
    _, jobs = decide(repo, "--output=/tmp/x")
    assert jobs["test"]["needed"]
    assert "cannot compute the diff" in jobs["test"]["reason"]


def test_empty_diff_forces_all(repo):
    base = setup_repo(repo)
    _, jobs = decide(repo, base)  # head == base
    for name in ("test", "lint"):
        assert jobs[name]["needed"] is True
        assert jobs[name]["reason"] == "no changed files found"


def test_three_dot_diff_ignores_target_progress(repo):
    base = setup_repo(repo)
    repo.write("docs/guide.md", "feature docs\n")
    head = repo.commit("feature docs")
    repo.git("checkout", "-q", "main")
    repo.write("src/app.py", "main moved\n")
    main_tip = repo.commit("main moved")
    _, jobs = decide(repo, main_tip, head=head)
    assert jobs["test"]["needed"] is False


def test_rename_counts_both_paths(repo):
    base = setup_repo(repo)
    repo.git("mv", "src/app.py", "docs/app.py")
    repo.commit("move")
    data, jobs = decide(repo, base)
    assert sorted(data["changed_files"]) == ["docs/app.py", "src/app.py"]
    assert jobs["test"]["needed"]


def test_job_without_paths(repo):
    base = setup_repo(repo, jobs={
        "all": {"on": ["open"], "branches": ["**"], "steps": ["ci/test.sh"]},
        "src": {"on": ["open"], "branches": ["**"], "paths": ["src/**"],
                "steps": ["ci/lint.sh"]},
    })
    repo.write("src/app.py", "x = 9\n")
    repo.commit("src")
    _, jobs = decide(repo, base)
    assert jobs["all"]["needed"] is True
    assert "outside needs_nothing" in jobs["all"]["reason"]
    assert jobs["src"]["needed"] is True


def test_job_without_paths_not_needed_for_needs_nothing(repo):
    base = setup_repo(repo, jobs={
        "all": {"on": ["open"], "branches": ["**"], "steps": ["ci/test.sh"]},
    })
    repo.write("README.md", "x\n")
    repo.commit("readme")
    _, jobs = decide(repo, base)
    assert jobs["all"]["needed"] is False
    assert jobs["all"]["reason"] == "only needs_nothing files changed"


def test_job_without_paths_does_not_cover_files(repo):
    base = setup_repo(repo, jobs={
        "all": {"on": ["open"], "branches": ["**"], "steps": ["ci/test.sh"]},
        "src": {"on": ["open"], "branches": ["**"], "paths": ["src/**"],
                "steps": ["ci/lint.sh"]},
    })
    repo.write("other/file.txt", "x\n")
    repo.commit("other")
    _, jobs = decide(repo, base)
    assert jobs["src"]["needed"] is True
    assert "other/file.txt is in no job's paths" in jobs["src"]["reason"]


def test_not_open_jobs_reported(repo):
    base = setup_repo(repo)
    repo.write("src/app.py", "x = 2\n")
    repo.commit("src")
    data, jobs = decide(repo, base)
    assert [j["name"] for j in data["jobs"]] == ["test", "lint", "release"]
    assert jobs["release"]["needed"] is False
    assert jobs["release"]["reason"] == "not an open job"


def test_unknown_trigger_is_refused(repo):
    base = setup_repo(repo)
    result = repo.run("decide", "--trigger", "nightly", "--target", "main",
                      "--source", "feature", "--base", base, "--head", base)
    assert result.returncode == 2
    assert "invalid choice: 'nightly'" in result.stderr


@pytest.mark.parametrize("trigger", ["open", "merge", "cron", "manual"])
def test_no_trigger_is_not_built(repo, trigger):
    base = setup_repo(repo)
    extra = {"cron": ["--cron=0 3 * * *"], "manual": ["--job=test"]}
    result = repo.run("decide", f"--trigger={trigger}", "--target=main",
                      "--source=main", f"--base={base}", f"--head={base}",
                      *extra.get(trigger, []))
    assert "not built" not in result.stdout + result.stderr
    assert result.returncode == 0, result.stderr


# ── merge: a change landed on a branch ──────────────────────────────────────

MERGE_JOBS = {
    "test": {"on": ["open"], "branches": ["**"], "paths": ["src/**"],
             "steps": ["ci/test.sh"]},
    "release": {"on": ["merge"], "branches": ["main"], "steps": ["ci/bump.sh"]},
    "docs": {"on": ["merge", "open"], "branches": ["main", "plan/**"],
             "paths": ["docs/**"], "steps": ["ci/lint.sh"]},
}


def setup_merge(repo):
    """A repo on main with the merge jobs; return the commit before a push."""
    base = setup_repo(repo, jobs=MERGE_JOBS, needs_nothing=["*.md"])
    repo.git("checkout", "-q", "main")
    return base


def decide_merge(repo, before, branch="main"):
    return decide(repo, before, target=branch, source=branch,
                  trigger="merge")


def test_merge_paths_and_open_jobs(repo):
    before = setup_merge(repo)
    repo.write("docs/guide.md", "new\n")
    repo.commit("docs")
    data, jobs = decide_merge(repo, before)
    assert data["trigger"] == "merge"
    assert data["changed_files"] == ["docs/guide.md"]
    assert jobs["test"] == dict(jobs["test"], needed=False,
                                reason="not a merge job")
    assert jobs["release"]["needed"] is True
    assert jobs["release"]["reason"] == ("1 changed file outside needs_nothing "
                                         "(the job has no paths)")
    assert jobs["docs"]["needed"] is True
    assert jobs["docs"]["reason"] == "1 changed file matches paths"


def test_merge_no_path_match(repo):
    before = setup_merge(repo)
    repo.write("src/app.py", "x = 3\n")
    repo.commit("src")
    _, jobs = decide_merge(repo, before)
    assert jobs["release"]["needed"] is True
    assert jobs["docs"]["needed"] is False
    assert jobs["docs"]["reason"] == "no changed file matches paths"


def test_merge_branches_bind(repo):
    before = setup_merge(repo)
    repo.write("docs/guide.md", "new\n")
    repo.commit("docs")
    _, jobs = decide_merge(repo, before, branch="plan/x")
    assert jobs["release"]["needed"] is False
    assert jobs["release"]["reason"] == "target plan/x does not match branches (main)"
    assert jobs["docs"]["needed"] is True


def test_merge_only_needs_nothing(repo):
    before = setup_merge(repo)
    repo.write("README.md", "changed\n")
    repo.commit("readme")
    _, jobs = decide_merge(repo, before)
    for name in ("release", "docs"):
        assert jobs[name]["needed"] is False
        assert jobs[name]["reason"] == "only needs_nothing files changed"


def test_merge_job_script_forces(repo):
    before = setup_merge(repo)
    repo.script("ci/test.sh", "echo changed\n")  # an open job's script
    repo.commit("script")
    _, jobs = decide_merge(repo, before)
    # in no job's paths, so every merge job is needed; none of them names it
    assert jobs["release"]["needed"] and jobs["docs"]["needed"]
    assert jobs["docs"]["reason"] == (
        "ci/test.sh is in no job's paths and not in needs_nothing")


@pytest.mark.parametrize("before,why", [
    ("0" * 40, "is the all-zero commit (the push created the branch)"),
    ("1" * 40, "is not a commit in this repository"),
])
def test_merge_without_a_diff_needs_every_matching_job(repo, before, why):
    setup_merge(repo)
    repo.write("README.md", "changed\n")  # needs_nothing only
    repo.commit("readme")
    data, jobs = decide_merge(repo, before)
    assert data["changed_files"] == []
    for name in ("release", "docs"):
        assert jobs[name]["needed"] is True
        assert jobs[name]["reason"] == (
            f"cannot compute the diff: base {before!r} {why}")
    assert jobs["test"]["needed"] is False
    _, jobs = decide_merge(repo, before, branch="other")
    assert not jobs["release"]["needed"] and not jobs["docs"]["needed"]


@pytest.mark.parametrize("paths,changed,needed", [
    (["src/*.py"], "src/a.py", True),
    (["src/*.py"], "src/x/a.py", False),
    (["src/**"], "src/x/y/a.py", True),
    (["src/v?.txt"], "src/v1.txt", True),
    (["src/v?.txt"], "src/v10.txt", False),
])
def test_patterns_in_paths(repo, paths, changed, needed):
    base = setup_repo(repo, jobs={
        "j": {"on": ["open"], "branches": ["**"], "paths": paths,
              "steps": ["ci/test.sh"]},
        "k": {"on": ["open"], "branches": ["**"], "paths": ["src/**"],
              "steps": ["ci/lint.sh"]},
    })
    repo.write(changed, "x\n")
    repo.commit("c")
    _, jobs = decide(repo, base)
    assert jobs["j"]["needed"] is needed


def test_github_output_written(repo, tmp_path):
    base = setup_repo(repo, max_parallel=2)
    repo.write("src/deep/a.py", "x\n")
    head = repo.commit("deep")
    out = tmp_path / "github_output"
    out.write_text("previous=1\n")
    result = repo.run("decide", "--trigger", "open", "--target", "main",
                      "--source", "feature", "--base", base, "--head", head,
                      env={"GITHUB_OUTPUT": str(out)})
    assert result.returncode == 0, result.stderr
    lines = out.read_text().splitlines()
    # test holds nothing: it runs in decide's runner job, so no job needs a
    # runner job of its own and decide reports
    assert lines == ["previous=1", "own=[]", "own_any=false"]


def test_github_output_none_needed(repo, tmp_path):
    base = setup_repo(repo)
    repo.write("README.md", "x\n")
    head = repo.commit("readme")
    out = tmp_path / "github_output"
    result = repo.run("decide", "--trigger", "open", "--target", "main",
                      "--source", "feature", "--base", base, "--head", head,
                      env={"GITHUB_OUTPUT": str(out)})
    assert result.returncode == 0
    assert out.read_text().splitlines() == ["own=[]", "own_any=false"]


def test_github_output_names_the_needed_jobs_of_their_own(repo, tmp_path):
    """`own` lists the needed jobs that declare a secret, in config
    order; a job that holds nothing, and one
    that is not needed, is not in it."""
    repo.script("ci/t.sh")
    repo.config({"jobs": {
        "plain": {"on": ["open"], "branches": ["**"], "steps": ["ci/t.sh"]},
        "pkg": {"on": ["open"], "branches": ["**"], "steps": ["ci/t.sh"],
                "secrets": ["PACKAGES_WRITE_TOKEN"]},
        "tok": {"on": ["open"], "branches": ["**"], "steps": ["ci/t.sh"],
                "secrets": ["CICD_READ_TOKEN"]},
        "later": {"on": ["merge"], "branches": ["**"],
                  "steps": ["ci/t.sh"], "secrets": ["CICD_READ_TOKEN"]}}})
    base = repo.commit("base")
    repo.write("x", "1\n")
    head = repo.commit("x")
    out = tmp_path / "github_output"
    result = repo.run("decide", "--trigger", "open", "--target", "main",
                      "--source", "feature", "--base", base, "--head", head,
                      env={"GITHUB_OUTPUT": str(out)})
    assert result.returncode == 0, result.stderr
    assert out.read_text().splitlines() == ['own=["pkg", "tok"]',
                                            "own_any=true"]


def test_human_output(repo):
    base = setup_repo(repo)
    repo.write("src/app.py", "x = 2\n")
    repo.write("README.md", "x\n")
    head = repo.commit("two")
    result = repo.run("decide", "--trigger", "open", "--target", "main",
                      "--source", "feature", "--base", base, "--head", head)
    assert result.returncode == 0
    assert "test: needed (1 changed file matches paths)" in result.stdout
    assert "release: not needed (not an open job)" in result.stdout
    assert "2 changed files" in result.stdout


def test_json_shape(repo):
    base = setup_repo(repo)
    data, _ = decide(repo, base)
    assert set(data) == {"trigger", "target", "source", "base", "head",
                         "changed_files", "jobs", "max_parallel"}
    assert set(data["jobs"][0]) == {"name", "title", "needed", "reason",
                                    "blocking"}
    assert data["jobs"][0]["title"] == \
        git_cicd.default_title(data["jobs"][0]["name"])


def test_invalid_config_refused(repo):
    base = setup_repo(repo)
    repo.config({"jobs": {"x": {"steps": ["ci/test.sh"]}}})
    result = repo.run("decide", "--trigger", "open", "--target", "main",
                      "--source", "f", "--base", base, "--head", base)
    assert result.returncode == 2
    assert "config: jobs.x: branches is missing" in result.stderr


def test_decide_function_with_given_files(repo):
    setup_repo(repo)
    config = git_cicd.load_config(str(repo.path))
    d = git_cicd.decide(config, str(repo.path), "open", "main", "f", "b", "h",
                        files=["src/sub/x.py"])
    assert git_cicd.needed_jobs(d) == ["test"]


# ── manual: one named job, run by hand ──────────────────────────────────────

MANUAL_JOBS = {
    "test": {"on": ["open"], "branches": ["**"], "paths": ["src/**"],
             "steps": ["ci/test.sh"]},
    "release": {"on": ["merge"], "branches": ["main"], "steps": ["ci/bump.sh"]},
    "lint": {"on": ["open"], "branches": ["**"], "steps": ["ci/lint.sh"],
             "manual": False},
}


# The role the Manual workflow reads for whoever started the run: an admin,
# who may start any manual run.
ADMIN = {"CICD_ACTOR": "octo", "CICD_ACTOR_ROLE": "admin"}


def decide_manual(repo, job, branch="main", env=ADMIN):
    head = repo.git("rev-parse", "HEAD")
    result = repo.run("decide", "--trigger=manual", f"--job={job}",
                      f"--target={branch}", f"--source={branch}",
                      f"--base={head}", f"--head={head}", "--json", env=env)
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    return data, {j["name"]: j for j in data["jobs"]}


def test_manual_run_of_a_job(repo):
    setup_repo(repo, jobs=MANUAL_JOBS)
    data, jobs = decide_manual(repo, "release")
    assert data["trigger"] == "manual" and data["job"] == "release"
    assert data["refused"] is None
    assert data["changed_files"] == []
    assert jobs["release"]["needed"] is True
    assert jobs["release"]["reason"] == "manual run"
    for name in ("test", "lint"):
        assert jobs[name]["needed"] is False
        assert jobs[name]["reason"] == "not the job asked for"


def test_manual_ignores_paths_and_triggers(repo):
    """paths and needs_nothing do not apply: a job with paths runs though
    nothing changed, and a job need not list a trigger in on."""
    setup_repo(repo, jobs=MANUAL_JOBS)
    _, jobs = decide_manual(repo, "test", branch="feature")
    assert jobs["test"]["needed"] is True
    assert jobs["test"]["reason"] == "manual run"


@pytest.mark.parametrize("job,branch,reason", [
    ("nope", "main", "unknown job 'nope' (declared: test, release, lint)"),
    ("lint", "main", 'job lint cannot be run by hand ("manual": false)'),
    ("release", "feature",
     "branch feature does not match the branches of job release (main)"),
])
def test_manual_refusals_are_recorded(repo, job, branch, reason):
    setup_repo(repo, jobs=MANUAL_JOBS)
    data, jobs = decide_manual(repo, job, branch=branch)
    assert data["refused"] == reason
    assert not any(j["needed"] for j in data["jobs"])
    if job in jobs:
        assert jobs[job]["reason"] == reason


def test_manual_refusal_outputs_need_no_job(repo, tmp_path):
    setup_repo(repo, jobs=MANUAL_JOBS)
    head = repo.git("rev-parse", "HEAD")
    out = tmp_path / "out"
    result = repo.run("decide", "--trigger=manual", "--job=lint",
                      "--target=main", "--source=main", f"--base={head}",
                      f"--head={head}",
                      env={"GITHUB_OUTPUT": str(out), **ADMIN})
    assert result.returncode == 0
    assert "refused: job lint cannot be run by hand" in result.stdout
    outputs = dict(line.split("=", 1) for line in out.read_text().splitlines())
    assert outputs == {"own": "[]", "own_any": "false"}


def test_manual_needs_job(repo):
    base = setup_repo(repo, jobs=MANUAL_JOBS)
    result = repo.run("decide", "--trigger=manual", "--target=main",
                      "--source=main", f"--base={base}", f"--head={base}")
    assert result.returncode == 2
    assert "--trigger manual needs --job NAME" in result.stderr


@pytest.mark.parametrize("trigger", ["open", "merge", "cron"])
def test_job_refused_for_other_triggers(repo, trigger):
    base = setup_repo(repo, jobs=MANUAL_JOBS)
    result = repo.run("decide", f"--trigger={trigger}", "--job=test",
                      "--target=main", "--source=main", f"--base={base}",
                      f"--head={base}")
    assert result.returncode == 2
    assert (f"--job is for --trigger manual only, not --trigger {trigger}"
            in result.stderr)


# ── manual: declared inputs ─────────────────────────────────────────────────

INPUT_JOBS = {
    "release": {"branches": ["main"], "steps": ["ci/bump.sh"],
                "inputs": {
                    "bump_type": {"choices": ["patch", "minor", "major"],
                                  "default": "patch"},
                    "note": {"required": True}}},
    "update": {"branches": ["main"], "steps": ["ci/bump.sh"],
               "inputs": {"vendor": {"default": "all"},
                          "private": {"choices": ["false", "true"]},
                          "free": {}}},
    "hidden": {"on": ["open"], "branches": ["main"], "steps": ["ci/bump.sh"],
               "manual": False, "inputs": {"secret": {"default": "s"}}},
}


def decide_inputs(repo, form, job="release"):
    head = repo.git("rev-parse", "HEAD")
    env = dict(ADMIN)
    if form is not None:
        env["CICD_MANUAL_FORM"] = form
    result = repo.run("decide", "--trigger=manual", f"--job={job}",
                      "--target=main", "--source=main", f"--base={head}",
                      f"--head={head}", "--json", env=env)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_manual_inputs_accepted(repo):
    setup_repo(repo, jobs=INPUT_JOBS)
    data = decide_inputs(repo, json.dumps({
        "bump_type": "minor", "note": "x"}))
    assert data["refused"] is None
    assert data["ignored"] == []
    # empty fields of other jobs are not noted
    data = decide_inputs(repo, json.dumps({"note": "x", "free": ""}))
    assert data["refused"] is None and data["ignored"] == []
    assert data["jobs"][0]["needed"] is True


def test_a_null_form_is_no_values(repo):
    """toJSON(inputs) of a workflow without inputs may be null: the job of
    a form with no fields takes its defaults."""
    setup_repo(repo, jobs=INPUT_JOBS)
    data = decide_inputs(repo, "null", job="update")
    assert data["refused"] is None and data["ignored"] == []
    assert data["jobs"][1]["needed"] is True


def test_manual_fields_of_other_jobs_are_ignored_and_noted(repo):
    setup_repo(repo, jobs=INPUT_JOBS)
    data = decide_inputs(repo, json.dumps({
        "job": "release", "bump_type": "major", "note": "x",
        "vendor": "mangimangi/git-semver", "private": "true", "free": "",
        "unknown": "u", "blank": ""}))
    assert data["refused"] is None
    assert data["ignored"] == [
        "ignored input job (job release does not declare it)",
        "ignored input vendor (job release does not declare it)",
        "ignored input private (job release does not declare it)",
        "ignored input unknown (job release does not declare it)"]
    assert data["jobs"][0]["needed"] is True
    head = repo.git("rev-parse", "HEAD")
    text = repo.run("decide", "--trigger=manual", "--job=release",
                    "--target=main", "--source=main", f"--base={head}",
                    f"--head={head}", env={**ADMIN, "CICD_MANUAL_FORM": json.dumps(
                        {"note": "x", "vendor": "v"})}).stdout
    assert "  ignored input vendor (job release does not declare it)\n" in text


def test_manual_without_the_form_takes_the_defaults(repo):
    setup_repo(repo, jobs=INPUT_JOBS)
    data = decide_inputs(repo, None, job="update")
    assert data["refused"] is None and data["ignored"] == []
    data = decide_inputs(repo, None)
    assert data["refused"] == "job release: input note is required"


@pytest.mark.parametrize("form,reason", [
    ("", "job release: input note is required"),
    ('{"note": ""}', "job release: input note is required"),
    ('{"note": "x", "bump_type": "huge"}',
     "job release: input bump_type: 'huge' is not one of the choices "
     "(patch, minor, major)"),
    ("not json", "the manual run's form values are not valid JSON"),
    ('["x"]', "the manual run's form values must be a JSON object of "
              "string values"),
    ('{"note": ["x"]}', "the manual run's form values must be a JSON object "
                        "of string values"),
])
def test_manual_input_failures_are_refusals(repo, form, reason):
    setup_repo(repo, jobs=INPUT_JOBS)
    data = decide_inputs(repo, form)
    assert data["refused"].startswith(reason), data["refused"]
    assert not data["jobs"][0]["needed"]


# ── cron: a schedule fired ──────────────────────────────────────────────────

CRON_JOBS = {
    "test": {"on": ["open"], "branches": ["**"], "steps": ["ci/test.sh"]},
    "nightly": {"on": ["cron"], "branches": ["main", "dev"],
                "cron": "0 3 * * *", "paths": ["src/**"],
                "steps": ["ci/lint.sh"]},
    "weekly": {"on": ["cron", "open"], "branches": ["main"],
               "cron": "0 9 * * 1", "steps": ["ci/bump.sh"]},
    "again": {"on": ["cron"], "branches": ["dev"], "cron": "0 3 * * *",
              "steps": ["ci/test.sh"]},
}


def setup_cron(repo, branches=("main", "dev")):
    """Remote-tracking heads for the cron branches, as after a full
    checkout. Return {branch: sha}."""
    setup_repo(repo, jobs=CRON_JOBS)
    heads = {}
    for branch in branches:
        repo.write(f"{branch}.txt", branch)
        heads[branch] = repo.commit(f"on {branch}")
        repo.git("update-ref", f"refs/remotes/origin/{branch}", heads[branch])
    return heads


def decide_cron(repo, expr, env=None):
    result = repo.run("decide", "--trigger=cron", f"--cron={expr}", "--json",
                      env=env)
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    return data, {j["name"]: j for j in data["jobs"]}


def test_cron_needs_the_jobs_of_the_fired_expression_on_each_branch(repo):
    heads = setup_cron(repo)
    data, jobs = decide_cron(repo, "0 3 * * *")
    assert data["trigger"] == "cron" and data["cron"] == "0 3 * * *"
    assert data["changed_files"] == []
    assert jobs["nightly"] == dict(jobs["nightly"], needed=True,
                                   reason="scheduled 0 3 * * *")
    assert jobs["again"]["needed"] is True
    assert jobs["weekly"]["needed"] is False
    assert jobs["weekly"]["reason"] == "scheduled at 0 9 * * 1"
    assert jobs["test"]["reason"] == "not a cron job"
    assert data["runs"] == [
        {"key": "nightly-1", "job": "nightly", "branch": "main",
         "sha": heads["main"]},
        {"key": "nightly-2", "job": "nightly", "branch": "dev",
         "sha": heads["dev"]},
        {"key": "again-1", "job": "again", "branch": "dev",
         "sha": heads["dev"]},
    ]
    assert data["heads"] == {"main": heads["main"], "dev": heads["dev"]}
    assert data["missing"] == []


def test_cron_other_expression(repo):
    heads = setup_cron(repo)
    data, jobs = decide_cron(repo, "0 9 * * 1")
    assert [r["job"] for r in data["runs"]] == ["weekly"]
    assert data["heads"] == {"main": heads["main"]}
    assert jobs["nightly"]["reason"] == "scheduled at 0 3 * * *"


def test_cron_missing_branch_is_recorded(repo):
    heads = setup_cron(repo, branches=("main",))
    data, _ = decide_cron(repo, "0 3 * * *")
    assert data["heads"] == {"main": heads["main"], "dev": None}
    assert [(r["job"], r["branch"]) for r in data["runs"]] == [
        ("nightly", "main")]
    assert data["missing"] == [
        {"job": "nightly", "branch": "dev",
         "reason": "branch dev does not exist"},
        {"job": "again", "branch": "dev",
         "reason": "branch dev does not exist"}]


def test_cron_outputs(repo, tmp_path):
    """On cron, a job of its own gets its branches (its matrix) and the heads
    they run on; a job that holds nothing runs in decide's runner job."""
    setup_cron(repo)
    config = json.loads(
        (repo.path / ".vendored/configs/git-cicd.json").read_text())
    config["jobs"]["nightly"]["secrets"] = ["CICD_WRITE_TOKEN"]
    repo.config(config)
    repo.commit("nightly holds a secret")
    out = tmp_path / "out"
    data, _ = decide_cron(repo, "0 3 * * *", env={"GITHUB_OUTPUT": str(out)})
    outputs = dict(line.split("=", 1) for line in out.read_text().splitlines())
    assert json.loads(outputs["own"]) == ["nightly"]
    assert outputs["own_any"] == "true"
    assert json.loads(outputs["own_branches"]) == {"nightly": ["main", "dev"]}
    assert json.loads(outputs["heads"]) == data["heads"]
    assert outputs["max_parallel"] == "3"
    # the other triggers' outputs carry no cron outputs
    base = repo.git("rev-parse", "HEAD")
    out.write_text("")
    repo.run("decide", "--trigger=open", "--target=main", "--source=f",
             f"--base={base}", f"--head={base}", env={"GITHUB_OUTPUT": str(out)})
    assert "own_branches=" not in out.read_text()


def test_cron_outputs_nothing_of_its_own(repo, tmp_path):
    """A schedule whose jobs hold nothing, or with no run at all, needs no
    runner job of its own: decide runs and reports. A missing branch has no
    head in the outputs."""
    setup_cron(repo, branches=("main",))
    out = tmp_path / "out"
    data, _ = decide_cron(repo, "0 3 * * *", env={"GITHUB_OUTPUT": str(out)})
    assert data["runs"]
    outputs = dict(line.split("=", 1) for line in out.read_text().splitlines())
    assert outputs["own"] == "[]" and outputs["own_any"] == "false"
    assert json.loads(outputs["own_branches"]) == {}
    assert json.loads(outputs["heads"]) == {"main": data["heads"]["main"]}
    out.write_text("")
    data, _ = decide_cron(repo, "0 4 * * *", env={"GITHUB_OUTPUT": str(out)})
    assert data["runs"] == []
    outputs = dict(line.split("=", 1) for line in out.read_text().splitlines())
    assert outputs["own"] == "[]" and outputs["own_any"] == "false"


def test_cron_needs_cron(repo):
    setup_cron(repo)
    result = repo.run("decide", "--trigger=cron")
    assert result.returncode == 2
    assert "--trigger cron needs --cron EXPR" in result.stderr
    result = repo.run("decide", "--trigger=open", "--cron=0 3 * * *",
                      "--target=main", "--source=f", "--base=HEAD",
                      "--head=HEAD")
    assert result.returncode == 2
    assert "--cron is for --trigger cron only" in result.stderr
    result = repo.run("decide", "--trigger=open", "--target=main")
    assert result.returncode == 2
    assert "--trigger open needs --source, --base, --head" in result.stderr


def test_unknown_trigger_is_refused_by_the_module_api(repo):
    setup_repo(repo)
    config = git_cicd.load_config(str(repo.path))
    message = "unknown trigger 'push' (allowed: open, merge, cron, manual)"
    with pytest.raises(git_cicd.UsageError, match=r"unknown trigger 'push'") \
            as e:
        git_cicd.decide(config, str(repo.path), "push", "main", "f", "HEAD",
                        "HEAD")
    assert str(e.value) == message
    with pytest.raises(git_cicd.UsageError) as e:
        git_cicd.run_job(config, str(repo.path), "test", {"trigger": "push"})
    assert str(e.value) == message


def test_empty_base_is_not_a_commit(repo):
    setup_repo(repo)
    result = repo.run("decide", "--trigger=open", "--target=main",
                      "--source=feature", "--base=", "--head=HEAD", "--json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    jobs = {j["name"]: j for j in data["jobs"]}
    assert "base '' is not a commit in this repository" \
        in jobs["test"]["reason"]


def test_unrelated_histories_report_the_diff_failure(repo):
    setup_repo(repo)
    repo.git("checkout", "-q", "--orphan", "other")
    repo.write("src/other.py", "y\n")
    other = repo.commit("unrelated")
    base = repo.git("rev-parse", "main")
    result = repo.run("decide", "--trigger=open", "--target=main",
                      "--source=other", f"--base={base}", f"--head={other}",
                      "--json")
    assert result.returncode == 0, result.stderr
    jobs = {j["name"]: j for j in json.loads(result.stdout)["jobs"]}
    assert "git diff failed: fatal:" in jobs["test"]["reason"]
    assert jobs["test"]["needed"] is True


def test_cron_text_lists_each_branch_and_run(repo):
    heads = setup_cron(repo, branches=("main",))
    result = repo.run("decide", "--trigger=cron", "--cron=0 3 * * *")
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[0] == "git-cicd decide: trigger cron, schedule 0 3 * * *"
    assert f"  branch main: {heads['main']}" in lines
    assert "  branch dev: does not exist" in lines
    assert f"  run nightly on main at {heads['main']}" in lines


# ── manual: each workflow is named by its job's row ──────────────────────────────

ROW_JOBS = {
    # no `name`: the row shows the job name in title case
    "update-vendored": {"branches": ["main"], "steps": ["ci/bump.sh"],
                        "inputs": {"vendor": {"default": "all"}}},
    # a written `name`, sharing the input with the job above
    "release": {"name": "Ship It", "branches": ["main"],
                "steps": ["ci/bump.sh"],
                "inputs": {"vendor": {"default": "all"}}},
    "lint": {"on": ["open"], "branches": ["**"], "steps": ["ci/lint.sh"],
             "manual": False},
}


def test_manual_workflows_are_named_for_their_jobs_and_map_both_ways(repo):
    """Each job that allows manual runs has a workflow of its own, named by
    the job's row name, that passes the config key to decide; only the key
    names the job, its row name is an unknown job. A job without `name` and two jobs
    sharing an input are both covered."""
    setup_repo(repo, jobs=ROW_JOBS)
    repo.install_tool()
    assert repo.run("generate").returncode == 0
    rows = ["Update Vendored / repo:update-vendored",
            "Ship It / repo:release"]
    for row, key in zip(rows, ("update-vendored", "release")):
        text = (repo.path / f".github/workflows/git-cicd-manual-{key}.yml"
                ).read_text()
        assert f"\nname: {json.dumps(row)}\n" in text
        assert f"decide --trigger=manual --job={key} " in text
        # each form is the job's own field, with no names of jobs appended
        form = text.split("\non:\n", 1)[1].split("\n# Each", 1)[0]
        assert "      vendor:\n" in form and "job:" not in form
        assert '        description: ""\n' in form
    assert not (repo.path / ".github/workflows/git-cicd-manual-lint.yml"
                ).exists()
    config = git_cicd.load_config(str(repo.path))
    for row, key in zip(rows, ("update-vendored", "release")):
        assert git_cicd.job_row(config, "repo", key) == row
        data, jobs = decide_manual(repo, key)
        assert data["job"] == key and data["refused"] is None
        assert [n for n, j in jobs.items() if j["needed"]] == [key]
        data, jobs = decide_manual(repo, row)
        assert data["refused"].startswith(f"unknown job {row!r}")
        assert not any(j["needed"] for j in jobs.values())


@pytest.mark.parametrize("value,reason", [
    ("Lint / repo:lint", "unknown job 'Lint / repo:lint' (declared: "
                         "update-vendored, release, lint)"),
    ("Ship It / other:release", "unknown job 'Ship It / other:release' "
                                "(declared: update-vendored, release, lint)"),
    ("lint", 'job lint cannot be run by hand ("manual": false)'),
])
def test_manual_values_the_form_does_not_offer_are_refused(repo, value,
                                                           reason):
    setup_repo(repo, jobs=ROW_JOBS)
    data, jobs = decide_manual(repo, value)
    assert data["refused"] == reason
    assert not any(j["needed"] for j in jobs.values())


def test_run_job_takes_the_config_key_only(repo):
    setup_repo(repo, jobs=ROW_JOBS)
    head = repo.git("rev-parse", "HEAD")
    facts = ["--trigger=manual", "--target=main", "--source=main",
             f"--base={head}", f"--head={head}"]
    result = repo.run("run-job", "release", *facts)
    assert result.returncode == 0, result.stderr
    assert "==> git-cicd: job release: passed" in result.stdout
    result = repo.run("run-job", "Ship It / repo:release", *facts)
    assert result.returncode == 2
    assert "unknown job 'Ship It / repo:release'" in result.stderr


# ── manual: who may start a run (manual_role) ───────────────────────────────

def role_env(role, actor="octo"):
    env = {"CICD_ACTOR_ROLE": role}
    if actor is not None:
        env["CICD_ACTOR"] = actor
    return env


def test_manual_role_admin_runs_by_default(repo):
    setup_repo(repo, jobs=MANUAL_JOBS)
    data, jobs = decide_manual(repo, "release", env=role_env("admin"))
    assert data["refused"] is None and jobs["release"]["needed"] is True


@pytest.mark.parametrize("role,reason", [
    ("write", 'octo has role write; a manual run needs role admin '
              '("manual_role": "admin")'),
    ("read", 'octo has role read; a manual run needs role admin '
             '("manual_role": "admin")'),
    ("", 'the role of octo could not be read; a manual run needs role admin '
         '("manual_role": "admin")'),
    ("maintain", "octo has the unknown role 'maintain'; a manual run needs "
                 'role admin ("manual_role": "admin")'),
    ("ADMIN", "octo has the unknown role 'ADMIN'; a manual run needs "
              'role admin ("manual_role": "admin")'),
])
def test_manual_role_below_admin_is_refused_by_default(repo, role, reason):
    setup_repo(repo, jobs=MANUAL_JOBS)
    data, jobs = decide_manual(repo, "release", env=role_env(role))
    assert data["refused"] == reason
    assert jobs["release"]["needed"] is False
    assert jobs["release"]["reason"] == reason
    assert not any(j["needed"] for j in data["jobs"])


def test_manual_without_a_role_is_refused(repo):
    """Fail closed: a decide that is given no role at all (the variable is
    unset, as on a laptop) is refused like an empty one."""
    setup_repo(repo, jobs=MANUAL_JOBS)
    data, _ = decide_manual(repo, "release", env={})
    assert data["refused"] == (
        "the role of the person who started the run could not be read; "
        'a manual run needs role admin ("manual_role": "admin")')


def test_manual_role_refusal_comes_before_the_job(repo):
    """Someone below the role learns nothing about the jobs."""
    setup_repo(repo, jobs=MANUAL_JOBS)
    data, _ = decide_manual(repo, "nope", env=role_env("write"))
    assert data["refused"].startswith("octo has role write;")


@pytest.mark.parametrize("role", ["admin", "write"])
def test_manual_role_write_lets_writers_run(repo, role):
    setup_repo(repo, jobs=MANUAL_JOBS, manual_role="write")
    data, jobs = decide_manual(repo, "release", env=role_env(role))
    assert data["refused"] is None and jobs["release"]["needed"] is True


@pytest.mark.parametrize("role,reason", [
    ("read", 'octo has role read; a manual run needs role write '
             '("manual_role": "write")'),
    ("", 'the role of octo could not be read; a manual run needs role write '
         '("manual_role": "write")'),
    ("none", "octo has the unknown role 'none'; a manual run needs role "
             'write ("manual_role": "write")'),
])
def test_manual_role_write_still_refuses_below_write(repo, role, reason):
    setup_repo(repo, jobs=MANUAL_JOBS, manual_role="write")
    data, _ = decide_manual(repo, "release", env=role_env(role))
    assert data["refused"] == reason


@pytest.mark.parametrize("actor,shown", [
    ("dependabot[bot]", "dependabot[bot] has role read"),
    ("a b; $(id)", "'a b; $(id)' has role read"),
    (None, "the person who started the run has role read"),
])
def test_manual_role_refusal_names_the_person(repo, actor, shown):
    setup_repo(repo, jobs=MANUAL_JOBS)
    data, _ = decide_manual(repo, "release", env=role_env("read", actor))
    assert data["refused"].startswith(shown + ";"), data["refused"]


def test_manual_role_refusal_is_reported_failed(repo, tmp_path):
    """decide records the reason, needs no job, and the report is FAILED
    with it."""
    setup_repo(repo, jobs=MANUAL_JOBS)
    repo.install_tool()
    assert repo.run("generate").returncode == 0
    head = repo.git("rev-parse", "HEAD")
    out = tmp_path / "out"
    decisions = tmp_path / "decisions.json"
    result = repo.run("decide", "--trigger=manual", "--job=release",
                      "--target=main", "--source=main", f"--base={head}",
                      f"--head={head}", "--json",
                      env={"GITHUB_OUTPUT": str(out), **role_env("write")})
    assert result.returncode == 0, result.stderr
    decisions.write_text(result.stdout)
    values = dict(line.split("=", 1)
                  for line in out.read_text().splitlines())
    assert values == {"own": "[]", "own_any": "false"}
    verdict = tmp_path / "verdict.txt"
    result = repo.run("report", "--trigger=manual",
                      f"--decisions={decisions}",
                      f"--results={tmp_path / 'none'}",
                      f"--verdict-out={verdict}")
    reason = ('octo has role write; a manual run needs role admin '
              '("manual_role": "admin")')
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout.splitlines()[-1] == f"FAILED - {reason}"
    assert verdict.read_text().splitlines() == ["failure", f"FAILED - {reason}"]


def test_run_job_manual_is_not_asked_for_a_role(repo):
    """run-job --trigger=manual (a laptop, or the run job after decide) does
    not check the role."""
    setup_repo(repo, jobs=MANUAL_JOBS)
    head = repo.git("rev-parse", "HEAD")
    for env in ({}, role_env("read")):
        result = repo.run("run-job", "release", "--trigger=manual",
                          "--target=main", "--source=main", f"--base={head}",
                          f"--head={head}", env=env)
        assert result.returncode == 0, result.stderr


# ── included jobs ───────────────────────────────────────────────────────────

SHARED = "shared/jobs.json"


def setup_included(repo, needs_nothing=None):
    """A config whose only open job, `shared`, comes from an include line;
    the file also holds a job no line names."""
    repo.write(SHARED, json.dumps({"jobs": {
        "shared": {"on": ["open"], "branches": ["main"],
                   "paths": ["src/**"], "steps": ["ci/lint.sh"]},
        "unnamed": {"on": ["open"], "branches": ["**"],
                    "steps": ["ci/lint.sh"]},
    }}))
    return setup_repo(repo, jobs={
        "test": {"on": ["open"], "branches": ["**"], "paths": ["tests/**"],
                 "steps": ["ci/test.sh"]},
    }, needs_nothing=needs_nothing, include=[
        {"path": SHARED, "jobs": {"shared": {}}}])


def test_included_open_job_needed_on_matching_paths(repo):
    base = setup_included(repo)
    repo.write("src/app.py", "x = 2\n")
    repo.commit("change src")
    data, jobs = decide(repo, base)
    assert jobs["shared"]["needed"] is True
    assert jobs["shared"]["reason"] == "1 changed file matches paths"
    assert jobs["test"]["needed"] is False
    assert "unnamed" not in jobs
    assert [j["name"] for j in data["jobs"]] == ["test", "shared"]


def test_included_open_job_not_needed_for_other_paths(repo):
    base = setup_included(repo)
    repo.write("tests/t.py", "t\n")
    repo.commit("change tests")
    _, jobs = decide(repo, base)
    assert jobs["shared"]["needed"] is False
    assert jobs["shared"]["reason"] == "no changed file matches paths"
    _, jobs = decide(repo, base, target="plan/x")
    assert jobs["shared"]["reason"] == "target plan/x does not match branches (main)"


def test_included_file_changed_forces_only_its_jobs(repo):
    base = setup_included(repo, needs_nothing=["shared/**"])
    path = repo.path / SHARED
    path.write_text(path.read_text() + "\n")
    repo.commit("touch included file")
    _, jobs = decide(repo, base)
    assert jobs["shared"]["needed"] is True
    assert jobs["shared"]["reason"] == f"taken from {SHARED}, which changed"
    assert jobs["test"]["needed"] is False
    assert jobs["test"]["reason"] == "only needs_nothing files changed"
    # branches still bind
    _, jobs = decide(repo, base, target="plan/x")
    assert jobs["shared"]["needed"] is False


def test_uncovered_included_file_forces_all(repo):
    base = setup_included(repo)
    path = repo.path / SHARED
    path.write_text(path.read_text() + "\n")
    repo.commit("touch included file")
    _, jobs = decide(repo, base)
    assert jobs["shared"]["reason"] == f"taken from {SHARED}, which changed"
    assert jobs["test"]["needed"] is True
    assert jobs["test"]["reason"] == (
        f"{SHARED} is in no job's paths and not in needs_nothing")


def test_install_shaped_change_runs_only_what_it_touches(repo):
    """An install pull request: included jobs.json files and .vendored/pkg
    scripts change, and .vendored/** is in one cheap job's paths."""
    semver, vendored = (".vendored/pkg/git-semver", ".vendored/pkg/git-vendored")
    for rel in (f"{semver}/git-semver", f"{semver}/release",
                f"{vendored}/update.sh", "ci/check-vendored.sh"):
        repo.script(rel)
    repo.write(f"{semver}/jobs.json", json.dumps({"jobs": {
        "check-version": {"on": ["open"], "branches": ["main"],
                          "paths": ["VERSION"],
                          "steps": [f"{semver}/git-semver"]},
        "release": {"on": ["merge"], "branches": ["main"],
                    "steps": [f"{semver}/release"]}}}))
    repo.write(f"{vendored}/jobs.json", json.dumps({"jobs": {
        "check-install": {"on": ["open"], "branches": ["main"],
                          "paths": ["install.sh"],
                          "steps": [f"{vendored}/update.sh"]},
        "update-vendored": {"on": [], "branches": ["main"],
                            "steps": [f"{vendored}/update.sh"]}}}))
    base = setup_repo(repo, jobs={
        "check-vendored": {"on": ["open"], "branches": ["**"],
                           "paths": [".vendored/**"],
                           "steps": ["ci/check-vendored.sh"]},
        "test": {"on": ["open"], "branches": ["**"], "paths": ["src/**"],
                 "setup": "ci/setup.sh", "steps": ["ci/test.sh"]},
        "lint": {"on": ["open"], "branches": ["**"], "paths": ["src/**"],
                 "steps": ["ci/lint.sh"]},
    }, include=[
        {"path": f"{semver}/jobs.json",
         "jobs": {"check-version": {}, "release": {}}},
        {"path": f"{vendored}/jobs.json",
         "jobs": {"check-install": {}, "update-vendored": {}}}])
    for rel in (f"{semver}/jobs.json", f"{vendored}/jobs.json"):
        path = repo.path / rel
        path.write_text(path.read_text() + "\n")
    repo.script(f"{semver}/git-semver", "echo new\n")
    repo.commit("install")
    _, jobs = decide(repo, base)
    assert {n: j["reason"] for n, j in jobs.items() if j["needed"]} == {
        "check-vendored": "3 changed files match paths",
        "check-version": f"its script changed: {semver}/git-semver",
        "check-install": f"taken from {vendored}/jobs.json, which changed"}
    # merging it: only the merge job taken from the changed file
    _, jobs = decide(repo, base, trigger="merge")
    assert [n for n, j in jobs.items() if j["needed"]] == ["release"]


def test_check_verdict_counts_an_included_job(repo):
    setup_included(repo)
    repo.install_tool()
    assert repo.run("generate").returncode == 0
    repo.git("add", "-A")
    repo.git("commit", "-q", "-m", "generate")
    repo.git("branch", "-f", "main", "HEAD")
    repo.write("src/app.py", "x = 2\n")
    repo.commit("change src")
    result = repo.run("check")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PASSED - 1 of 2 jobs needed" in result.stdout
    assert "shared: needed" in result.stdout
