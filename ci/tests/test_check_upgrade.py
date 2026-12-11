"""The whole upgrade check, run against a local stand-in for the packages'
source (tests/standin.py): every baseline, the steps, the proofs, and the
failures seen before, each named by baseline, step and tool."""

import os

import pytest

from tests.conftest import GIT_ENV, git, run_check
from tests.standin import BASELINES, LATEST, PREVIOUS, START, TOOLS, World

FAKE_TOKEN = "ghp_FAKEtoken0123456789abcdefABCDEF0123"
ALL = "git-vendored, git-semver, git-cicd"


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def make_caller(tmp_path, origin=None, name="caller"):
    """A checkout the check runs from, with origin (if given) as its remote."""
    path = tmp_path / name
    path.mkdir()
    git(path, "init", "--quiet", "--initial-branch=main")
    (path / "README.md").write_text("caller\n")
    git(path, "add", "-A")
    git(path, "commit", "--quiet", "-m", "caller")
    if origin:
        git(path, "remote", "add", "origin", origin)
    return path


def clone_caller(tmp_path, world, ref, name="caller", origin=None):
    """A checkout of the stand-in source at ref (its origin the source, or
    the given URL for it)."""
    path = tmp_path / name
    git(tmp_path, "clone", "--quiet", world.url, str(path))
    git(path, "checkout", "--quiet", "--detach", ref)
    if origin:
        git(path, "remote", "set-url", "origin", origin)
    return path


def check(world, caller, tmpdir_env, *args, env=None):
    full = dict(GIT_ENV, TMPDIR=str(tmpdir_env))
    full.update(env or {})
    return run_check("--baselines", str(world.baselines), *args, cwd=caller,
                     env=full)


def snapshot(path):
    """The caller's tree and refs, to compare before and after."""
    files = {str(p.relative_to(path)): p.read_bytes()
             for p in sorted(path.rglob("*")) if p.is_file()
             and "objects" not in p.relative_to(path).parts
             and p.name not in ("index", "FETCH_HEAD", "ORIG_HEAD")}
    refs = git(path, "for-each-ref", "--format=%(refname) %(objectname)")
    return files, refs, git(path, "rev-parse", "HEAD"), \
        git(path, "status", "--porcelain", "--untracked-files=all")


AT_RELEASES = ("every tool is at the expected version: git-vendored 0.2.0 "
               "(git-vendored/), git-semver 0.2.0 (git-semver/), git-cicd "
               "0.2.0 (git-cicd/)")


def test_a_caller_that_is_not_the_source_passes_every_baseline_and_skips_steps_3_and_4(
        tmp_path, world, tmpdir_env):
    caller = make_caller(tmp_path, origin=str(tmp_path / "elsewhere"))
    before = snapshot(caller)
    result = check(world, caller, tmpdir_env)
    out = result.stdout
    assert result.returncode == 0, out
    assert ("is not a checkout of the packages' source; steps 3 and 4 are "
            "skipped") in out
    for name in ("released", "previous"):
        for step in ("as released", "to the commit under test"):
            assert f"[{name}] {step}: skipped: the caller" in out
        assert f"[{name}] to the releases: {AT_RELEASES}" in out
        assert (f"[{name}] to the releases: git-cicd workspace check (no host "
                "read) finds the requirement files valid: "
                ".vendored/pkg/git-cicd/git-host.requires.json, "
                ".vendored/pkg/git-semver/git-host.requires.json") in out
        assert f"baseline {name}: passed" in out
    assert ("[previous] start: install git-vendored 0.1.0, git-semver 0.1.0, "
            "git-cicd 0.1.0 (git-vendored registered)") in out
    assert ("[previous] start: bootstrap git-vendored 0.1.0 (clone "
            "git-vendored/v0.1.0, run its git-vendored/install.sh with "
            "VENDOR_CHECKOUT)") in out
    assert ("[released] start: git-semver is the package git-semver of its "
            "source (tags git-semver/vX.Y.Z)") in out
    assert "git-cicd decide --trigger cron" in out
    assert "check-upgrade: every baseline passed (2)" in out
    assert snapshot(caller) == before
    assert list(tmpdir_env.iterdir()) == []


def test_a_caller_without_an_origin_is_not_the_source(tmp_path, world,
                                                      tmpdir_env):
    caller = make_caller(tmp_path)
    result = check(world, caller, tmpdir_env, "--baseline", "previous")
    assert result.returncode == 0, result.stdout
    assert ("the caller (no origin remote) is not a checkout of the packages' "
            "source") in result.stdout


def test_a_checkout_of_the_source_is_upgraded_to_the_commit_under_test(
        tmp_path, world, tmpdir_env):
    sha = world["git-semver"].unreleased()
    caller = clone_caller(tmp_path, world, sha)
    before = snapshot(caller)
    result = check(world, caller, tmpdir_env)
    out = result.stdout
    assert result.returncode == 0, out
    assert (f"the caller is a checkout of {ALL} (origin {world.url}); the "
            f"commit under test is {sha}") in out
    for name in ("released", "previous"):
        step = f"[{name}] to the commit under test"
        assert (f"{step}: the caller is {ALL}: install them at the commit "
                f"under test {sha}") in out
        assert (f"{step}: run .vendored/install all with VENDORED_OVERRIDES "
                f"naming {ALL} at {sha}") in out
        assert (f"{step}: expect {ALL} at the commit under test") in out
        assert (f"{step}: every tool is at the expected version: "
                + ", ".join(f"{tool} at {sha}" for tool in TOOLS)) in out
        assert f"{step}: git status is clean" in out
        assert f"baseline {name}: passed" in out
    assert "GIT_DEPS_OVERRIDES" not in out
    assert snapshot(caller) == before
    assert list(tmpdir_env.iterdir()) == []


@pytest.mark.parametrize("form", [
    "file://{path}", "file://{path}/", "{path}.git", "file://{path}.git"])
def test_the_origin_matches_the_source_in_any_form(tmp_path, world, tmpdir_env,
                                                   form):
    sha = world["git-semver"].unreleased()
    caller = clone_caller(tmp_path, world, sha,
                          origin=form.format(path=world.url))
    result = check(world, caller, tmpdir_env, "--baseline", "released")
    assert result.returncode == 0, result.stdout
    assert f"the caller is a checkout of {ALL}" in result.stdout


def test_cicd_head_is_preferred_over_head(tmp_path, world, tmpdir_env):
    tool = world["git-cicd"]
    first = tool.unreleased(branch="first")
    second = tool.unreleased(branch="second", knobs={"second": True})
    assert first != second
    caller = clone_caller(tmp_path, world, first)
    git(caller, "fetch", "--quiet", "origin", "second")
    result = check(world, caller, tmpdir_env, "--baseline", "released",
                   env={"CICD_HEAD": second})
    assert result.returncode == 0, result.stdout
    assert f"the commit under test is {second}" in result.stdout
    assert f"git-cicd at {second}" in result.stdout


def test_a_commit_under_test_not_reachable_from_the_source_could_not_be_checked(
        tmp_path, world, tmpdir_env):
    caller = clone_caller(tmp_path, world, "main")
    git(caller, "commit", "--quiet", "--allow-empty", "-m", "local only")
    sha = git(caller, "rev-parse", "HEAD")
    result = check(world, caller, tmpdir_env, "--baseline", "released")
    out = result.stdout
    assert result.returncode == 1, out
    assert ('COULD NOT BE CHECKED: baseline released, step "to the commit '
            f'under test", tool {ALL}: the commit under test {sha} could not '
            f"be fetched from {world.url} (it must be reachable from the "
            "source)") in out
    assert "not our ref" in out
    assert ('baseline released: could not be checked at step "to the commit '
            f'under test", tool {ALL}') in out
    assert list(tmpdir_env.iterdir()) == []


# ── The failures seen before ────────────────────────────────────────────────

def test_an_install_that_leaves_workflows_not_matching_the_config_is_caught(
        tmp_path, tmpdir_env):
    world = World(tmp_path, knobs={
        ("git-cicd", "0.2.0"): {"format": "2", "no_regenerate": True},
        ("git-vendored", "0.2.0"): {"regenerates": False}})
    result = check(world, make_caller(tmp_path), tmpdir_env)
    out = result.stdout
    assert result.returncode == 1, out
    assert ('FAILED: baseline previous, step "to the releases", tool '
            "git-cicd: git-cicd generate changed the tree") in out
    assert ('baseline previous: failed at step "to the releases", tool '
            "git-cicd") in out
    assert "  command: " in out and "git-cicd generate" in out
    assert "    |  M .github/workflows/git-cicd-open.yml" in out
    # The released baseline starts at 0.2.0, whose install never ran generate
    # over a config it changed: it passes.
    assert "baseline released: passed" in out
    assert "check-upgrade: 1 of 2 baselines did not pass" in out
    assert list(tmpdir_env.iterdir()) == []


def test_all_failing_on_another_packages_config_is_caught(tmp_path,
                                                          tmpdir_env):
    world = World(tmp_path, knobs={
        ("git-vendored", "0.2.0"): {"crash_on_cicd_config": True}})
    result = check(world, make_caller(tmp_path), tmpdir_env, "--baseline",
                   "previous")
    out = result.stdout
    assert result.returncode == 1, out
    assert ('FAILED: baseline previous, step "to the releases", tool '
            "git-vendored: .vendored/install all failed") in out
    assert "KeyError: 'vendors'" in out
    assert list(tmpdir_env.iterdir()) == []


def test_an_installer_that_cannot_install_the_next_version_is_caught(
        tmp_path, tmpdir_env):
    # The git-vendored handed the update over to cannot update an installed
    # vendor; a baseline already at the newest releases updates nothing.
    world = World(tmp_path, knobs={
        ("git-vendored", "0.2.0"): {"fails_on_update": True}})
    world.write_baselines({"old": START, "newest": LATEST})
    result = check(world, make_caller(tmp_path), tmpdir_env)
    out = result.stdout
    assert result.returncode == 1, out
    assert ('FAILED: baseline old, step "to the releases", tool '
            "git-vendored: .vendored/install all failed") in out
    assert "::error::Cannot access repo" in out
    assert "baseline newest: passed" in out


# ── Other failures the proofs catch ─────────────────────────────────────────

def test_a_package_left_behind_by_all_is_named(tmp_path, tmpdir_env):
    world = World(tmp_path, knobs={
        ("git-vendored", "0.2.0"): {"skip_vendors": ["git-cicd"]}})
    result = check(world, make_caller(tmp_path), tmpdir_env, "--baseline",
                   "previous")
    assert result.returncode == 1
    assert ('FAILED: baseline previous, step "to the releases", tool '
            "git-cicd: 1 tool(s) left behind: git-cicd is at 0.1.0, not the "
            "expected 0.2.0") in result.stdout


def test_a_second_install_all_that_changes_the_repository_fails(tmp_path,
                                                                tmpdir_env):
    world = World(tmp_path, knobs={
        ("git-vendored", "0.2.0"): {"touch_on_all": True}})
    result = check(world, make_caller(tmp_path), tmpdir_env, "--baseline",
                   "released")
    assert result.returncode == 1
    assert ('FAILED: baseline released, step "to the releases", tool '
            "git-vendored: a second .vendored/install all changed the "
            "repository") in result.stdout
    assert "    | ?? .vendored/last-run" in result.stdout or \
        "    |  M .vendored/last-run" in result.stdout


def test_an_override_installed_without_the_override_line_fails(tmp_path,
                                                               tmpdir_env):
    world = World(tmp_path)
    # The commit under test's git-vendored installs the others without
    # saying so.
    sha = world["git-vendored"].unreleased(knobs={"no_override_line": True})
    result = check(world, clone_caller(tmp_path, world, sha), tmpdir_env,
                   "--baseline", "released")
    assert result.returncode == 1
    assert ('FAILED: baseline released, step "to the commit under test", '
            "tool git-vendored: git-vendored printed no override line for "
            "git-semver, git-cicd ('<name>: installing override ...')"
            ) in result.stdout


def test_an_override_that_installed_the_release_fails(tmp_path, tmpdir_env):
    world = World(tmp_path)
    sha = world["git-vendored"].unreleased(knobs={"fake_override": True})
    result = check(world, clone_caller(tmp_path, world, sha), tmpdir_env,
                   "--baseline", "released")
    out = result.stdout
    assert result.returncode == 1
    assert ('FAILED: baseline released, step "to the commit under test", tool '
            "git-semver, git-cicd: 2 tool(s) left behind: git-semver's "
            "manifest holds commit") in out
    assert f"not the commit under test {sha}" in out


def test_a_vendor_check_failure_on_an_install_commit_is_named(tmp_path,
                                                              tmpdir_env):
    world = World(tmp_path)
    # git-semver 0.3.0's install.sh also rewrites git-cicd's installed script.
    tool = world["git-semver"]
    script = world.path / "git-semver" / "install.sh"
    script.write_text(script.read_text()
                      + 'echo "# changed" >> .vendored/pkg/git-cicd/git-cicd\n')
    git(world.path, "commit", "--quiet", "-am", "breaks git-cicd")
    git(world.path, "tag", "git-semver/v0.3.0")
    assert tool.newest() == "0.3.0"
    # git-vendored at its newest release has nothing to update in itself,
    # so the install commit holds git-semver alone.
    world.write_baselines({"one": {"git-vendored": "latest",
                                   "git-semver": "0.2.0",
                                   "git-cicd": "latest"}})
    result = check(world, make_caller(tmp_path), tmpdir_env)
    out = result.stdout
    assert result.returncode == 1, out
    assert "as a pull request from chore/install-git-semver-v0.3.0" in out
    assert ('FAILED: baseline one, step "to the releases", tool git-vendored: '
            ".vendored/check failed") in out
    assert "git-cicd: .vendored/pkg/git-cicd/git-cicd" in out


# ── Where a baseline's versions do not support everything ──────────────────

def test_the_scratch_config_has_only_the_triggers_the_baseline_git_cicd_takes(
        tmp_path, tmpdir_env):
    world = World(tmp_path, knobs={
        ("git-cicd", "0.1.0"): {"triggers": ["open", "merge"]}})
    result = check(world, make_caller(tmp_path), tmpdir_env, "--baseline",
                   "previous")
    assert result.returncode == 0, result.stdout
    assert ("[previous] start: write a git-cicd config with a job on open, "
            "merge, including") in result.stdout


def test_a_git_cicd_that_takes_none_of_the_jobs_keeps_its_own_config(
        tmp_path, tmpdir_env):
    world = World(tmp_path, knobs={("git-cicd", "0.1.0"): {"triggers": []}})
    result = check(world, make_caller(tmp_path), tmpdir_env, "--baseline",
                   "previous")
    assert result.returncode == 0, result.stdout
    assert "the installed git-cicd takes none of the scratch jobs" in \
        result.stdout


# ── Sources ─────────────────────────────────────────────────────────────────

def test_an_unreachable_source_could_not_be_checked_and_every_baseline_runs(
        tmp_path, world, tmpdir_env):
    world.write_baselines(BASELINES,
                          sources={"git-semver": str(tmp_path / "no-such")})
    result = check(world, make_caller(tmp_path), tmpdir_env)
    out = result.stdout
    assert result.returncode == 1, out
    for name in BASELINES:
        assert (f'COULD NOT BE CHECKED: baseline {name}, step "start", tool '
                f"git-semver: {tmp_path / 'no-such'} could not be read") in out
        assert (f'baseline {name}: could not be checked at step "start", '
                "tool git-semver") in out
    assert "check-upgrade: 2 of 2 baselines did not pass" in out


def test_a_baseline_version_with_no_tag_fails_naming_it(tmp_path, world,
                                                        tmpdir_env):
    world.write_baselines({"typo": dict(START, **{"git-semver": "9.9.9"})})
    result = check(world, make_caller(tmp_path), tmpdir_env)
    assert result.returncode == 1
    assert ('FAILED: baseline typo, step "start", tool git-semver: git-semver '
            "9.9.9 has no tag in") in result.stdout
    assert "(series git-semver/vX.Y.Z)" in result.stdout


def test_a_series_with_no_version_tag_fails(tmp_path, world, tmpdir_env):
    world.write_baselines({"b": dict(START, **{"git-semver": "latest"})},
                          packages={"git-semver": "nothing"})
    result = check(world, make_caller(tmp_path), tmpdir_env)
    assert result.returncode == 1
    assert (f"tool git-semver: {world.url} has no version tag in the series "
            "nothing/vX.Y.Z") in result.stdout


def test_a_git_vendored_tag_that_cannot_be_cloned_could_not_be_checked(
        tmp_path, world, tmpdir_env):
    # The tag is listed, but it names a blob: no branch can be cloned at it.
    other = tmp_path / "other"
    git(tmp_path, "clone", "--quiet", "--mirror", world.url, str(other))
    blob = git(other, "rev-parse", "HEAD:.vendored/configs/git-semver.json")
    git(other, "tag", "-f", "git-vendored/v0.1.0", blob)
    world.write_baselines({"b": START}, sources={"git-vendored": str(other)})
    result = check(world, make_caller(tmp_path), tmpdir_env)
    assert result.returncode == 1, result.stdout
    assert ('COULD NOT BE CHECKED: baseline b, step "start", tool '
            f"git-vendored: {other} could not be read") in result.stdout


# ── Tokens ──────────────────────────────────────────────────────────────────

def test_no_token_in_the_environment_is_printed(tmp_path, world, tmpdir_env):
    caller = make_caller(
        tmp_path, origin=f"https://user:{FAKE_TOKEN}@example.invalid/x/y.git")
    result = check(world, caller, tmpdir_env, "--baseline", "released", env={
        "GITHUB_TOKEN": FAKE_TOKEN, "CICD_WRITE_TOKEN": FAKE_TOKEN + "w",
        "CICD_READ_TOKEN": FAKE_TOKEN + "r", "GH_TOKEN": FAKE_TOKEN + "g"})
    assert result.returncode == 0, result.stdout
    assert "FAKE" not in result.stdout + result.stderr
    assert "(origin https://example.invalid/x/y.git)" in result.stdout


def test_a_failure_output_holding_a_token_is_redacted(tmp_path, tmpdir_env):
    world = World(tmp_path, knobs={
        ("git-vendored", "0.2.0"): {"crash_on_cicd_config": True}})
    # A token value that also appears in what a command prints.
    result = check(world, make_caller(tmp_path), tmpdir_env, "--baseline",
                   "previous", env={"GH_TOKEN": "vendors"})
    assert result.returncode == 1
    assert "KeyError: '***'" in result.stdout
    assert "vendors" not in result.stdout


def test_no_token_or_gh_reaches_a_scratch_repository(tmp_path, tmpdir_env):
    # Every installer refuses to run when it is given a token, and a gh on
    # PATH fails loudly: every baseline still passes, with every token set.
    world = World(tmp_path, knobs={
        ("git-vendored", version): {"refuses_tokens": True}
        for version in ("0.1.0", "0.2.0")})
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "gh").write_text("#!/bin/sh\necho gh was run >&2\nexit 1\n")
    (bindir / "gh").chmod(0o755)
    sha = world["git-vendored"].unreleased(knobs={"refuses_tokens": True})
    result = check(world, clone_caller(tmp_path, world, sha), tmpdir_env, env={
        "GITHUB_TOKEN": FAKE_TOKEN, "GH_TOKEN": FAKE_TOKEN + "g",
        "CICD_WRITE_TOKEN": FAKE_TOKEN + "w",
        "CICD_READ_TOKEN": FAKE_TOKEN + "r",
        "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}"})
    out = result.stdout
    assert result.returncode == 0, out
    assert "check-upgrade: every baseline passed (2)" in out
    assert "gh was run" not in out and "FAKE" not in out


# ── Options ─────────────────────────────────────────────────────────────────

def test_baseline_limits_the_run_to_one(tmp_path, world, tmpdir_env):
    result = check(world, make_caller(tmp_path), tmpdir_env, "--baseline",
                   "previous")
    assert result.returncode == 0, result.stdout
    assert "baselines: previous (from" in result.stdout
    assert "[released]" not in result.stdout
    assert "check-upgrade: every baseline passed (1)" in result.stdout


def test_an_unknown_baseline_exits_2_listing_the_known_ones(tmp_path, world,
                                                            tmpdir_env):
    result = check(world, make_caller(tmp_path), tmpdir_env, "--baseline",
                   "olde")
    assert result.returncode == 2
    assert ("check-upgrade: unknown baseline 'olde' (known: released, "
            "previous)") in result.stdout
    assert list(tmpdir_env.iterdir()) == []


def test_the_environment_variable_names_the_baselines_file(tmp_path, world,
                                                           tmpdir_env):
    caller = make_caller(tmp_path)
    full = dict(GIT_ENV, TMPDIR=str(tmpdir_env),
                CHECK_UPGRADE_BASELINES=str(world.baselines))
    result = run_check("--baseline", "released", cwd=caller, env=full)
    assert result.returncode == 0, result.stdout
    assert f"(from {world.baselines})" in result.stdout


def test_the_old_environment_variable_is_not_read(tmp_path, world,
                                                  tmpdir_env):
    world.write_baselines({"only-here": START})
    full = dict(GIT_ENV, TMPDIR=str(tmpdir_env),
                UPGRADE_CHECK_BASELINES=str(world.baselines))
    result = run_check("--baseline", "only-here", cwd=make_caller(tmp_path),
                       env=full)
    # The shipped file is read (and nothing is fetched: the baseline is
    # refused first).
    assert result.returncode == 2
    assert ("check-upgrade: unknown baseline 'only-here' (known: released, "
            "previous)") in result.stdout


def test_the_option_wins_over_the_environment_variable(tmp_path, world,
                                                       tmpdir_env):
    caller = make_caller(tmp_path)
    other = tmp_path / "other.json"
    other.write_text("not json")
    result = check(world, caller, tmpdir_env, "--baseline", "released",
                   env={"CHECK_UPGRADE_BASELINES": str(other)})
    assert result.returncode == 0, result.stdout
    result = run_check("--baselines", str(other), cwd=caller,
                       env=dict(GIT_ENV, TMPDIR=str(tmpdir_env),
                                CHECK_UPGRADE_BASELINES=str(world.baselines)))
    assert result.returncode == 2
    assert "is not valid JSON" in result.stdout


def test_a_temporary_directory_inside_the_caller_is_refused(tmp_path, world):
    caller = make_caller(tmp_path)
    inside = caller / "tmp"
    inside.mkdir()
    result = check(world, caller, inside)
    assert result.returncode == 2
    assert "is inside the caller" in result.stdout
    assert list(inside.iterdir()) == []


def test_a_bootstrap_that_fails_is_named(tmp_path, tmpdir_env):
    world = World(tmp_path, knobs={
        ("git-vendored", "0.1.0"): {"bootstrap_fails": True}})
    result = check(world, make_caller(tmp_path), tmpdir_env, "--baseline",
                   "previous")
    assert result.returncode == 1
    assert ('FAILED: baseline previous, step "start", tool git-vendored: the '
            "bootstrap failed") in result.stdout
    assert "cannot install (stand-in knob bootstrap_fails)" in result.stdout


# ── Labels: the release an update installs ──────────────────────────────────

@pytest.mark.parametrize("name", ["defect", "eol"])
def test_a_labelled_newest_release_is_not_expected(tmp_path, tmpdir_env, name):
    world = World(tmp_path)
    # A name the check does not know rules nothing out.
    world.label({"git-semver/v0.2.0": [name], "git-cicd/v0.2.0": ["note"]})
    world.write_baselines({"b": START})
    result = check(world, make_caller(tmp_path), tmpdir_env)
    out = result.stdout
    assert result.returncode == 0, out
    assert ("[b] to the releases: expect git-vendored at the newest release no "
            "label rules out, chosen by git-vendored 0.1.0; the other "
            "packages at the newest release no label rules out, updated by "
            "git-vendored 0.2.0") in out
    assert ("[b] to the releases: every tool is at the expected version: "
            "git-vendored 0.2.0 (git-vendored/), git-semver 0.1.0 "
            "(git-semver/), git-cicd 0.2.0 (git-cicd/)") in out


def test_an_installer_that_installs_a_labelled_release_is_caught(tmp_path,
                                                                 tmpdir_env):
    world = World(tmp_path, knobs={
        ("git-vendored", "0.2.0"): {"ignores_labels": True}})
    world.label({"git-cicd/v0.2.0": ["defect"]})
    world.write_baselines({"b": START})
    result = check(world, make_caller(tmp_path), tmpdir_env)
    assert result.returncode == 1, result.stdout
    assert ('FAILED: baseline b, step "to the releases", tool git-cicd: '
            "1 tool(s) left behind: git-cicd is at 0.2.0, not the expected "
            "0.1.0") in result.stdout


def test_a_labels_file_of_format_2_could_not_be_checked(tmp_path, tmpdir_env):
    world = World(tmp_path)
    world.label({}, text='{"format": 2, "versions": {}}\n')
    world.write_baselines({"b": START})
    result = check(world, make_caller(tmp_path), tmpdir_env)
    out = result.stdout
    assert result.returncode == 1, out
    # Named versions are looked up in the labels at the start.
    assert ('COULD NOT BE CHECKED: baseline b, step "start", tool '
            f"git-vendored: release-labels.json of {world.url} cannot be "
            "read: it has format 2; the check reads format 1") in out


# ── The requirement files ───────────────────────────────────────────────────

@pytest.mark.parametrize("knobs, message", [
    ({"bad_requires": True}, "(it exited 2)"),
    ({"no_json": True},
     "(it exited 3; it did not gather .vendored/pkg/git-cicd/"),
    ({"gathers_nothing": True},
     "(it exited 0; it did not gather "
     ".vendored/pkg/git-cicd/git-host.requires.json; it did not gather "
     ".vendored/pkg/git-semver/git-host.requires.json)"),
])
def test_a_workspace_check_that_does_not_prove_fails(tmp_path, tmpdir_env,
                                                     knobs, message):
    world = World(tmp_path, knobs={("git-cicd", "0.2.0"): knobs})
    result = check(world, make_caller(tmp_path), tmpdir_env, "--baseline",
                   "released")
    assert result.returncode == 1, result.stdout
    assert ('FAILED: baseline released, step "to the releases", tool '
            "git-cicd: git-cicd workspace check did not find the installed "
            "requirement files valid " + message) in result.stdout


def test_a_step_with_no_install_commit_says_so(tmp_path, tmpdir_env):
    world = World(tmp_path)
    result = check(world, make_caller(tmp_path), tmpdir_env, "--baseline",
                   "released")
    assert result.returncode == 0, result.stdout
    assert ("[released] to the releases: .vendored/check: no install commit to "
            "check (nothing changed)") in result.stdout


# ── A registered git-vendored, and previous ─────────────────────────────────

def test_a_git_vendored_passes_registered_or_not(tmp_path, tmpdir_env):
    world = World(tmp_path)
    world.write_baselines({"unregistered": START,
                           "registered": dict(START, registered=True)})
    result = check(world, make_caller(tmp_path), tmpdir_env)
    out = result.stdout
    assert result.returncode == 0, out
    for name in ("unregistered", "registered"):
        assert f"[{name}] to the releases: {AT_RELEASES}" in out
        assert f"baseline {name}: passed" in out
    assert ("[registered] start: register git-vendored: the installed "
            "installer updates git-vendored by name at its own version "
            "0.1.0") in out
    assert "[unregistered] start: register" not in out


def test_a_package_with_one_release_starts_previous_at_it(tmp_path,
                                                          tmpdir_env):
    world = World(tmp_path, versions={"git-cicd": ["0.1.0"]})
    world.write_baselines({"previous": dict(PREVIOUS, registered=True)})
    result = check(world, make_caller(tmp_path), tmpdir_env)
    out = result.stdout
    assert result.returncode == 0, out
    assert ("[previous] start: note: git-cicd has only one release no label "
            "rules out (0.1.0), so there is no release before the newest: the "
            "baseline starts it at that one") in out
    assert "note: git-semver has only one release" not in out


def test_a_registration_that_leaves_no_registry_fails(tmp_path, tmpdir_env):
    world = World(tmp_path, knobs={("git-vendored", "0.1.0"):
                                   {"no_registry": True}})
    world.write_baselines({"b": dict(START, registered=True)})
    result = check(world, make_caller(tmp_path), tmpdir_env)
    assert result.returncode == 1, result.stdout
    assert ('FAILED: baseline b, step "start", tool git-vendored: git-vendored '
            "is not registered (no .vendored/manifests/git-vendored.registry) "
            "after updating it by name") in result.stdout
