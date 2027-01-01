"""git-host.requires.json: what git-vendored requires of its host.

The file is read by `git-host check` (mangimangi/git-host, format 1). These
tests hold it to that format's shape and vocabulary, keep platform names out
of it, and prove an install puts it at
.vendored/pkg/git-vendored/git-host.requires.json and lists it in
git-vendored's manifest.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import copy_git_vendored

ROOT = Path(__file__).parent.parent
REQUIRES = ROOT / "git-host.requires.json"
INSTALLED = ".vendored/pkg/git-vendored/git-host.requires.json"

# The vocabulary of git-host format 1 (its README, "The vocabulary of
# format 1"), with each fact's scope.
REPOSITORY_FACTS = {
    "repository.visibility", "repository.license", "access.write",
    "site.served", "site.source_branch", "merge.methods",
    "merge.delete_source_branch", "merge.auto_merge_allowed", "secret.present",
    "ci.may_open_change_requests", "ci.schedules_enabled",
    "ci.contributors_requiring_run_approval",
}
BRANCH_FACTS = {
    "branch.change_request_required", "branch.required_statuses",
    "branch.up_to_date_before_merge", "branch.required_approvals",
    "branch.force_push", "branch.deletion", "branch.bypass",
}
TAG_FACTS = {"tag.protected"}
VOCABULARY = REPOSITORY_FACTS | BRANCH_FACTS | TAG_FACTS
assert len(VOCABULARY) == 20

STATEMENT_KEYS = {"fact", "why", "pattern", "name", "is", "exactly",
                  "create", "move", "delete"}

# Platform names, and platforms' own words for a setting, that the file must
# not contain (matched case-insensitively, as words).
PLATFORM_WORDS = [
    "github", "gitlab", "bitbucket", "gitea", "forgejo", "codeberg",
    "azure", "sourcehut", "gerrit", "actions", "pull request",
    "merge request", "ruleset", "workflow", "branch protection",
]


@pytest.fixture(scope="module")
def requires():
    return json.loads(REQUIRES.read_text())


class TestShape:
    def test_top_level(self, requires):
        assert set(requires) == {"format", "tool", "requires"}
        assert requires["format"] == 1
        assert requires["tool"] == "git-vendored"
        assert isinstance(requires["requires"], list)
        assert requires["requires"]

    def test_every_statement(self, requires):
        for i, st in enumerate(requires["requires"]):
            where = f"requires[{i}]"
            assert set(st) <= STATEMENT_KEYS, where
            assert st.get("fact") in VOCABULARY, where
            assert isinstance(st.get("why"), str) and st["why"].strip(), where
            fact = st["fact"]
            if fact in BRANCH_FACTS | TAG_FACTS:
                assert isinstance(st.get("pattern"), str) and st["pattern"], \
                    where
            else:
                assert "pattern" not in st, where
            if fact == "secret.present":
                assert isinstance(st.get("name"), str) and st["name"], where
            else:
                assert "name" not in st, where
            if fact == "tag.protected":
                assert "is" not in st, where
                assert {"create", "move", "delete"} & set(st), where
            else:
                assert "is" in st, where

    def test_states_the_write_token(self, requires):
        assert {"fact": "secret.present", "name": "CICD_WRITE_TOKEN",
                "is": True} == {k: v for k, v in
                                requires["requires"][0].items() if k != "why"}

    def test_no_platform_name_anywhere(self):
        text = REQUIRES.read_text().lower()
        for word in PLATFORM_WORDS:
            assert not re.search(rf"\b{re.escape(word)}\b", text), word

    @pytest.mark.parametrize("text", [
        "the GitHub token", "a pull request", "GitLab", "an Actions secret",
    ])
    def test_platform_check_catches(self, text):
        assert any(re.search(rf"\b{re.escape(w)}\b", text.lower())
                   for w in PLATFORM_WORDS)


class TestInstalled:
    """An install of the package from a repository that holds it."""

    @pytest.fixture
    def source(self, vendor_repo):
        repo = vendor_repo("source")
        copy_git_vendored(repo.path / "git-vendored")
        repo.commit("the package")
        for version in ("1.0.0", "1.1.0", "1.2.3"):
            repo.tag(f"git-vendored/v{version}")
        return repo

    @pytest.fixture
    def scratch(self, tmp_path):
        path = tmp_path / "scratch"
        path.mkdir()
        subprocess.run(["git", "init", "-q", str(path)], check=True)
        return path

    def run_install(self, source, cwd, version="1.2.3"):
        return subprocess.run(
            [sys.executable, str(ROOT / "templates/install"),
             f"{source.url}:git-vendored", "--version", version],
            cwd=str(cwd), capture_output=True, text=True, timeout=60)

    def manifest(self, cwd):
        return (cwd / ".vendored/manifests/git-vendored.files") \
            .read_text().splitlines()

    def test_bootstrap_installs_and_lists_it(self, source, scratch):
        result = self.run_install(source, scratch)
        assert result.returncode == 0, result.stdout + result.stderr
        installed = scratch / INSTALLED
        assert installed.read_bytes() == REQUIRES.read_bytes()
        assert not os.access(installed, os.X_OK)
        assert INSTALLED in self.manifest(scratch)
        assert not (scratch / ".vendored/git-host.requires.json").exists()

    def test_upgrade_replaces_it_and_keeps_it_listed(self, source, scratch):
        assert self.run_install(source, scratch, "1.0.0").returncode == 0
        (scratch / INSTALLED).write_text("stale\n")
        result = self.run_install(source, scratch, "1.1.0")
        assert result.returncode == 0, result.stdout + result.stderr
        assert (scratch / INSTALLED).read_bytes() == REQUIRES.read_bytes()
        assert INSTALLED in self.manifest(scratch)
