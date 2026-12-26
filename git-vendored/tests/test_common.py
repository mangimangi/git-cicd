"""git-vendored's commands without the helpers they share with the other
tools of the repository, and without the installer that three of them load."""

import importlib.machinery
import importlib.util
import subprocess
import sys

import pytest

from conftest import PACKAGE


def load(name, monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    loader = importlib.machinery.SourceFileLoader(
        "command_alone", str(PACKAGE / "templates" / name))
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


@pytest.mark.parametrize("name", ["install", "update-vendored-workspace"])
def test_a_command_without_its_shared_helpers_says_so_and_exits_2(
        name, capsys, monkeypatch):
    module = load(name, monkeypatch)
    with pytest.raises(SystemExit) as stopped:
        module.load_common("absent.py", "../absent.py")
    assert stopped.value.code == 2
    line, = capsys.readouterr().err.splitlines()
    assert line.startswith(f"error: {name} cannot read its shared helpers: ")


@pytest.mark.parametrize("held", [None, "def broken(\n"])
@pytest.mark.parametrize("name", ["check", "remove",
                                  "update-vendored-workspace"])
def test_a_command_without_the_installer_says_so_and_exits_2(
        name, held, capsys, monkeypatch, tmp_path):
    module, path = load(name, monkeypatch), tmp_path / "install"
    if held:
        path.write_text(held)
    with pytest.raises(SystemExit) as stopped:
        module.load_installer(str(path))
    assert stopped.value.code == 2
    line, = capsys.readouterr().err.splitlines()
    assert line.startswith(f"error: {name} cannot read the installer {path}: ")


@pytest.mark.parametrize("name", ["check", "remove"])
def test_the_same_when_it_is_run(name, tmp_path):
    alone = tmp_path / name
    alone.write_bytes((PACKAGE / "templates" / name).read_bytes())
    result = subprocess.run([sys.executable, str(alone), "tool"],
                            capture_output=True, text=True)
    assert (result.returncode, result.stdout) == (2, "")
    assert result.stderr.startswith(f"error: {name} cannot read the installer "
                                    f"{tmp_path / 'install'}: ")
