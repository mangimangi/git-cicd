"""Tests for CLI commands (version, check, bump, released)."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

import git_semver


# ── Helpers ─────────────────────────────────────────────────────────────────

def make_args(**kwargs):
    """Create a SimpleNamespace mimicking parsed args."""
    defaults = {
        "config": None,
        "subdir": None,
        "since": None,
        "bump_type": "patch",
        "description": None,
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


# ── cmd_version ─────────────────────────────────────────────────────────────

class TestCmdVersion:
    def test_prints_root_version(self, make_config, make_version_file, capsys):
        path = make_config({"files": [], "updates": {}})
        make_version_file("1.2.3")
        git_semver.cmd_version(make_args(config=path))
        assert capsys.readouterr().out.strip() == "1.2.3"

    def test_prints_subdir_version(self, make_config, make_version_file, capsys):
        path = make_config({
            "frontend": {
                "version_file": "frontend/VERSION",
                "files": [], "updates": {},
            },
        })
        make_version_file("2.0.0", path="frontend/VERSION")
        git_semver.cmd_version(make_args(config=path, subdir="frontend"))
        assert capsys.readouterr().out.strip() == "2.0.0"

    def test_nonexistent_subdir(self, make_config, make_version_file):
        path = make_config({"files": [], "updates": {}})
        make_version_file("1.0.0")
        with pytest.raises(git_semver.SemverError, match="Subdirectory 'nope' not found"):
            git_semver.cmd_version(make_args(config=path, subdir="nope"))


# ── cmd_check ───────────────────────────────────────────────────────────────

class TestCmdCheck:
    def test_matching_files_returns_0(self, make_config, mock_git, capsys):
        path = make_config({"files": ["src/**/*.py"], "updates": {}})
        calls, mock = mock_git
        result = MagicMock()
        result.stdout = "src/main.py\n"
        mock.return_value = result

        rc = git_semver.cmd_check(make_args(config=path, since="abc"))
        assert rc == 0
        assert "Matched" in capsys.readouterr().out

    def test_no_matching_files_returns_1(self, make_config, mock_git, capsys):
        path = make_config({"files": ["src/**/*.py"], "updates": {}})
        calls, mock = mock_git
        result = MagicMock()
        result.stdout = "README.md\n"
        mock.return_value = result

        rc = git_semver.cmd_check(make_args(config=path, since="abc"))
        assert rc == 1
        assert "No matching files" in capsys.readouterr().out

    def test_no_files_changed_returns_1(self, make_config, mock_git, capsys):
        path = make_config({"files": ["src/**/*.py"], "updates": {}})
        calls, mock = mock_git
        result = MagicMock()
        result.stdout = ""
        mock.return_value = result

        rc = git_semver.cmd_check(make_args(config=path, since="abc"))
        assert rc == 1
        assert "No files changed" in capsys.readouterr().out

    def test_default_since(self, make_config, mock_git):
        """Without --since, defaults to HEAD~1."""
        path = make_config({"files": ["*.py"], "updates": {}})
        calls, mock = mock_git
        result = MagicMock()
        result.stdout = ""
        mock.return_value = result

        git_semver.cmd_check(make_args(config=path))
        # Should have called git diff with HEAD~1
        assert calls[0][0] == ("diff", "--name-only", "HEAD~1", "HEAD")

    def test_with_subdir(self, make_config, mock_git, capsys):
        path = make_config({
            "frontend": {
                "files": ["frontend/**/*.js"],
                "updates": {},
            },
        })
        calls, mock = mock_git
        result = MagicMock()
        result.stdout = "frontend/app.js\n"
        mock.return_value = result

        rc = git_semver.cmd_check(make_args(config=path, subdir="frontend", since="abc"))
        assert rc == 0

    def test_empty_files_raises(self, make_config, mock_git):
        path = make_config({"files": [], "updates": {}})
        with pytest.raises(git_semver.SemverError, match="No 'files' patterns configured"):
            git_semver.cmd_check(make_args(config=path, since="abc"))


# ── cmd_bump ────────────────────────────────────────────────────────────────

class TestCmdBump:
    def test_patch_edits_files_only(self, make_config, make_version_file, mock_git, capsys):
        path = make_config({
            "files": ["*.py"], "updates": {"VERSION": "file"},
            "changelog": False,
        })
        make_version_file("1.0.0")

        git_semver.cmd_bump(make_args(config=path))
        assert "1.0.1" in capsys.readouterr().out
        # Version file should be updated
        from pathlib import Path
        assert Path("VERSION").read_text().strip() == "1.0.1"

    def test_minor_bump(self, make_config, make_version_file, mock_git, capsys):
        path = make_config({
            "files": [], "updates": {},
            "changelog": False,
        })
        make_version_file("1.2.3")

        git_semver.cmd_bump(make_args(config=path, bump_type="minor"))
        assert "1.3.0" in capsys.readouterr().out

    def test_major_bump(self, make_config, make_version_file, mock_git, capsys):
        path = make_config({
            "files": [], "updates": {},
            "changelog": False,
        })
        make_version_file("1.2.3")

        git_semver.cmd_bump(make_args(config=path, bump_type="major"))
        assert "2.0.0" in capsys.readouterr().out

    def test_bump_subdir(self, make_config, make_version_file, mock_git, capsys):
        path = make_config({
            "frontend": {
                "version_file": "frontend/VERSION",
                "files": ["frontend/**/*.js"],
                "updates": {"frontend/VERSION": "file"},
            },
            "changelog": False,
        })
        make_version_file("2.0.0", path="frontend/VERSION")

        git_semver.cmd_bump(make_args(config=path, subdir="frontend"))
        out = capsys.readouterr().out
        assert "frontend" in out
        assert "2.0.1" in out

    def test_bump_with_description(self, make_config, make_version_file, mock_git, tmp_repo):
        path = make_config({
            "files": [], "updates": {},
            "changelog": {"file": "CHANGELOG.md"},
        })
        make_version_file("1.0.0")
        (tmp_repo / "CHANGELOG.md").write_text("# Changelog\n")

        git_semver.cmd_bump(make_args(
            config=path, description="Major redesign",
        ))
        content = (tmp_repo / "CHANGELOG.md").read_text()
        assert "Major redesign" in content


# ── bump_component ──────────────────────────────────────────────────────────

class TestBumpComponent:
    def test_root_bump(self, make_config, make_version_file, mock_git, capsys):
        path = make_config({
            "files": [], "updates": {"VERSION": "file"},
            "changelog": False,
        })
        make_version_file("1.0.0")

        old, new = git_semver.bump_component(
            git_semver.load_config(path), bump_type="patch",
        )
        assert old == "1.0.0"
        assert new == "1.0.1"

    def test_subdir_bump(self, make_config, make_version_file, mock_git, capsys):
        path = make_config({
            "frontend": {
                "version_file": "frontend/VERSION",
                "files": [], "updates": {},
            },
            "changelog": False,
        })
        make_version_file("2.0.0", path="frontend/VERSION")

        config = git_semver.load_config(path)
        old, new = git_semver.bump_component(
            config, subdir="frontend", bump_type="minor",
        )
        assert old == "2.0.0"
        assert new == "2.1.0"

    def test_tag_ahead_of_version_file(self, make_config, make_version_file, mock_git, capsys):
        """When a tag exists ahead of VERSION (e.g. queued CI run), use tag as baseline."""
        path = make_config({
            "files": [], "updates": {"VERSION": "file"},
            "changelog": False,
        })
        make_version_file("0.2.25")

        # Mock git to return existing tag v0.2.26 from tag -l
        calls, mock = mock_git
        tag_result = MagicMock()
        tag_result.returncode = 0
        tag_result.stdout = "v0.2.25\nv0.2.26\n"

        def side_effect(*args, **kwargs):
            if args and args[0] == "tag" and args[1] == "-l":
                return tag_result
            r = MagicMock()
            r.stdout = ""
            r.returncode = 0
            return r

        mock.side_effect = side_effect

        old, new = git_semver.bump_component(
            git_semver.load_config(path), bump_type="patch",
        )
        assert new == "0.2.27"
        out = capsys.readouterr().out
        assert "using as baseline" in out

    def test_tag_at_version_file_no_adjustment(self, make_config, make_version_file, mock_git, capsys):
        """When the latest tag matches VERSION, no adjustment needed (normal state)."""
        path = make_config({
            "files": [], "updates": {"VERSION": "file"},
            "changelog": False,
        })
        make_version_file("1.0.0")

        calls, mock = mock_git
        tag_result = MagicMock()
        tag_result.returncode = 0
        tag_result.stdout = "v1.0.0\n"

        def side_effect(*args, **kwargs):
            if args and args[0] == "tag" and args[1] == "-l":
                return tag_result
            r = MagicMock()
            r.stdout = ""
            r.returncode = 0
            return r

        mock.side_effect = side_effect

        old, new = git_semver.bump_component(
            git_semver.load_config(path), bump_type="patch",
        )
        # Normal bump, no tag adjustment
        assert new == "1.0.1"
        out = capsys.readouterr().out
        assert "using as baseline" not in out


# ── cmd_released ────────────────────────────────────────────────────────────

def _git_result(stdout="", returncode=0):
    r = MagicMock()
    r.stdout = stdout
    r.stderr = ""
    r.returncode = returncode
    return r


class TestCmdReleased:
    def _tags(self, mock, stdout):
        def _side(*args, **kwargs):
            if args[:2] == ("tag", "--points-at"):
                return _git_result(stdout)
            return _git_result()
        mock.side_effect = _side

    def test_prints_version_tag(self, mock_git, capsys):
        calls, mock = mock_git
        self._tags(mock, "v1.2.3\nlatest\n")
        git_semver.cmd_released(make_args(ref="HEAD"))
        assert capsys.readouterr().out == "v1.2.3\n"

    def test_latest_only_prints_nothing(self, mock_git, capsys):
        calls, mock = mock_git
        self._tags(mock, "latest\n")
        assert git_semver.cmd_released(make_args(ref="HEAD")) is None
        assert capsys.readouterr().out == ""

    def test_untagged_prints_nothing(self, mock_git, capsys):
        calls, mock = mock_git
        self._tags(mock, "")
        assert git_semver.cmd_released(make_args(ref="HEAD")) is None
        assert capsys.readouterr().out == ""

    def test_root_and_subdir_tags_sorted(self, mock_git, capsys):
        calls, mock = mock_git
        self._tags(mock, "v1.0.1\nlatest\nbackend/v2.3.0\n")
        git_semver.cmd_released(make_args(ref="HEAD"))
        assert capsys.readouterr().out == "backend/v2.3.0\nv1.0.1\n"

    def test_non_version_tags_ignored(self, mock_git, capsys):
        calls, mock = mock_git
        self._tags(mock, "foo\nv1\nv1.2\nrelease-1.0.0\nv1.2.3-rc1\nv0.0.16\n")
        git_semver.cmd_released(make_args(ref="HEAD"))
        assert capsys.readouterr().out == "v0.0.16\n"

    def test_explicit_ref(self, mock_git, capsys):
        calls, mock = mock_git
        self._tags(mock, "v3.0.0\n")
        git_semver.cmd_released(make_args(ref="abc123"))
        git_cmds = [c[0] for c in calls]
        assert ("tag", "--points-at", "abc123") in git_cmds
        assert ("rev-parse", "--verify", "--quiet", "abc123^{commit}") in git_cmds

    def test_bad_ref_raises(self, mock_git):
        calls, mock = mock_git
        mock.return_value = _git_result(returncode=1)
        with pytest.raises(git_semver.SemverError, match="not a commit: nope"):
            git_semver.cmd_released(make_args(ref="nope"))


class TestCmdReleasedRealRepo:
    """Against a real temporary repository: local git only, no network."""

    @pytest.fixture
    def repo(self, tmp_repo):
        import subprocess

        def g(*args):
            return subprocess.run(["git", *args], cwd=tmp_repo, check=True,
                                  capture_output=True, text=True)
        g("init", "-q")
        g("-c", "user.name=t", "-c", "user.email=t@example.com",
          "commit", "-q", "--allow-empty", "-m", "first")
        g("-c", "user.name=t", "-c", "user.email=t@example.com",
          "tag", "-a", "v0.1.0", "-m", "v0.1.0")
        g("tag", "latest")
        g("-c", "user.name=t", "-c", "user.email=t@example.com",
          "commit", "-q", "--allow-empty", "-m", "second")
        return g

    def test_tagged_commit(self, repo, capsys):
        git_semver.cmd_released(make_args(ref="HEAD~1"))
        assert capsys.readouterr().out == "v0.1.0\n"

    def test_untagged_head_via_main(self, repo, capsys):
        with patch("sys.argv", ["git-semver", "released"]):
            git_semver.main()
        assert capsys.readouterr().out == ""

    def test_bad_ref_exits_nonzero(self, repo, capsys):
        with patch("sys.argv", ["git-semver", "released", "no-such-ref"]):
            with pytest.raises(SystemExit) as exc_info:
                git_semver.main()
        assert exc_info.value.code == 1
        assert "not a commit: no-such-ref" in capsys.readouterr().err


# ── CLI / main ──────────────────────────────────────────────────────────────

class TestMain:
    def test_no_command_exits(self):
        with patch("sys.argv", ["git-semver"]):
            with pytest.raises(SystemExit) as exc_info:
                git_semver.main()
            assert exc_info.value.code == 1

    def test_semver_error_exits_1(self, make_config):
        """SemverError is caught and exits with code 1."""
        path = make_config({"files": [], "updates": {}})
        # version command with missing version file -> SemverError
        with patch("sys.argv", ["git-semver", "--config", path, "version"]):
            with pytest.raises(SystemExit) as exc_info:
                git_semver.main()
            assert exc_info.value.code == 1

    def test_check_exit_code_propagated(self, make_config, mock_git):
        path = make_config({"files": ["*.py"], "updates": {}})
        calls, mock = mock_git
        result = MagicMock()
        result.stdout = ""
        mock.return_value = result

        with patch("sys.argv", ["git-semver", "--config", path, "check", "--since", "abc"]):
            with pytest.raises(SystemExit) as exc_info:
                git_semver.main()
            assert exc_info.value.code == 1

    def test_build_parser(self):
        parser = git_semver.build_parser()
        # Verify subcommands exist
        args = parser.parse_args(["version"])
        assert args.command == "version"

        args = parser.parse_args(["check", "--since", "abc"])
        assert args.command == "check"
        assert args.since == "abc"

        args = parser.parse_args(["bump", "minor"])
        assert args.command == "bump"
        assert args.bump_type == "minor"

        assert parser.parse_args(["release"]).command == "release"

        args = parser.parse_args(["released"])
        assert args.command == "released"
        assert args.ref == "HEAD"

        args = parser.parse_args(["released", "abc123"])
        assert args.ref == "abc123"

    @pytest.mark.parametrize("argv", [
        ["bump", "--no-push"], ["bump", "--no-commit"], ["bump", "--push"],
        ["bump", "--tag"], ["bump-all", "--since", "HEAD"], ["tag"],
        ["release", "bump"]])
    def test_no_command_or_flag_commits_tags_or_pushes_a_bump(self, argv,
                                                              capsys):
        with pytest.raises(SystemExit) as exc_info:
            git_semver.build_parser().parse_args(argv)
        assert exc_info.value.code == 2

    def test_build_parser_subdir_flag(self):
        parser = git_semver.build_parser()
        args = parser.parse_args(["version", "--subdir", "frontend"])
        assert args.subdir == "frontend"

        args = parser.parse_args(["check", "--subdir", "backend", "--since", "abc"])
        assert args.subdir == "backend"

        args = parser.parse_args(["bump", "--subdir", "api"])
        assert args.subdir == "api"
