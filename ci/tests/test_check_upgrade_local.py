"""--local (or CHECK_UPGRADE_LOCAL=1): steps 3 and 4 read the commit under
test from the caller's checkout, so a commit that is not pushed can be
proved. Stand-in source and caller built in the test (tests/standin.py); no
network."""

import subprocess

import pytest

from tests.conftest import GIT_ENV, check_upgrade as uc, git
from tests.standin import START, World
from tests.test_check_upgrade import (ALL, FAKE_TOKEN, check, clone_caller,
                                      make_caller)

TOKENS = {"GITHUB_TOKEN": FAKE_TOKEN, "GH_TOKEN": FAKE_TOKEN + "g",
          "CICD_WRITE_TOKEN": FAKE_TOKEN + "w",
          "CICD_READ_TOKEN": FAKE_TOKEN + "r"}


def local_commit(tmp_path, world, version=None):
    """A checkout of the source with a commit of its own, not in the
    source (as an unpushed commit is): the package git-semver changed, its
    VERSION raised to version when given."""
    caller = clone_caller(tmp_path, world, "main")
    home = caller / "git-semver"
    (home / "git-semver").write_text((home / "git-semver").read_text()
                                     + "# changed, not pushed\n")
    if version:
        (home / "VERSION").write_text(version + "\n")
    git(caller, "commit", "--quiet", "-am", "not pushed")
    return caller, git(caller, "rev-parse", "HEAD")


@pytest.mark.parametrize("how", ["option", "environment"])
def test_an_unpushed_commit_could_not_be_checked_and_passes_with_local(
        tmp_path, tmpdir_env, how):
    world = World(tmp_path)
    caller, sha = local_commit(tmp_path, world)
    before = git(world.path, "for-each-ref",
                 "--format=%(refname) %(objectname)")

    result = check(world, caller, tmpdir_env, "--baseline", "released",
                   env=TOKENS)
    out = result.stdout
    assert result.returncode == 1, out
    assert ('COULD NOT BE CHECKED: baseline released, step "to the commit '
            f'under test", tool {ALL}: the commit under test {sha} could not '
            "be fetched") in out
    assert "not our ref" in out

    args, env = (["--local"], {}) if how == "option" else \
        ([], {"CHECK_UPGRADE_LOCAL": "1"})
    result = check(world, caller, tmpdir_env, "--baseline", "released", *args,
                   env=dict(TOKENS, **env))
    out = result.stdout
    assert result.returncode == 0, out
    assert out.count("--local: steps 3 and 4 read the commit under test from "
                     "the local checkout (a bare copy of it with the tags of "
                     f"{world.url}, reached by git in place of the source); "
                     "steps 1 and 2 read the source") == 1
    assert ("[released] to the commit under test: every tool is at the "
            "expected version: " + ", ".join(
                f"{tool} at {sha}" for tool in ("git-vendored", "git-semver",
                                                "git-cicd"))) in out
    assert "baseline released: passed" in out
    # No token is printed; the source got nothing.
    assert "FAKE" not in out + result.stderr
    assert git(world.path, "for-each-ref",
               "--format=%(refname) %(objectname)") == before
    assert subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"],
                          cwd=world.path, env=GIT_ENV,
                          capture_output=True).returncode != 0
    assert list(tmpdir_env.iterdir()) == []


def test_an_unpushed_release_is_rehearsed_from_the_local_checkout(
        tmp_path, tmpdir_env):
    world = World(tmp_path)
    caller, sha = local_commit(tmp_path, world, version="0.3.0")
    result = check(world, caller, tmpdir_env, "--local")
    out = result.stdout
    assert result.returncode == 0, out
    for name in ("released", "previous"):
        assert (f"[{name}] as released: the commit under test would release "
                "git-semver/v0.3.0") in out
        assert (f"[{name}] as released: every tool is at the expected "
                "version: git-vendored 0.2.0 (git-vendored/), git-semver "
                "0.3.0 (git-semver/), git-cicd 0.2.0 (git-cicd/)") in out
        assert (f"[{name}] to the commit under test: every tool is at the "
                f"expected version: git-vendored at {sha}") in out
        assert f"baseline {name}: passed" in out
    assert "git-semver/v0.3.0" not in git(world.path, "tag", "--list")


def test_local_changes_nothing_for_a_caller_that_is_not_the_source(
        tmp_path, tmpdir_env):
    world = World(tmp_path)
    world.write_baselines({"b": START})
    result = check(world, make_caller(tmp_path), tmpdir_env, "--local")
    out = result.stdout
    assert result.returncode == 0, out
    assert ("is not a checkout of the packages' source; steps 3 and 4 are "
            "skipped (--local changes nothing)") in out
    assert "[b] to the commit under test: skipped" in out


@pytest.mark.parametrize("value", ["", "0", "no"])
def test_the_environment_variable_turns_local_on_only_when_true(
        tmp_path, tmpdir_env, value):
    world = World(tmp_path)
    caller, _ = local_commit(tmp_path, world)
    result = check(world, caller, tmpdir_env, "--baseline", "released",
                   env={"CHECK_UPGRADE_LOCAL": value})
    assert result.returncode == 1, result.stdout
    assert "--local" not in result.stdout


def test_a_local_copy_that_cannot_be_built_fails_every_baseline(
        tmp_path, tmpdir_env):
    # CICD_HEAD names a commit the caller does not have.
    world = World(tmp_path)
    caller = clone_caller(tmp_path, world, "main")
    absent = "1" * 40
    result = check(world, caller, tmpdir_env, "--local",
                   env={"CICD_HEAD": absent})
    out = result.stdout
    assert result.returncode == 1, out
    for name in ("released", "previous"):
        # The rehearsal reads the commit from the copy, which cannot be made.
        assert (f'COULD NOT BE CHECKED: baseline {name}, step "as released", '
                f"tool {ALL}: the local copy (--local) could not be built: the "
                f"commit under test {absent} could not be fetched from the "
                f"caller {caller}") in out
    assert "check-upgrade: 2 of 2 baselines did not pass" in out


def test_a_source_whose_tags_cannot_be_read_fails_the_local_copy(tmp_path):
    # Steps 1 and 2 read the source before the copy is made, so a source
    # that cannot be read fails there first; the copy still names it.
    class Ctx:
        source = str(tmp_path / "no-such")
        sha = "1" * 40
        caller = tmp_path
        scratch = tmp_path
        label = ALL
        tags = uc.Tags({}, uc.scratch_env({"PATH": "/usr/bin:/bin"},
                                          tmp_path), tmp_path)
    with pytest.raises(uc.StepFailed) as failure:
        uc.LocalCopy(Ctx()).build("to the commit under test")
    assert failure.value.unchecked
    assert failure.value.message == (
        "the local copy (--local) could not be built: the tags of "
        f"{tmp_path / 'no-such'} could not be fetched")
