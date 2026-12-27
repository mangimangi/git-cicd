"""What an update does with what a vendor no longer ships and with options it
does not know, and the order of `all`."""

import importlib.machinery
import importlib.util
import sys

import pytest

from conftest import printed
from test_package_self_update import ROOT

MANIFESTS = ".vendored/manifests"


def _load():
    path = str(ROOT / "templates" / "install")
    loader = importlib.machinery.SourceFileLoader("vendored_install_rf", path)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


inst = _load()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    path = tmp_path / "repo"
    (path / MANIFESTS).mkdir(parents=True)
    (path / ".vendored" / "configs").mkdir()
    monkeypatch.chdir(path)
    return path


def _write(path, text=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_no_longer_shipped_is_the_vendors_own_under_vendored(repo):
    gone = ".vendored/pkg/tool/gone.sh"
    kept = [".vendored/pkg/tool/tool.sh", ".vendored/shared.sh",
            ".vendored/configs/tool.json", f"{MANIFESTS}/tool.version",
            ".github/workflows/tool.yml", "README"]
    for name in (gone, *kept):
        _write(repo / name)
    inst.write_manifest("other", [".vendored/shared.sh"])
    inst.write_manifest("tool", [gone, *kept, ".vendored/pkg/tool/never-there",
                                 ".vendored/../README"])
    assert inst.no_longer_shipped("tool", [kept[0]]) == [gone]
    assert inst.no_longer_shipped("tool", [gone, f"./{kept[0]}"]) == []


class TestUnknownOptions:
    def _main(self, monkeypatch, *args):
        monkeypatch.setattr(sys, "argv", ["install", *args])
        monkeypatch.setattr(inst, "run", lambda args: None)
        inst.main()

    def test_ignored_with_a_warning_when_handed_over_to(self, monkeypatch,
                                                        capsys):
        monkeypatch.setenv("GIT_VENDORED_HANDOVER", "99.0.0")
        self._main(monkeypatch, "all", "--deps", "install", "--pr")
        assert printed(capsys) == (
            "warning: ignored, not options of this git-vendored: "
            "--deps install\n")

    def test_refused_otherwise(self, monkeypatch, capsys):
        monkeypatch.delenv("GIT_VENDORED_HANDOVER", raising=False)
        with pytest.raises(SystemExit) as exc_info:
            self._main(monkeypatch, "all", "--deps=install")
        assert exc_info.value.code == 2
        assert "unrecognized arguments: --deps=install" in \
            capsys.readouterr().err


def test_all_installs_git_vendored_first_then_by_name(repo, monkeypatch):
    for name in ("tool", "git-vendored", "a-tool"):
        _write(repo / f".vendored/configs/{name}.json", "{}")
        inst.write_registry(name, {"repo": f"o/{name}"})
    order = []

    def update(name, *args, **kwargs):
        order.append(name)
        return {"vendor": name, "old_version": "1", "new_version": "1",
                "changed": False}
    monkeypatch.setattr(inst, "install_existing_vendor", update)
    monkeypatch.setattr(sys, "argv", ["install", "all"])
    inst.main()
    assert order == ["git-vendored", "a-tool", "tool"]
