"""What git-vendored needs of .vendored/configs/git-cicd.json, which is the
repository's that holds the package: a change to a file it releases is never
one that needs no job. The jobs there are held by git-cicd's
tests/test_own_jobs.py."""

import json

from conftest import REPO_ROOT

PACKAGE = "git-vendored"
CONFIG_PATH = REPO_ROOT / ".vendored" / "configs" / "git-cicd.json"
SEMVER_CONFIG_PATH = REPO_ROOT / ".vendored" / "configs" / "git-semver.json"


def test_semver_files_are_not_needs_nothing():
    """A change to only a file git-semver watches still runs check-version."""
    with CONFIG_PATH.open() as f:
        needs_nothing = json.load(f)["needs_nothing"]
    with SEMVER_CONFIG_PATH.open() as f:
        semver = json.load(f)
    for pattern in semver[PACKAGE]["files"]:
        assert pattern not in needs_nothing
    # The package's README and docs are among those files and its tests read
    # them: no needs_nothing pattern covers them (*.md is the root's only).
    for pattern in needs_nothing:
        assert not pattern.startswith(f"{PACKAGE}/"), pattern
        assert not pattern.startswith("**"), pattern
