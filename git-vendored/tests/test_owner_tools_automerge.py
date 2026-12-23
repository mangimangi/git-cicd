"""The installed .vendored/install reads automerge as the repository's (gv-e1e6).

The owner's tools merge on green when the repository that installs them
gives each one `"automerge": true` in its registry. That value is the
repository's choice, so the installed .vendored/install (the release this
repository runs, rule 7) must read it from the registry, keep it through an
update whatever the vendor ships, and request auto-merge only when every
changed vendor has it.

Each test builds the registries it describes in its own empty directory
(conftest's per-test working directory); nothing here reads this
repository's own registries or says which vendors it installs, since this
suite ships with git-vendored to every repository.
"""

import importlib.machinery
import importlib.util
import json
from pathlib import Path

import pytest

from conftest import REPO_ROOT

# The installed installer is what is tested.
pytestmark = pytest.mark.installed_tools

INSTALLED = REPO_ROOT / ".vendored" / "install"


@pytest.fixture
def installed():
    loader = importlib.machinery.SourceFileLoader(
        "installed_vendored_install", str(INSTALLED))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def _write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def _register(name, registry, config=None):
    """A vendor as an install leaves it: its config and its registry."""
    _write(f".vendored/configs/{name}.json", config or {})
    _write(f".vendored/manifests/{name}.registry", registry)


def test_automerge_is_a_field_the_repository_owns(installed):
    assert "automerge" in installed.REGISTRY_FIELDS
    assert "automerge" in installed.REPO_OWNED_FIELDS
    assert "automerge" not in installed.VENDOR_OWNED_FIELDS


def test_load_config_reads_automerge_from_the_registry(installed):
    _register("tool-a", {"repo": "owner/tool-a", "automerge": True})
    _register("tool-b", {"repo": "owner/tool-b", "automerge": False})
    _register("tool-c", {"repo": "owner/tool-c"})
    vendors = installed.load_config()["vendors"]
    assert vendors["tool-a"]["automerge"] is True
    assert vendors["tool-b"]["automerge"] is False
    assert "automerge" not in vendors["tool-c"]


@pytest.mark.parametrize("ours,shipped", [
    (True, None),
    (True, False),
    (False, True),
])
def test_an_update_keeps_the_repositorys_automerge(installed, ours, shipped):
    old = {"repo": "owner/tool", "protected": [".vendored/pkg/tool/**"],
           "automerge": ours}
    _register("tool", old)
    snapshot = installed.snapshot_vendor_state("tool")
    # What the new version's install.sh writes: its own registry.
    new = {"repo": "owner/tool", "protected": [".vendored/pkg/tool/v2/**"]}
    if shipped is not None:
        new["automerge"] = shipped
    _write(".vendored/manifests/tool.registry", new)

    registry = installed.refresh_registry("tool", old, snapshot)

    assert registry["automerge"] is ours
    assert registry["protected"] == [".vendored/pkg/tool/v2/**"]
    assert installed.load_config()["vendors"]["tool"]["automerge"] is ours


def test_an_update_of_vendors_that_all_have_automerge_requests_it(installed):
    _register("tool-a", {"repo": "owner/tool-a", "automerge": True})
    _register("tool-b", {"repo": "owner/tool-b", "automerge": True})
    vendors = installed.load_config()["vendors"]
    changed = [{"vendor": "tool-a"}, {"vendor": "tool-b"}]
    assert installed._automerge_decision(changed, vendors)[0] is True


@pytest.mark.parametrize("other", [{"automerge": False}, {}])
def test_one_vendor_without_automerge_refuses_it(installed, other):
    _register("tool-a", {"repo": "owner/tool-a", "automerge": True})
    _register("tool-b", {"repo": "owner/tool-b", **other})
    vendors = installed.load_config()["vendors"]
    changed = [{"vendor": "tool-a"}, {"vendor": "tool-b"}]
    assert installed._automerge_decision(changed, vendors)[0] is False


def test_only_the_changed_vendors_decide(installed):
    _register("tool-a", {"repo": "owner/tool-a", "automerge": True})
    _register("tool-b", {"repo": "owner/tool-b"})
    vendors = installed.load_config()["vendors"]
    assert installed._automerge_decision(
        [{"vendor": "tool-a"}], vendors)[0] is True
