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

import sys

import pytest

from test_package_self_update import (PACKAGE, _clone, _commit, _env, _install, _run,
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
    _install(suite, checkout, path, "0.5.1")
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
