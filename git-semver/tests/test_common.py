"""git-semver without the helpers it shares with the other tools."""

import pytest

import git_semver


def test_a_tool_without_its_shared_helpers_says_so_and_exits_2(capsys):
    with pytest.raises(SystemExit) as stopped:
        git_semver.load_common("absent.py", "../absent.py")
    assert stopped.value.code == 2
    line, = capsys.readouterr().err.splitlines()
    assert line.startswith("error: git-semver cannot read its shared helpers: ")
