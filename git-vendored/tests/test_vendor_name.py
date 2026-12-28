"""One rule for a vendor's name, wherever it comes in (common.is_name)."""

import importlib.machinery
import json
import sys
import types
from pathlib import Path

import pytest

from conftest import install_json

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"


def _load(name):
    loader = importlib.machinery.SourceFileLoader(f"{name}_names",
                                                  str(TEMPLATES / name))
    module = types.ModuleType(loader.name)
    module.__file__ = loader.path
    loader.exec_module(module)
    return module


inst, rem = _load("install"), _load("remove")
RULE = f"is not a vendor name ({inst.common.NAME_RULE})"


@pytest.fixture
def run(monkeypatch, capsys):
    """Run a command; (exit code, stderr)."""
    def _run(module, *args):
        monkeypatch.setattr(sys, "argv", ["x", *args])
        code = 0
        try:
            module.main()
        except SystemExit as e:
            code = e.code
        return code, capsys.readouterr().err
    return _run


@pytest.fixture
def vendor(vendor_repo):
    def _make(name="tool"):
        repo = vendor_repo(name)
        repo.write("install.json", install_json())
        repo.write("tool.sh", "a tool\n")
        repo.commit()
        repo.tag("v1.0.0")
        return repo
    return _make


def files():
    return [path for path in Path(".").rglob("*") if path.is_file()]


@pytest.mark.parametrize("name", ["a/b", "../x", ".hidden", "-x", "a b"])
def test_a_name_that_is_given(vendor, run, name):
    """Until 0.21.0 a/b was installed, and was then in no list and no
    update."""
    assert run(inst, vendor().url, f"--name={name}") == (
        2, f"error: --name: {name!r} {RULE}\n")
    assert files() == []


def test_a_name_from_an_address(vendor, run):
    repo = vendor(".github")
    assert run(inst, repo.url) == (
        2, f"error: the name in {repo.url}: '.github' {RULE}; give another "
        "with --name\n")
    assert files() == []
    assert run(inst, repo.url, "--name", "dot-github")[0] == 0
    assert Path(".vendored/pkg/dot-github/tool.sh").is_file()


def test_the_contract_check_says_it(vendor, capsys):
    assert inst.check_vendor_contract(vendor(".github").url) == 1
    out = capsys.readouterr().out
    assert "[FAIL] Its name can be a vendor's" in out and RULE in out


@pytest.mark.parametrize("name, package, why", [
    ("old name", None, "'old name' " + RULE + "; remove it "
     "(.vendored/remove 'old name') and add it again with --name"),
    ("tool", "a/b", f"package: 'a/b' {RULE}")])
def test_a_registry_that_is_there(vendor, run, name, package, why):
    """Nothing is installed; a vendor of such a name can be removed."""
    repo = vendor()
    for path, text in ((f"configs/{name}.json", "{}"),
                       (f"manifests/{name}.files", ""),
                       (f"manifests/{name}.registry", json.dumps(
                           {"repo": repo.url, "package": package}))):
        file = Path(".vendored", path)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
    before = files()
    assert run(inst, "all") == (
        2, f"error: .vendored/manifests/{name}.registry: {why}\n")
    assert files() == before
    assert run(rem, name, "--force")[0] == 0
    assert files() == []
