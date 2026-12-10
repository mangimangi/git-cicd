"""Tests for the semver CI orchestration script."""

import json
import sys
import types
from unittest.mock import MagicMock, patch as mock_patch

import pytest

import semver_script as bar


# ── Fixtures ────────────────────────────────────────────────────────────────

def _make_result(stdout="", stderr="", returncode=0):
    r = MagicMock()
    r.stdout = stdout
    r.stderr = stderr
    r.returncode = returncode
    return r


@pytest.fixture(autouse=True)
def no_semver_config(tmp_path, monkeypatch):
    """Keep these tests away from the working directory's own config.

    release reads git-semver's config relative to the working directory,
    which for these tests is this repository. Point it at a missing file;
    the tests here never get as far as reading it.
    """
    monkeypatch.setattr(bar, "SEMVER_CONFIG_PATH",
                        str(tmp_path / "no-git-semver-config.json"))


@pytest.fixture
def mock_run(monkeypatch):
    """Replace semver_script.run with a recorder.

    Returns (calls, set_response).
      calls:        list of command tuples captured
      set_response: register a return value for a command prefix
    """
    calls = []
    responses = {}

    def _run(*cmd, check=True, capture=True):
        calls.append(cmd)
        for length in range(len(cmd), 0, -1):
            key = cmd[:length]
            if key in responses:
                return responses[key]
        return _make_result()

    def set_response(cmd_prefix, stdout="", stderr="", returncode=0):
        responses[tuple(cmd_prefix)] = _make_result(stdout, stderr, returncode)

    monkeypatch.setattr(bar, "run", _run)
    return calls, set_response


@pytest.fixture
def env(monkeypatch):
    """Helper to set environment variables, clearing CI defaults."""
    cleared = [
        "GITHUB_EVENT_NAME", "GITHUB_EVENT_BEFORE", "GITHUB_SHA",
        "INPUT_BUMP_TYPE", "INPUT_SUBDIRECTORY", "INPUT_CHANGELOG_DESCRIPTION",
        "GH_TOKEN", "GITHUB_REPOSITORY", "GITHUB_REF",
        "CICD_TRIGGER", "CICD_BASE", "CICD_HEAD", "CICD_TARGET_BRANCH",
        "CICD_SOURCE_BRANCH", "CICD_JOB", "CICD_CHANGED_FILES",
        "CICD_INPUT_BUMP_TYPE", "CICD_INPUT_SUBDIRECTORY",
        "CICD_INPUT_CHANGELOG_DESCRIPTION",
    ]
    for key in cleared:
        monkeypatch.delenv(key, raising=False)

    def _set(**kwargs):
        for k, v in kwargs.items():
            monkeypatch.setenv(k, v)

    return _set


# ── git_semver helper ──────────────────────────────────────────────────────

class TestGitSemver:
    def test_passes_capture_false_to_run(self, monkeypatch):
        """git_semver() must pass capture=False so git-semver output is visible in CI."""
        captured_kwargs = {}

        def _run(*cmd, check=True, capture=True):
            captured_kwargs["capture"] = capture
            return _make_result()

        monkeypatch.setattr(bar, "run", _run)
        bar.git_semver("bump-all", "--since", "abc123")
        assert captured_kwargs["capture"] is False


# ── main ──────────────────────────────────────────────────────────────────

class TestMain:
    def test_no_subcommand_without_trigger_exits_with_reason(
            self, monkeypatch, mock_run, env, capsys):
        # No subcommand is now the auto entry point; with no trigger
        # variables it still refuses, naming what is missing.
        calls, _ = mock_run
        env()
        monkeypatch.setattr(sys, "argv", ["semver"])
        with pytest.raises(SystemExit) as exc:
            bar.main()
        assert exc.value.code != 0
        assert "CICD_TRIGGER" in capsys.readouterr().err
        assert calls == []

    def test_unknown_subcommand_exits(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["semver", "unknown"])
        with pytest.raises(SystemExit):
            bar.main()

    @pytest.mark.parametrize("subcommand", ["bump", "publish"])
    def test_removed_subcommands_are_refused_naming_the_release(
            self, monkeypatch, mock_run, env, capsys, subcommand):
        calls, _ = mock_run
        env(GITHUB_EVENT_NAME="push")
        monkeypatch.setattr(sys, "argv", ["release", subcommand])
        with pytest.raises(SystemExit) as exc:
            bar.main()
        assert exc.value.code != 0
        err = capsys.readouterr().err
        assert repr(subcommand) in err
        assert "removed in git-semver 0.6.0" in err
        assert calls == []


# ── release with no subcommand ────────────────────────────────────────────

@pytest.fixture
def auto(monkeypatch):
    """Run `release` with no subcommand against a fake run(); return calls."""
    def _go():
        calls = []

        def _run(*cmd, check=True, capture=True):
            calls.append(cmd)
            return _make_result()

        monkeypatch.setattr(bar, "run", _run)
        monkeypatch.setattr(sys, "argv", ["release"])
        bar.main()
        return calls
    return _go


class TestAutoTrigger:
    @pytest.mark.parametrize("trigger", ["open", "cron"])
    def test_other_cicd_triggers_refused(self, auto, env, capsys, trigger):
        env(CICD_TRIGGER=trigger)
        with pytest.raises(SystemExit) as exc:
            calls = auto()
        assert exc.value.code != 0
        err = capsys.readouterr().err
        assert repr(trigger) in err and "CICD_TRIGGER" in err

    def test_refused_trigger_runs_nothing(self, monkeypatch, mock_run, env):
        calls, _ = mock_run
        env(CICD_TRIGGER="cron")
        monkeypatch.setattr(sys, "argv", ["release"])
        with pytest.raises(SystemExit):
            bar.main()
        assert calls == []

    def test_unknown_github_event_refused(self, auto, env, capsys):
        env(GITHUB_EVENT_NAME="pull_request")
        with pytest.raises(SystemExit) as exc:
            auto()
        assert exc.value.code != 0
        assert "'pull_request'" in capsys.readouterr().err


# ── run (the real subprocess wrapper) ───────────────────────────────────────

class TestRun:
    def test_returns_captured_result(self):
        result = bar.run(sys.executable, "-c", "print('hi')")
        assert result.returncode == 0
        assert result.stdout == "hi\n"

    def test_failure_exits_1_naming_command_and_stderr(self, capsys):
        with pytest.raises(SystemExit) as exc_info:
            bar.run(sys.executable, "-c",
                    "import sys; sys.stderr.write('boom\\n'); sys.exit(3)")
        assert exc_info.value.code == 1
        err = capsys.readouterr().err
        assert f"Command failed: {sys.executable} -c" in err
        assert "boom" in err

    def test_failure_with_empty_stderr_names_only_command(self, capsys):
        with pytest.raises(SystemExit):
            bar.run(sys.executable, "-c", "import sys; sys.exit(2)")
        err = capsys.readouterr().err
        assert err.startswith("Command failed: ")
        assert err.count("\n") == 1

    def test_check_false_returns_failure(self):
        result = bar.run(sys.executable, "-c", "import sys; sys.exit(4)",
                         check=False)
        assert result.returncode == 4

    def test_uncaptured_failure_prints_no_stderr(self, capfd):
        with pytest.raises(SystemExit):
            bar.run(sys.executable, "-c", "import sys; sys.exit(5)",
                    capture=False)
        assert capfd.readouterr().err.startswith("Command failed: ")
