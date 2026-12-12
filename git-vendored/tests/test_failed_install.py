"""A failed vendor install leaves the vendor's config and registry as they
were (gcd-dd2d.4).

When git-cicd/install.sh failed (seen: the include line's secret limit
refused at generate), .vendored/configs/git-cicd.json was left with the
`_vendor` block its installer writes into it (the vendor contract: an
installer ships its registry in the config, and git-vendored restores the
repository's file after a successful install). After a failed installer,
.vendored/configs/<vendor>.json, its .registry and .vendored/config.json
are byte for byte what they were (absent if absent), on the update and add
paths. Each test builds its scratch vendor repository and reads it through
a file:// URL; nothing reaches the network.
"""

import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


def _import_install():
    filepath = str(ROOT / "templates" / "install")
    loader = importlib.machinery.SourceFileLoader("vendored_install_failed",
                                                  filepath)
    spec = importlib.util.spec_from_file_location("vendored_install_failed",
                                                  filepath, loader=loader)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = filepath
    spec.loader.exec_module(module)
    return module


inst = _import_install()

# As git-cicd/install.sh does: sets the `_vendor` block it ships into an
# existing .vendored/configs/<vendor>.json (its other keys untouched), or
# creates the file from config.json beside it; then, with a file `fail`
# beside it, also writes an entry into .vendored/config.json's vendors and
# fails (as a failing generate does after the config is written).
INSTALL_SH = """#!/bin/bash
set -euo pipefail
here="$VENDOR_CHECKOUT"
name="$(basename "$VENDOR_INSTALL_DIR")"
mkdir -p "$VENDOR_INSTALL_DIR" .vendored/configs
cp "$here/tool.sh" "$VENDOR_INSTALL_DIR/tool.sh"
config=".vendored/configs/$name.json"
python3 - "$config" "$here/config.json" <<'PY'
import json, os, sys
config, shipped = sys.argv[1:]
block = json.load(open(shipped))["_vendor"]
data = json.load(open(config)) if os.path.isfile(config) else {"mine": 1}
data["_vendor"] = block
with open(config, "w") as f:
    json.dump(data, f, indent=2)
PY
if [ -f "$here/fail" ]; then
    python3 - "$name" <<'PY'
import json, sys
path = ".vendored/config.json"
data = json.load(open(path))
data.setdefault("vendors", {})[sys.argv[1]] = {"repo": "written/by-failure"}
with open(path, "w") as f:
    json.dump(data, f)
PY
    echo "install.sh: generate refused (the include line's secret limit)" >&2
    exit 1
fi
printf '%s\\n' "$VENDOR_INSTALL_DIR/tool.sh" > "$VENDOR_MANIFEST"
"""


def release(repo, version, fail=False):
    repo.write("install.sh", INSTALL_SH)
    repo.write("tool.sh", f"echo {version}\n")
    repo.write("config.json", json.dumps({"_vendor": {
        "repo": repo.url, "install_branch": "chore/install-tool",
        "protected": [".vendored/pkg/tool/**"],
        "allowed": [".vendored/configs/tool.json"],
        "shipped": version}}))
    if fail:
        repo.write("fail", "")
    repo.commit(version)
    repo.tag(f"v{version}")


@pytest.fixture
def adopter(tmp_path, monkeypatch):
    path = tmp_path / "adopter"
    (path / ".vendored").mkdir(parents=True)
    (path / ".vendored" / "config.json").write_text('{"vendors": {}}\n')
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    monkeypatch.chdir(path)
    for name in ("GIT_DEPS_OVERRIDES", "VENDORED_OVERRIDES",
                 "VENDORED_VERSION", "VENDORED_VENDOR"):
        monkeypatch.delenv(name, raising=False)
    return path


def _main(monkeypatch, *args):
    inst._LABELS_READ.clear()
    inst._OVERRIDE_SHAS.clear()
    monkeypatch.setattr(sys, "argv", ["install", *args])
    inst.main()


STATE = (".vendored/configs/tool.json", ".vendored/manifests/tool.registry",
         ".vendored/config.json")


def state(adopter):
    return {p: (adopter / p).read_bytes() if (adopter / p).exists() else None
            for p in STATE}


class TestUpdatePath:
    @pytest.mark.parametrize("target", ["tool", "all"])
    def test_a_failed_update_leaves_config_registry_and_config_json(
            self, vendor_repo, adopter, monkeypatch, target):
        repo = vendor_repo("tool")
        release(repo, "1.0.0")
        _main(monkeypatch, repo.url)
        # The repository's own config value, as a repository sets it
        config = adopter / ".vendored/configs/tool.json"
        config.write_text(json.dumps({"mine": 2}) + "\n")
        assert "_vendor" not in json.loads(config.read_text())
        before = state(adopter)
        assert before[".vendored/manifests/tool.registry"] is not None

        release(repo, "2.0.0", fail=True)
        with pytest.raises(SystemExit) as exc:
            _main(monkeypatch, target)
        assert exc.value.code
        assert state(adopter) == before
        assert (adopter / ".vendored/manifests/tool.version").read_text() \
            .strip() == "1.0.0"


class TestAddPath:
    def test_a_failed_add_leaves_no_config_and_no_registry(
            self, vendor_repo, adopter, monkeypatch):
        repo = vendor_repo("tool")
        release(repo, "1.0.0", fail=True)
        before = state(adopter)
        assert before[".vendored/configs/tool.json"] is None
        with pytest.raises(SystemExit) as exc:
            _main(monkeypatch, repo.url)
        assert exc.value.code
        assert state(adopter) == before
        assert not (adopter / ".vendored/configs/tool.json").exists()
        assert not (adopter / ".vendored/manifests/tool.registry").exists()

    def test_a_failed_add_leaves_an_existing_config_as_it_was(
            self, vendor_repo, adopter, monkeypatch):
        repo = vendor_repo("tool")
        release(repo, "1.0.0", fail=True)
        (adopter / ".vendored/configs").mkdir()
        # Not a vendor's (no registry): the repository's own config
        (adopter / ".vendored/configs/tool.json").write_text('{"x": 1}\n')
        before = state(adopter)
        with pytest.raises(SystemExit):
            _main(monkeypatch, repo.url)
        assert state(adopter) == before


class TestRestoreVendorState:
    def test_puts_back_and_removes(self, adopter):
        (adopter / ".vendored/configs").mkdir()
        (adopter / ".vendored/manifests").mkdir()
        snapshot = inst.snapshot_vendor_state("tool")
        (adopter / ".vendored/configs/tool.json").write_text("{}")
        (adopter / ".vendored/manifests/tool.registry").write_text("{}")
        (adopter / ".vendored/config.json").write_text("{}")
        inst.restore_vendor_state("tool", snapshot)
        assert state(adopter) == {
            ".vendored/configs/tool.json": None,
            ".vendored/manifests/tool.registry": None,
            ".vendored/config.json": b'{"vendors": {}}\n'}
        # unchanged files are not rewritten
        inst.restore_vendor_state("tool", snapshot)
        assert state(adopter)[".vendored/config.json"] == \
            b'{"vendors": {}}\n'
