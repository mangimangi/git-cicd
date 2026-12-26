"""An update from 0.19.0, the last release with .vendored/audit and with a copy
of each config's schema under .vendored/manifests/, to this checkout's package:
both are gone afterwards. 0.19.0 is the real one, from this repository's
history; it and a vendor with a schema are local repositories (file://)."""

import os
import subprocess
import sys

import pytest

from conftest import (GIT_VENDORED_FILES, REPO_ROOT, VendorRepo,
                      copy_git_vendored, install_json, released_commit)
from test_package_self_update import (PACKAGE, _clone, _commit, _env, _run,
                                      _scratch)

OLD, NEW = "0.19.0", "0.99.0"
AUDIT = ".vendored/audit"
MANIFESTS = ".vendored/manifests"
SCHEMAS = [f"{MANIFESTS}/{name}.schema" for name in (PACKAGE, "tool")]


@pytest.fixture
def adopter(tmp_path, monkeypatch):
    """A repository with git-vendored 0.19.0 and a vendor `tool`, installed by
    it; the source also has this checkout's package, as a newer release."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    commit = released_commit(OLD)
    if commit is None:
        pytest.fail(f"git-vendored's release {OLD} is not in this "
                    "repository's history (a shallow checkout? CI checks "
                    "out with fetch-depth: 0)")
    source = VendorRepo(tmp_path / "git-cicd")
    archive = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "archive", commit, "shared",
         *(f"{PACKAGE}/{name}" for name in GIT_VENDORED_FILES)],
        capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(source.path)],
                   input=archive.stdout, check=True)
    source.commit(OLD)
    source.tag(f"{PACKAGE}/v{OLD}")
    checkout = _clone(source, f"{PACKAGE}/v{OLD}", tmp_path / "checkout")
    source.git("rm", "-rq", PACKAGE, "shared")
    copy_git_vendored(source.path / PACKAGE)
    source.write(f"{PACKAGE}/VERSION", f"{NEW}\n")
    source.commit(NEW)
    source.tag(f"{PACKAGE}/v{NEW}")

    tool = VendorRepo(tmp_path / "tool")
    tool.write("install.json", install_json(config={"schema": "schema"}))
    tool.write("schema", '{"$schema": "x"}')
    tool.write("tool.sh", "a tool\n")
    tool.commit("one")
    tool.tag("v1.0.0")

    path = _scratch(tmp_path / "adopter")
    for address in (f"{source.url}:{PACKAGE}", tool.url):
        version = ["--version", OLD] if address != tool.url else []
        _run(path, sys.executable, checkout / PACKAGE / "templates/install",
             address, *version)
    _commit(path, f"git-vendored {OLD} and a vendor")
    for name in (AUDIT, *SCHEMAS):
        assert (path / name).is_file(), name
    return path


def _there(path):
    return [name for name in (AUDIT, *SCHEMAS) if (path / name).exists()]


def _version(path):
    return (path / MANIFESTS / f"{PACKAGE}.version").read_text().strip()


def _accepted(path, branch, message):
    """Commit what the install left, and run the installed check on it."""
    base = _run(path, "git", "rev-parse", "HEAD").stdout.strip()
    _commit(path, message)
    _run(path, sys.executable, ".vendored/check", "--base", base,
         env=_env(CICD_SOURCE_BRANCH=branch))


def test_an_update_removes_the_audit_and_every_schema_copy(adopter):
    """In one run, also the copy of a vendor that is current already."""
    result = _run(adopter, sys.executable, ".vendored/install", "all")
    assert _version(adopter) == NEW
    assert _there(adopter) == []
    assert (f"git-vendored: removed (no longer shipped): {AUDIT}\n"
            in result.stdout)
    assert (f"tool: already at v1.0.0, skipping\ntool: removed {SCHEMAS[1]} "
            "(no longer used)\n") in result.stdout
    deleted = _run(adopter, "git", "ls-files", "--deleted").stdout.split()
    assert deleted == sorted([AUDIT, *SCHEMAS])
    for vendor in (PACKAGE, "tool"):
        for listed in (adopter / MANIFESTS / f"{vendor}.files") \
                .read_text().splitlines():
            assert (adopter / listed).is_file(), listed
    _accepted(adopter, "chore/install-vendors", NEW)

    again = _run(adopter, sys.executable, ".vendored/install", "all")
    assert "removed" not in again.stdout
    assert _run(adopter, "git", "status", "--porcelain").stdout == ""


def test_an_update_of_git_vendored_alone_and_back(adopter):
    """It touches no other vendor's files, which its branch may not change; the
    copy that is left is protected until a run names its vendor. The older
    version, by its own installer, can be installed again."""
    _run(adopter, sys.executable, ".vendored/install", PACKAGE)
    assert _there(adopter) == [SCHEMAS[1]]
    _accepted(adopter, "chore/install-git-vendored", NEW)
    (adopter / SCHEMAS[1]).unlink()
    base = _run(adopter, "git", "rev-parse", "HEAD").stdout.strip()
    _commit(adopter, "by hand")
    result = _run(adopter, sys.executable, ".vendored/check", "--base", base,
                  env=_env(CICD_SOURCE_BRANCH="work"), check=False)
    assert result.returncode == 1 and f"- {SCHEMAS[1]}\n" in result.stdout

    _run(adopter, sys.executable, ".vendored/install", PACKAGE, "--version",
         OLD)
    assert _version(adopter) == OLD
    assert _there(adopter) == [AUDIT, SCHEMAS[0]]


@pytest.mark.parametrize("command", [
    ("docs", "out"), ("install-doc", "install.json", "out"),
    ("check-vendor-contract", "owner/tool")])
def test_the_older_installer_does_not_hand_a_new_command_over(adopter,
                                                              command):
    """It knows none and refuses the line: none reaches the newer version as
    an install."""
    result = _run(adopter, sys.executable, ".vendored/install", *command,
                  check=False)
    assert result.returncode == 2
    assert "unrecognized arguments: " in result.stderr
    assert "handing the update over" not in result.stdout
    assert _run(adopter, "git", "status", "--porcelain").stdout == ""
