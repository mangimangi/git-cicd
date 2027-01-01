"""The two formats: git-host.requires.json and git-cicd.workspace.json.

Valid files load; each invalid case is rejected (exit code 2) with a message
naming the file, the statement and the problem; the schemas under templates/
agree with the loader on every case and on every JSON example in docs/workspace.md.
"""

import copy
import json
import re

import jsonschema
import pytest

import git_cicd
from tests.conftest import ROOT

REQUIRES_SCHEMA = json.loads((ROOT / "templates/requires.schema").read_text())
POLICY_SCHEMA = json.loads((ROOT / "templates/workspace.schema").read_text())

PLATFORMS = ("github", "gitlab", "bitbucket", "gitea", "forgejo", "codeberg",
             "azure", "sourcehut")


def requirements(*statements, **top):
    doc = {"format": 1, "tool": "tool-a", "requires": list(statements)}
    doc.update(top)
    return doc


def policy(*statements, **top):
    doc = {"format": 1,
           "repositories": {"repo-a": {"url": "/srv/git/repo-a"},
                            "repo-b": {"url": "file:///srv/git/repo-b"}},
           "requirements": [".vendored/pkg/*/git-host.requires.json"],
           "policy": list(statements)}
    doc.update(top)
    return doc


WHY = "a reason in one sentence"

# One valid statement per fact of the vocabulary.
VALID = {
    "repository.visibility": {"is": "private"},
    "repository.license": {"is": "MIT"},
    "access.write": {"is": ["user:someone", "team:core", "key:deploy-key"],
                     "exactly": True},
    "site.served": {"is": False},
    "site.source_branch": {"is": "docs"},
    "merge.methods": {"is": ["squash", "merge"]},
    "merge.delete_source_branch": {"is": True},
    "merge.auto_merge_allowed": {"is": False},
    "branch.change_request_required": {"pattern": "main", "is": True},
    "branch.required_statuses": {"pattern": "main", "is": ["Test"],
                                 "exactly": True},
    "branch.up_to_date_before_merge": {"pattern": "main", "is": True},
    "branch.required_approvals": {"pattern": "release/*", "is": 1},
    "branch.force_push": {"pattern": "main", "is": False},
    "branch.deletion": {"pattern": "main", "is": False},
    "branch.bypass": {"pattern": "main", "is": ["role:admin", "app:ci-bot"]},
    "tag.protected": {"pattern": "v*", "create": True, "move": False,
                      "delete": False},
    "secret.present": {"name": "CICD_WRITE_TOKEN", "is": True},
    "ci.may_open_change_requests": {"is": True},
    "ci.schedules_enabled": {"is": True},
    "ci.contributors_requiring_run_approval": {"is": "external"},
}


def stmt(fact, **changes):
    s = {"fact": fact, **copy.deepcopy(VALID[fact]), "why": WHY}
    for key, value in changes.items():
        if value is DROP:
            s.pop(key)
        else:
            s[key] = value
    return s


DROP = object()


def check_requirements_text(doc):
    text = doc if isinstance(doc, str) else json.dumps(doc)
    return git_cicd.load_requirements(text, "tool-a (git-host.requires.json)")


def check_policy_text(doc, tmp_path):
    path = tmp_path / "git-cicd.workspace.json"
    path.write_text(doc if isinstance(doc, str) else json.dumps(doc))
    return git_cicd.load_policy(path)


def schema_valid(schema, doc):
    return jsonschema.Draft202012Validator(schema).is_valid(doc)


# ── Valid files ─────────────────────────────────────────────────────────────

class TestValid:
    def test_every_fact_loads_in_a_requirements_file(self):
        doc = requirements(*(stmt(f) for f in VALID))
        req = check_requirements_text(doc)
        assert req.tool == "tool-a"
        assert [s.fact for s in req.statements] == list(git_cicd.FACTS)
        assert schema_valid(REQUIRES_SCHEMA, doc)

    def test_every_fact_loads_in_a_policy_file(self, tmp_path):
        doc = policy(*(stmt(f, repositories=["repo-a"]) for f in VALID))
        pol = check_policy_text(doc, tmp_path)
        assert list(pol.repositories) == ["repo-a", "repo-b"]
        assert pol.repositories["repo-b"].url == "file:///srv/git/repo-b"
        assert pol.requirements == [".vendored/pkg/*/git-host.requires.json"]
        assert all(s.repositories == ["repo-a"] for s in pol.statements)
        assert pol.source == str(tmp_path / "git-cicd.workspace.json")
        assert schema_valid(POLICY_SCHEMA, doc)

    def test_vocabulary_is_exactly_format_1s(self):
        assert list(git_cicd.FACTS) == list(VALID)

    def test_values_in_neutral_form(self):
        req = check_requirements_text(requirements(*(stmt(f) for f in VALID)))
        got = {s.fact: (s.scope, s.expected, s.exactly)
               for s in req.statements}
        assert got["merge.methods"] == (None, ["merge", "squash"], False)
        assert got["branch.required_statuses"] == ("main", ["Test"], True)
        assert got["branch.bypass"] == ("main", ["app:ci-bot", "role:admin"],
                                        False)
        assert got["access.write"] == (
            None, ["key:deploy-key", "team:core", "user:someone"], True)
        assert got["tag.protected"] == (
            "v*", {"create": True, "move": False, "delete": False}, False)
        assert got["secret.present"] == ("CICD_WRITE_TOKEN", True, False)
        assert got["branch.required_approvals"] == ("release/*", 1, False)
        assert all(s.why == WHY and s.source ==
                   "tool-a (git-host.requires.json)" for s in req.statements)

    def test_tag_keys_left_out_are_unconstrained(self):
        req = check_requirements_text(requirements(
            stmt("tag.protected", create=DROP, delete=DROP)))
        assert req.statements[0].expected == {"move": False}

    def test_approvals_zero_and_empty_lists(self):
        req = check_requirements_text(requirements(
            stmt("branch.required_approvals", **{"is": 0}),
            stmt("branch.bypass", **{"is": []}),
            stmt("branch.required_statuses", exactly=DROP, **{"is": []})))
        assert [s.expected for s in req.statements] == [0, [], []]
        assert req.statements[2].exactly is False

    def test_loads_from_a_path(self, tmp_path):
        path = tmp_path / "git-host.requires.json"
        path.write_text(json.dumps(requirements(stmt("ci.schedules_enabled"))))
        req = git_cicd.load_requirements(path)
        assert req.source == str(path)
        assert req.statements[0].source == str(path)


# ── Invalid files ───────────────────────────────────────────────────────────

# (name, kind, document, where, problem, the schema can express it)
INVALID = [
    ("missing format", "requires",
     {"tool": "tool-a", "requires": []}, None, '"format" is missing', True),
    ("unsupported format 2", "requires",
     requirements(format=2), None,
     "format 2 is not supported by this version", True),
    ("format as a string", "policy",
     policy(format="1"), None, 'format "1" is not supported', True),
    ("format as a boolean", "requires",
     requirements(format=True), None, "format true is not supported", True),
    ("unknown fact", "requires",
     requirements(stmt("ci.schedules_enabled"),
                  {"fact": "branch.protected", "pattern": "main", "is": True,
                   "why": WHY}),
     "requires[1]", 'unknown fact "branch.protected"', True),
    ("missing pattern on a branch fact", "requires",
     requirements(stmt("branch.up_to_date_before_merge", pattern=DROP)),
     "requires[0] (branch.up_to_date_before_merge)",
     '"pattern" is missing: branch.up_to_date_before_merge is about the '
     "branches matching a pattern", True),
    ("missing pattern on a tag fact", "requires",
     requirements(stmt("tag.protected", pattern=DROP)),
     "requires[0] (tag.protected)",
     '"pattern" is missing: tag.protected is about the tags', True),
    ("empty pattern", "requires",
     requirements(stmt("branch.deletion", pattern="")),
     "requires[0] (branch.deletion)", '"pattern" must be a non-empty', True),
    ("pattern on a repository fact", "requires",
     requirements(stmt("merge.methods", pattern="main")),
     "requires[0] (merge.methods)", 'unknown key "pattern"', True),
    ("boolean fact given a string", "requires",
     requirements(stmt("ci.schedules_enabled", **{"is": "yes"})),
     "requires[0] (ci.schedules_enabled)",
     '"is" must be true or false, not a string', True),
    ("visibility not in its enum", "policy",
     policy(stmt("repository.visibility", **{"is": "internal"})),
     "policy[0] (repository.visibility)",
     '"is" must be one of public, private, not "internal"', True),
    ("license as a list", "policy",
     policy(stmt("repository.license", **{"is": ["MIT"]})),
     "policy[0] (repository.license)",
     '"is" must be a license\'s SPDX identifier, or none or other, not '
     '["MIT"]', True),
    ("license empty", "requires",
     requirements(stmt("repository.license", **{"is": ""})),
     "requires[0] (repository.license)",
     '"is" must be a license\'s SPDX identifier, or none or other, not ""',
     True),
    ("site served as a string", "policy",
     policy(stmt("site.served", **{"is": "no"})),
     "policy[0] (site.served)",
     '"is" must be true or false, not a string', True),
    ("site branch as null", "policy",
     policy(stmt("site.source_branch", **{"is": None})),
     "policy[0] (site.source_branch)",
     '"is" must be a branch\'s name, or none or other, not null', True),
    ("site branch empty", "requires",
     requirements(stmt("site.source_branch", **{"is": ""})),
     "requires[0] (site.source_branch)",
     '"is" must be a branch\'s name, or none or other, not ""', True),
    ("approvals as a boolean", "requires",
     requirements(stmt("branch.required_approvals", **{"is": True})),
     "requires[0] (branch.required_approvals)",
     '"is" must be a non-negative whole number, not true', True),
    ("approvals negative", "requires",
     requirements(stmt("branch.required_approvals", **{"is": -1})),
     "requires[0] (branch.required_approvals)",
     "non-negative whole number, not -1", True),
    ("approvals fractional", "requires",
     requirements(stmt("branch.required_approvals", **{"is": 1.5})),
     "requires[0] (branch.required_approvals)",
     "non-negative whole number, not 1.5", True),
    ("methods not a list", "requires",
     requirements(stmt("merge.methods", **{"is": "squash"})),
     "requires[0] (merge.methods)", '"is" must be a list, not a string', True),
    ("methods with an unknown method", "requires",
     requirements(stmt("merge.methods", **{"is": ["squash", "fast-forward"]})),
     "requires[0] (merge.methods)",
     'may hold only merge, squash, rebase, not "fast-forward"', True),
    ("methods with a duplicate", "requires",
     requirements(stmt("merge.methods", **{"is": ["squash", "squash"]})),
     "requires[0] (merge.methods)", "names a merge method more than once",
     True),
    ("statuses holding a number", "requires",
     requirements(stmt("branch.required_statuses", **{"is": ["Test", 3]})),
     "requires[0] (branch.required_statuses)",
     "must be a list of status names", True),
    ("statuses holding an empty name", "requires",
     requirements(stmt("branch.required_statuses", **{"is": [""]})),
     "requires[0] (branch.required_statuses)",
     "must be a list of status names", True),
    ("exactly not a boolean", "requires",
     requirements(stmt("branch.required_statuses", exactly="yes")),
     "requires[0] (branch.required_statuses)",
     '"exactly" must be true or false, not a string', True),
    ("exactly on another fact", "requires",
     requirements(stmt("branch.force_push", exactly=True)),
     "requires[0] (branch.force_push)", 'unknown key "exactly"', True),
    ("bypass without a kind", "requires",
     requirements(stmt("branch.bypass", **{"is": ["admin"]})),
     "requires[0] (branch.bypass)",
     "<kind>:<name> with kind one of user, team, role, app", True),
    ("bypass with an unknown kind", "requires",
     requirements(stmt("branch.bypass", **{"is": ["group:admins"]})),
     "requires[0] (branch.bypass)", 'not one holding "group:admins"', True),
    ("bypass with an empty name", "requires",
     requirements(stmt("branch.bypass", **{"is": ["user:"]})),
     "requires[0] (branch.bypass)", 'not one holding "user:"', True),
    ("bypass holding a number", "requires",
     requirements(stmt("branch.bypass", **{"is": [7]})),
     "requires[0] (branch.bypass)", "not one holding 7", True),
    ("writers with an app", "requires",
     requirements(stmt("access.write", **{"is": ["app:ci-bot"]})),
     "requires[0] (access.write)",
     "<kind>:<name> with kind one of user, team, key, not", True),
    ("run approval of another word", "requires",
     requirements(stmt("ci.contributors_requiring_run_approval",
                       **{"is": "new-to-host"})),
     "requires[0] (ci.contributors_requiring_run_approval)",
     'must be one of external, new, none, not "new-to-host"', True),
    ("tag with no action stated", "requires",
     requirements(stmt("tag.protected", create=DROP, move=DROP,
                       delete=DROP)),
     "requires[0] (tag.protected)",
     "state at least one of create, move, delete", True),
    ("tag action not a boolean", "requires",
     requirements(stmt("tag.protected", move="no")),
     "requires[0] (tag.protected)", '"move" must be true or false', True),
    ("tag given is", "requires",
     requirements(stmt("tag.protected", **{"is": True})),
     "requires[0] (tag.protected)", 'unknown key "is"', True),
    ("missing is", "requires",
     requirements(stmt("merge.auto_merge_allowed", **{"is": DROP})),
     "requires[0] (merge.auto_merge_allowed)", '"is" is missing', True),
    ("secret without a name", "requires",
     requirements(stmt("secret.present", name=DROP)),
     "requires[0] (secret.present)", '"name" is missing', True),
    ("secret with an empty name", "requires",
     requirements(stmt("secret.present", name="")),
     "requires[0] (secret.present)", '"name" must be a non-empty', True),
    ("statement with no why", "requires",
     requirements(stmt("ci.schedules_enabled", why=DROP)),
     "requires[0] (ci.schedules_enabled)", '"why" is missing', True),
    ("statement with an empty why", "policy",
     policy(stmt("ci.schedules_enabled", why="")),
     "policy[0] (ci.schedules_enabled)", '"why" must be a non-empty string',
     True),
    ("unknown key in a statement", "requires",
     requirements(stmt("ci.schedules_enabled", whyy=WHY)),
     "requires[0] (ci.schedules_enabled)", 'unknown key "whyy"', True),
    ("several unknown keys in a statement", "requires",
     requirements(stmt("ci.schedules_enabled", a=1, b=2)),
     "requires[0] (ci.schedules_enabled)", 'unknown keys "a", "b"', True),
    ("repositories in a requirements file", "requires",
     requirements(stmt("ci.schedules_enabled", repositories=["repo-a"])),
     "requires[0] (ci.schedules_enabled)", 'unknown key "repositories"',
     True),
    ("unknown top-level key", "requires",
     requirements(extra=1), None, 'unknown key "extra" at the top level',
     True),
    ("several unknown top-level keys", "policy",
     policy(extra=1, more=2), None, 'unknown keys "extra", "more"', True),
    ("statement not an object", "requires",
     requirements("ci.schedules_enabled"), "requires[0]",
     "a statement must be an object, not a string", True),
    ("boolean fact given null", "requires",
     requirements(stmt("ci.schedules_enabled", **{"is": None})),
     "requires[0] (ci.schedules_enabled)",
     '"is" must be true or false, not null', True),
    ("boolean fact given a boolean-looking number", "requires",
     requirements(stmt("merge.delete_source_branch", **{"is": 1})),
     "requires[0] (merge.delete_source_branch)",
     '"is" must be true or false, not a number', True),
    ("statuses given a boolean", "requires",
     requirements(stmt("branch.required_statuses", **{"is": False})),
     "requires[0] (branch.required_statuses)",
     '"is" must be a list, not a boolean', True),
    ("exactly given a boolean list", "requires",
     requirements(stmt("branch.required_statuses", exactly=[True])),
     "requires[0] (branch.required_statuses)",
     '"exactly" must be true or false, not a list', True),
    ("statement without a fact", "requires",
     requirements({"is": True, "why": WHY}), "requires[0]",
     '"fact" is missing', True),
    ("fact not a string", "requires",
     requirements({"fact": 1, "is": True, "why": WHY}), "requires[0]",
     '"fact" must be a string, not a number', True),
    ("requires not a list", "requires",
     requirements(requires={}), None,
     '"requires" must be a list of statements, not an object', True),
    ("missing tool", "requires",
     {"format": 1, "requires": []}, None, '"tool" is missing', True),
    ("empty tool", "requires",
     requirements(tool=""), None, '"tool" must be a non-empty string', True),
    ("not an object", "requires",
     [], None, "must be a JSON object, not a list", True),
    ("policy statement naming an unknown repository", "policy",
     policy(stmt("ci.schedules_enabled", repositories=["repo-a", "repo-z"])),
     "policy[0] (ci.schedules_enabled)",
     'names the repository "repo-z", which is not in "repositories"', False),
    ("policy statement repositories not a list", "policy",
     policy(stmt("ci.schedules_enabled", repositories="repo-a")),
     "policy[0] (ci.schedules_enabled)",
     '"repositories" must be a list of repository names', True),
    ("repositories not an object", "policy",
     policy(repositories=["repo-a"]), None,
     '"repositories" must be an object', True),
    ("repository with an empty name", "policy",
     policy(repositories={"": {"url": "/x"}}), 'repositories[""]',
     "a repository name must not be empty", True),
    ("repository entry not an object", "policy",
     policy(repositories={"repo-a": "/x"}), "repositories.repo-a",
     'must be an object {"url": ...}, not a string', True),
    ("repository entry with an unknown key", "policy",
     policy(repositories={"repo-a": {"url": "/x", "branch": "main"}}),
     "repositories.repo-a", 'unknown key "branch" (allowed: url)', True),
    ("repository without a url", "policy",
     policy(repositories={"repo-a": {}}), "repositories.repo-a",
     '"url" must be a non-empty string', True),
    ("requirements not a list of globs", "policy",
     policy(requirements=[""]), None,
     '"requirements" must be a list of path globs', True),
    ("requirements null", "policy", policy(requirements=None), None,
     '"requirements" must be a list of path globs (non-empty strings)', True),
    ("policy not a list", "policy", policy(policy={}), None,
     '"policy" must be a list of statements, not an object', True),
    ("policy null", "policy", policy(policy=None), None,
     '"policy" must be a list of statements, not null', True),
    ("missing repositories", "policy",
     {"format": 1, "requirements": [], "policy": []}, None,
     '"repositories" is missing', True),
    ("malformed JSON", "requires",
     '{"format": 1, "tool": "tool-a", "requires": [}', None,
     "not valid JSON: Expecting value: line 1", False),
    ("malformed JSON in a policy", "policy",
     "{", None, "not valid JSON", False),
]


@pytest.mark.parametrize("name,kind,doc,where,problem,in_schema", INVALID,
                         ids=[case[0] for case in INVALID])
class TestInvalid:
    def test_rejected_with_exit_2_naming_file_statement_and_problem(
            self, name, kind, doc, where, problem, in_schema, tmp_path):
        with pytest.raises(git_cicd.FormatError) as caught:
            if kind == "requires":
                check_requirements_text(doc)
            else:
                check_policy_text(doc, tmp_path)
        err = caught.value
        assert err.exit_code == 2
        message = str(err)
        source = ("tool-a (git-host.requires.json)" if kind == "requires"
                  else str(tmp_path / "git-cicd.workspace.json"))
        assert message.startswith(source + ": "), message
        if where:
            assert message.startswith(f"{source}: {where}"), message
        assert problem in message, message

    def test_the_schema_agrees(self, name, kind, doc, where, problem,
                               in_schema, tmp_path):
        if isinstance(doc, str):
            # Not JSON: no schema is reached; JSON itself refuses the text
            # (git-host 0.1.2 skipped these cases; here they assert it).
            with pytest.raises(ValueError):
                json.loads(doc)
            return
        schema = REQUIRES_SCHEMA if kind == "requires" else POLICY_SCHEMA
        # Every case but a cross-reference (which no schema can express)
        # is rejected by the schema too.
        assert schema_valid(schema, doc) is (not in_schema)


class TestOptionalKeys:
    """"requirements" and "policy" may be absent: an empty list."""

    @pytest.mark.parametrize("absent", [
        ("requirements",), ("policy",), ("requirements", "policy")])
    def test_absent_loads_as_the_empty_list(self, absent, tmp_path):
        empty = policy(stmt("ci.schedules_enabled"),
                       **{key: [] for key in absent})
        without = {k: v for k, v in empty.items() if k not in absent}
        assert check_policy_text(without, tmp_path) == \
            check_policy_text(empty, tmp_path)
        assert schema_valid(POLICY_SCHEMA, without)


class TestFileErrors:
    def test_a_file_that_is_not_utf_8_is_named(self, tmp_path):
        path = tmp_path / "w.json"
        path.write_bytes(b'{"caf\xe9": 1}')
        with pytest.raises(git_cicd.FormatError) as caught:
            git_cicd.load_policy(path)
        assert str(caught.value) == f"{path}: is not UTF-8 text"

    def test_an_unreadable_file_names_the_path(self, tmp_path):
        with pytest.raises(git_cicd.FormatError) as caught:
            git_cicd.load_policy(tmp_path / "missing.json")
        assert str(caught.value) == (
            f"{tmp_path / 'missing.json'}: cannot be read: "
            "No such file or directory")
        with pytest.raises(git_cicd.FormatError):
            git_cicd.load_requirements(tmp_path / "missing.json")

    def test_unknown_fact_lists_the_vocabulary(self):
        with pytest.raises(git_cicd.FormatError) as caught:
            check_requirements_text(requirements(
                {"fact": "x", "why": WHY}))
        assert f"(format 1 knows: {', '.join(git_cicd.FACTS)})" in \
            str(caught.value)


# ── The documented examples and the schemas ────────────────────────────────

def documented_examples():
    text = (ROOT / "docs" / "workspace.md").read_text()
    return [json.loads(block) for block in
            re.findall(r"```json\n(.*?)```", text, re.S)]


class TestDocumentedExamples:
    @pytest.mark.parametrize("doc", documented_examples())
    def test_loader_and_schema_give_the_same_verdict(self, doc, tmp_path):
        if "tool" in doc:
            schema = REQUIRES_SCHEMA
            try:
                check_requirements_text(doc)
                loads = True
            except git_cicd.FormatError:
                loads = False
        else:
            schema = POLICY_SCHEMA
            try:
                check_policy_text(doc, tmp_path)
                loads = True
            except git_cicd.FormatError:
                loads = False
        assert schema_valid(schema, doc) is loads
        assert loads


class TestSchemas:
    def test_schemas_are_valid_json_schemas(self):
        jsonschema.Draft202012Validator.check_schema(REQUIRES_SCHEMA)
        jsonschema.Draft202012Validator.check_schema(POLICY_SCHEMA)

    def test_schemas_name_every_fact(self):
        for schema in (REQUIRES_SCHEMA, POLICY_SCHEMA):
            assert schema["$defs"]["statement"]["properties"]["fact"][
                "enum"] == list(git_cicd.FACTS)

    def test_schemas_define_every_fact(self):
        """The statement takes each fact's own definition, about that fact."""
        for schema in (REQUIRES_SCHEMA, POLICY_SCHEMA):
            defs = schema["$defs"]
            assert [d["$ref"] for d in defs["statement"]["oneOf"]] == \
                [f"#/$defs/{fact}" for fact in git_cicd.FACTS]
            for fact in git_cicd.FACTS:
                assert defs[fact]["properties"]["fact"] == {"const": fact}

    def test_installed_with_the_tool(self):
        assert (ROOT / "templates/requires.schema").is_file()
        assert (ROOT / "templates/workspace.schema").is_file()


# ── No platform in the formats ──────────────────────────────────────────────

def _words():
    """Every fact name, key and documented enum value of the formats."""
    words = list(git_cicd.FACTS)
    words += [f.meaning for f in git_cicd.FACTS.values()]
    words += list(git_cicd.NO_IDENTIFIER + git_cicd.NO_SITE_BRANCH +
                  git_cicd.MERGE_METHODS + git_cicd.TAG_ACTIONS)
    for some in (git_cicd.CHOICES, git_cicd.WHO_KINDS):
        words += sum(some.values(), ())
    words += ["format", "tool", "requires", "repositories", "requirements",
              "policy", "url", "fact", "why", "pattern", "name", "is",
              "exactly"]
    return words


class TestNoPlatform:
    @pytest.mark.parametrize("platform", PLATFORMS)
    def test_no_fact_key_or_value_names_a_platform(self, platform):
        for word in _words():
            assert platform not in word.lower(), word

    @pytest.mark.parametrize("platform", PLATFORMS)
    def test_the_schemas_name_no_platform(self, platform):
        for name in ("requires.schema", "workspace.schema"):
            text = (ROOT / "templates" / name).read_text().lower()
            assert platform not in text, name

