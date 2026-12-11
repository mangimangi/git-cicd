"""The host adapter for github.com: one function per fact, fed recorded-shape
responses (tests/fixtures/github/) through an injected transport. No test
opens a network connection (conftest's guard fails any that tries)."""

import io
import json
import re
import urllib.error

import pytest

import git_cicd
from tests.conftest import ROOT, source_git

FIXTURES = ROOT / "tests" / "fixtures" / "github"
BASE = "https://api.github.com/repos/owner/repo-a"
URL = "https://github.com/owner/repo-a"
REPO = git_cicd.Repository("repo-a", URL)
P1 = "per_page=100&page=1"


def fixture(name):
    return json.loads((FIXTURES / f"{name}.json").read_text())


DEFAULT_ROUTES = {
    "": "repo",
    f"/branches?protected=true&{P1}": "branches_protected",
    "/branches/main/protection": "protection_main",
    "/branches/release%2F1.x/protection": "protection_release",
    f"/rulesets?includes_parents=true&{P1}": "rulesets",
    "/rulesets/42?includes_parents=true": "ruleset_42",
    "/rulesets/43?includes_parents=true": "ruleset_43",
    "/rulesets/44?includes_parents=true": "ruleset_44",
    "/rulesets/45?includes_parents=true": "ruleset_45",
    "/actions/permissions": "actions_permissions",
    "/actions/permissions/workflow": "workflow_permissions",
    f"/actions/workflows?{P1}": "workflows",
    f"/actions/secrets?{P1}": "secrets",
    f"/actions/organization-secrets?{P1}": "organization_secrets",
}


class FakeAPI:
    """A transport answering from fixtures. routes: path (relative to the
    repository's API address) -> fixture name, a JSON value, or (status,
    fixture name or value or bytes). Unrouted paths answer 404.
    anonymous: the same, for a request carrying no Authorization header;
    a path it does not hold is answered from routes."""

    def __init__(self):
        self.routes = dict(DEFAULT_ROUTES)
        self.anonymous = {}
        self.requests = []

    def __call__(self, url, headers):
        self.requests.append((url, dict(headers)))
        assert url.startswith(BASE), url
        path = url[len(BASE):]
        routes = self.routes
        if "Authorization" not in headers and path in self.anonymous:
            routes = self.anonymous
        answer = routes.get(path, (404, "not_found"))
        if isinstance(answer, Exception):
            raise answer
        status, body = answer if isinstance(answer, tuple) else (200, answer)
        if isinstance(body, str):
            body = fixture(body)
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        return status, body


@pytest.fixture
def api(monkeypatch):
    fake = FakeAPI()
    monkeypatch.setattr(git_cicd, "github_transport", fake)
    monkeypatch.setattr(git_cicd, "_GITHUB_CLIENTS", {})
    return fake


def read(fact, scope=None, repository=REPO):
    return git_cicd.GITHUB_ADAPTER[fact](repository, scope)


def readme_needs():
    """The README's token-permissions table: fact -> permission."""
    text = (ROOT / "README.md").read_text()
    section = text[text.index("### Token permissions"):]
    rows = re.findall(r"^\| `([a-z_.]+)` \| [^|]* \| ([^|]+) \|$", section,
                      re.M)
    return {fact: need.strip() for fact, need in rows}


# ── Shape ───────────────────────────────────────────────────────────────────

class TestShape:
    def test_one_function_per_fact(self):
        assert set(git_cicd.GITHUB_ADAPTER) == set(git_cicd.FACTS)
        assert all(callable(f) for f in git_cicd.GITHUB_ADAPTER.values())

    def test_registered_for_its_host_only(self):
        assert git_cicd.ADAPTERS == {"github.com": git_cicd.GITHUB_ADAPTER}
        assert git_cicd.adapter_for(URL) is git_cicd.GITHUB_ADAPTER
        assert git_cicd.adapter_for("git@github.com:owner/repo-a.git") is \
            git_cicd.GITHUB_ADAPTER
        assert git_cicd.adapter_for("https://git.example/o/r") == \
            git_cicd.Unknown("no host adapter for git.example")

    @pytest.mark.parametrize("url,path", [
        ("https://github.com/owner/repo-a", "owner/repo-a"),
        ("https://github.com/owner/repo-a.git", "owner/repo-a"),
        ("https://github.com/owner/repo-a/", "owner/repo-a"),
        ("ssh://git@github.com/owner/repo-a.git", "owner/repo-a"),
        ("git@github.com:owner/repo-a.git", "owner/repo-a"),
        ("https://github.com/owner", None),
        ("https://github.com/a/b/c", None),
        ("github.com", None),
    ])
    def test_repository_path(self, url, path):
        assert git_cicd.github_repository_path(url) == path

    def test_a_url_without_owner_and_name_is_unknown(self, api):
        repo = git_cicd.Repository("x", "https://github.com/owner")
        got = read("repository.visibility", repository=repo)
        assert got == git_cicd.Unknown(
            "https://github.com/owner does not name an owner and a "
            "repository")
        assert api.requests == []


# ── Every fact ──────────────────────────────────────────────────────────────

class TestRepositoryFacts:
    def test_visibility(self, api):
        assert read("repository.visibility") == "public"

    @pytest.mark.parametrize("answer,value", [
        ({"visibility": "private"}, "private"),
        ({"visibility": "internal"}, "private"),
        ({"private": True}, "private"),
        ({"private": False}, "public"),
    ])
    def test_visibility_forms(self, api, answer, value):
        api.routes[""] = answer
        assert read("repository.visibility") == value

    def test_visibility_missing(self, api):
        api.routes[""] = {}
        assert read("repository.visibility") == git_cicd.Unknown(
            "the repository's visibility is not in the host's answer")

    def test_merge_settings(self, api):
        assert read("merge.methods") == ["squash"]
        assert read("merge.delete_source_branch") is True
        assert read("merge.auto_merge_allowed") is True

    def test_merge_settings_hidden_from_a_read_only_token(self, api):
        api.routes[""] = "repo_read_only"
        got = read("merge.methods")
        assert isinstance(got, git_cicd.Unknown)
        assert got.reason == (
            "the token may not read the repository's allow_merge_commit "
            "setting (it is not in the answer): it needs Administration: "
            "read")
        assert read("repository.visibility") == "private"

    def test_the_repository_is_read_once(self, api):
        read("merge.methods")
        read("merge.auto_merge_allowed")
        read("repository.visibility")
        assert [u for u, _ in api.requests] == [BASE]

    def test_a_repository_answer_that_is_not_an_object(self, api):
        api.routes[""] = []
        assert read("merge.methods") == git_cicd.Unknown(
            "the host's answer reading the repository is not an object")


class TestCIAndSecrets:
    def test_secret_present_in_the_repository(self, api):
        assert read("secret.present", "CICD_WRITE_TOKEN") is True
        assert not any("organization-secrets" in u for u, _ in api.requests)

    def test_secret_shared_by_the_organization(self, api):
        assert read("secret.present", "ORG_READ_TOKEN") is True

    def test_secret_absent(self, api):
        assert read("secret.present", "MISSING") is False

    def test_secret_names_only(self, api):
        read("secret.present", "MISSING")
        assert all("/actions/secrets/" not in u for u, _ in api.requests)

    def test_ci_may_open_change_requests(self, api):
        assert read("ci.may_open_change_requests") is True
        api.routes["/actions/permissions/workflow"] = {
            "default_workflow_permissions": "read",
            "can_approve_pull_request_reviews": False}
        git_cicd._GITHUB_CLIENTS.clear()
        assert read("ci.may_open_change_requests") is False

    def test_ci_may_open_change_requests_missing(self, api):
        api.routes["/actions/permissions/workflow"] = {}
        assert isinstance(read("ci.may_open_change_requests"),
                          git_cicd.Unknown)

    def test_schedules_enabled(self, api):
        assert read("ci.schedules_enabled") is True

    def test_schedules_off_when_workflows_are_disabled(self, api):
        api.routes["/actions/permissions"] = {"enabled": False}
        assert read("ci.schedules_enabled") is False

    def test_schedules_off_when_a_workflow_is_disabled_for_inactivity(
            self, api):
        workflows = fixture("workflows")
        workflows["workflows"][1]["state"] = "disabled_inactivity"
        api.routes[f"/actions/workflows?{P1}"] = workflows
        assert read("ci.schedules_enabled") is False

    def test_schedules_setting_missing(self, api):
        api.routes["/actions/permissions"] = {}
        assert read("ci.schedules_enabled") == git_cicd.Unknown(
            "enabled is not in the host's answer")


ALL_BRANCH = {
    "branch.change_request_required": True,
    "branch.required_statuses": ["Lint", "Test"],
    "branch.up_to_date_before_merge": True,
    "branch.required_approvals": 2,
    "branch.force_push": False,
    "branch.deletion": False,
    "branch.bypass": ["app:123456", "app:release-bot", "role:admin",
                      "team:maintainers", "user:someone"],
}

DEFAULTS = {
    "branch.change_request_required": False,
    "branch.required_statuses": [],
    "branch.up_to_date_before_merge": False,
    "branch.required_approvals": 0,
    "branch.force_push": True,
    "branch.deletion": True,
    "branch.bypass": [],
}


def branch_facts(pattern):
    return {fact: read(fact, pattern) for fact in ALL_BRANCH}


class TestBranchFacts:
    def test_both_mechanisms_give_the_strictest(self, api):
        assert branch_facts("main") == ALL_BRANCH

    def test_classic_protection_alone(self, api):
        api.routes[f"/rulesets?includes_parents=true&{P1}"] = []
        assert branch_facts("main") == {
            "branch.change_request_required": True,
            "branch.required_statuses": ["Test"],
            "branch.up_to_date_before_merge": True,
            "branch.required_approvals": 1,
            "branch.force_push": False,
            "branch.deletion": False,
            "branch.bypass": ["app:release-bot", "role:admin",
                              "team:maintainers", "user:someone"],
        }

    def test_rulesets_alone(self, api):
        api.routes["/branches/main/protection"] = (404,
                                                   "branch_not_protected")
        api.routes["/branches/release%2F1.x/protection"] = (
            404, "branch_not_protected")
        assert branch_facts("main") == {
            "branch.change_request_required": True,
            "branch.required_statuses": ["Lint"],
            "branch.up_to_date_before_merge": False,
            "branch.required_approvals": 2,
            "branch.force_push": False,
            "branch.deletion": False,
            "branch.bypass": ["app:123456", "role:admin"],
        }

    def test_a_glob_pattern_takes_in_matching_protected_branches(self, api):
        assert branch_facts("release/*") == {
            **DEFAULTS, "branch.deletion": False}

    def test_no_rule_for_the_pattern_gives_the_hosts_defaults(self, api):
        assert branch_facts("feature") == DEFAULTS

    def test_no_rules_at_all(self, api):
        api.routes[f"/branches?protected=true&{P1}"] = []
        api.routes[f"/rulesets?includes_parents=true&{P1}"] = []
        assert branch_facts("main") == DEFAULTS

    def test_an_evaluate_only_ruleset_is_not_enforced(self, api):
        # Ruleset 44 (~ALL, deletion) is in evaluate mode.
        api.routes[f"/branches?protected=true&{P1}"] = []
        assert read("branch.deletion", "feature") is True

    def test_ruleset_ref_conditions(self, api):
        api.routes[f"/branches?protected=true&{P1}"] = []
        rules = fixture("ruleset_42")
        rules["conditions"] = {"ref_name": {
            "include": ["refs/tags/dev", "refs/heads/release/*",
                        "refs/heads/dev"],
            "exclude": ["refs/heads/release/old"]}}
        api.routes["/rulesets/42?includes_parents=true"] = rules
        assert read("branch.deletion", "release/*") is False   # identical
        assert read("branch.deletion", "release/2.x") is False  # matches
        assert read("branch.deletion", "release/old") is True   # excluded
        assert read("branch.deletion", "rel*") is True  # no glob overlap
        assert read("branch.deletion", "dev") is False
        assert read("branch.deletion", "main") is True

    def test_a_branch_ruleset_entry_for_tags_is_ignored(self, api):
        api.routes[f"/branches?protected=true&{P1}"] = []
        rules = fixture("ruleset_42")
        rules["conditions"] = {"ref_name": {"include": ["refs/tags/main"]}}
        api.routes["/rulesets/42?includes_parents=true"] = rules
        assert read("branch.deletion", "main") is True

    def test_a_ruleset_without_ref_conditions_takes_in_every_branch(
            self, api):
        api.routes[f"/branches?protected=true&{P1}"] = []
        rules = fixture("ruleset_42")
        del rules["conditions"]
        api.routes["/rulesets/42?includes_parents=true"] = rules
        assert read("branch.deletion", "anything") is False

    def test_summary_and_detail_must_both_be_active(self, api):
        api.routes[f"/branches?protected=true&{P1}"] = []
        rules = fixture("ruleset_42")
        rules["enforcement"] = "disabled"
        api.routes["/rulesets/42?includes_parents=true"] = rules
        assert read("branch.deletion", "main") is True

    @pytest.mark.parametrize("actor,who", [
        ({"actor_id": 2, "actor_type": "RepositoryRole"}, "role:maintain"),
        ({"actor_id": 4, "actor_type": "RepositoryRole"}, "role:write"),
        ({"actor_id": 9, "actor_type": "RepositoryRole"}, "role:9"),
        ({"actor_id": 1, "actor_type": "OrganizationAdmin"},
         "role:organization-admin"),
        ({"actor_id": 77, "actor_type": "Team"}, "team:77"),
        ({"actor_id": None, "actor_type": "DeployKey"}, "app:deploy-key"),
        ({"actor_id": 3, "actor_type": "EnterpriseOwner"},
         "role:EnterpriseOwner"),
    ])
    def test_bypass_actors(self, api, actor, who):
        api.routes[f"/branches?protected=true&{P1}"] = []
        rules = fixture("ruleset_42")
        rules["bypass_actors"] = [actor]
        api.routes["/rulesets/42?includes_parents=true"] = rules
        assert read("branch.bypass", "main") == [who]

    def test_bypass_hidden_from_the_token_is_unknown(self, api):
        rules = fixture("ruleset_42")
        del rules["bypass_actors"]
        api.routes["/rulesets/42?includes_parents=true"] = rules
        got = read("branch.bypass", "main")
        assert got == git_cicd.Unknown(
            "the token may not read who may bypass a ruleset (it is not in "
            "the answer): it needs Administration: read")
        # The other branch facts are still read.
        assert read("branch.deletion", "main") is False

    def test_classic_protection_hidden_from_the_token_is_unknown(self, api):
        api.routes["/branches/main/protection"] = (404, "not_found")
        got = read("branch.force_push", "main")
        assert got == git_cicd.Unknown(
            "the token may not read the protection of branch main (HTTP "
            "404): it needs Administration: read")

    def test_a_404_without_json_is_unknown(self, api):
        api.routes["/branches/main/protection"] = (404, b"<html>")
        assert isinstance(read("branch.force_push", "main"),
                          git_cicd.Unknown)

    def test_classic_status_checks_from_checks_only(self, api):
        api.routes[f"/rulesets?includes_parents=true&{P1}"] = []
        protection = fixture("protection_main")
        protection["required_status_checks"]["contexts"] = []
        protection["required_status_checks"]["checks"] = [
            {"context": "Build", "app_id": 1}]
        api.routes["/branches/main/protection"] = protection
        assert read("branch.required_statuses", "main") == ["Build"]

    def test_each_url_is_read_once_per_repository(self, api):
        branch_facts("main")
        urls = [u for u, _ in api.requests]
        assert len(urls) == len(set(urls))


class TestTagFacts:
    def test_repository_and_organization_rulesets_together(self, api):
        assert read("tag.protected", "v*") == {
            "create": False, "move": False, "delete": False}

    def test_repository_ruleset_alone(self, api):
        api.routes[f"/rulesets?includes_parents=true&{P1}"] = [
            fixture("rulesets")[1]]
        assert read("tag.protected", "v*") == {
            "create": True, "move": False, "delete": False}

    def test_organization_ruleset_alone(self, api):
        api.routes[f"/rulesets?includes_parents=true&{P1}"] = [
            fixture("rulesets")[3]]
        assert read("tag.protected", "v*") == {
            "create": False, "move": True, "delete": True}

    def test_excluded_and_unmatched_patterns(self, api):
        assert read("tag.protected", "nightly-*") == {
            "create": True, "move": True, "delete": True}

    def test_a_plain_tag_name_matches_a_ruleset_glob(self, api):
        assert read("tag.protected", "v1.0.0") == {
            "create": False, "move": False, "delete": False}

    def test_non_fast_forward_forbids_moving(self, api):
        api.routes[f"/rulesets?includes_parents=true&{P1}"] = [
            fixture("rulesets")[1]]
        rules = fixture("ruleset_43")
        rules["rules"] = [{"type": "non_fast_forward"}]
        api.routes["/rulesets/43?includes_parents=true"] = rules
        assert read("tag.protected", "v*") == {
            "create": True, "move": False, "delete": True}

    def test_no_tag_rules(self, api):
        api.routes[f"/rulesets?includes_parents=true&{P1}"] = []
        assert read("tag.protected", "v*") == {
            "create": True, "move": True, "delete": True}
        assert not any(u == BASE for u, _ in api.requests)


# ── Unknowns ────────────────────────────────────────────────────────────────

# For each fact, the settings path whose refusal makes it unknown, and a scope.
SETTINGS = {
    "repository.visibility": ("", None),
    "merge.methods": ("", None),
    "merge.delete_source_branch": ("", None),
    "merge.auto_merge_allowed": ("", None),
    "branch.change_request_required": ("/branches/main/protection", "main"),
    "branch.required_statuses": ("/branches/main/protection", "main"),
    "branch.up_to_date_before_merge": ("/branches/main/protection", "main"),
    "branch.required_approvals": ("/branches/main/protection", "main"),
    "branch.force_push": ("/branches/main/protection", "main"),
    "branch.deletion": ("/branches/main/protection", "main"),
    "branch.bypass": ("/branches/main/protection", "main"),
    "tag.protected": (f"/rulesets?includes_parents=true&{P1}", "v*"),
    "secret.present": (f"/actions/secrets?{P1}", "CICD_WRITE_TOKEN"),
    "ci.may_open_change_requests": ("/actions/permissions/workflow", None),
    "ci.schedules_enabled": ("/actions/permissions", None),
}


class TestUnknown:
    def test_every_fact_has_a_refusal_case(self):
        assert set(SETTINGS) == set(git_cicd.FACTS)

    def test_the_readme_table_names_every_fact(self):
        assert readme_needs() == git_cicd.GITHUB_NEEDS

    @pytest.mark.parametrize("status", [401, 403, 404])
    @pytest.mark.parametrize("fact", list(SETTINGS))
    def test_a_refusal_is_unknown_naming_what_the_token_needs(
            self, api, fact, status):
        path, scope = SETTINGS[fact]
        api.routes[path] = (status, "forbidden" if status == 403
                            else "not_found")
        got = read(fact, scope)
        assert isinstance(got, git_cicd.Unknown), got
        need = readme_needs()[fact]
        assert f"(HTTP {status}): it needs {need}" in got.reason

    def test_organization_secrets_refused(self, api):
        api.routes[f"/actions/organization-secrets?{P1}"] = (403,
                                                             "forbidden")
        assert read("secret.present", "CICD_WRITE_TOKEN") is True
        got = read("secret.present", "MISSING")
        assert got.reason.startswith(
            "the token may not read the organization secret names shared "
            "with the repository (HTTP 403)")

    def test_other_http_errors(self, api):
        api.routes[""] = (500, b"oops")
        assert read("repository.visibility") == git_cicd.Unknown(
            "the host answered HTTP 500 reading the repository")

    def test_an_answer_that_is_not_json(self, api):
        api.routes[""] = (200, b"<html>")
        assert read("repository.visibility") == git_cicd.Unknown(
            "the host's answer reading the repository is not JSON")

    def test_a_listing_that_is_not_a_list(self, api):
        api.routes[f"/actions/secrets?{P1}"] = {"total_count": 0}
        assert read("secret.present", "X") == git_cicd.Unknown(
            "the host's answer reading the repository's secret names has "
            "no list")

    def test_network_errors(self, api):
        api.routes[""] = urllib.error.URLError("no route to host")
        assert read("repository.visibility") == git_cicd.Unknown(
            "the host could not be reached reading the repository: no route "
            "to host")

    def test_pagination(self, api):
        page1 = {"secrets": [{"name": f"S{i}"} for i in range(100)]}
        api.routes[f"/actions/secrets?{P1}"] = page1
        api.routes["/actions/secrets?per_page=100&page=2"] = {
            "secrets": [{"name": "LAST"}]}
        assert read("secret.present", "LAST") is True


# ── A weaker token: facts anyone may read ──────────────────────────────────

MERGE_FACTS = {"merge.methods": ["squash"],
               "merge.delete_source_branch": True,
               "merge.auto_merge_allowed": True}
NEED = ("it needs Administration: read")


@pytest.fixture
def weaker(api, monkeypatch):
    """A public repository read with a token lacking Administration: read:
    the authenticated answer leaves the settings out, the tokenless one
    (recorded shape) carries them."""
    monkeypatch.setenv("CICD_READ_TOKEN", "tok_SECRET_weaker")
    api.routes[""] = "repo_weaker_token"
    api.anonymous[""] = "repo_anonymous"
    return api


class TestWeakerToken:
    @pytest.mark.parametrize("fact", list(MERGE_FACTS))
    def test_no_token_reads_the_settings(self, api, fact):
        api.routes[""] = "repo_anonymous"
        assert read(fact) == MERGE_FACTS[fact]

    @pytest.mark.parametrize("fact", list(MERGE_FACTS))
    def test_a_weaker_token_reads_the_same(self, weaker, fact):
        assert read(fact) == MERGE_FACTS[fact]

    def test_the_fallback_read_carries_no_token(self, weaker):
        for fact in MERGE_FACTS:
            read(fact)
        assert [u for u, _ in weaker.requests] == [BASE, BASE]
        first, fallback = (h for _, h in weaker.requests)
        assert first["Authorization"] == "Bearer tok_SECRET_weaker"
        assert "Authorization" not in fallback
        assert all("tok_SECRET" not in v for v in fallback.values())

    def test_a_full_answer_needs_no_fallback(self, api, monkeypatch):
        monkeypatch.setenv("CICD_READ_TOKEN", "tok_SECRET_weaker")
        for fact in MERGE_FACTS:
            assert read(fact) == MERGE_FACTS[fact]
        assert len(api.requests) == 1

    def test_no_token_makes_no_second_read(self, api):
        api.routes[""] = "repo_weaker_token"
        assert isinstance(read("merge.methods"), git_cicd.Unknown)
        assert len(api.requests) == 1

    @pytest.mark.parametrize("fact,key", [
        ("merge.methods", "allow_merge_commit"),
        ("merge.delete_source_branch", "delete_branch_on_merge"),
        ("merge.auto_merge_allowed", "allow_auto_merge")])
    @pytest.mark.parametrize("anonymous", [
        (404, "not_found"),           # a private repository: not seen at all
        "repo_weaker_token",          # seen, but without the setting
        (500, b"oops"),
        (200, b"<html>"),
        [],
        urllib.error.URLError("no route to host")])
    def test_neither_read_shows_it(self, weaker, fact, key, anonymous):
        weaker.anonymous[""] = anonymous
        got = read(fact)
        assert got == git_cicd.Unknown(
            f"the token may not read the repository's {key} setting (it is "
            f"not in the answer): {NEED}")
        assert readme_needs()[fact] == "Administration: read"

    def test_a_private_repository_stays_unknown(self, api, monkeypatch):
        monkeypatch.setenv("CICD_READ_TOKEN", "tok_SECRET_weaker")
        api.routes[""] = "repo_read_only"
        assert read("merge.methods") == git_cicd.Unknown(
            "the token may not read the repository's allow_merge_commit "
            "setting (it is not in the answer): it needs Administration: "
            "read")
        assert read("repository.visibility") == "private"

    def test_only_get_and_no_token_on_the_fallback(self, monkeypatch):
        """Through the real transport: every request a GET, and the
        tokenless one without an Authorization header."""
        fake = FakeAPI()
        fake.routes[""] = "repo_weaker_token"
        fake.anonymous[""] = "repo_anonymous"
        seen = []

        class Response(io.BytesIO):
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        def urlopen(request, timeout=None):
            headers = dict(request.header_items())
            seen.append((request.get_method(), headers))
            assert request.data is None
            return Response(fake(request.full_url, headers)[1])

        monkeypatch.setenv("CICD_READ_TOKEN", "tok_SECRET_weaker")
        monkeypatch.setattr(git_cicd.urllib.request, "urlopen", urlopen)
        monkeypatch.setattr(git_cicd, "_GITHUB_CLIENTS", {})
        for fact in MERGE_FACTS:
            assert read(fact) == MERGE_FACTS[fact]
        assert [m for m, _ in seen] == ["GET", "GET"]
        # urllib capitalizes header names as "Authorization".
        assert "Authorization" in seen[0][1]
        assert "Authorization" not in seen[1][1]


# ── Token and read-only ─────────────────────────────────────────────────────

class TestTokenAndReadOnly:
    def test_the_token_is_sent_as_a_header_only(self, api, monkeypatch):
        monkeypatch.setenv("CICD_READ_TOKEN", "tok_SECRET_adapter")
        read("repository.visibility")
        url, headers = api.requests[0]
        assert headers["Authorization"] == "Bearer tok_SECRET_adapter"
        assert "tok_SECRET" not in url

    def test_no_token_no_header(self, api):
        read("repository.visibility")
        assert "Authorization" not in api.requests[0][1]

    def test_the_token_is_in_no_reason(self, api, monkeypatch):
        monkeypatch.setenv("CICD_READ_TOKEN", "tok_SECRET_adapter")
        api.routes[""] = urllib.error.URLError("bad tok_SECRET_adapter")
        got = read("repository.visibility")
        assert "tok_SECRET" not in got.reason

    def test_only_get_is_ever_issued(self, monkeypatch):
        """Every adapter function, through the real transport, with
        urlopen replaced: each request is a GET."""
        fake = FakeAPI()
        methods = []

        class Response(io.BytesIO):
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        def urlopen(request, timeout=None):
            methods.append(request.get_method())
            assert request.data is None
            status, body = fake(request.full_url, dict(request.header_items()))
            if status != 200:
                raise urllib.error.HTTPError(request.full_url, status, "x",
                                             {}, io.BytesIO(body))
            return Response(body)

        monkeypatch.setattr(git_cicd.urllib.request, "urlopen", urlopen)
        monkeypatch.setattr(git_cicd, "_GITHUB_CLIENTS", {})
        for fact, (path, scope) in SETTINGS.items():
            read(fact, scope)
        fake.routes[""] = (403, "forbidden")
        monkeypatch.setattr(git_cicd, "_GITHUB_CLIENTS", {})
        assert isinstance(read("repository.visibility"), git_cicd.Unknown)
        assert methods and set(methods) == {"GET"}

    def test_the_source_issues_no_other_method(self):
        # git-cicd's start POSTs in its own section; the reader's section
        # (all of git-host 0.1.2's script then) issues GET only.
        text = reader_section()
        assert re.findall(r"method=\"(\w+)\"", text) == ["GET"]
        for verb in ("POST", "PUT", "PATCH", "DELETE"):
            assert f'"{verb}"' not in text


# ── Platform code only inside the adapter section ──────────────────────────

def reader_section():
    text = (ROOT / "git-cicd").read_text()
    start = text.index("# ═══ BEGIN runner adapter: GitHub, reading host facts")
    end = text.index("# ═══ END runner adapter: GitHub, reading host facts")
    return text[start:end]


class TestSection:
    def outside(self):
        """git-cicd outside its runner adapter sections (the reader's, and
        start's, which also names the platform)."""
        text = (ROOT / "git-cicd").read_text()
        for name in ("GitHub, reading host facts",
                     "GitHub Actions, starting a manual run"):
            start = text.index(f"# ═══ BEGIN runner adapter: {name}")
            end = text.index(f"# ═══ END runner adapter: {name}")
            text = text[:start] + text[end:]
        return text

    # git-cicd names GitHub outside the sections (its generated workflows'
    # GITHUB_* facts), so "github" alone stands for the host's name here.
    @pytest.mark.parametrize("word", [r"(?<![\w.])github\.com",
                                      r"api\.github\.com", "/repos/",
                                      "x-github", r"vnd\.", "rulesets",
                                      "bearer"])
    def test_platform_words_only_inside_the_section(self, word):
        assert not re.search(word, self.outside().lower())


# ── End to end ──────────────────────────────────────────────────────────────

class TestCheckEndToEnd:
    def test_check_uses_the_adapter_for_a_github_url(
            self, api, capsys, tmp_path, monkeypatch, make_source, git_urls):
        src = make_source("repo-a")
        src.write(".vendored/pkg/tool-a/git-host.requires.json", {
            "format": 1, "tool": "tool-a", "requires": [
                {"fact": "tag.protected", "pattern": "v*", "move": False,
                 "delete": False, "why": "released tags never move"},
                {"fact": "branch.up_to_date_before_merge", "pattern": "main",
                 "is": True, "why": "no two bumps to one version"}]}).commit()
        git_urls(URL, src)
        api.routes[f"/actions/permissions"] = (403, "forbidden")
        ws = tmp_path / "ws"
        ws.mkdir()
        source_git("init", "--quiet", cwd=ws)   # the workspace's checkout
        monkeypatch.chdir(ws)
        (ws / "git-cicd.workspace.json").write_text(json.dumps({
            "format": 1, "repositories": {"repo-a": {"url": URL}},
            "requirements": [".vendored/pkg/*/git-host.requires.json"],
            "policy": [
                {"fact": "merge.methods", "is": ["merge"],
                 "why": "merge commits on main"},
                {"fact": "ci.schedules_enabled", "is": True,
                 "why": "the update job runs on a schedule"}]}))
        code = git_cicd.main(["workspace", "check", "--json"])
        data = json.loads(capsys.readouterr().out)
        results = data["repositories"][0]["results"]
        assert code == 1
        assert [(r["fact"], r["outcome"]) for r in results] == [
            ("tag.protected", "met"),
            ("branch.up_to_date_before_merge", "met"),
            ("merge.methods", "differs"),
            ("ci.schedules_enabled", "unknown")]
        assert results[2]["found"] == ["squash"]
        assert results[3]["reason"] == (
            "the token may not read the repository's workflow settings "
            "(HTTP 403): it needs Administration: read and Actions: read")

    def test_another_host_has_no_adapter(self, capsys, tmp_path, monkeypatch,
                                         make_source, git_urls):
        src = make_source("repo-a").write("a", "x").commit()
        url = git_urls("https://git.example/owner/repo-a", src)
        ws = tmp_path / "ws"
        ws.mkdir()
        source_git("init", "--quiet", cwd=ws)   # the workspace's checkout
        monkeypatch.chdir(ws)
        (ws / "git-cicd.workspace.json").write_text(json.dumps({
            "format": 1, "repositories": {"repo-a": {"url": url}},
            "requirements": [], "policy": [
                {"fact": "ci.schedules_enabled", "is": True, "why": "w"}]}))
        assert git_cicd.main(["workspace", "check", "--json"]) == 3
        data = json.loads(capsys.readouterr().out)
        assert data["repositories"][0]["results"][0]["reason"] == \
            "no host adapter for git.example"
