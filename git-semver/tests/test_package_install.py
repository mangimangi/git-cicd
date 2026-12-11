"""git-semver installs as the package git-semver of mangimangi/git-cicd
(gcd-86ca.4).

The world is built here, with no network (rule 13):

- a vendor repository reached by file://, holding a copy of this checkout's
  package under git-semver/, committed and tagged git-semver/v0.6.0, then
  git-semver/v0.6.1 (VERSION raised), beside a root release of its own
  (another tag series);
- git config that sends https://github.com/mangimangi/git-cicd to it
  (url.<file://...>.insteadOf, in a global config of the test's own), so
  the address is the real one, mangimangi/git-cicd:git-semver;
- a scratch repository with this checkout's git-vendored installed
  (git-vendored/install.sh from this checkout).

`.vendored/install mangimangi/git-cicd:git-semver` installs what
mangimangi/git-semver's installer installed at 0.5.1 (read from the history
brought across under git-semver/), less .github/workflows/version-bump.yml,
which 0.6.0 removed; then an update goes from 0.6.0 to 0.6.1, and a second
update changes nothing.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PACKAGE = "git-semver"
ROOT = Path(__file__).resolve().parent.parent      # git-semver/
REPO_ROOT = ROOT.parent                             # the repository
ADDRESS = "mangimangi/git-cicd:git-semver"
GITHUB = "https://github.com/mangimangi/git-cicd.git"  # git-vendored's URL for it
REMOVED_IN_0_6_0 = {".github/workflows/version-bump.yml"}
# What this checkout's installer adds since (its package is tagged 0.6.0 and
# 0.6.1 in the world below): the git-cicd jobs it ships.
ADDED_SINCE = {".vendored/pkg/git-semver/jobs.json"}


def _git(cwd, *args, env=None, check=True):
    result = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t",
         "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
        cwd=str(cwd), capture_output=True, text=True, env=env)
    if check:
        assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout.strip()


@pytest.fixture
def world(tmp_path, monkeypatch):
    for key in [k for k in os.environ if k.startswith(
            ("VENDOR_", "VENDORED_", "GIT_VENDORED", "CICD_", "GITHUB_"))]:
        monkeypatch.delenv(key, raising=False)
    for key in ("GH_TOKEN", "GIT_DEPS_OVERRIDES", "CI"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    # No gh: git-vendored reads the vendor with git only.
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "gh").write_text("#!/bin/sh\nexit 127\n")
    (bin_dir / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")

    suite = tmp_path / "git-cicd"
    suite.mkdir()
    _git(suite, "init", "-q", "-b", "main")
    files = _git(REPO_ROOT, "ls-files", "-z", "--", PACKAGE).split("\0")
    for rel in filter(None, files):
        source = REPO_ROOT / rel
        if not source.is_file():
            continue
        target = suite / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
        target.chmod(source.stat().st_mode & 0o777)
    (suite / "VERSION").write_text("9.9.9\n")
    (suite / PACKAGE / "VERSION").write_text("0.6.0\n")
    _git(suite, "add", "-A")
    _git(suite, "commit", "-qm", "git-semver 0.6.0")
    _git(suite, "tag", f"{PACKAGE}/v0.6.0")
    _git(suite, "tag", "v9.9.9")
    (suite / PACKAGE / "VERSION").write_text("0.6.1\n")
    _git(suite, "commit", "-qam", "git-semver 0.6.1")
    _git(suite, "tag", "-a", "-m", "git-semver 0.6.1", f"{PACKAGE}/v0.6.1")

    gitconfig = tmp_path / "gitconfig"
    gitconfig.write_text(
        f'[url "{suite.as_uri()}"]\n\tinsteadOf = {GITHUB}\n')
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(gitconfig))

    adopter = tmp_path / "adopter"
    adopter.mkdir()
    _git(adopter, "init", "-q", "-b", "main")
    run(adopter, "bash", REPO_ROOT / "git-vendored" / "install.sh", "0.5.0",
        env=dict(os.environ, VENDOR_CHECKOUT=str(REPO_ROOT)))
    commit(adopter, "git-vendored")
    return adopter


def run(cwd, *cmd, env=None, check=True):
    result = subprocess.run([str(c) for c in cmd], cwd=str(cwd),
                            capture_output=True, text=True, env=env,
                            timeout=300)
    if check:
        assert result.returncode == 0, result.stdout + result.stderr
    return result


def commit(path, message):
    _git(path, "add", "-A")
    _git(path, "commit", "-q", "--allow-empty", "-m", message)


def manifest(path):
    return set((path / ".vendored/manifests/git-semver.files")
               .read_text().splitlines())


def released_0_5_1(tmp_path):
    """mangimangi/git-semver's package at its release 0.5.1, from the
    history brought across under git-semver/ (the first commit whose
    git-semver/VERSION reads 0.5.1)."""
    log = _git(REPO_ROOT, "log", "--full-history", "--reverse",
               "--format=%H", "HEAD", "--", f"{PACKAGE}/VERSION")
    for sha in log.split():
        shown = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "show", f"{sha}:{PACKAGE}/VERSION"],
            capture_output=True, text=True)
        if shown.returncode == 0 and shown.stdout.strip() == "0.5.1":
            break
    else:
        pytest.fail("git-semver's release 0.5.1 is not in this repository's "
                    "history (a shallow checkout? CI checks out with "
                    "fetch-depth: 0)")
    old = tmp_path / "gs-0.5.1"
    old.mkdir()
    archive = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "archive", sha, PACKAGE],
        capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(old), "--strip-components=1"],
                   input=archive.stdout, check=True)
    return old


def test_installs_what_0_5_1_installed_less_the_removals_then_updates(
        world, tmp_path):
    # What mangimangi/git-semver's installer installs at 0.5.1, on a first
    # install (its manifest).
    old = released_0_5_1(tmp_path)
    by_0_5_1 = tmp_path / "by-0.5.1"
    by_0_5_1.mkdir()
    _git(by_0_5_1, "init", "-q", "-b", "main")
    run(by_0_5_1, "bash", old / "install.sh", "0.5.1",
        env=dict(os.environ, VENDOR_CHECKOUT=str(old),
                 VENDOR_INSTALL_DIR=".vendored/pkg/git-semver",
                 VENDOR_MANIFEST=".vendored/manifests/git-semver.files"))
    expected = manifest(by_0_5_1)
    assert expected == {
        ".vendored/pkg/git-semver/git-semver",
        ".vendored/pkg/git-semver/release",
        ".vendored/pkg/git-semver/git-host.requires.json",
        ".vendored/manifests/git-semver.schema",
        ".github/workflows/version-bump.yml",
    }

    # The package, installed by its address with this checkout's git-vendored.
    result = run(world, sys.executable, ".vendored/install", ADDRESS,
                 "--version", "0.6.0")
    assert "Installing git-semver v0.6.0 from" in result.stdout
    assert manifest(world) == expected - REMOVED_IN_0_6_0 | ADDED_SINCE
    for rel in manifest(world):
        assert (world / rel).is_file(), rel
    assert not (world / ".github/workflows/version-bump.yml").exists()
    versions = world / ".vendored/manifests/git-semver.version"
    assert versions.read_text().strip() == "0.6.0"
    registry = json.loads(
        (world / ".vendored/manifests/git-semver.registry").read_text())
    assert registry["repo"] == "mangimangi/git-cicd"
    assert registry["package"] == PACKAGE
    assert registry["protected"] == [".vendored/pkg/git-semver/**"]
    config = json.loads(
        (world / ".vendored/configs/git-semver.json").read_text())
    assert config["bump_on"] == "pull_request"
    assert "_vendor" not in config
    assert (world / ".vendored/pkg/git-semver/release").read_bytes() == \
        (ROOT / "release").read_bytes()
    assert (world / ".vendored/pkg/git-semver/jobs.json").read_bytes() == \
        (ROOT / "templates" / "jobs.json").read_bytes()
    commit(world, "git-semver 0.6.0")

    # An update takes the package's newest release, 0.6.1.
    update = run(world, sys.executable, ".vendored/install", PACKAGE)
    assert versions.read_text().strip() == "0.6.1", update.stdout
    assert manifest(world) == expected - REMOVED_IN_0_6_0 | ADDED_SINCE
    commit(world, "git-semver 0.6.1")

    # A second run changes nothing.
    run(world, sys.executable, ".vendored/install", PACKAGE)
    assert _git(world, "status", "--porcelain") == ""
