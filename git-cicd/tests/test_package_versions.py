"""The package git-cicd has its own version, changelog and tag series
(git-semver's component `git-cicd` in .vendored/configs/git-semver.json:
git-cicd/VERSION, git-cicd/CHANGELOG.md, tags git-cicd/vX.Y.Z). The root
has no component any more (gcd-478d.3): its series ended at v0.6.1, the
last root install.sh (the handover of root installs to the package), which
the tag keeps; mangimangi/git-cicd is installed only by package.

Each test works in a scratch copy of this repository's working tree, run
with the installed git-semver (.vendored/pkg/git-semver/git-semver, copied
with the tree). Its release asks that HEAD be on the remote's default branch, so a local bare repository is the origin, with main pushed to it.
No network, no push to anything else, no token."""

import json
import os
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT, Repo, copy_working_tree

# The installed git-semver runs in every scratch copy.
pytestmark = pytest.mark.installed_tools

SEMVER = ".vendored/pkg/git-semver/git-semver"
# What check-bump says of the root, which has no component.
ROOT_SKIPPED = "root: skipped (no 'files' configured)"


def read(path):
    return path.read_text().strip()


@pytest.fixture
def scratch(tmp_path):
    """A repository holding this working tree in one commit on main, whose
    origin (a local bare repository) has main."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)],
                   check=True)
    path = tmp_path / "repo"
    path.mkdir()
    repo = Repo(path)
    copy_working_tree(path)
    repo.base = repo.commit("the change under test")
    repo.git("remote", "add", "origin", str(origin))
    repo.git("push", "-q", "origin", "main")
    repo.git("fetch", "-q", "origin")
    repo.git("remote", "set-head", "origin", "main")
    return repo


def semver(repo, *args):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITHUB_", "CICD_", "VENDORED_"))
           and k not in ("GH_TOKEN", "CICD_WRITE_TOKEN", "CICD_READ_TOKEN")}
    return subprocess.run([sys.executable, SEMVER, *args], cwd=repo.path,
                          capture_output=True, text=True, env=env)


def release(repo, bin_dir):
    """The release job's step, as the installed git-semver ships it, started
    by hand. git-semver before 0.9.0 asks gh for a page here too: a stand-in
    says that there is one."""
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / "gh").write_text("#!/bin/sh\nexit 0\n")
    (bin_dir / "gh").chmod(0o755)
    jobs = json.loads((repo.path / ".vendored/pkg/git-semver/jobs.json")
                      .read_text())["jobs"]
    (step,) = jobs["release"]["steps"]
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITHUB_", "CICD_", "VENDORED_"))
           and k != "GH_TOKEN"}
    env.update(CICD_TRIGGER="manual",
               PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    return subprocess.run([step] if isinstance(step, str) else step,
                          cwd=repo.path, capture_output=True, text=True,
                          env=env)


def tags(repo):
    return set(repo.git("tag", "-l").split())


def test_the_package_series_is_past_the_last_root_release():
    """The root's last release, v0.6.1, and the package's git-cicd/v0.6.1
    are the same version: a root install updated to v0.6.1 finds itself
    current in the package series. The root has no VERSION of its own."""
    assert not (REPO_ROOT / "VERSION").exists()
    package = tuple(int(part) for part in
                    read(REPO_ROOT / "git-cicd" / "VERSION").split("."))
    assert package >= (0, 6, 1)


def test_versions_are_read_per_component(scratch):
    for name in ("git-cicd", "git-vendored", "git-semver"):
        package = semver(scratch, "version", "--subdir", name)
        assert package.returncode == 0, package.stderr
        assert package.stdout.strip() == read(scratch.path / f"{name}/VERSION")


def test_release_creates_the_package_tags(scratch, tmp_path):
    """On the merge into main the release tags each component whose version
    is untagged: exactly git-cicd/v<git-cicd/VERSION>,
    git-vendored/v<git-vendored/VERSION> and git-semver/v<git-semver/VERSION>
    (git-vendored/v0.5.0 and git-semver/v0.6.0 when they were first released
    from here), and nothing else: no root tag (the root has no VERSION)."""
    expected = {f"git-cicd/v{read(scratch.path / 'git-cicd/VERSION')}",
                f"git-vendored/v{read(scratch.path / 'git-vendored/VERSION')}",
                f"git-semver/v{read(scratch.path / 'git-semver/VERSION')}"}
    for tag in expected & tags(scratch):  # made by a release already
        scratch.git("tag", "-d", tag)
    before = tags(scratch)
    result = release(scratch, tmp_path / "bin")
    assert result.returncode == 0, result.stdout + result.stderr
    assert tags(scratch) - before == expected
    assert tags(scratch) >= before
    again = release(scratch, tmp_path / "bin")
    assert again.returncode == 0, again.stdout + again.stderr
    assert "Nothing to release" in again.stdout
    assert tags(scratch) - before == expected


def check_bump(repo):
    return semver(repo, "check-bump", "--base", repo.base, "--no-fix")


def test_a_change_to_the_package_needs_the_package_bump_only(scratch):
    """A later change to a file under git-cicd/ alone fails check-bump for
    the git-cicd component only, and passes once git-cicd/VERSION alone is
    raised."""
    tool = scratch.path / "git-cicd" / "git-cicd"
    tool.write_text(tool.read_text() + "# a change\n")
    scratch.commit("change the package")
    result = check_bump(scratch)
    assert result.returncode == 1, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert ROOT_SKIPPED in lines
    assert any(line.startswith("git-cicd: FAIL: configured files changed "
                               "(git-cicd/git-cicd)") for line in lines)
    assert not any(line.startswith("root: FAIL") for line in lines)
    assert "git-vendored: no configured file changed" in lines

    version = scratch.path / "git-cicd" / "VERSION"
    major, minor, patch = read(version).split(".")
    version.write_text(f"{major}.{minor}.{int(patch) + 1}\n")
    scratch.commit("raise the package's version")
    result = check_bump(scratch)
    assert result.returncode == 0, result.stdout + result.stderr
    assert ROOT_SKIPPED in result.stdout.splitlines()
    assert "git-cicd: version raised" in result.stdout


def test_a_change_outside_the_packages_needs_no_bump(scratch):
    """The root has no component: a change to a file outside the packages
    (the root README.md) needs no version raised."""
    readme = scratch.path / "README.md"
    readme.write_text(readme.read_text() + "a change\n")
    scratch.commit("change the root README")
    result = check_bump(scratch)
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert ROOT_SKIPPED in lines
    for name in ("git-cicd", "git-vendored", "git-semver"):
        assert f"{name}: no configured file changed" in lines


def test_a_change_to_git_vendored_needs_its_bump_only(scratch):
    """The package git-vendored is git-semver's component `git-vendored`: a
    change to a file under git-vendored/ alone fails check-bump for that
    component only, and passes once git-vendored/VERSION alone is raised."""
    installer = scratch.path / "git-vendored" / "templates" / "install"
    installer.write_text(installer.read_text() + "# a change\n")
    scratch.commit("change git-vendored")
    result = check_bump(scratch)
    assert result.returncode == 1, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert ROOT_SKIPPED in lines
    assert "git-cicd: no configured file changed" in lines
    assert any(line.startswith("git-vendored: FAIL: configured files changed "
                               "(git-vendored/templates/install)")
               for line in lines)

    version = scratch.path / "git-vendored" / "VERSION"
    major, minor, patch = read(version).split(".")
    version.write_text(f"{major}.{minor}.{int(patch) + 1}\n")
    scratch.commit("raise git-vendored's version")
    result = check_bump(scratch)
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert ROOT_SKIPPED in lines
    assert "git-cicd: no configured file changed" in lines
    assert "git-vendored: version raised" in result.stdout


def test_git_vendored_version_is_read_from_its_component(scratch):
    result = semver(scratch, "version", "--subdir", "git-vendored")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == read(scratch.path / "git-vendored/VERSION")
