"""The real packages, installed as a repository installs them: a first install
into an empty repository by the README's lines, an update from git-vendored
0.12.2 and the releases beside it, the oldest a repository of the workspace
still has (pearls, madreperla, medici), one package updated alone by the newest
release, and an update of this repository with its four packages.

The packages' source is a clone of this checkout, with every tag, and the
working tree's packages tagged 99.0.0 on top; git reaches it wherever
mangimangi/git-tools is named (url.<copy>.insteadOf in a global config of the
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
BEFORE = "0.12.2"  # installed by a script, as those beside it are
BESIDE = {"git-cicd": "0.20.0", "git-docs": "0.1.0", "git-semver": "0.10.0"}
# what they installed and nothing ships or reads now
GONE = (".vendored/audit", ".vendored/lib/vendor-helpers.sh",
        *(f".vendored/manifests/{package}.schema" for package in BESIDE))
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
        """The packages that have a copy of this source's shared/common.py
        and of its adapters, each recorded as the package's file."""
        found = []
        for package, files in self.installed("files").items():
            path = f".vendored/pkg/{package}/common.py"
            assert (path in files.splitlines()) == (self.path / path).exists()
            sources = {path: COMMON, **{
                f".vendored/pkg/{package}/" + source.partition("/")[2]:
                    (REPO_ROOT / source).read_bytes()
                for source in ADAPTERS[package]}}
            if set(sources) <= set(files.splitlines()) and all(
                    (self.path / copy).read_bytes() == held
                    for copy, held in sources.items()):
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
    """The environment in which mangimangi/git-tools is the clone."""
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
    source = Repository(base / "git-tools", env)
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
                "\tinsteadOf = https://github.com/mangimangi/git-tools.git\n"
                # The source's name before its rename, which the host
                # redirects: git-vendored 0.12.2 writes it in the registry,
                # and this repository's own registries have it.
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
    """The four packages at the releases a repository updates from, installed
    by their own scripts, with the jobs they ship taken."""
    clone = repo.path.parent / "clone"
    repo.ok("git", "clone", "--quiet", "--depth", "1", "--branch",
            f"git-vendored/v{BEFORE}",
            "https://github.com/mangimangi/git-tools.git", str(clone))
    repo.ok("bash", str(clone / "git-vendored/install.sh"), BEFORE,
            VENDOR_CHECKOUT=str(clone))
    for package, version in BESIDE.items():
        repo.ok(*INSTALL, f"mangimangi/git-tools:{package}", "--version",
                version)
    config = repo.path / ".vendored/configs/git-cicd.json"
    config.write_text(json.dumps({"jobs": {}, "include": [
        {"path": f".vendored/pkg/{package}/jobs.json", "jobs": {
            job: {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]}}}
        for package, job in (("git-vendored", "update-vendored"),
                             ("git-semver", "check-version"))]}))
    repo.ok(CICD, "generate")
    for name in GONE:
        assert (repo.path / name).is_file(), name
    repo.commit("the releases before")
    return repo


def test_an_update_from_the_oldest_release_in_use(before):
    """The registry it wrote does not say what git-cicd generates; the
    workflows, which change, are git-cicd's all the same."""
    assert before.installed() == {"git-vendored": BEFORE, **BESIDE}
    registry = before.path / ".vendored/manifests/git-cicd.registry"
    held = json.loads(registry.read_text())
    assert "generates" not in held
    registry.write_text(json.dumps(dict(held, automerge=True)))
    before.commit("automerge")
    base = before.ok("git", "rev-parse", "HEAD").strip()
    out = before.ok(*INSTALL, "all")
    assert (f"git-vendored {BEFORE} -> {NEW}: handing the update over to "
            f"git-vendored git-vendored/v{NEW}") in out
    assert before.installed() == dict.fromkeys(PACKAGES, NEW)
    assert (before.path / ".vendored/install").read_bytes() == \
        (REPO_ROOT / "git-vendored/templates/install").read_bytes()
    assert json.loads(registry.read_text())["automerge"] is True
    assert "wrote .github/workflows/" in out
    assert [name for name in GONE if (before.path / name).exists()] == []
    assert before.shares() == list(PACKAGES)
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


def test_a_manifest_with_workflows_is_read_after_the_handover(before, env):
    """The old release would take {workflows} for text. In a run for `all` it
    reads no manifest: the installer it hands over to does."""
    source = Repository(before.path.parent / "placeholder", env)
    before.ok("git", "clone", "--quiet",
              "https://github.com/mangimangi/git-tools.git", str(source.path))
    manifest = source.path / "git-cicd/install.json"
    text = manifest.read_text().replace(".github/workflows/", "{workflows}")
    assert text.count("{workflows}git-cicd-*.yml") == 2
    manifest.write_text(text)
    source.commit("{workflows}")
    source.ok("git", "push", "--quiet", "origin", "HEAD:refs/heads/placeholder")
    before.ok(*INSTALL, "all", VENDORED_OVERRIDES="git-cicd=placeholder")
    registry = json.loads((before.path / ".vendored/manifests/"
                           "git-cicd.registry").read_text())
    assert registry["allowed"] == [".vendored/configs/git-cicd.json",
                                   ".github/workflows/git-cicd-*.yml"]
    assert registry["generates"]["paths"] == [
        ".github/workflows/git-cicd-*.yml"]
    assert "workflows match config" in before.ok(CICD, "verify")


def newest(package):
    """The newest release of a package, by its tags in this checkout."""
    tags = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "tag", "--list", f"{package}/v*",
         "--sort=-version:refname"], capture_output=True, text=True).stdout
    return tags.split()[0].rpartition("/v")[2]


@pytest.fixture
def released(repo):
    """The four packages at their newest releases, the first installed as its
    README says and the others by it."""
    versions = {package: newest(package) for package in PACKAGES}
    clone = repo.path.parent / "clone"
    repo.ok("git", "clone", "--quiet", "--depth", "1", "--branch",
            f"git-vendored/v{versions['git-vendored']}",
            "https://github.com/mangimangi/git-tools.git", str(clone))
    for package, version in versions.items():
        installer = INSTALL if package != "git-vendored" else (
            sys.executable, str(clone / "git-vendored/templates/install"))
        repo.ok(*installer, f"mangimangi/git-tools:{package}", "--version",
                version)
    repo.commit("the releases")
    assert repo.installed() == versions
    return repo


@pytest.mark.parametrize("package,command", [
    ("git-semver", (".vendored/pkg/git-semver/git-semver", "--help")),
    ("git-docs", (".vendored/pkg/git-docs/git-docs", "--help")),
    ("git-cicd", (CICD, "verify"))])
def test_the_released_installer_updates_one_package(released, package,
                                                    command):
    """git-vendored's newest release itself reads the new install.json, since
    it hands over only an update of git-vendored."""
    versions = released.installed()
    out = released.ok(*INSTALL, package)
    assert "handing the update over" not in out
    assert released.installed() == {**versions, package: NEW}
    assert package in released.shares()
    released.ok(*command)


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
