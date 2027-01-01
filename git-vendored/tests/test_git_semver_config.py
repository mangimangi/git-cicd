"""Guard the .vendored/configs/git-semver.json files audit (gv-f2c0).

Asserts that user-facing shipped files are covered by the file patterns and
that internal/repo-only files are not — so a future edit cannot silently
drop coverage of the install payload, check-vendor-contract CLI, or docs.

git-vendored is the package git-vendored/ of mangimangi/git-tools: the
patterns are the `files` of the component `git-vendored` in that
repository's .vendored/configs/git-semver.json, read with the repository's
installed git-semver, and the paths are the repository's.
"""

import importlib.machinery
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from conftest import REPO_ROOT

# The installed git-semver's pattern matcher is loaded below.
pytestmark = pytest.mark.installed_tools

ROOT = REPO_ROOT
GIT_SEMVER_BIN = ROOT / ".vendored" / "pkg" / "git-semver" / "git-semver"
CONFIG_PATH = ROOT / ".vendored" / "configs" / "git-semver.json"
COMPONENT = "git-vendored"


def _load_matches_pattern():
    """Import git-semver's pattern matcher (the script has no .py extension)."""
    loader = importlib.machinery.SourceFileLoader("git_semver_bin", str(GIT_SEMVER_BIN))
    spec = importlib.util.spec_from_file_location("git_semver_bin", str(GIT_SEMVER_BIN), loader=loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules["git_semver_bin"] = module
    spec.loader.exec_module(module)
    return lambda path, pattern: bool(
        module.check_files_changed([path], [pattern]))


matches_pattern = _load_matches_pattern()


def _patterns():
    with CONFIG_PATH.open() as f:
        return json.load(f)[COMPONENT]["files"]


@pytest.mark.parametrize(
    "filepath",
    [
        # Top-level shipped artifacts
        "git-vendored/install.json",
        "git-vendored/git-host.requires.json",
        # Install-payload (installed into consumer .vendored/)
        "LICENSE",
        "git-vendored/templates/install",
        "git-vendored/templates/check",
        "git-vendored/templates/remove",
        "git-vendored/templates/config.schema",
        "git-vendored/templates/install.schema",
        # User-facing docs
        "git-vendored/docs/jobs.md",
        "git-vendored/docs/writing-a-vendor.md",
        "git-vendored/README.md",
    ],
)
def test_user_facing_file_is_covered(filepath):
    assert (ROOT / filepath).is_file(), f"{filepath} is gone: name a file that exists"
    patterns = _patterns()
    assert any(matches_pattern(filepath, p) for p in patterns), (
        f"{filepath} is user-facing but no pattern in git-semver.json matches it"
    )


@pytest.mark.parametrize(
    "filepath",
    [
        # Repo-internal config / metadata
        "git-vendored/VERSION",
        ".pearls/config.yaml",
        ".madreperla/config.yaml",
        # The repository's agent context, no longer the package's (the
        # component's files leave it out)
        "AGENTS.md",
        # Tracker / session artifacts
        ".pearls/issues.jsonl",
        ".madreperla/sessions.jsonl",
        # Repo's own CI (consumers don't ship these)
        ".github/workflows/git-cicd-open.yml",
        "git-vendored/pyproject.toml",
        "git-vendored/ci/check-install.sh",
        # Tests aren't shipped to consumers
        "git-vendored/tests/test_install.py",
        # Vendor configs themselves
        ".vendored/configs/git-semver.json",
        # The other packages of the repository
        "git-cicd/git-cicd",
        "git-cicd/install.json",
    ],
)
def test_internal_file_is_not_covered(filepath):
    # Whether the file exists is not checked: most are outside the `paths` of
    # test-git-vendored, so the change that removes one would not run this.
    patterns = _patterns()
    assert not any(matches_pattern(filepath, p) for p in patterns), (
        f"{filepath} is repo-internal — matching it would trigger spurious version bumps"
    )


def test_all_patterns_reference_real_files():
    """No stale patterns: each pattern should match at least one tracked file."""
    import subprocess

    tracked = subprocess.check_output(
        ["git", "ls-files"], cwd=ROOT, text=True
    ).splitlines()
    for pattern in _patterns():
        assert any(matches_pattern(f, pattern) for f in tracked), (
            f"pattern {pattern!r} matches no tracked file (stale entry)"
        )
