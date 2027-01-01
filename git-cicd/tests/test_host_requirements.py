"""git-host.requires.json: what git-cicd requires of its host.

The file is read by `git-cicd workspace check` (format 1, the format of
git-host 0.1.2's requirement files), in a workspace that names a repository
git-cicd is installed in. These tests hold it to that format's rules, as far
as git-cicd's file uses them, and to naming no platform.
"""

import json
import re
from pathlib import Path

from tests.conftest import git_cicd

ROOT = Path(__file__).parent.parent
REPO_ROOT = ROOT.parent  # the repository: .vendored/ is there
REQUIRES = ROOT / "git-host.requires.json"

# The vocabulary of format 1 (docs/workspace.md, "The vocabulary of format 1"):
# fact -> scope ("branch", "tag", "secret" or "repository").
VOCABULARY = {
    "repository.visibility": "repository",
    "repository.license": "repository",
    "access.write": "repository",
    "site.served": "repository",
    "site.source_branch": "repository",
    "merge.methods": "repository",
    "merge.delete_source_branch": "repository",
    "merge.auto_merge_allowed": "repository",
    "branch.change_request_required": "branch",
    "branch.required_statuses": "branch",
    "branch.up_to_date_before_merge": "branch",
    "branch.required_approvals": "branch",
    "branch.force_push": "branch",
    "branch.deletion": "branch",
    "branch.bypass": "branch",
    "tag.protected": "tag",
    "secret.present": "secret",
    "ci.may_open_change_requests": "repository",
    "ci.schedules_enabled": "repository",
    "ci.contributors_requiring_run_approval": "repository",
}
STATEMENT_KEYS = {"fact", "why", "pattern", "name", "is", "exactly",
                  "create", "move", "delete"}

# Platforms, and platform words for a setting, that must not appear.
PLATFORM_WORDS = ["github", "gitlab", "bitbucket", "gitea", "forgejo",
                  "codeberg", "azure", "sourcehut", "actions", "ruleset",
                  "pull request", "merge request", "workflow"]


def load():
    return json.loads(REQUIRES.read_text())


def test_top_level_shape():
    data = load()
    assert set(data) == {"format", "tool", "requires"}
    assert data["format"] == 1
    assert data["tool"] == "git-cicd"
    assert isinstance(data["requires"], list) and data["requires"]


def test_every_statement_is_valid_format_1():
    for i, st in enumerate(load()["requires"]):
        where = f"requires[{i}] ({st.get('fact')})"
        assert set(st) <= STATEMENT_KEYS, where
        assert st["fact"] in VOCABULARY, where
        assert isinstance(st["why"], str) and st["why"].strip(), where
        scope = VOCABULARY[st["fact"]]
        if scope in ("branch", "tag"):
            assert isinstance(st.get("pattern"), str) and st["pattern"], where
        else:
            assert "pattern" not in st, where
        if scope == "secret":
            assert isinstance(st.get("name"), str) and st["name"], where
        else:
            assert "name" not in st, where
        if st["fact"] == "tag.protected":
            assert "is" not in st, where
            assert {"create", "move", "delete"} & set(st), where
        else:
            assert "is" in st, where
            assert not {"create", "move", "delete"} & set(st), where
        if "exactly" in st:
            assert st["fact"] == "branch.required_statuses", where
            assert isinstance(st["exactly"], bool), where


def test_no_statement_names_a_platform():
    text = json.dumps(load()).lower()
    for word in PLATFORM_WORDS:
        assert not re.search(rf"\b{re.escape(word)}", text), word


def test_required_status_is_the_one_git_cicd_posts():
    """The status name comes from the code that posts it."""
    statuses = [st for st in load()["requires"]
                if st["fact"] == "branch.required_statuses"]
    assert statuses == [{"fact": "branch.required_statuses",
                         "pattern": "main", "is": [git_cicd.VERDICT_STATUS],
                         "why": statuses[0]["why"]}]


def test_semver_counts_the_file_as_shipped():
    """A change to the file raises the version, like the tool's."""
    files = json.loads((REPO_ROOT / ".vendored/configs/git-semver.json")
                       .read_text())["git-cicd"]["files"]
    assert "git-cicd/git-host.requires.json" in files
