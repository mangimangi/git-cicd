"""git-host.requires.json: what git-semver requires of its host (git-host format 1)."""

import json
from pathlib import Path

ROOT = Path(__file__).parent.parent
REQUIRES = ROOT / "git-host.requires.json"

# The vocabulary of git-host format 1 (mangimangi/git-host README) and each
# fact's scope.
REPOSITORY_FACTS = {
    "repository.visibility",
    "repository.license",
    "access.write",
    "site.served",
    "site.source_branch",
    "merge.methods",
    "merge.delete_source_branch",
    "merge.auto_merge_allowed",
    "secret.present",
    "ci.may_open_change_requests",
    "ci.schedules_enabled",
    "ci.contributors_requiring_run_approval",
}
BRANCH_FACTS = {
    "branch.change_request_required",
    "branch.required_statuses",
    "branch.up_to_date_before_merge",
    "branch.required_approvals",
    "branch.force_push",
    "branch.deletion",
    "branch.bypass",
}
TAG_FACTS = {"tag.protected"}
VOCABULARY = REPOSITORY_FACTS | BRANCH_FACTS | TAG_FACTS

STATEMENT_KEYS = {"fact", "why", "pattern", "name", "is", "exactly",
                  "create", "move", "delete"}

PLATFORMS = ["github", "gitlab", "bitbucket", "gitea", "forgejo", "codeberg",
             "azure", "sourcehut", "gerrit", "pagure", "launchpad",
             "pull request", "merge request", "ruleset", "actions"]


def _load() -> dict:
    return json.loads(REQUIRES.read_text())


def test_vocabulary_has_twenty_facts():
    assert len(VOCABULARY) == 20


def test_top_level_shape():
    data = _load()
    assert set(data) == {"format", "tool", "requires"}
    assert data["format"] == 1
    assert data["tool"] == "git-semver"
    assert isinstance(data["requires"], list) and data["requires"]


def test_every_statement_is_valid_format_1():
    for i, st in enumerate(_load()["requires"]):
        where = f"requires[{i}]"
        assert set(st) <= STATEMENT_KEYS, where
        assert st["fact"] in VOCABULARY, where
        assert isinstance(st["why"], str) and st["why"].strip(), where
        fact = st["fact"]
        if fact in BRANCH_FACTS | TAG_FACTS:
            assert isinstance(st.get("pattern"), str) and st["pattern"], where
        else:
            assert "pattern" not in st, where
        if fact == "secret.present":
            assert isinstance(st.get("name"), str) and st["name"], where
        else:
            assert "name" not in st, where
        if fact == "tag.protected":
            assert "is" not in st, where
            stated = [k for k in ("create", "move", "delete") if k in st]
            assert stated, where
            assert all(isinstance(st[k], bool) for k in stated), where
        else:
            assert "is" in st, where
            assert not {"create", "move", "delete"} & set(st), where
        if "exactly" in st:
            assert fact == "branch.required_statuses", where


def test_version_tags_never_move_or_disappear():
    tags = {st["pattern"]: st for st in _load()["requires"] if st["fact"] == "tag.protected"}
    for pattern in ("v*", "*/v*"):
        assert tags[pattern]["move"] is False
        assert tags[pattern]["delete"] is False
        assert "create" not in tags[pattern]


def test_main_is_up_to_date_before_merge():
    [st] = [s for s in _load()["requires"] if s["fact"] == "branch.up_to_date_before_merge"]
    assert st["pattern"] == "main" and st["is"] is True


def test_no_statement_names_a_platform():
    for i, st in enumerate(_load()["requires"]):
        text = json.dumps(st).lower()
        for word in PLATFORMS:
            assert word not in text, f"requires[{i}] names {word!r}"
