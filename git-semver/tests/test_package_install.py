"""git-semver installs as the package git-semver of mangimangi/git-tools
(gcd-86ca.4), from its install.json.

The world is built here, with no network (rule 13):

- a vendor repository reached by file://, holding a copy of this checkout's
  package under git-semver/, its shared/ and its LICENSE, committed and tagged git-semver/v0.6.0, then
  git-semver/v0.6.1 (VERSION raised), beside a root release of its own
  (another tag series);
- git config that sends https://github.com/mangimangi/git-tools to it
  (url.<file://...>.insteadOf, in a global config of the test's own), so
  the address is the real one, mangimangi/git-tools:git-semver;
- an empty repository, into which this checkout's git-vendored installs.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import git_semver

PACKAGE = "git-semver"
ROOT = Path(__file__).resolve().parent.parent      # git-semver/
REPO_ROOT = ROOT.parent                             # the repository
INSTALL = REPO_ROOT / "git-vendored" / "templates" / "install"
ADDRESS = "mangimangi/git-tools:git-semver"
GITHUB = "https://github.com/mangimangi/git-tools.git"  # git-vendored's URL for it
PKG = ".vendored/pkg/git-semver"
CONFIG = ".vendored/configs/git-semver.json"
FILES = {f"{PKG}/git-semver": "git-semver",
         f"{PKG}/git-host.requires.json": "git-host.requires.json",
         f"{PKG}/jobs.json": "templates/jobs.json",
         **{f"{PKG}/templates/{name}": f"templates/{name}" for name in (
             "config.schema", "components.schema", "components.view.json")},
         f"{PKG}/common.py": "../shared/common.py",
         f"{PKG}/LICENSE": "../LICENSE",
         f"{PKG}/hosts/github.com.py": "../shared/hosts/github.com.py",
         f"{PKG}/runners/github-actions.py":
             "../shared/runners/github-actions.py"}


def _git(cwd, *args):
    result = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t",
         "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
        cwd=str(cwd), capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout.strip()


@pytest.fixture
def world(tmp_path, monkeypatch):
    for key in [k for k in os.environ if k.startswith(
            ("VENDORED_", "GIT_VENDORED", "CICD_", "GITHUB_"))]:
        monkeypatch.delenv(key, raising=False)
    for key in ("GH_TOKEN", "CI"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")

    suite = tmp_path / "git-cicd"
    suite.mkdir()
    _git(suite, "init", "-q", "-b", "main")
    listed = _git(REPO_ROOT, "ls-files", "-z", "-co", "--exclude-standard",
                  "--", PACKAGE, "shared/", "LICENSE")
    for rel in filter(None, listed.split("\0")):
        source = REPO_ROOT / rel
        if source.is_file():
            target = suite / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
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
    return adopter


def install(path, *args):
    result = subprocess.run([sys.executable, str(INSTALL), *args], cwd=path,
                            capture_output=True, text=True, timeout=300)
    assert result.returncode == 0, result.stdout + result.stderr
    _git(path, "add", "-A")
    _git(path, "commit", "-q", "--allow-empty", "-m", " ".join(args))
    return result


def read(path, rel):
    return (path / rel).read_text()


def test_install_update_and_nothing_to_do(world):
    install(world, ADDRESS, "--version", "0.6.0")
    manifests = ".vendored/manifests/git-semver"
    assert set(read(world, f"{manifests}.files").splitlines()) == set(FILES)
    for rel, source in FILES.items():
        assert (world / rel).read_bytes() == (ROOT / source).read_bytes(), rel
        assert os.access(world / rel, os.X_OK) is (source == "git-semver"), rel
    assert read(world, f"{manifests}.version") == "0.6.0\n"
    assert json.loads(read(world, f"{manifests}.registry")) == {
        "repo": "mangimangi/git-tools", "package": PACKAGE,
        "install_branch": "chore/install-git-semver",
        "allowed": [CONFIG], "generates": None}
    assert read(world, CONFIG) == (ROOT / "templates/config.json").read_text()
    assert not (world / ".github").exists()

    # An update takes the package's newest release and leaves the config.
    (world / CONFIG).write_text('{"files": ["mine/**"]}')
    install(world, PACKAGE)
    assert read(world, f"{manifests}.version") == "0.6.1\n"
    assert read(world, CONFIG) == '{"files": ["mine/**"]}'
    before = _git(world, "rev-parse", "HEAD^{tree}")
    install(world, PACKAGE)
    assert _git(world, "rev-parse", "HEAD^{tree}") == before


def test_the_default_config_is_one_the_tool_takes():
    """It has no key the tool refuses, so none that is a comment."""
    git_semver.load_config(ROOT / "templates" / "config.json")
