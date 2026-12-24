"""Step 3, "as released": the release the commit under test would become,
rehearsed from a local stand-in source the check builds and tags itself.
Stand-in installers and source built in the test (tests/standin.py); no
network, no token."""

import json

import pytest

from tests.conftest import git
from tests.standin import World
from tests.test_check_upgrade import ALL, check, clone_caller

STEP = "as released"
UNCHANGED = {
    "git-vendored": "git-vendored/VERSION 0.2.0 is the newest tag "
                    "git-vendored/v0.2.0",
    "git-semver": "git-semver/VERSION 0.2.0 is the newest tag "
                  "git-semver/v0.2.0",
    "git-cicd": "git-cicd/VERSION 0.2.0 is the newest tag git-cicd/v0.2.0",
    "git-docs": "git-docs/VERSION 0.2.0 is the newest tag git-docs/v0.2.0",
}


def refs(path):
    return git(path, "for-each-ref", "--format=%(refname) %(objectname)")


def test_a_release_every_installer_can_take_passes_as_released(
        tmp_path, tmpdir_env):
    world = World(tmp_path)
    sha = world["git-semver"].unreleased(version="0.3.0")
    caller = clone_caller(tmp_path, world, sha)
    before = (refs(caller), refs(world.path))
    result = check(world, caller, tmpdir_env)
    out = result.stdout
    assert result.returncode == 0, out
    for name in ("released", "previous"):
        assert (f"[{name}] {STEP}: the commit under test would release "
                "git-semver/v0.3.0 (no VERSION; "
                f"{UNCHANGED['git-vendored']}; git-semver/VERSION 0.3.0, "
                "newest tag git-semver/v0.2.0: would release "
                f"git-semver/v0.3.0; {UNCHANGED['git-cicd']}; "
                f"{UNCHANGED['git-docs']}): a local copy "
                f"of {world.url} at {sha} carries it, reached by git in "
                "place of the source; nothing is tagged or pushed anywhere "
                "real") in out
        assert (f"[{name}] {STEP}: run .vendored/install all with no override "
                "(as the update job does the day the release is tagged)") in out
        assert (f"[{name}] {STEP}: every tool is at the expected version: "
                "git-vendored 0.2.0 (git-vendored/), git-semver 0.3.0 "
                "(git-semver/), git-cicd 0.2.0 (git-cicd/), git-docs 0.2.0 "
                "(git-docs/)") in out
        assert (f"[{name}] {STEP}: .vendored/check on") in out
        assert "as a pull request from chore/install-git-semver-v0.3.0" in out
        # The step comes after "to the releases" and before "to the commit
        # under test", which still runs from there with its override.
        assert out.index(f"[{name}] to the releases: git status is clean") \
            < out.index(f"[{name}] {STEP}: git status is clean") \
            < out.index(f"[{name}] to the commit under test: git status is "
                        "clean")
        assert f"baseline {name}: passed" in out
    assert "VENDORED_OVERRIDES" not in out[out.index(f"[previous] {STEP}"):
                                           out.index("[previous] to the "
                                                     "commit")]
    # Nothing was tagged or pushed in the caller or its source.
    assert (refs(caller), refs(world.path)) == before
    assert "git-semver/v0.3.0" not in git(world.path, "tag", "--list")
    assert list(tmpdir_env.iterdir()) == []


def test_a_package_whose_installer_fails_on_the_tag_fails_as_released(
        tmp_path, tmpdir_env):
    world = World(tmp_path)
    # The same package, raising its version: its install.sh cannot install
    # it from the would-be release's tag.
    sha = world["git-semver"].unreleased(version="0.3.0",
                                         knobs={"fails_on_tag": True})
    result = check(world, clone_caller(tmp_path, world, sha), tmpdir_env,
                   "--baseline", "previous")
    out = result.stdout
    assert result.returncode == 1, out
    assert (f'FAILED: baseline previous, step "as released", tool {ALL}: '
            ".vendored/install all failed on the would-be release "
            "(git-semver/v0.3.0)") in out
    assert ("cannot install from the tag git-semver/v0.3.0 (stand-in knob "
            "fails_on_tag)") in out
    assert f'baseline previous: failed at step "as released", tool {ALL}' in out


def test_the_commit_that_fails_on_the_tag_passes_to_the_commit_under_test(
        tmp_path, tmpdir_env):
    # The same knob, the version not raised: "as released" is not run, and
    # "to the commit under test" (an override, from a commit, not a tag)
    # passes: only the rehearsal finds the failure above.
    world = World(tmp_path)
    sha = world["git-semver"].unreleased(knobs={"fails_on_tag": True})
    result = check(world, clone_caller(tmp_path, world, sha), tmpdir_env,
                   "--baseline", "previous")
    out = result.stdout
    assert result.returncode == 0, out
    assert (f"[previous] {STEP}: skipped: the commit under test would release "
            "nothing (no VERSION; " + "; ".join(UNCHANGED.values()) + ")"
            ) in out
    assert ("[previous] to the commit under test: every tool is at the "
            f"expected version: git-vendored at {sha}, git-semver at {sha}"
            ) in out
    assert "baseline previous: passed" in out


def test_a_version_behind_the_newest_tag_would_release_nothing(tmp_path,
                                                               tmpdir_env):
    world = World(tmp_path)
    sha = world["git-cicd"].unreleased(version="0.1.5")
    result = check(world, clone_caller(tmp_path, world, sha), tmpdir_env,
                   "--baseline", "previous")
    out = result.stdout
    assert result.returncode == 0, out
    assert (f"[previous] {STEP}: skipped: the commit under test would release "
            "nothing (") in out
    assert "git-cicd/VERSION 0.1.5 is behind the newest tag git-cicd/v0.2.0" \
        in out
    assert "would release git" not in out
    assert "baseline previous: passed" in out


def test_a_root_and_a_package_released_together_carry_both_tags(
        tmp_path, tmpdir_env):
    world = World(tmp_path)
    sha = world["git-semver"].unreleased(version="0.3.0",
                                         files={"VERSION": "0.1.0\n"})
    result = check(world, clone_caller(tmp_path, world, sha), tmpdir_env,
                   "--baseline", "previous")
    out = result.stdout
    assert result.returncode == 0, out
    assert (f"[previous] {STEP}: the commit under test would release v0.1.0, "
            "git-semver/v0.3.0 (VERSION 0.1.0, newest tag none: would release "
            "v0.1.0; ") in out
    assert "carries them, reached by git" in out
    assert (f"[previous] {STEP}: every tool is at the expected version: "
            "git-vendored 0.2.0 (git-vendored/), git-semver 0.3.0") in out


def test_every_package_released_together(tmp_path, tmpdir_env):
    world = World(tmp_path)
    world["git-vendored"].commit("0.3.0")
    world["git-semver"].commit("0.3.0")
    sha = world["git-cicd"].commit("0.3.0")
    result = check(world, clone_caller(tmp_path, world, sha), tmpdir_env,
                   "--baseline", "released")
    out = result.stdout
    assert result.returncode == 0, out
    assert (f"[released] {STEP}: the commit under test would release "
            "git-vendored/v0.3.0, git-semver/v0.3.0, git-cicd/v0.3.0") in out
    # The installed installer hands the update over to the would-be
    # release, found through the stand-in.
    assert (f"[released] {STEP}: every tool is at the expected version: "
            "git-vendored 0.3.0 (git-vendored/), git-semver 0.3.0 "
            "(git-semver/), git-cicd 0.3.0 (git-cicd/)") in out
    assert "baseline released: passed" in out


def test_git_vendored_rehearses_its_own_release(tmp_path, tmpdir_env):
    world = World(tmp_path)
    sha = world["git-vendored"].unreleased(version="0.3.0")
    result = check(world, clone_caller(tmp_path, world, sha), tmpdir_env)
    out = result.stdout
    assert result.returncode == 0, out
    for name in ("released", "previous"):
        assert (f"[{name}] {STEP}: every tool is at the expected version: "
                "git-vendored 0.3.0 (git-vendored/)") in out
        assert f"baseline {name}: passed" in out


def test_a_version_file_that_is_not_a_version_fails_the_rehearsal(
        tmp_path, tmpdir_env):
    world = World(tmp_path)
    sha = world["git-cicd"].unreleased(files={"git-cicd/VERSION": "next\n"})
    result = check(world, clone_caller(tmp_path, world, sha), tmpdir_env)
    out = result.stdout
    assert result.returncode == 1, out
    for name in ("released", "previous"):
        assert (f'FAILED: baseline {name}, step "as released", tool {ALL}: '
                "the release could not be rehearsed: git-cicd/VERSION holds "
                "'next', not a valid X.Y.Z version, so git-semver's release "
                "would fail") in out
    assert "check-upgrade: 2 of 2 baselines did not pass" in out


def test_a_commit_the_caller_does_not_have_is_read_from_the_copy(
        tmp_path, tmpdir_env):
    # CICD_HEAD names a commit of the source the caller has not fetched.
    world = World(tmp_path)
    caller = clone_caller(tmp_path, world, "main")
    sha = world["git-cicd"].unreleased(version="0.3.0", branch="later")
    result = check(world, caller, tmpdir_env, "--baseline", "previous",
                   env={"CICD_HEAD": sha})
    out = result.stdout
    assert result.returncode == 0, out
    assert (f"[previous] {STEP}: the commit under test would release "
            "git-cicd/v0.3.0") in out
    assert "git-cicd 0.3.0 (git-cicd/)" in out


def test_a_copy_that_cannot_be_built_fails_every_baseline(tmp_path,
                                                          tmpdir_env):
    # A commit neither the caller nor the source has: no copy can be made.
    world = World(tmp_path)
    caller = clone_caller(tmp_path, world, "main")
    absent = "1" * 40
    result = check(world, caller, tmpdir_env, env={"CICD_HEAD": absent})
    out = result.stdout
    assert result.returncode == 1, out
    for name in ("released", "previous"):
        assert (f'FAILED: baseline {name}, step "as released", tool {ALL}: '
                f"the release could not be rehearsed: {world.url} or the "
                f"commit under test {absent} could not be fetched") in out


SEMVER_CONFIG = ".vendored/configs/git-semver.json"


@pytest.mark.parametrize("config", [
    {"version_file": "VERSION", "_vendor": {"ignored": True},
     "changelog": {"enabled": False},
     "git-semver": {"version_file": "git-semver/VERSION"}},
])
def test_only_the_components_of_the_semver_config_are_rehearsed(
        tmp_path, tmpdir_env, config):
    world = World(tmp_path)
    sha = world["git-semver"].unreleased(version="0.3.0", files={
        SEMVER_CONFIG: json.dumps(config) + "\n"})
    result = check(world, clone_caller(tmp_path, world, sha), tmpdir_env,
                   "--baseline", "previous")
    out = result.stdout
    assert result.returncode == 0, out
    assert (f"[previous] {STEP}: the commit under test would release "
            "git-semver/v0.3.0 (no VERSION; git-semver/VERSION 0.3.0, newest "
            "tag git-semver/v0.2.0: would release git-semver/v0.3.0)") in out


# ── A package the repository does not have yet ──────────────────────────────

def test_a_packages_first_release_is_added_as_released(tmp_path, tmpdir_env):
    """git-docs has no release at all; the commit under test holds its first
    version. The repository starts without it and adds it from the would-be
    tag, with the job it ships."""
    world = World(tmp_path, versions={"git-docs": []})
    sha = world["git-docs"].unreleased(version="0.1.0")
    result = check(world, clone_caller(tmp_path, world, sha), tmpdir_env,
                   "--baseline", "released")
    out = result.stdout
    assert result.returncode == 0, out
    assert ("[released] start: note: the baseline starts without git-docs, "
            "which a later step adds") in out
    assert "git-docs" not in out[out.index("[released] to the releases: exp"):
                                 out.index(f"[released] {STEP}")]
    assert "newest tag none: would release git-docs/v0.1.0" in out
    assert (f"[released] {STEP}: add git-docs, which the repository does not "
            "have, with .vendored/install, and take its jobs") in out
    assert "as a pull request from chore/install-git-docs-v0.1.0" in out
    assert "git-docs 0.1.0 (git-docs/)" in out
    # installed there, it is updated like the others in the last step
    last = out[out.index("[released] to the commit under test"):]
    assert "add git-docs" not in last and f"git-docs at {sha}" in last


def test_a_package_that_cannot_be_added_fails(tmp_path, tmpdir_env):
    world = World(tmp_path)
    sha = world["git-docs"].unreleased(
        files={"git-docs/install.sh": "echo no such luck\nexit 1\n"})
    result = check(world, clone_caller(tmp_path, world, sha), tmpdir_env,
                   "--baseline", "released")
    assert result.returncode == 1
    assert ('FAILED: baseline released, step "to the commit under test", '
            "tool git-vendored: adding git-docs failed") in result.stdout
    assert "no such luck" in result.stdout
