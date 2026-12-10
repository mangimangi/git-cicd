"""The owner's tools merge on green (gv-e1e6).

Each of git-vendored, git-semver, git-cicd and git-dev has the
repository-owned field `"automerge": true` in its registry, as the installed
.vendored/install reads it, so an update that changes only those vendors
requests auto-merge. git-deps (retired) has no automerge.
"""

import importlib.machinery
import importlib.util
from pathlib import Path

import pytest

from conftest import REPO_ROOT

# The repository whose installed .vendored/install and registries are read:
# mangimangi/git-cicd, which holds git-vendored as its package git-vendored/.
ROOT = REPO_ROOT
OWNER_TOOLS = ["git-vendored", "git-semver", "git-cicd", "git-dev"]
# mangimangi/git-cicd installs every owner's tool but git-cicd, which is its
# own package git-cicd/ and runs from the source (not a vendor here).
OWN_PACKAGE = "git-cicd"
INSTALLED_HERE = [name for name in OWNER_TOOLS if name != OWN_PACKAGE]


@pytest.fixture
def installed(monkeypatch):
    monkeypatch.chdir(ROOT)
    loader = importlib.machinery.SourceFileLoader(
        "installed_vendored_install", str(ROOT / ".vendored" / "install"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_installed_install_reads_automerge_true(installed):
    vendors = installed.load_config()["vendors"]
    for name in OWNER_TOOLS:
        if name in vendors:
            assert vendors[name].get("automerge") is True, name
    assert set(INSTALLED_HERE) <= set(vendors)
    assert OWN_PACKAGE not in vendors


def test_automerge_is_a_field_the_repository_owns(installed):
    assert "automerge" in installed.REPO_OWNED_FIELDS


def test_an_update_of_only_the_owners_tools_requests_automerge(installed):
    vendors = installed.load_config()["vendors"]
    changed = [{"vendor": n} for n in INSTALLED_HERE]
    assert installed._automerge_decision(changed, vendors)[0] is True


def test_git_deps_is_left_alone(installed):
    vendors = installed.load_config()["vendors"]
    if "git-deps" in vendors:
        assert "automerge" not in vendors["git-deps"]
