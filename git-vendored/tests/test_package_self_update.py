"""git-vendored as the package git-vendored of mangimangi/git-cicd (gcd-ab12.3).

git-vendored's bootstrap is the package's installer, git-vendored/install.sh,
run from a checkout of the repository that holds the package; with no
registry installed it registers git-vendored as that package
(`"repo": <the repository>, "package": "git-vendored"`), so the update's
handover resolves git-vendored in the package's tag series
(`git-vendored/vX.Y.Z`) and runs `git-vendored/templates/install` at the
newest one.

The repository here is a local one (file://) holding a copy of this
checkout's package, committed and tagged git-vendored/v0.5.0, then
git-vendored/v0.5.1 (VERSION raised and a marker line in its installer, so
the installed .vendored/install shows which ran). Nothing reaches the
network. The installer of git-vendored's last release from
mangimangi/git-vendored, 0.4.1, is read from this repository's history
(the history brought across under git-vendored/), not fetched.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import (GIT_ISOLATION_ENV, REPO_ROOT, VendorRepo, labels_file,
                      released_commit)

PACKAGE = "git-vendored"
ROOT = Path(__file__).resolve().parent.parent
# What the package ships (install.sh reads these from its checkout).
PACKAGE_FILES = ("install.sh", "git-host.requires.json", "VERSION",
                 "templates")
MARKER = "# git-vendored 0.5.1 (test release)\n"
REGISTRY = {
    "repo": "mangimangi/git-cicd",
    "package": PACKAGE,
    "install_branch": "chore/install-git-vendored",
    "protected": [".vendored/**", ".github/workflows/install-vendored.yml",
                  ".github/workflows/check-vendor.yml"],
}


def _env(**extra):
    env = {k: v for k, v in os.environ.items()
           if k not in ("GIT_VENDORED_HANDOVER", "VENDORED_OVERRIDES",
                        "GH_TOKEN", "GITHUB_TOKEN",
                        "CICD_READ_TOKEN", "CICD_WRITE_TOKEN", "VENDOR_PAT",
                        "GITHUB_ACTIONS", "CI", "VENDORED_VENDOR",
                        "VENDORED_VERSION", "VENDOR_PACKAGE", "VENDOR_REF",
                        "VENDOR_REPO", "VENDOR_CHECKOUT", "VENDOR_MANIFEST",
                        "VENDOR_INSTALL_DIR")}
    env.update(GIT_ISOLATION_ENV)
    env.update(extra)
    return env


def _run(cwd, *cmd, env=None, check=True):
    result = subprocess.run([str(c) for c in cmd], cwd=str(cwd),
                            capture_output=True, text=True,
                            env=env or _env(), timeout=300)
    if check:
        assert result.returncode == 0, result.stdout + result.stderr
    return result


def _copy_package(dest):
    """This checkout's package, as a repository holds it: dest/git-vendored/."""
    archive = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z", "--", *PACKAGE_FILES],
        capture_output=True, check=True)
    for rel in archive.stdout.decode().split("\0"):
        if not rel:
            continue
        target = dest / PACKAGE / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        source = ROOT / rel
        target.write_bytes(source.read_bytes())
        target.chmod(source.stat().st_mode & 0o777)


@pytest.fixture
def suite(tmp_path_factory, monkeypatch):
    """The repository holding the package, tagged git-vendored/v0.5.0 and
    git-vendored/v0.5.1, with a root tag of its own (another series)."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    repo = VendorRepo(tmp_path_factory.mktemp("suite") / "git-cicd")
    _copy_package(repo.path)
    repo.write("VERSION", "9.9.9\n")
    repo.write(f"{PACKAGE}/VERSION", "0.5.0\n")
    repo.commit("git-vendored 0.5.0")
    repo.tag(f"{PACKAGE}/v0.5.0")
    repo.tag("v9.9.9")
    repo.write(f"{PACKAGE}/VERSION", "0.5.1\n")
    installer = repo.path / PACKAGE / "templates" / "install"
    text = installer.read_text()
    first, rest = text.split("\n", 1)
    installer.write_text(first + "\n" + MARKER + rest)
    repo.commit("git-vendored 0.5.1")
    repo.tag(f"{PACKAGE}/v0.5.1", annotated=True)
    repo.installer_051 = installer.read_bytes()
    repo.commit_051 = repo.rev("HEAD")
    return repo


def _clone(suite, tag, dest):
    _run(dest.parent, "git", "clone", "-q", "--depth", "1", "--branch", tag,
         "-c", "advice.detachedHead=false", suite.url, dest)
    return dest


def _scratch(path):
    path.mkdir()
    _run(path, "git", "init", "-q", "-b", "main")
    return path


def _commit(path, message):
    _run(path, "git", "add", "-A")
    _run(path, "git", "-c", "user.name=t", "-c", "user.email=t@t",
         "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty",
         "-m", message)


def _bootstrap(suite, tmp_path, *repo_arg):
    """A repository bootstrapped at 0.5.0 from a checkout of the suite."""
    checkout = _clone(suite, f"{PACKAGE}/v0.5.0", tmp_path / "checkout")
    path = _scratch(tmp_path / "adopter")
    result = _run(path, "bash", checkout / PACKAGE / "install.sh", "0.5.0",
                  *repo_arg, env=_env(VENDOR_CHECKOUT=str(checkout)))
    _commit(path, "bootstrap git-vendored 0.5.0")
    return path, result


def _registry(path):
    return json.loads(
        (path / ".vendored/manifests/git-vendored.registry").read_text())


def _installed_files(path):
    """Every file the install left, relative to the repository."""
    return sorted(str(p.relative_to(path)) for p in path.rglob("*")
                  if p.is_file() and ".git" not in p.relative_to(path).parts)


def test_bootstrap_installs_what_0_4_1_installs_and_registers_the_package(
        suite, tmp_path):
    commit = released_commit("0.4.1")
    if commit is None:
        pytest.fail("git-vendored's release 0.4.1 is not in this "
                    "repository's history (a shallow checkout? CI checks "
                    "out with fetch-depth: 0)")
    old = tmp_path / "gv-0.4.1"
    old.mkdir()
    archive = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "archive", commit, PACKAGE],
        capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(old), "--strip-components=1"],
                   input=archive.stdout, check=True)
    before = _scratch(tmp_path / "by-0.4.1")
    _run(before, "bash", old / "install.sh", "0.4.1",
         env=_env(VENDOR_CHECKOUT=str(old)))

    path, result = _bootstrap(suite, tmp_path)
    assert "Installing git-vendored v0.5.0 from mangimangi/git-cicd" in \
        result.stdout
    manifest = ".vendored/manifests/git-vendored.files"
    # what 0.4.1 installs, and the step of update-vendored-workspace, shipped
    # since 0.7.0 (gcd-f993.1), without feedback, gone in 0.10.0 (gcd-1342)
    added = ".vendored/pkg/git-vendored/update-vendored-workspace"
    gone = ".vendored/feedback"
    assert (path / manifest).read_text().splitlines() == sorted(
        {*(before / manifest).read_text().splitlines(), added} - {gone})
    assert (path / ".vendored/manifests/git-vendored.version").read_text() \
        == "0.5.0\n"
    # 0.4.1 also created .vendored/config.json, which nothing needs now;
    # the registry, and the commit installed (gcd-dd2d.3), 0.4.1 wrote neither
    registered = {".vendored/manifests/git-vendored.registry",
                  ".vendored/configs/git-vendored.json",
                  ".vendored/manifests/git-vendored.commit"}
    assert set(_installed_files(path)) - registered == \
        (set(_installed_files(before)) | {added}) - {".vendored/config.json",
                                                     gone}
    assert not registered & set(_installed_files(before))
    assert _registry(path) == REGISTRY
    assert json.loads(
        (path / ".vendored/configs/git-vendored.json").read_text()) == {}
    assert ".vendored/manifests/git-vendored.registry" not in \
        (path / manifest).read_text().splitlines()


def test_update_hands_over_to_the_package_release_then_changes_nothing(
        suite, tmp_path):
    path, _ = _bootstrap(suite, tmp_path, suite.url)
    assert _registry(path) == dict(REGISTRY, repo=suite.url)

    result = _run(path, sys.executable, ".vendored/install", PACKAGE)
    out = result.stdout + result.stderr
    assert "git-vendored 0.5.0 -> 0.5.1: handing the update over to " \
        "git-vendored git-vendored/v0.5.1" in out
    manifests = path / ".vendored" / "manifests"
    assert (manifests / "git-vendored.version").read_text().strip() == "0.5.1"
    # the 0.5.1 installer ran and installed itself
    assert (path / ".vendored/install").read_bytes() == suite.installer_051
    assert (manifests / "git-vendored.commit").read_text().strip() == \
        suite.commit_051
    assert _registry(path) == dict(REGISTRY, repo=suite.url)
    _commit(path, "git-vendored 0.5.1")

    again = _run(path, sys.executable, ".vendored/install", PACKAGE)
    assert "handing the update over" not in again.stdout
    assert _run(path, "git", "status", "--porcelain").stdout == ""


def test_all_updates_git_vendored_by_its_package(suite, tmp_path):
    path, _ = _bootstrap(suite, tmp_path, suite.url)
    result = _run(path, sys.executable, ".vendored/install", "all")
    assert "handing the update over to git-vendored git-vendored/v0.5.1" in \
        result.stdout
    assert (path / ".vendored/manifests/git-vendored.version").read_text() \
        .strip() == "0.5.1"


def test_a_defect_label_on_the_package_release_is_honoured(suite, tmp_path):
    suite.git("checkout", "-q", "main")
    suite.write("release-labels.json", labels_file(**{
        f"{PACKAGE}/v0.5.1": [("defect", "breaks the update", "0.5.2",
                               suite.commit_051)]}))
    suite.commit("label git-vendored/v0.5.1")
    path, _ = _bootstrap(suite, tmp_path, suite.url)

    # latest stays 0.5.0, the version installed: nothing changes
    latest = _run(path, sys.executable, ".vendored/install", PACKAGE)
    assert "handing the update over" not in latest.stdout
    assert "passed over" in latest.stdout and "breaks the update" in \
        latest.stdout
    assert (path / ".vendored/manifests/git-vendored.version").read_text() \
        .strip() == "0.5.0"
    assert _run(path, "git", "status", "--porcelain").stdout == ""

    # named, it is refused, naming the label and --allow-labelled
    named = _run(path, sys.executable, ".vendored/install", PACKAGE,
                 "--version", "0.5.1", check=False)
    assert named.returncode != 0
    assert "breaks the update" in named.stdout
    assert "--allow-labelled" in named.stdout
    assert _run(path, "git", "status", "--porcelain").stdout == ""

    # with --allow-labelled it is installed
    allowed = _run(path, sys.executable, ".vendored/install", PACKAGE,
                   "--version", "0.5.1", "--allow-labelled")
    assert "handing the update over to git-vendored git-vendored/v0.5.1" in \
        allowed.stdout
    assert (path / ".vendored/install").read_bytes() == suite.installer_051


def test_an_override_by_the_repository_hands_over_at_its_commit(
        suite, tmp_path):
    path, _ = _bootstrap(suite, tmp_path, suite.url)
    result = _run(path, sys.executable, ".vendored/install", PACKAGE,
                  env=_env(VENDORED_OVERRIDES=f"{suite.url}="
                           f"{suite.commit_051}"))
    out = result.stdout + result.stderr
    assert f"handing over to override {suite.commit_051}" in out
    assert (path / ".vendored/install").read_bytes() == suite.installer_051
    manifests = path / ".vendored" / "manifests"
    assert (manifests / "git-vendored.commit").read_text().strip() == \
        suite.commit_051
    assert (manifests / "git-vendored.version").read_text().strip() == \
        suite.commit_051


def test_the_bootstrap_records_the_commit_so_the_next_install_does_not_warn(
        suite, tmp_path):
    """gcd-dd2d.3: a repository moved from an older install kept that
    install's .commit, and the next install warned that the tag "now points
    at" another commit."""
    checkout = _clone(suite, f"{PACKAGE}/v0.5.0", tmp_path / "checkout")
    path = _scratch(tmp_path / "adopter")
    manifests = path / ".vendored" / "manifests"
    manifests.mkdir(parents=True)
    # left by an earlier install: another release's commit
    (manifests / "git-vendored.commit").write_text(suite.commit_051 + "\n")
    (manifests / "git-vendored.version").write_text("0.4.1\n")
    _run(path, "bash", checkout / PACKAGE / "install.sh", "0.5.0", suite.url,
         env=_env(VENDOR_CHECKOUT=str(checkout)))
    tagged = _run(suite.path, "git", "rev-parse",
                  f"{PACKAGE}/v0.5.0^{{commit}}").stdout.strip()
    assert (manifests / "git-vendored.commit").read_text() == tagged + "\n"
    _commit(path, "bootstrap git-vendored 0.5.0")

    result = _run(path, sys.executable, ".vendored/install", PACKAGE,
                  "--version", "0.5.0")
    out = result.stdout + result.stderr
    assert "now points at" not in out, out
    assert (manifests / "git-vendored.commit").read_text() == tagged + "\n"
    assert _run(path, "git", "status", "--porcelain").stdout == ""
