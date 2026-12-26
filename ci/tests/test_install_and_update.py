"""The real packages, installed as a repository installs them: a first install
into an empty repository by the README's lines, an update from the release
before install.json (git-vendored 0.15.0, whose own installer starts it), one
from the release before shared/common.py (0.16.0), and an update of this
repository with its four packages.

The packages' source is a clone of this checkout, with every tag, and the
working tree's packages tagged 99.0.0 on top; git reaches it wherever
mangimangi/git-cicd is named (url.<copy>.insteadOf in a global config of the
test's own). No network, no token.
"""

import json
import os
import re
import shutil
import subprocess
import sys

import adapter_cases
import pytest

from tests.conftest import CI, GIT_ENV

REPO_ROOT = CI.parent
PACKAGES = ("git-vendored", "git-cicd", "git-docs", "git-semver")
NEW = "99.0.0"
BEFORE = "0.15.0"  # the last git-vendored installed by a script
BESIDE = {"git-cicd": "0.28.0", "git-docs": "0.4.0", "git-semver": "0.14.0"}
# the last releases without a copy of shared/common.py
UNSHARED = {"git-vendored": "0.16.0", "git-cicd": "0.29.0",
            "git-docs": "0.5.0", "git-semver": "0.15.0"}
# the last releases with the host and the runner inside each program
INLINE = {"git-vendored": "0.17.1", "git-cicd": "0.30.1",
          "git-docs": "0.6.1", "git-semver": "0.16.1"}
COMMON = (REPO_ROOT / "shared/common.py").read_bytes()
# the adapters each package has of its own, and of shared/
ADAPTERS = {
    "git-vendored": ["shared/hosts/github.com.py",
                     "shared/runners/github-actions.py"],
    "git-cicd": ["shared/hosts/github.com.py", "git-cicd/facts/github.com.py",
                 "git-cicd/runners/github-actions.py"],
    "git-docs": ["shared/hosts/github.com.py"],
    "git-semver": ["shared/hosts/github.com.py",
                   "shared/runners/github-actions.py"]}
CICD = ".vendored/pkg/git-cicd/git-cicd"
INSTALL = (sys.executable, ".vendored/install")
BRANCH = "chore/install-vendors"


class Repository:
    def __init__(self, path, env):
        self.path, self.env = path, env

    def run(self, *command, **env):
        return subprocess.run(command, cwd=self.path, capture_output=True,
                              text=True, env={**self.env, **env})

    def ok(self, *command, **env):
        result = self.run(*command, **env)
        assert result.returncode == 0, \
            (command, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def commit(self, message):
        self.ok("git", "add", "-A")
        self.ok("git", "commit", "--quiet", "--allow-empty", "-m", message)

    def installed(self, kind="version"):
        found = {}
        for package in PACKAGES:
            path = self.path / f".vendored/manifests/{package}.{kind}"
            if path.is_file():
                found[package] = path.read_text().strip()
        return found

    def shares(self):
        """The packages that have a copy of this source's shared/common.py,
        recorded as the package's file, and its adapters with it."""
        found = []
        for package, files in self.installed("files").items():
            path = f".vendored/pkg/{package}/common.py"
            assert (path in files.splitlines()) == (self.path / path).exists()
            if path in files.splitlines() and \
                    (self.path / path).read_bytes() == COMMON:
                for source in ADAPTERS[package]:
                    copy = f".vendored/pkg/{package}/" + \
                        source.partition("/")[2]
                    assert copy in files.splitlines()
                    assert (self.path / copy).read_bytes() == \
                        (REPO_ROOT / source).read_bytes()
                found.append(package)
        return found

    def holds(self, base):
        """The update just made is whole: the vendor check passes on its
        commit, the workflows match the config, nothing of a script is left
        and a second update has nothing to do."""
        self.commit("update")
        self.ok(sys.executable, ".vendored/check", "--base", base,
                CICD_SOURCE_BRANCH=BRANCH)
        assert "workflows match config" in self.ok(CICD, "verify")
        assert not (self.path / ".vendored/lib").exists()
        for name, text in self.installed("files").items():
            for listed in text.splitlines():
                assert (self.path / listed).is_file(), (name, listed)
        self.ok(*INSTALL, "all")
        assert self.ok("git", "status", "--porcelain") == ""


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    """The environment in which mangimangi/git-cicd is the clone."""
    base = tmp_path_factory.mktemp("source")
    config = base / "gitconfig"
    env = dict(GIT_ENV, GIT_CONFIG_GLOBAL=str(config), HOME=str(base),
               GIT_ALLOW_PROTOCOL="file", PYTHONDONTWRITEBYTECODE="1",
               PATH=os.pathsep.join([os.path.dirname(sys.executable),
                                     os.environ["PATH"]]))
    config.write_text(
        "[user]\n\tname = Test\n\temail = test@example.invalid\n"
        "[commit]\n\tgpgsign = false\n[tag]\n\tgpgsign = false\n"
        "[init]\n\tdefaultBranch = main\n")
    source = Repository(base / "git-cicd", env)
    subprocess.run(["git", "clone", "--quiet", "--shared", str(REPO_ROOT),
                    str(source.path)], check=True, env=env)
    for package in PACKAGES:
        shutil.rmtree(source.path / package)
        shutil.copytree(REPO_ROOT / package, source.path / package,
                        ignore=shutil.ignore_patterns("__pycache__",
                                                      ".coverage*"))
    adapter_cases.copy_shared(source.path / "shared")
    source.commit("the packages of the working tree")
    for package in PACKAGES:
        source.ok("git", "tag", f"{package}/v{NEW}")
    with config.open("a") as f:
        f.write(f'[url "file://{source.path}"]\n'
                "\tinsteadOf = https://github.com/mangimangi/git-cicd.git\n")
    return env


@pytest.fixture
def repo(tmp_path, env):
    repo = Repository(tmp_path / "repository", env)
    repo.path.mkdir()
    repo.ok("git", "init", "--quiet")
    return repo


def readme_blocks(heading):
    """The code blocks of a section of git-vendored's README."""
    text = (REPO_ROOT / "git-vendored/README.md").read_text()
    section = re.search(rf"^## {heading}\n(.*?)(?=^## )", text, re.M | re.S)[1]
    return re.findall(r"^```\w+\n(.*?)^```$", section, re.M | re.S)


def test_a_first_install_into_an_empty_repository_as_the_readme_says(repo):
    line, = readme_blocks("Install")
    assert line.count("templates/install") == 1
    out = repo.ok("bash", "-euc", line, TMPDIR=str(repo.path.parent))
    assert "Added vendor: git-vendored" in out
    assert repo.installed() == {"git-vendored": NEW}
    assert repo.shares() == ["git-vendored"]
    assert (repo.path / ".vendored/install").read_bytes() == \
        (REPO_ROOT / "git-vendored/templates/install").read_bytes()

    # what it installed works: the README's next lines
    add, config = readme_blocks("The smallest config")
    repo.ok("bash", "-euc", add)
    (repo.path / ".vendored/configs/git-cicd.json").write_text(config)
    repo.ok(CICD, "generate")
    repo.commit("install git-vendored and git-cicd")
    assert repo.shares() == ["git-vendored", "git-cicd"]
    assert "workflows match config" in repo.ok(CICD, "verify")
    repo.ok(*INSTALL, "all")
    assert repo.ok("git", "status", "--porcelain") == ""


@pytest.fixture
def before(repo):
    """The four packages at the releases before install.json, installed by
    their own scripts, with the jobs they ship taken."""
    clone = repo.path.parent / "clone"
    repo.ok("git", "clone", "--quiet", "--depth", "1", "--branch",
            f"git-vendored/v{BEFORE}",
            "https://github.com/mangimangi/git-cicd.git", str(clone))
    repo.ok("bash", str(clone / "git-vendored/install.sh"), BEFORE,
            VENDOR_CHECKOUT=str(clone))
    for package, version in BESIDE.items():
        repo.ok(*INSTALL, f"mangimangi/git-cicd:{package}", "--version",
                version)
    config = repo.path / ".vendored/configs/git-cicd.json"
    config.write_text(json.dumps({"jobs": {}, "include": [
        {"path": f".vendored/pkg/{package}/jobs.json", "jobs": {
            job: {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]}}}
        for package, job in (("git-vendored", "update-vendored"),
                             ("git-semver", "check-version"))]}))
    repo.ok(CICD, "generate")
    assert (repo.path / ".vendored/lib/vendor-helpers.sh").is_file()
    repo.commit("before install.json")
    return repo


def test_an_update_from_the_release_before_install_json(before):
    assert before.installed() == {"git-vendored": BEFORE, **BESIDE}
    registry = before.path / ".vendored/manifests/git-cicd.registry"
    registry.write_text(json.dumps(dict(json.loads(registry.read_text()),
                                        automerge=True)))
    before.commit("automerge")
    base = before.ok("git", "rev-parse", "HEAD").strip()
    out = before.ok(*INSTALL, "all")
    assert (f"git-vendored {BEFORE} -> {NEW}: handing the update over to "
            f"git-vendored git-vendored/v{NEW}") in out
    assert before.installed() == dict.fromkeys(PACKAGES, NEW)
    assert (before.path / ".vendored/install").read_bytes() == \
        (REPO_ROOT / "git-vendored/templates/install").read_bytes()
    assert json.loads(registry.read_text())["automerge"] is True
    before.holds(base)


def test_git_vendored_alone_can_be_updated_first(before):
    """The others stay at a release without an install.json, which matters
    only when they are updated; the workflows are still regenerated."""
    base = before.ok("git", "rev-parse", "HEAD").strip()
    before.ok(*INSTALL, "git-vendored")
    assert before.installed() == {"git-vendored": NEW, **BESIDE}
    before.commit("git-vendored first")
    before.ok(CICD, "verify")
    before.ok(*INSTALL, "all")
    assert before.installed() == dict.fromkeys(PACKAGES, NEW)
    before.holds(base)


def released(repo, versions):
    """The four packages at `versions`, releases, the first installed as its
    README says and the others by it."""
    clone = repo.path.parent / "clone"
    version = versions["git-vendored"]
    repo.ok("git", "clone", "--quiet", "--depth", "1", "--branch",
            f"git-vendored/v{version}",
            "https://github.com/mangimangi/git-cicd.git", str(clone))
    for package, version in versions.items():
        installer = INSTALL if package != "git-vendored" else (
            sys.executable, str(clone / "git-vendored/templates/install"))
        repo.ok(*installer, f"mangimangi/git-cicd:{package}", "--version",
                version)
    repo.commit("the releases")
    assert (repo.installed(), repo.shares()) == (versions, [])
    return repo


@pytest.fixture
def unshared(repo):
    """The releases before shared/common.py."""
    return released(repo, UNSHARED)


@pytest.mark.parametrize("versions", [UNSHARED, INLINE],
                         ids=["no-shared-file", "inline-hosts"])
def test_an_update_from_the_releases_before_the_shared_files(repo, versions):
    """In one run, which the new installer makes from its checkout, where the
    adapters are the source's; a second one changes nothing (holds)."""
    released(repo, versions)
    base = repo.ok("git", "rev-parse", "HEAD").strip()
    out = repo.ok(*INSTALL, "all")
    assert f"git-vendored {versions['git-vendored']} -> {NEW}: handing" in out
    assert repo.installed() == dict.fromkeys(PACKAGES, NEW)
    assert repo.shares() == list(PACKAGES)
    repo.holds(base)


@pytest.mark.parametrize("package,command", [
    ("git-semver", (".vendored/pkg/git-semver/git-semver", "--help")),
    ("git-docs", (".vendored/pkg/git-docs/git-docs", "--help")),
    ("git-cicd", (CICD, "verify"))])
def test_the_released_installer_brings_one_package_its_copy(
        unshared, package, command):
    """git-vendored 0.16.0 itself installs the package, whose tool runs with
    its copy beside three packages that have none."""
    unshared.ok(*INSTALL, package)
    assert unshared.installed() == {**UNSHARED, package: NEW}
    assert unshared.shares() == [package]
    unshared.ok(*command)


@pytest.mark.installed_tools
def test_an_update_of_this_repository(tmp_path, env):
    """This repository as it is, whichever release it has installed, with one
    generated workflow out of date: git-cicd's `generates` writes it anew."""
    repo = Repository(tmp_path / "this", env)
    subprocess.run(["git", "clone", "--quiet", "--shared", str(REPO_ROOT),
                    str(repo.path)], check=True, env=env)
    shutil.copytree(REPO_ROOT / ".vendored/configs",
                    repo.path / ".vendored/configs", dirs_exist_ok=True)
    workflow = repo.path / ".github/workflows/git-cicd-open.yml"
    expected = workflow.read_text()
    workflow.write_text("stale\n")
    repo.commit("a stale workflow")
    base = repo.ok("git", "rev-parse", "HEAD").strip()
    out = repo.ok(*INSTALL, "all")
    assert "wrote .github/workflows/git-cicd-open.yml" in out
    assert repo.installed() == dict.fromkeys(PACKAGES, NEW)
    assert repo.shares() == list(PACKAGES)
    assert "jobs" in expected and workflow.read_text() != "stale\n"
    repo.holds(base)
