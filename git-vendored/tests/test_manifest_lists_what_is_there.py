"""The manifest lists only files that are there, after any install
(gcd-2354.2).

madreperla and medici deleted .github/workflows/install-vendored.yml and
check-vendor.yml, and .vendored/manifests/git-vendored.files still listed
both: git-vendored was already at the newest release, so a plain
`.vendored/install git-vendored` said "already at ..., skipping" and left
the manifest as it was; only a forced reinstall rewrote it.

The repository holding the package is a local one (file://) with this
checkout's package tagged git-vendored/v0.5.0 and v0.5.1 (the suite of
test_package_self_update.py); the adopter is bootstrapped at the newest,
v0.5.1, from a checkout of it, as a consumer at the current version is, with
the two workflows a release before 0.12.0 installed there and listed.
Nothing reaches the network.
"""

import json
import subprocess
import sys

import pytest

from test_package_self_update import (PACKAGE, _clone, _commit, _env, _run,
                                      _scratch, suite)  # noqa: F401

WORKFLOWS = (".github/workflows/install-vendored.yml",
             ".github/workflows/check-vendor.yml")
MANIFEST = ".vendored/manifests/git-vendored.files"


def _dropped_line(*files):
    return (f"git-vendored: dropped from .vendored/manifests/git-vendored.files"
            f" (not there): {', '.join(files)}")


@pytest.fixture
def adopter(suite, tmp_path):  # noqa: F811
    """git-vendored 0.5.1 (the newest) bootstrapped from the suite."""
    checkout = _clone(suite, f"{PACKAGE}/v0.5.1", tmp_path / "checkout")
    path = _scratch(tmp_path / "adopter")
    _run(path, "bash", checkout / PACKAGE / "install.sh", "0.5.1", suite.url,
         env=_env(VENDOR_CHECKOUT=str(checkout)))
    (path / WORKFLOWS[0]).parent.mkdir(parents=True)
    for workflow in WORKFLOWS:
        (path / workflow).write_text("# from an earlier release\n")
    with open(path / MANIFEST, "a") as f:
        f.write("".join(f"{workflow}\n" for workflow in WORKFLOWS))
    _commit(path, "git-vendored 0.5.1, with an earlier release's workflows")
    return path


def _listed(path):
    return (path / MANIFEST).read_text().splitlines()


def test_deleted_workflows_are_dropped_and_not_reinstalled(adopter):
    for workflow in WORKFLOWS:
        (adopter / workflow).unlink()
    _commit(adopter, "the repository no longer has the two workflows")
    before = _listed(adopter)

    result = _run(adopter, sys.executable, ".vendored/install", PACKAGE)
    out = result.stdout + result.stderr
    assert "git-vendored: already at git-vendored/v0.5.1, skipping" in out
    for workflow in WORKFLOWS:
        assert not (adopter / workflow).exists()
    assert _listed(adopter) == [f for f in before if f not in WORKFLOWS]
    assert [line for line in out.splitlines() if "dropped from" in line] == [
        _dropped_line(*sorted(WORKFLOWS, key=before.index))]
    # every file still listed is there
    for listed in _listed(adopter):
        assert (adopter / listed).exists(), listed
    status = _run(adopter, "git", "status", "--porcelain").stdout
    assert status.splitlines() == [f" M {MANIFEST}"]

    # The change is the installer's: the vendor check passes on it, as on
    # git-vendored's install branch.
    base = _run(adopter, "git", "rev-parse", "HEAD").stdout.strip()
    _commit(adopter, "the manifest lists what is there")
    check = _run(adopter, sys.executable, ".vendored/check", "--base", base,
                 env=_env(CICD_SOURCE_BRANCH="chore/install-git-vendored",
                          GITHUB_HEAD_REF="chore/install-git-vendored"),
                 check=False)
    assert check.returncode == 0, check.stdout + check.stderr

    # A second run has nothing to drop.
    again = _run(adopter, sys.executable, ".vendored/install", PACKAGE)
    assert "dropped from" not in again.stdout + again.stderr
    assert _run(adopter, "git", "status", "--porcelain").stdout == ""


def test_a_file_that_is_there_stays_listed(adopter):
    (adopter / WORKFLOWS[0]).unlink()
    _commit(adopter, "the repository no longer has install-vendored.yml")
    result = _run(adopter, sys.executable, ".vendored/install", PACKAGE)
    assert _dropped_line(WORKFLOWS[0]) in result.stdout
    listed = _listed(adopter)
    assert WORKFLOWS[0] not in listed
    assert WORKFLOWS[1] in listed and (adopter / WORKFLOWS[1]).is_file()


def test_nothing_missing_prints_nothing_and_changes_nothing(adopter):
    result = _run(adopter, sys.executable, ".vendored/install", PACKAGE)
    assert "dropped from" not in result.stdout + result.stderr
    assert _run(adopter, "git", "status", "--porcelain").stdout == ""


def test_all_drops_them_too(adopter):
    for workflow in WORKFLOWS:
        (adopter / workflow).unlink()
    _commit(adopter, "the repository no longer has the two workflows")
    result = _run(adopter, sys.executable, ".vendored/install", "all")
    assert _dropped_line(*WORKFLOWS[::-1]) in result.stdout or \
        _dropped_line(*WORKFLOWS) in result.stdout
    assert not set(WORKFLOWS) & set(_listed(adopter))


def test_an_installer_that_writes_no_manifest_keeps_only_what_is_there(
        vendor_repo, tmp_path, monkeypatch):
    """The update path of a vendor whose install.sh writes no manifest: the
    old one is kept, without the files that are gone."""
    import importlib.machinery
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parent.parent / "templates" / "install"
    loader = importlib.machinery.SourceFileLoader("vendored_install_dm",
                                                  str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    inst = importlib.util.module_from_spec(spec)
    loader.exec_module(inst)

    repo = vendor_repo("tool")
    repo.write("install.sh", "#!/bin/bash\ntrue\n")
    repo.commit("one")
    repo.tag("v1.0.0")
    repo.commit("two")
    repo.tag("v1.1.0")
    work = tmp_path / "work"
    (work / ".vendored" / "manifests").mkdir(parents=True)
    (work / ".vendored" / "pkg" / "tool").mkdir(parents=True)
    (work / ".vendored" / "pkg" / "tool" / "kept.sh").write_text("x\n")
    manifests = work / ".vendored" / "manifests"
    (manifests / "tool.files").write_text(
        ".vendored/pkg/tool/gone.sh\n.vendored/pkg/tool/kept.sh\n")
    (manifests / "tool.version").write_text("1.0.0\n")
    (manifests / "tool.registry").write_text(json.dumps(
        {"repo": repo.url, "protected": [".vendored/pkg/tool/**"]}))
    monkeypatch.chdir(work)
    subprocess.run(["git", "init", "-q"], check=True)
    inst.install_existing_vendor("tool", {"repo": repo.url}, "latest")
    assert (manifests / "tool.files").read_text() == \
        ".vendored/pkg/tool/kept.sh\n"
    assert (manifests / "tool.version").read_text() == "1.0.0\n"
