"""No tag or release while a dependency override is active.

With VENDORED_OVERRIDES set to a non-empty value `git-semver release`, the one
command that tags, refuses; every other command works as usual.
Real temporary repositories with a local bare `origin` (the `world` fixture
of test_default_branch.py): no token, no network. The suite clears the
variables once (tests/conftest.py); each test here sets it itself.
"""

import os

import pytest

import git_semver as gs
from tests.test_default_branch import (  # noqa: F401  (world is a fixture)
    g, remote_tags, run_release, semver, tags, world,
)

VAR = "VENDORED_OVERRIDES"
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


class TestSuiteGuard:
    def test_variable_cleared_for_the_suite(self):
        assert VAR not in os.environ


class TestRefusal:
    def test_set_refuses(self, monkeypatch):
        monkeypatch.setenv(VAR, VALUE)
        with pytest.raises(gs.SemverError) as exc:
            gs.require_no_override()
        assert VAR in str(exc.value) and "secret-ref" not in str(exc.value)

    def test_unset_and_empty_pass(self, monkeypatch):
        gs.require_no_override()
        monkeypatch.setenv(VAR, "")
        gs.require_no_override()


class TestGitSemver:
    def test_bump_unaffected(self, world):
        result = semver(world.repo, "bump", **{VAR: VALUE})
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
    @pytest.mark.parametrize("trigger", ["merge", "manual"])
    def test_refused(self, world, trigger):
        main = g(world.origin, "rev-parse", "main")
        result = run_release(world.repo, CICD_TRIGGER=trigger,
                             CICD_BASE=world.older, CICD_HEAD=main,
                             **{VAR: VALUE})
        assert_refused(result)
        assert result.pages.calls() == []
        assert_nothing_happened(world, main)

    def test_empty_value_releases(self, world):
        result = run_release(world.repo, CICD_TRIGGER="manual", **{VAR: ""})
        assert result.returncode == 0, result.stderr
        assert remote_tags(world.origin) == ["v1.0.0"]
        assert result.pages.there() == ["v1.0.0"]
