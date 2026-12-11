"""A first install writes only the vendor-owned registry fields (gcd-56ee.8).

`private`, `automerge` and `dependency_mode` are the consuming repository's
own choices. An update already keeps them from the old registry; a first
install (`.vendored/install <repo>`) takes none of them from what the
vendor's installer wrote, only `--private` sets `private`. Each vendor here
is a local git repository whose install.sh ships all three, in either place
the add path reads: a `_vendor` block in .vendored/configs/<vendor>.json, or
its entry under `vendors` in the legacy .vendored/config.json.
"""

import importlib.machinery
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
INSTALL = ROOT / "templates" / "install"


def _import_install():
    filepath = str(INSTALL)
    loader = importlib.machinery.SourceFileLoader(
        "vendored_install_first", filepath)
    spec = importlib.util.spec_from_file_location(
        "vendored_install_first", filepath, loader=loader)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = filepath
    spec.loader.exec_module(module)
    return module


inst = _import_install()

REPO_OWNED = ("private", "automerge", "dependency_mode")
DROPPED_LINE = ("tool: not taken from the vendor's installer "
                "(repository-owned): automerge, dependency_mode, private")

# The registry block the vendor ships: vendor-owned fields and all three
# repository-owned ones. No `repo`: the framework fills in the file:// URL.
SHIPPED = {
    "install_branch": "chore/install-tool",
    "protected": [".vendored/pkg/tool/**"],
    "allowed": [".vendored/configs/tool.json"],
    "private": True,
    "automerge": True,
    "dependency_mode": "install",
}

INSTALL_HEAD = """#!/bin/bash
set -euo pipefail
mkdir -p "$VENDOR_INSTALL_DIR"
cp "$VENDOR_CHECKOUT/tool.sh" "$VENDOR_INSTALL_DIR/tool.sh"
printf '%s\\n' "$VENDOR_INSTALL_DIR/tool.sh" > "$VENDOR_MANIFEST"
"""

# Writes the registry as a _vendor block of .vendored/configs/tool.json,
# beside a project config key of its own.
INSTALL_CONFIGS = INSTALL_HEAD + """mkdir -p .vendored/configs
cp "$VENDOR_CHECKOUT/shipped.json" .vendored/configs/tool.json
"""

# Writes the registry into the legacy .vendored/config.json.
INSTALL_LEGACY = INSTALL_HEAD + """cp "$VENDOR_CHECKOUT/shipped.json" .vendored/config.json
"""


def make_vendor(vendor_repo, where, version="1.0.0"):
    """The vendor `tool` at `version`, shipping SHIPPED in `where`."""
    repo = vendor_repo("tool")
    _release(repo, where, version)
    return repo


def _release(repo, where, version):
    if where == "configs":
        repo.write("install.sh", INSTALL_CONFIGS)
        shipped = {"_vendor": SHIPPED, "prefix": "t"}
    else:
        repo.write("install.sh", INSTALL_LEGACY)
        shipped = {"vendors": {"tool": SHIPPED}}
    repo.write("shipped.json", json.dumps(shipped, indent=2) + "\n")
    repo.write("tool.sh", f"echo {version}\n")
    repo.commit(version)
    repo.tag(f"v{version}")


@pytest.fixture
def adopter(tmp_path, monkeypatch):
    """A repository with git-vendored set up and no vendor yet (cwd)."""
    path = tmp_path / "adopter"
    (path / ".vendored").mkdir(parents=True)
    (path / ".vendored" / "config.json").write_text('{"vendors": {}}\n')
    monkeypatch.chdir(path)
    return path


@pytest.fixture
def adopter_with_configs(tmp_path, monkeypatch):
    """A repository whose .vendored/configs/ is in use (no config.json)."""
    path = tmp_path / "adopter"
    configs = path / ".vendored" / "configs"
    configs.mkdir(parents=True)
    (configs / "own.json").write_text('{"jobs": {}}\n')
    monkeypatch.chdir(path)
    return path


def _main(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["install", *args])
    inst.main()


def _registry(root):
    return json.loads(
        (root / ".vendored" / "manifests" / "tool.registry").read_text())


def _config(root):
    return json.loads((root / ".vendored" / "configs" / "tool.json").read_text())


def _assert_vendor_owned_only(root, repo):
    registry = _registry(root)
    for field in REPO_OWNED:
        assert field not in registry
    assert registry == {
        "repo": repo.url,
        "install_branch": SHIPPED["install_branch"],
        "protected": SHIPPED["protected"],
        "allowed": SHIPPED["allowed"],
    }
    config = _config(root)
    assert "_vendor" not in config
    for field in REPO_OWNED:
        assert field not in config


class TestFirstInstallFromConfigs:
    """install.sh ships the registry as a _vendor block under configs/."""

    def test_repo_owned_fields_not_taken(self, vendor_repo, adopter,
                                         monkeypatch, capsys):
        repo = make_vendor(vendor_repo, "configs")
        _main(monkeypatch, repo.url)
        _assert_vendor_owned_only(adopter, repo)
        assert _config(adopter) == {"prefix": "t"}
        out = capsys.readouterr().out
        assert out.count(DROPPED_LINE) == 1
        assert "Added vendor: tool" in out

    def test_private_flag_sets_private_only(self, vendor_repo, adopter,
                                            monkeypatch, capsys):
        monkeypatch.setenv("CICD_READ_TOKEN", "fake-read-token")
        repo = make_vendor(vendor_repo, "configs")
        _main(monkeypatch, repo.url, "--private")
        registry = _registry(adopter)
        assert registry["private"] is True
        assert "automerge" not in registry
        assert "dependency_mode" not in registry
        assert DROPPED_LINE in capsys.readouterr().out

    def test_update_keeps_fields_set_by_hand(self, vendor_repo, adopter,
                                             monkeypatch, capsys):
        repo = make_vendor(vendor_repo, "configs")
        _main(monkeypatch, repo.url)
        # The repository sets its own fields in an ordinary change
        path = adopter / ".vendored" / "manifests" / "tool.registry"
        registry = dict(_registry(adopter), automerge=False,
                        dependency_mode="warn")
        path.write_text(json.dumps(registry, indent=2) + "\n")
        _release(repo, "configs", "2.0.0")
        capsys.readouterr()
        _main(monkeypatch, "tool")
        assert (adopter / ".vendored/manifests/tool.version").read_text() \
            == "2.0.0\n"
        after = _registry(adopter)
        assert after["automerge"] is False
        assert after["dependency_mode"] == "warn"
        assert "private" not in after
        # An update says nothing of dropped fields: it keeps the repository's
        assert "not taken from the vendor's installer" not in \
            capsys.readouterr().out

    def test_vendor_owned_only_installer_says_nothing(self, vendor_repo,
                                                      adopter, monkeypatch,
                                                      capsys):
        repo = vendor_repo("tool")
        repo.write("install.sh", INSTALL_CONFIGS)
        block = {k: v for k, v in SHIPPED.items() if k not in REPO_OWNED}
        repo.write("shipped.json", json.dumps({"_vendor": block}) + "\n")
        repo.write("tool.sh", "echo one\n")
        repo.commit("one")
        repo.tag("v1.0.0")
        _main(monkeypatch, repo.url)
        _assert_vendor_owned_only(adopter, repo)
        assert "not taken from the vendor's installer" not in \
            capsys.readouterr().out


class TestFirstInstallMigratedFromConfigJson:
    """install.sh writes the legacy config.json while configs/ is in use."""

    def test_repo_owned_fields_not_taken(self, vendor_repo,
                                         adopter_with_configs, monkeypatch,
                                         capsys):
        root = adopter_with_configs
        repo = make_vendor(vendor_repo, "legacy")
        _main(monkeypatch, repo.url)
        _assert_vendor_owned_only(root, repo)
        # The entry was moved out of config.json
        legacy = json.loads((root / ".vendored" / "config.json").read_text())
        assert "vendors" not in legacy
        assert capsys.readouterr().out.count(DROPPED_LINE) == 1

    def test_private_flag_sets_private_only(self, vendor_repo,
                                            adopter_with_configs,
                                            monkeypatch, capsys):
        monkeypatch.setenv("CICD_READ_TOKEN", "fake-read-token")
        root = adopter_with_configs
        repo = make_vendor(vendor_repo, "legacy")
        _main(monkeypatch, repo.url, "--private")
        registry = _registry(root)
        assert registry["private"] is True
        assert "automerge" not in registry
        assert "dependency_mode" not in registry

    def test_update_keeps_fields_set_by_hand(self, vendor_repo,
                                             adopter_with_configs,
                                             monkeypatch, capsys):
        root = adopter_with_configs
        repo = make_vendor(vendor_repo, "legacy")
        _main(monkeypatch, repo.url)
        path = root / ".vendored" / "manifests" / "tool.registry"
        registry = dict(_registry(root), automerge=True,
                        dependency_mode="warn")
        path.write_text(json.dumps(registry, indent=2) + "\n")
        _release(repo, "legacy", "2.0.0")
        _main(monkeypatch, "tool")
        after = _registry(root)
        assert after["automerge"] is True
        assert after["dependency_mode"] == "warn"
        assert "private" not in after
