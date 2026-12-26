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

from conftest import (REPO_ROOT, VendorRepo, copy_git_vendored, printed,
                      released_commit)
from test_package_self_update import (PACKAGE, ROOT, _clone, _commit,
                                      _run, _scratch, _env)

OLD, NEW = "0.8.0", "0.10.0"
FEEDBACK = ".vendored/feedback"
HELPERS = ".vendored/lib/vendor-helpers.sh"  # until 0.15.0
AUDIT = ".vendored/audit"  # until 0.19.0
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
    copy_git_vendored(source.path / PACKAGE)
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
    assert (f"git-vendored: removed (no longer shipped): {AUDIT}, {FEEDBACK}, "
            f"{HELPERS}\n") in result.stdout
    assert ("warning: ignored, not options of this git-vendored: "
            "--deps=install\n") in result.stderr
    # nothing it still ships is gone, and only those are deleted
    for listed in _listed(adopter):
        assert (adopter / listed).is_file(), listed
    deleted = _run(adopter, "git", "ls-files", "--deleted").stdout
    assert deleted.split() == [AUDIT, FEEDBACK, HELPERS]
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


def test_no_longer_shipped_is_the_vendors_own_under_vendored(repo):
    gone = ".vendored/pkg/tool/gone.sh"
    kept = [".vendored/pkg/tool/tool.sh", ".vendored/shared.sh",
            ".vendored/configs/tool.json", f"{MANIFESTS}/tool.schema",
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
