"""No tag or release while a dependency override is active.

With VENDORED_OVERRIDES set to a non-empty value (or its old name,
GIT_DEPS_OVERRIDES, while VENDORED_OVERRIDES is unset), every path that creates or
pushes a version tag or creates a release refuses: `git-semver tag`, a
tagging `bump` and `bump-all`, and `release` with and without a subcommand.
Real temporary repositories with a local bare `origin` (the `world` fixture
of test_default_branch.py): no token, no network. The suite clears the
variables once (tests/conftest.py); each test here sets it itself.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import git_semver as gs
from tests.test_default_branch import (  # noqa: F401  (world is a fixture)
    CONFIG, RELEASE, clean_env, commit, g, remote_tags, semver, tags, world,
    write,
)

VAR = "VENDORED_OVERRIDES"
OLD_VAR = "GIT_DEPS_OVERRIDES"
# A value with a ref and a path in it: neither may be printed.
VALUE = "git-cicd=feature/secret-ref,/tmp/overrides-file.json"


def assert_refused(result, var=VAR):
    assert result.returncode == 1
    out = result.stdout + result.stderr
    assert "dependency override is active" in out
    assert f"({var} is set); run again without {var}" in out
    assert "secret-ref" not in out and "overrides-file" not in out
    lines = [line for line in result.stderr.splitlines() if "OVERRIDES" in line]
    assert len(lines) == 1


def assert_nothing_happened(world, main_before):
    assert tags(world.repo) == [] and remote_tags(world.origin) == []
    assert g(world.origin, "rev-parse", "main") == main_before


def release(cwd, *args, **env):
    fake_bin = Path(cwd).parent / "bin"
    fake_bin.mkdir(exist_ok=True)
    gh = fake_bin / "gh"
    # No release page exists: `gh release view` fails as gh does for one.
    gh.write_text("#!/bin/sh\necho \"gh $*\" >> \"$GH_LOG\"\n"
                  "if [ \"$1 $2\" = \"release view\" ]; then\n"
                  "  echo 'release not found' >&2; exit 1\nfi\n")
    gh.chmod(0o755)
    log = Path(cwd).parent / "gh.log"
    env = clean_env(PATH=f"{fake_bin}:{os.environ['PATH']}", GH_LOG=str(log),
                    GITHUB_REPOSITORY="owner/repo", **env)
    result = subprocess.run([sys.executable, RELEASE, *args], cwd=cwd,
                            env=env, capture_output=True, text=True,
                            check=False)
    result.gh = log.read_text() if log.exists() else ""
    return result


def pr_mode(world):
    write(world.repo, CONFIG, json.dumps({
        "version_file": "VERSION", "files": ["src/**"],
        "bump_on": "pull_request"}))
    commit(world.repo, "pr mode")
    g(world.repo, "push", "-q", "origin", "main")


class TestSuiteGuard:
    def test_variable_cleared_for_the_suite(self):
        assert VAR not in os.environ and OLD_VAR not in os.environ


class TestRefusal:
    def test_set_refuses(self, monkeypatch):
        monkeypatch.setenv(VAR, VALUE)
        with pytest.raises(gs.SemverError) as exc:
            gs.require_no_override()
        assert VAR in str(exc.value) and "secret-ref" not in str(exc.value)

    def test_unset_and_empty_pass(self, monkeypatch):
        assert gs.override_refusal() is None
        monkeypatch.setenv(VAR, "")
        assert gs.override_refusal() is None
        gs.require_no_override()


class TestOldName:
    """GIT_DEPS_OVERRIDES counts unless VENDORED_OVERRIDES has a value."""

    def test_old_name_alone_refuses_naming_it(self, monkeypatch):
        monkeypatch.setenv(OLD_VAR, VALUE)
        with pytest.raises(gs.SemverError) as exc:
            gs.require_no_override()
        assert f"({OLD_VAR} is set); run again without {OLD_VAR}" in str(exc.value)
        assert "secret-ref" not in str(exc.value)

    def test_old_name_empty_passes(self, monkeypatch):
        monkeypatch.setenv(OLD_VAR, "")
        assert gs.override_refusal() is None

    def test_new_name_wins_when_both_set(self, monkeypatch):
        monkeypatch.setenv(VAR, VALUE)
        monkeypatch.setenv(OLD_VAR, VALUE)
        assert f"({VAR} is set)" in gs.override_refusal()
        assert OLD_VAR not in gs.override_refusal()

    def test_new_name_set_empty_does_not_hide_old_name(self, monkeypatch):
        """The installer installs GIT_DEPS_OVERRIDES' override when
        VENDORED_OVERRIDES is empty, so the old name refuses."""
        monkeypatch.setenv(VAR, "")
        monkeypatch.setenv(OLD_VAR, VALUE)
        assert f"({OLD_VAR} is set); run again without {OLD_VAR}" in \
            gs.override_refusal()

    def test_both_empty_pass(self, monkeypatch):
        monkeypatch.setenv(VAR, "")
        monkeypatch.setenv(OLD_VAR, "")
        assert gs.override_refusal() is None

    def test_tag_refused_under_old_name(self, world):
        main = g(world.origin, "rev-parse", "main")
        assert_refused(semver(world.repo, "tag", "--push", **{OLD_VAR: VALUE}),
                       var=OLD_VAR)
        assert_nothing_happened(world, main)

    def test_release_refused_under_old_name(self, world):
        pr_mode(world)
        main = g(world.origin, "rev-parse", "main")
        result = release(world.repo, CICD_TRIGGER="manual", CICD_HEAD=main,
                         **{OLD_VAR: VALUE})
        assert_refused(result, var=OLD_VAR)
        assert result.gh == ""
        assert_nothing_happened(world, main)

    def test_release_refused_naming_new_when_both_set(self, world):
        pr_mode(world)
        main = g(world.origin, "rev-parse", "main")
        result = release(world.repo, CICD_TRIGGER="manual", CICD_HEAD=main,
                         **{VAR: VALUE, OLD_VAR: VALUE})
        assert_refused(result)
        assert OLD_VAR not in result.stderr
        assert_nothing_happened(world, main)

    def test_release_refused_when_new_name_empty_and_old_set(self, world):
        pr_mode(world)
        main = g(world.origin, "rev-parse", "main")
        result = release(world.repo, CICD_TRIGGER="manual", CICD_HEAD=main,
                         **{VAR: "", OLD_VAR: VALUE})
        assert_refused(result, var=OLD_VAR)
        assert result.gh == ""
        assert_nothing_happened(world, main)

    def test_tag_refused_when_new_name_empty_and_old_set(self, world):
        main = g(world.origin, "rev-parse", "main")
        assert_refused(semver(world.repo, "tag", "--push",
                              **{VAR: "", OLD_VAR: VALUE}), var=OLD_VAR)
        assert_nothing_happened(world, main)


class TestGitSemver:
    def test_tag_push_refused(self, world):
        main = g(world.origin, "rev-parse", "main")
        result = semver(world.repo, "tag", "--push", **{VAR: VALUE})
        assert_refused(result)
        assert_nothing_happened(world, main)

    def test_tag_without_push_refused(self, world):
        main = g(world.origin, "rev-parse", "main")
        assert_refused(semver(world.repo, "tag", **{VAR: VALUE}))
        assert_nothing_happened(world, main)

    def test_tag_with_empty_value_tags(self, world):
        result = semver(world.repo, "tag", "--push", **{VAR: ""})
        assert result.returncode == 0, result.stderr
        assert remote_tags(world.origin) == ["v1.0.0"]

    def test_tagging_bump_refused_before_writing(self, world):
        main = g(world.origin, "rev-parse", "main")
        head = g(world.repo, "rev-parse", "HEAD")
        assert_refused(semver(world.repo, "bump", **{VAR: VALUE}))
        assert g(world.repo, "rev-parse", "HEAD") == head
        assert (world.repo / "VERSION").read_text() == "1.0.0\n"
        assert_nothing_happened(world, main)

    def test_tagging_bump_all_refused_before_writing(self, world):
        main = g(world.origin, "rev-parse", "main")
        result = semver(world.repo, "bump-all", "--since", world.older,
                        **{VAR: VALUE})
        assert_refused(result)
        assert (world.repo / "VERSION").read_text() == "1.0.0\n"
        assert_nothing_happened(world, main)

    def test_no_push_bump_unaffected(self, world):
        result = semver(world.repo, "bump", "--no-push", **{VAR: VALUE})
        assert result.returncode == 0, result.stderr
        assert (world.repo / "VERSION").read_text() == "1.0.1\n"
        assert tags(world.repo) == []

    def test_read_only_command_unaffected(self, world):
        plain = semver(world.repo, "releasable")
        overridden = semver(world.repo, "releasable", **{VAR: VALUE})
        assert overridden.returncode == plain.returncode == 0
        assert overridden.stdout == plain.stdout
        assert overridden.stderr == plain.stderr


class TestRelease:
    def test_no_subcommand_pull_request_mode_refused(self, world):
        pr_mode(world)
        main = g(world.origin, "rev-parse", "main")
        for trigger in ("merge", "manual"):
            result = release(world.repo, CICD_TRIGGER=trigger,
                             CICD_HEAD=main, **{VAR: VALUE})
            assert_refused(result)
            assert result.gh == ""
        assert_nothing_happened(world, main)

    def test_no_subcommand_merge_mode_refused(self, world):
        main = g(world.origin, "rev-parse", "main")
        write(world.repo, "src/app.py", "x\n")
        landed = commit(world.repo, "feat: x")
        g(world.repo, "push", "-q", "origin", "main")
        result = release(world.repo, CICD_TRIGGER="merge", CICD_BASE=main,
                         CICD_HEAD=landed, **{VAR: VALUE})
        assert_refused(result)
        assert g(world.repo, "rev-parse", "HEAD") == landed
        assert result.gh == ""
        assert_nothing_happened(world, landed)

    @pytest.mark.parametrize("subcommand", ["bump", "publish"])
    def test_subcommand_refused(self, world, subcommand):
        main = g(world.origin, "rev-parse", "main")
        commit(world.repo, "chore: bump version to v1.0.0")
        head = g(world.repo, "rev-parse", "HEAD")
        g(world.repo, "push", "-q", "origin", "main")
        result = release(world.repo, subcommand, GITHUB_EVENT_NAME="push",
                         GITHUB_EVENT_BEFORE=main, **{VAR: VALUE})
        assert_refused(result)
        assert g(world.repo, "rev-parse", "HEAD") == head
        assert result.gh == ""
        assert_nothing_happened(world, head)

    def test_empty_value_with_old_name_set_refuses(self, world):
        """VENDORED_OVERRIDES empty, GIT_DEPS_OVERRIDES set: the installer
        installs the old name's override, so release refuses naming it."""
        pr_mode(world)
        main = g(world.origin, "rev-parse", "main")
        result = release(world.repo, CICD_TRIGGER="manual", CICD_HEAD=main,
                         **{VAR: "", OLD_VAR: VALUE})
        assert_refused(result, var=OLD_VAR)
        assert result.gh == ""
        assert_nothing_happened(world, main)

    def test_both_empty_release(self, world):
        pr_mode(world)
        main = g(world.origin, "rev-parse", "main")
        result = release(world.repo, CICD_TRIGGER="manual", CICD_HEAD=main,
                         **{VAR: "", OLD_VAR: ""})
        assert result.returncode == 0, result.stderr
        assert remote_tags(world.origin) == ["v1.0.0"]
        assert "gh release create v1.0.0" in result.gh
