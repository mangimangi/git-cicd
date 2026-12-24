"""What an update does with what a vendor no longer ships, and with what is
left of the features removed in 0.10.0 (gcd-1342): `dogfood`, `support` and
.vendored/feedback, the post-install hooks, `deps.json` and `--deps`.

The update tests start from the real release 0.8.0, the last one before
0.10.0 that is in this repository's history (0.9.0 was squashed into the
commit that released 0.10.1), and end at this checkout's package, tagged
0.10.0 in a local repository (file://): 0.8.0's installer hands over to this
one, as in every repository that updates. Nothing reaches the network.
"""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys

import pytest

from conftest import REPO_ROOT, VendorRepo, released_commit, printed
from test_package_self_update import (PACKAGE, ROOT, _clone, _commit,
                                      _copy_package, _run, _scratch, _env)

OLD, NEW = "0.8.0", "0.10.0"
FEEDBACK = ".vendored/feedback"
WORKFLOW = ".github/workflows/install-vendored.yml"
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
def adopter(tmp_path, monkeypatch):
    """A repository with git-vendored 0.8.0, from a source that also has
    this checkout's package as 0.10.0."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    commit = released_commit(OLD)
    if commit is None:
        pytest.fail(f"git-vendored's release {OLD} is not in this "
                    "repository's history (a shallow checkout? CI checks "
                    "out with fetch-depth: 0)")
    source = VendorRepo(tmp_path / "git-cicd")
    archive = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "archive", commit, PACKAGE],
        capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(source.path)],
                   input=archive.stdout, check=True)
    source.commit(OLD)
    source.tag(f"{PACKAGE}/v{OLD}")
    source.git("rm", "-rq", PACKAGE)
    _copy_package(source.path)
    source.write(f"{PACKAGE}/VERSION", f"{NEW}\n")
    source.commit(NEW)
    source.tag(f"{PACKAGE}/v{NEW}")

    checkout = _clone(source, f"{PACKAGE}/v{OLD}", tmp_path / "checkout")
    path = _scratch(tmp_path / "adopter")
    _run(path, "bash", checkout / PACKAGE / "install.sh", OLD, source.url,
         env=_env(VENDOR_CHECKOUT=str(checkout)))
    _commit(path, f"bootstrap git-vendored {OLD}")
    return path


def _listed(path):
    return (path / MANIFESTS / "git-vendored.files").read_text().splitlines()


def test_an_update_removes_the_installed_feedback(adopter):
    assert (adopter / FEEDBACK).is_file()
    assert FEEDBACK in _listed(adopter)
    assert "--deps=install" in (adopter / WORKFLOW).read_text()

    # the arguments 0.8.0's update-vendored.sh and workflow give, but --pr
    result = _run(adopter, sys.executable, ".vendored/install", "all",
                  "--version", "latest", "--deps=install")
    assert (adopter / MANIFESTS / "git-vendored.version").read_text() \
        == f"{NEW}\n"
    assert not (adopter / FEEDBACK).exists()
    assert FEEDBACK not in _listed(adopter)
    assert f"git-vendored: removed (no longer shipped): {FEEDBACK}\n" in \
        result.stdout
    assert ("warning: ignored, not options of this git-vendored: "
            "--deps=install\n") in result.stderr
    # nothing it still ships is gone, and only feedback is deleted
    for listed in _listed(adopter):
        assert (adopter / listed).is_file(), listed
    deleted = _run(adopter, "git", "ls-files", "--deleted").stdout
    assert deleted.split() == [FEEDBACK]
    # the installed step runs the installed version without it; the workflow
    # is the repository's own now (gcd-bdaf): kept, and not listed
    assert (adopter / WORKFLOW).is_file()
    assert WORKFLOW not in _listed(adopter)
    assert "--deps" not in (
        adopter / ".vendored/pkg/git-vendored/update-vendored.sh").read_text()

    base = _run(adopter, "git", "rev-parse", "HEAD").stdout.strip()
    _commit(adopter, f"git-vendored {NEW}")
    branch = "chore/install-git-vendored"
    _run(adopter, sys.executable, ".vendored/check", "--base", base,
         env=_env(CICD_SOURCE_BRANCH=branch, GITHUB_HEAD_REF=branch))
    _run(adopter, sys.executable, ".vendored/install", "all")
    assert _run(adopter, "git", "status", "--porcelain").stdout == ""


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


class TestRemoveNoLongerShipped:
    def test_only_the_vendors_own_files_under_vendored(self, repo, capsys):
        gone = ".vendored/pkg/tool/gone.sh"
        kept = [".vendored/pkg/tool/tool.sh", ".vendored/shared.sh",
                ".vendored/configs/tool.json", f"{MANIFESTS}/tool.schema",
                ".github/workflows/tool.yml", "README"]
        for name in (gone, *kept):
            _write(repo / name)
        inst.write_manifest("tool", [gone])
        inst.write_manifest("other", [".vendored/shared.sh"])
        inst.remove_no_longer_shipped(
            "tool", [gone, *kept, ".vendored/pkg/tool/never-there",
                     ".vendored/../README"], [kept[0]])
        assert not (repo / gone).exists()
        for name in kept:
            assert (repo / name).exists(), name
        assert capsys.readouterr().out == \
            f"tool: removed (no longer shipped): {gone}\n"

    def test_nothing_to_remove_says_nothing(self, repo, capsys):
        _write(repo / ".vendored/pkg/tool/tool.sh")
        inst.remove_no_longer_shipped(
            "tool", [".vendored/pkg/tool/tool.sh"],
            ["./.vendored/pkg/tool/tool.sh"])
        assert (repo / ".vendored/pkg/tool/tool.sh").exists()
        assert capsys.readouterr().out == ""


VENDOR_INSTALL_SH = """#!/bin/bash
set -euo pipefail
mkdir -p "$VENDOR_INSTALL_DIR/hooks" .vendored/configs
cp "$VENDOR_CHECKOUT/post-install.sh" "$VENDOR_INSTALL_DIR/hooks/"
echo "$VENDOR_INSTALL_DIR/hooks/post-install.sh" > "$VENDOR_MANIFEST"
cp "$VENDOR_CHECKOUT/shipped.json" .vendored/configs/tool.json
"""


def test_what_is_left_of_each_feature_is_ignored(repo, vendor_repo,
                                                 monkeypatch, capsys):
    """The one rule for the four: a registry field is dropped like any
    unknown one, deps.json and hooks/post-install.sh are files like any
    other; nothing is refused, on an add or an update."""
    (repo / ".git").mkdir()
    vendor = vendor_repo("tool")
    vendor.write("install.sh", VENDOR_INSTALL_SH)
    vendor.write("post-install.sh", "touch hook-ran\n")
    vendor.write("deps.json", json.dumps({"dep": {"repo": "o/dep"}}))
    vendor.write("shipped.json", json.dumps({"_vendor": {
        "install_branch": "chore/install-tool", "protected": ["x"],
        "dogfood": True, "support": {"issues": "x"},
        "dependency_mode": "install"}}))
    vendor.commit("one")
    vendor.tag("v1.0.0")
    monkeypatch.setattr(sys, "argv", ["install", vendor.url])
    inst.main()
    registry = repo / MANIFESTS / "tool.registry"
    expected = {"repo": vendor.url, "install_branch": "chore/install-tool",
                "protected": ["x"]}
    assert json.loads(registry.read_text()) == expected

    registry.write_text(json.dumps(dict(
        expected, dogfood=True, support={}, dependency_mode="error")))
    vendor.write("README", "two\n")
    vendor.commit("two")
    vendor.tag("v1.1.0")
    monkeypatch.setattr(sys, "argv", ["install", "tool"])
    inst.main()
    assert json.loads(registry.read_text()) == expected
    assert (repo / ".vendored/pkg/tool/hooks/post-install.sh").is_file()
    assert not (repo / "hook-ran").exists()
    assert sorted(p.name for p in (repo / MANIFESTS).iterdir()) == [
        "tool.commit", "tool.files", "tool.registry", "tool.version"]
    assert "::" not in capsys.readouterr().out


class TestUnknownOptions:
    def _main(self, monkeypatch, *args):
        monkeypatch.setattr(sys, "argv", ["install", *args])
        monkeypatch.setattr(inst, "run", lambda args, parser: None)
        inst.main()

    def test_ignored_with_a_warning_when_handed_over_to(self, monkeypatch,
                                                        capsys):
        monkeypatch.setenv("GIT_VENDORED_HANDOVER", NEW)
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
