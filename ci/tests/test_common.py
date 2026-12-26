"""check-upgrade without the helpers it shares with the packages' tools."""

import pytest

from tests.conftest import check_upgrade


def test_a_tool_without_its_shared_helpers_says_so_and_exits_2(capsys):
    with pytest.raises(SystemExit) as stopped:
        check_upgrade.load_common("absent.py", "../absent.py")
    assert stopped.value.code == 2
    line, = capsys.readouterr().err.splitlines()
    assert line.startswith("error: check-upgrade cannot read its shared helpers: ")
