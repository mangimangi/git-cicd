"""git-vendored's commands without the helpers they share with the other
tools of the repository."""

import importlib.machinery
import importlib.util
import sys

import pytest

from conftest import PACKAGE


@pytest.mark.parametrize("name", ["install", "update-vendored-workspace"])
def test_a_command_without_its_shared_helpers_says_so_and_exits_2(
        name, capsys, monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    loader = importlib.machinery.SourceFileLoader(
        "without_common", str(PACKAGE / "templates" / name))
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    with pytest.raises(SystemExit) as stopped:
        module.load_common("absent.py", "../absent.py")
    assert stopped.value.code == 2
    line, = capsys.readouterr().err.splitlines()
    assert line.startswith(f"error: {name} cannot read its shared helpers: ")
