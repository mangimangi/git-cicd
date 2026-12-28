"""The command line of `git-cicd workspace` (moved from git-host 0.1.2's
tests/test_cli.py): --help, no command, a bad option.

git-host's TestVersion (`git-host --version`, and "unknown" without a
VERSION file) is not carried: git-cicd has no --version, and the workspace
commands take only --file and --json."""

import pytest

import git_cicd


def main(argv):
    """git_cicd.main, with argparse's own exits (help, usage) as codes."""
    try:
        return git_cicd.main(argv)
    except SystemExit as exc:
        return exc.code


class TestHelp:
    def test_help_exits_0_and_describes_the_tool(self, capsys):
        assert main(["workspace", "--help"]) == 0
        out = capsys.readouterr().out
        assert out.startswith("usage: git-cicd workspace")
        assert "check" in out and "list" in out

    @pytest.mark.parametrize("command", ["check", "list"])
    def test_each_command_has_files_and_exit_status(self, command, capsys):
        assert main(["workspace", command, "--help"]) == 0
        out = capsys.readouterr().out
        assert out.startswith(f"usage: git-cicd workspace {command}")
        assert "\nFILES\n  git-cicd.workspace.json\n" in out
        assert "\nEXIT STATUS\n  0  " in out
        assert "  2  a file or the command line is wrong, or\n" in out

    def test_the_tools_help_lists_workspace(self, capsys):
        assert main(["--help"]) == 0
        assert "workspace" in capsys.readouterr().out

    def test_no_command_prints_usage_to_stderr_and_exits_2(self, capsys):
        assert main(["workspace"]) == 2
        assert capsys.readouterr().err.startswith("usage: git-cicd workspace")

    def test_bad_option_exits_2(self, capsys):
        assert main(["workspace", "check", "--frobnicate"]) == 2
        assert "unrecognized arguments" in capsys.readouterr().err
