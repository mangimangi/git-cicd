"""git-vendored as the package git-vendored of mangimangi/git-cicd (gcd-ab12.3).

git-vendored's bootstrap is its installer, git-vendored/templates/install, run
from a clone of the repository that holds the package and given its address
(README, "Install"). It registers git-vendored as that package
(`"repo": <the repository>, "package": "git-vendored"`), so the update's
handover resolves git-vendored in the package's tag series
(`git-vendored/vX.Y.Z`) and runs `git-vendored/templates/install` at the
newest one.

The repository here is a local one (file://) holding a copy of this
checkout's package, committed and tagged git-vendored/v0.5.0, then
git-vendored/v0.5.1 (VERSION raised and a marker line in its installer, so
the installed .vendored/install shows which ran). Nothing reaches the
network.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import (GIT_ISOLATION_ENV, VendorRepo, copy_git_vendored,
                      labels_file)

PACKAGE = "git-vendored"
ROOT = Path(__file__).resolve().parent.parent
MARKER = "# git-vendored 0.5.1 (test release)\n"
REGISTRY = {
    "package": PACKAGE,
    "install_branch": "chore/install-git-vendored",
    "allowed": [".vendored/configs/git-vendored.json"],
}


def _env(**extra):
    """No token, no CI, and no branch of the change this suite runs for:
    `check` reads that one before the scratch repository's own."""
    env = {k: v for k, v in os.environ.items()
           if k not in ("GIT_VENDORED_HANDOVER", "VENDORED_OVERRIDES",
                        "GH_TOKEN", "GITHUB_TOKEN",
                        "CICD_READ_TOKEN", "CICD_WRITE_TOKEN", "VENDOR_PAT",
                        "GITHUB_ACTIONS", "CI", "CICD_SOURCE_BRANCH",
                        "GITHUB_HEAD_REF", "GITHUB_BASE_REF")}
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


@pytest.fixture
def suite(tmp_path_factory, monkeypatch):
    """The repository holding the package, tagged git-vendored/v0.5.0 and
    git-vendored/v0.5.1, with a root tag of its own (another series)."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    repo = VendorRepo(tmp_path_factory.mktemp("suite") / "git-cicd")
    copy_git_vendored(repo.path / PACKAGE)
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


def _install(suite, checkout, path, version):
    """The bootstrap: the installer of a clone, run in the repository."""
    return _run(path, sys.executable, checkout / PACKAGE / "templates/install",
                f"{suite.url}:{PACKAGE}", "--version", version)


def _bootstrap(suite, tmp_path):
    """A repository bootstrapped at 0.5.0 from a clone of the suite."""
    checkout = _clone(suite, f"{PACKAGE}/v0.5.0", tmp_path / "checkout")
    path = _scratch(tmp_path / "adopter")
    result = _install(suite, checkout, path, "0.5.0")
    _commit(path, "bootstrap git-vendored 0.5.0")
    return path, result


def _registry(path):
    return json.loads(
        (path / ".vendored/manifests/git-vendored.registry").read_text())


def _installed_files(path):
    """Every file the install left, relative to the repository."""
    return sorted(str(p.relative_to(path)) for p in path.rglob("*")
                  if p.is_file() and ".git" not in p.relative_to(path).parts)


def test_the_bootstrap_installs_what_install_json_names(suite, tmp_path):
    path, _ = _bootstrap(suite, tmp_path)
    shipped = json.loads((ROOT / "install.json").read_text())
    files = [entry["to"] for entry in shipped["files"]
             if not entry["from"].startswith("../shared/")]
    package = ".vendored/pkg/git-vendored"
    files = sorted([*files, f"{package}/common.py",
                    f"{package}/hosts/github.com.py",
                    f"{package}/runners/github-actions.py",
                    ".vendored/manifests/git-vendored.schema"])
    manifests = path / ".vendored/manifests"
    assert (manifests / "git-vendored.files").read_text().splitlines() == files
    assert _installed_files(path) == sorted([
        *files, ".vendored/configs/git-vendored.json",
        *(f".vendored/manifests/git-vendored.{kind}"
          for kind in ("commit", "files", "registry", "version"))])
    assert (manifests / "git-vendored.version").read_text() == "0.5.0\n"
    assert _registry(path) == dict(REGISTRY, repo=suite.url)
    assert (path / ".vendored/configs/git-vendored.json").read_text() == "{}\n"


def test_update_hands_over_to_the_package_release_then_changes_nothing(
        suite, tmp_path):
    path, _ = _bootstrap(suite, tmp_path)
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


def test_a_registry_that_still_holds_protected(suite, tmp_path):
    """Up to 0.18 an install wrote the field: it is read by nothing, and the
    next install writes the registry without it."""
    path, _ = _bootstrap(suite, tmp_path)
    registry = path / ".vendored/manifests/git-vendored.registry"
    old = dict(_registry(path), protected=[".vendored/**", "own/**"])
    registry.write_text(json.dumps(old, indent=2) + "\n")
    _commit(path, "as 0.18 left it")

    def checked(branch, change):
        _run(path, "git", "switch", "-q", "-c", branch)
        change()
        _commit(path, branch)
        return _run(path, sys.executable, ".vendored/check", "--base", "main",
                    check=False)

    def edit(name):
        (path / name).parent.mkdir(exist_ok=True)
        (path / name).write_text("ours\n")

    said = checked("work", lambda: edit("own/file"))
    assert said.returncode == 0, said.stdout
    _run(path, "git", "checkout", "-q", "main")
    said = checked("chore/install-git-vendored", lambda: _run(
        path, sys.executable, ".vendored/install", "all"))
    assert said.returncode == 0, said.stdout
    assert _registry(path) == dict(REGISTRY, repo=suite.url)
    _run(path, "git", "checkout", "-q", "-B", "main")
    said = checked("later", lambda: edit("own/file"))
    assert said.returncode == 0, said.stdout
    said = checked("wrong", lambda: edit(".vendored/remove"))
    assert said.returncode == 1 and ".vendored/remove" in said.stdout


def test_all_updates_git_vendored_by_its_package(suite, tmp_path):
    path, _ = _bootstrap(suite, tmp_path)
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
    path, _ = _bootstrap(suite, tmp_path)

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
    path, _ = _bootstrap(suite, tmp_path)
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
    _install(suite, checkout, path, "0.5.0")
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
