"""The package git-cicd has its own version, changelog and tag series
(git-semver's component `git-cicd` in .vendored/configs/git-semver.json:
git-cicd/VERSION, git-cicd/CHANGELOG.md, tags git-cicd/vX.Y.Z); the root
keeps its series for the root install.sh alone, whose last release is
v0.6.1 (the fix of its handover for a git-vendored older than 0.4.0).

Each test works in a scratch copy of this repository's working tree, run
with the installed git-semver (.vendored/pkg/git-semver/git-semver, copied
with the tree). `git-semver tag` asks that HEAD be on the remote's default
branch, so a local bare repository is the origin, with main pushed to it.
No network, no push to anything else, no token."""

import os
import subprocess
import sys

import pytest

from tests.conftest import REPO_ROOT, Repo, copy_working_tree

SEMVER = ".vendored/pkg/git-semver/git-semver"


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
           if not k.startswith(("GITHUB_", "CICD_", "VENDORED_", "GIT_DEPS_"))
           and k not in ("GH_TOKEN", "CICD_WRITE_TOKEN", "CICD_READ_TOKEN",
                         "VENDOR_PAT")}
    return subprocess.run([sys.executable, SEMVER, *args], cwd=repo.path,
                          capture_output=True, text=True, env=env)


def tags(repo):
    return set(repo.git("tag", "-l").split())


def test_both_series_meet_at_0_6():
    """The two series meet at 0.6.0 (the move) and were both raised to 0.6.1
    (the fix of the root install.sh for a git-vendored older than 0.4.0), the
    root's last release: a root install updated to v0.6.1 finds itself
    current in the package series."""
    assert read(REPO_ROOT / "VERSION") == "0.6.1"
    package = tuple(int(part) for part in
                    read(REPO_ROOT / "git-cicd" / "VERSION").split("."))
    assert package >= (0, 6, 1)


def test_versions_are_read_per_component(scratch):
    root = semver(scratch, "version")
    assert root.returncode == 0, root.stderr
    assert root.stdout.strip() == read(scratch.path / "VERSION")
    package = semver(scratch, "version", "--subdir", "git-cicd")
    assert package.returncode == 0, package.stderr
    assert package.stdout.strip() == read(scratch.path / "git-cicd/VERSION")


def test_tag_creates_the_root_and_the_package_tag(scratch):
    """On the merge into main the release tags each component whose version
    is untagged: exactly v<VERSION>, git-cicd/v<git-cicd/VERSION>,
    git-vendored/v<git-vendored/VERSION> and git-semver/v<git-semver/VERSION>
    (v0.6.0 and git-cicd/v0.6.0 at the move of git-cicd; git-vendored/v0.5.0
    and git-semver/v0.6.0 when they are first released from here), and
    nothing else."""
    expected = {f"v{read(scratch.path / 'VERSION')}",
                f"git-cicd/v{read(scratch.path / 'git-cicd/VERSION')}",
                f"git-vendored/v{read(scratch.path / 'git-vendored/VERSION')}",
                f"git-semver/v{read(scratch.path / 'git-semver/VERSION')}"}
    for tag in expected & tags(scratch):  # made by a release already
        scratch.git("tag", "-d", tag)
    before = tags(scratch)
    result = semver(scratch, "tag")
    assert result.returncode == 0, result.stdout + result.stderr
    assert tags(scratch) - before == expected
    assert tags(scratch) >= before
    again = semver(scratch, "tag")
    assert again.returncode == 0, again.stdout + again.stderr
    assert "No tags created" in again.stdout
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
    assert "root: no configured file changed" in lines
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
    assert "root: no configured file changed" in result.stdout.splitlines()
    assert "git-cicd: version raised" in result.stdout


def test_a_change_to_the_root_installer_needs_the_root_bump(scratch):
    """The root install.sh is the root component's only file: changing it
    fails check-bump for the root alone."""
    installer = scratch.path / "install.sh"
    installer.write_text(installer.read_text() + "# a change\n")
    scratch.commit("change the root installer")
    result = check_bump(scratch)
    assert result.returncode == 1, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert any(line.startswith("root: FAIL: configured files changed "
                               "(install.sh)") for line in lines)
    assert "git-cicd: no configured file changed" in lines
    assert "git-vendored: no configured file changed" in lines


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
    assert "root: no configured file changed" in lines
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
    assert "root: no configured file changed" in lines
    assert "git-cicd: no configured file changed" in lines
    assert "git-vendored: version raised" in result.stdout


def test_git_vendored_version_is_read_from_its_component(scratch):
    result = semver(scratch, "version", "--subdir", "git-vendored")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == read(scratch.path / "git-vendored/VERSION")
