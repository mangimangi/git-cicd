"""The host adapter for github.com: one function per fact, fed recorded-shape
responses (tests/fixtures/github/) through an injected transport. No test
opens a network connection (conftest's guard fails any that tries)."""

import io
import json
import urllib.error

import pytest

import git_cicd
from tests.conftest import (ROOT, answering, answering_query, github_facts,
                            github_host, scratch_git)

FIXTURES = ROOT / "tests" / "fixtures" / "github"
API = "https://api.github.com"
BASE = f"{API}/repos/owner/repo-a"
URL = "https://github.com/owner/repo-a"
REPO = git_cicd.Repository("repo-a", URL)
P1 = "per_page=100&page=1"


def fixture(name):
    return json.loads((FIXTURES / f"{name}.json").read_text())


DEFAULT_ROUTES = {
    "": "repo",
    "/pages": "pages",
    f"/branches?protected=true&{P1}": "branches_protected",
    "/branches/main/protection": "protection_main",
    "/branches/release%2F1.x/protection": "protection_release",
    f"/rulesets?includes_parents=true&{P1}": "rulesets",
    "/rulesets/42?includes_parents=true": "ruleset_42",
    "/rulesets/43?includes_parents=true": "ruleset_43",
    "/rulesets/44?includes_parents=true": "ruleset_44",
    "/rulesets/45?includes_parents=true": "ruleset_45",
    f"/collaborators?{P1}": "collaborators",
    f"/teams?{P1}": "teams",
    f"/keys?{P1}": "keys",
    f"/orgs/owner/installations?{P1}": "installations",
    "/actions/permissions/fork-pr-contributor-approval":
        "fork_contributor_approval",
    "/actions/permissions/fork-pr-workflows-private-repos":
        "fork_private_repos",
    "/actions/permissions": "actions_permissions",
    "/actions/permissions/workflow": "workflow_permissions",
    f"/actions/workflows?{P1}": "workflows",
    f"/actions/secrets?{P1}": "secrets",
    f"/actions/organization-secrets?{P1}": "organization_secrets",
}


class FakeAPI:
    """A transport answering from fixtures. routes: path (relative to the
    repository's API address, or from the API's root) -> fixture name, a JSON value, or (status,
    fixture name or value or bytes). Unrouted paths answer 404.
    graphql: the answer to the merge settings' query, in the same forms;
    None fails the test that asks it."""

    def __init__(self):
        self.routes = dict(DEFAULT_ROUTES)
        self.graphql = None
        self.requests = []
        self.queries = []

    def __call__(self, url, headers):
        self.requests.append((url, dict(headers)))
        assert url.startswith((BASE, f"{API}/orgs/")), url
        path = url.removeprefix(BASE).removeprefix(API)
        return self.answer(self.routes.get(path, (404, "not_found")))

    def query(self, headers, variables):
        self.queries.append((dict(headers), dict(variables)))
        assert self.graphql is not None, "GraphQL was asked"
        return self.answer(self.graphql)

    @staticmethod
    def answer(answer):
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
    monkeypatch.setattr(github_facts, "github_transport", answering(fake))
    monkeypatch.setattr(github_facts, "github_query",
                        answering_query(fake.query))
    monkeypatch.setattr(github_facts, "_GITHUB_CLIENTS", {})
    return fake


def read(fact, scope=None, repository=REPO):
    """The fact as the core reads it: its value, or Unknown."""
    return git_cicd.read_fact(github_facts.ADAPTER, repository, fact, scope)


# ── Shape ───────────────────────────────────────────────────────────────────

class TestShape:
    def test_one_function_per_fact(self):
        assert set(github_facts.GITHUB_FACTS) == set(git_cicd.FACTS)
        assert all(callable(f) for f in github_facts.GITHUB_FACTS.values())

    def test_registered_for_its_host_only(self):
        for kind in ("host", "facts"):
            assert git_cicd.ADAPTERS[kind].names() == ["github.com"]
        adapter = github_facts.ADAPTER
        assert git_cicd.facts_file(URL) is adapter
        assert git_cicd.facts_file("git@github.com:owner/repo-a.git") is \
            adapter
        assert git_cicd.facts_file("https://git.example/o/r") == \
            git_cicd.Unknown(git_cicd.ADAPTERS["host"].missing("git.example"))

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
        assert github_host.github_repository_path(url) == path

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

    def test_license(self, api):
        assert read("repository.license") == "MIT"
        # from the repository's own metadata, and nothing else
        assert [u for u, _ in api.requests] == [BASE]
        assert github_facts.GITHUB_NEEDS["repository.license"] == \
            github_facts.GITHUB_NEEDS["repository.visibility"]

    @pytest.mark.parametrize("answer,value", [
        ({"key": "apache-2.0", "name": "Apache License 2.0",
          "spdx_id": "Apache-2.0"}, "Apache-2.0"),
        (None, "none"),
        ({"key": "other", "name": "Other", "spdx_id": "NOASSERTION"},
         "other"),
        ({"key": "own", "name": "Own", "spdx_id": None}, "other"),
    ])
    def test_license_forms(self, api, answer, value):
        api.routes[""] = {"license": answer}
        assert read("repository.license") == value

    @pytest.mark.parametrize("answer", [
        {}, {"license": "MIT"}, {"license": {"key": "mit"}}])
    def test_license_missing(self, api, answer):
        api.routes[""] = answer
        assert read("repository.license") == git_cicd.Unknown(
            "the repository's license is not in the host's answer")

    @pytest.mark.parametrize("identifier", ["", 1])
    def test_license_identifier_that_is_no_name(self, api, identifier):
        api.routes[""] = {"license": {"spdx_id": identifier}}
        assert read("repository.license") == git_cicd.Unknown(
            "the license's SPDX identifier in the host's answer is not a "
            "name")

    SITE = ("site.served", "site.source_branch")

    def site(self):
        return tuple(read(fact) for fact in self.SITE)

    def test_site_served_from_a_branch(self, api):
        assert self.site() == (True, "docs")
        # the site's own answer is enough, and is read once
        assert [u for u, _ in api.requests] == [f"{BASE}/pages"]
        assert {github_facts.GITHUB_NEEDS[f] for f in self.SITE} == \
            {"Pages: read"}

    @pytest.mark.parametrize("change,branch", [
        ({"build_type": None}, "docs"),
        ({"status": None}, "docs"),             # not built yet
        ({"public": False}, "docs"),            # for the repository's readers
        ({"build_type": "workflow"}, "other"),  # a source it does not use
        ({"build_type": "workflow", "source": None}, "other"),
    ])
    def test_site_forms(self, api, change, branch):
        api.routes["/pages"] = {**fixture("pages"), **change}
        assert self.site() == (True, branch)

    def test_no_site(self, api):
        """A 404, and the repository says that it has none."""
        api.routes["/pages"] = (404, "not_found")
        api.routes[""] = {**fixture("repo"), "has_pages": False}
        assert self.site() == (False, "none")

    @pytest.mark.parametrize("repository,said", [
        ({"has_pages": True}, "says there is a site"),
        ({}, "does not say whether there is a site"),
        ({"has_pages": None}, "does not say whether there is a site"),
        ((500, b"oops"), "was not read: "),
        ((404, "not_found"), "was not read: "),
    ])
    def test_a_404_alone_is_not_no_site(self, api, repository, said):
        api.routes["/pages"] = (404, "not_found")
        api.routes[""] = repository
        for got in self.site():
            assert isinstance(got, git_cicd.Unknown), got
            assert got.reason.startswith(
                "the token may not read the site served from the repository "
                "(HTTP 404): it needs Pages: read; the repository's own "
                f"answer {said}")

    @pytest.mark.parametrize("status", [401, 403])
    def test_a_refusal_is_not_no_site(self, api, status):
        """Whatever the repository says."""
        api.routes["/pages"] = (status, "forbidden")
        api.routes[""] = {"has_pages": False}
        assert self.site() == (git_cicd.Unknown(
            "the token may not read the site served from the repository "
            f"(HTTP {status}): it needs Pages: read"),) * 2

    @pytest.mark.parametrize("answer,reason", [
        ((500, b"oops"), "the host answered HTTP 500 reading the site served "
                         "from the repository"),
        ((200, b"<html>"), "the host's answer reading the site served from "
                           "the repository is not JSON"),
        ([], "the host's answer reading the site served from the repository "
             "is not an object"),
        (urllib.error.URLError("no route"),
         "the host could not be reached reading the site served from the "
         "repository: no route"),
    ])
    def test_a_site_that_cannot_be_read(self, api, answer, reason):
        api.routes["/pages"] = answer
        api.routes[""] = {"has_pages": False}
        assert self.site() == (git_cicd.Unknown(reason),) * 2

    @pytest.mark.parametrize("change", [
        {"source": None}, {"source": {"path": "/"}},
        {"source": {"branch": ""}}, {"build_type": "new"}])
    def test_a_site_whose_source_is_not_told(self, api, change):
        api.routes["/pages"] = {**fixture("pages"), **change}
        assert self.site() == (True, git_cicd.Unknown(
            "what the site is served from is not in the host's answer"))

    @pytest.mark.parametrize("name", git_cicd.NO_SITE_BRANCH)
    def test_a_branch_named_like_a_site_without_one(self, api, name):
        """It would meet a statement that says no site is served."""
        api.routes["/pages"] = {**fixture("pages"),
                                "source": {"branch": name, "path": "/"}}
        assert self.site() == (True, git_cicd.Unknown(
            f"the site is served from a branch named {name}, which this "
            "fact uses for a site without one"))

    def test_merge_settings(self, api):
        assert read("merge.methods") == ["squash"]
        assert read("merge.delete_source_branch") is True
        assert read("merge.auto_merge_allowed") is True

    def test_the_repository_is_read_once(self, api):
        read("merge.methods")
        read("merge.auto_merge_allowed")
        read("repository.visibility")
        assert [u for u, _ in api.requests] == [BASE]

    def test_a_repository_answer_that_is_not_an_object(self, api):
        api.routes[""] = []
        assert read("repository.visibility") == git_cicd.Unknown(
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
        github_facts._GITHUB_CLIENTS.clear()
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


WRITERS = ["app:release-bot", "team:core", "user:a-maintainer",
           "user:a-writer", "user:the-admin"]
PERSONAL = {"type": "User", "login": "owner"}


class TestAccessWrite:
    def test_users_teams_and_apps_that_can_write(self, api):
        assert read("access.write") == WRITERS

    def test_a_deploy_key_that_can_write(self, api):
        api.routes[f"/keys?{P1}"] = [{"id": 2, "read_only": False}]
        assert read("access.write") == ["app:deploy-key", *WRITERS]

    def test_an_app_on_selected_repositories_is_not_known_to_write(self, api):
        apps = fixture("installations")
        apps["installations"][0]["repository_selection"] = "selected"
        api.routes[f"/orgs/owner/installations?{P1}"] = apps
        assert read("access.write") == git_cicd.Unknown(
            "not every app that can write is known: the host shows no token "
            "which repositories these apps were given: app:release-bot; known "
            f"to write: {', '.join(WRITERS[1:])}")

    def test_the_apps_of_a_personal_account_are_not_shown(self, api):
        """The owner is named whether or not it is among the collaborators."""
        api.routes[""] = {**fixture("repo"), "owner": PERSONAL}
        api.routes[f"/collaborators?{P1}"] = []
        api.routes[f"/teams?{P1}"] = []
        assert read("access.write") == git_cicd.Unknown(
            "not every app that can write is known: the host shows no token "
            "which apps are installed on a personal account's repository; "
            "known to write: user:owner")
        assert not any("/orgs/" in url for url, _ in api.requests)

    @pytest.mark.parametrize("path", ["/teams", "/keys",
                                      "/orgs/owner/installations"])
    def test_every_listing_has_to_be_readable(self, api, path):
        api.routes[f"{path}?{P1}"] = (403, "forbidden")
        assert read("access.write").reason.endswith(
            f"(HTTP 403): it needs {github_facts.GITHUB_NEEDS['access.write']}")

    @pytest.mark.parametrize("path", ["collaborators", "teams"])
    def test_an_entry_without_its_access(self, api, path):
        api.routes[f"/{path}?{P1}"] = [{"login": "x", "slug": "x"}]
        assert read("access.write") == git_cicd.Unknown(
            f"the host's answer reading the repository's {path} does not say "
            "who can write")


class TestRunApproval:
    FACT = "ci.contributors_requiring_run_approval"

    @pytest.mark.parametrize("policy,value", [
        ("all_external_contributors", "external"),
        ("first_time_contributors", "new"),
        ("first_time_contributors_new_to_github", "new-to-host"),
    ])
    def test_a_public_repository(self, api, policy, value):
        api.routes["/actions/permissions/fork-pr-contributor-approval"] = {
            "approval_policy": policy}
        assert read(self.FACT) == value

    @pytest.mark.parametrize("answer", [{}, {"approval_policy": "other"}])
    def test_a_setting_that_is_not_known(self, api, answer):
        api.routes["/actions/permissions/fork-pr-contributor-approval"] = \
            answer
        assert read(self.FACT) == git_cicd.Unknown(
            "approval_policy in the host's answer is no setting that is known")

    @pytest.mark.parametrize("runs,asks,value", [
        (True, True, "external"), (True, False, "none"),
        (False, False, "external"), (False, True, "external")])
    def test_a_private_repository(self, api, runs, asks, value):
        api.routes[""] = {"visibility": "private"}
        api.routes["/actions/permissions/fork-pr-workflows-private-repos"] = {
            **fixture("fork_private_repos"),
            "run_workflows_from_fork_pull_requests": runs,
            "require_approval_for_fork_pr_workflows": asks}
        assert read(self.FACT) == value

    def test_a_private_repository_without_the_settings(self, api):
        api.routes[""] = {"visibility": "private"}
        api.routes["/actions/permissions/fork-pr-workflows-private-repos"] = {}
        assert read(self.FACT) == git_cicd.Unknown(
            "the settings for pull requests from forks are not in the host's "
            "answer")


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

    def test_a_ruleset_for_a_set_in_brackets(self, api):
        """GitHub's globs have sets and the shared matcher has none: a name
        one could take in is unknown, never a wrong answer."""
        api.routes[f"/branches?protected=true&{P1}"] = []
        rules = fixture("ruleset_42")
        rules["conditions"] = {"ref_name": {
            "include": ["refs/heads/release/[0-9]*", "refs/heads/release/1.x",
                        "refs/heads/**/x"]}}
        api.routes["/rulesets/42?includes_parents=true"] = rules
        got = read("branch.deletion", "release/2.x")
        assert "refs/heads/release/[0-9]*, and a set in brackets" in got.reason
        assert read("branch.deletion", "release/1.x") is False  # another entry
        assert read("branch.deletion", "a/b/x") is False        # ** is read
        assert read("branch.deletion", "main") is True      # not by any set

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
    "repository.license": ("", None),
    "access.write": (f"/collaborators?{P1}", None),
    "site.served": ("/pages", None),
    "site.source_branch": ("/pages", None),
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
    "ci.contributors_requiring_run_approval": (
        "/actions/permissions/fork-pr-contributor-approval", None),
}


class TestUnknown:
    def test_every_fact_has_a_refusal_case(self):
        assert set(SETTINGS) == set(git_cicd.FACTS)

    @pytest.mark.parametrize("status", [401, 403, 404])
    @pytest.mark.parametrize("fact", [f for f in SETTINGS
                                      if not f.startswith("merge.")])
    def test_a_refusal_is_unknown_naming_what_the_token_needs(
            self, api, fact, status):
        path, scope = SETTINGS[fact]
        api.routes[path] = (status, "forbidden" if status == 403
                            else "not_found")
        got = read(fact, scope)
        assert isinstance(got, git_cicd.Unknown), got
        need = github_facts.GITHUB_NEEDS[fact]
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


# ── The merge settings: REST, else GraphQL ─────────────────────────────────

MERGE_FACTS = {"merge.methods": ["squash"],
               "merge.delete_source_branch": True,
               "merge.auto_merge_allowed": True}
MERGE_KEYS = {
    "merge.methods": (
        "allow_merge_commit, allow_squash_merge, allow_rebase_merge",
        "mergeCommitAllowed, squashMergeAllowed, rebaseMergeAllowed"),
    "merge.delete_source_branch": ("delete_branch_on_merge",
                                   "deleteBranchOnMerge"),
    "merge.auto_merge_allowed": ("allow_auto_merge", "autoMergeAllowed")}
TOKEN = "tok_SECRET_readonly"


def unknown(fact, rest, graphql):
    keys, names = MERGE_KEYS[fact]
    return git_cicd.Unknown(
        f"the host did not show {keys}: the REST answer for the repository "
        f"{rest}; GraphQL (repository: {names}) {graphql}")


@pytest.fixture
def readonly(api, monkeypatch):
    """A repository read with a read-only token: the REST answer leaves the
    settings out, GraphQL's carries them."""
    monkeypatch.setenv("CICD_READ_TOKEN", TOKEN)
    api.routes[""] = "repo_read_only"
    api.graphql = "graphql_merge_settings"
    return api


class TestMergeSettings:
    @pytest.mark.parametrize("fact", list(MERGE_FACTS))
    def test_graphql_carries_what_rest_lacks(self, readonly, fact):
        assert read(fact) == MERGE_FACTS[fact]

    def test_one_query_for_all(self, readonly):
        for fact in MERGE_FACTS:
            read(fact)
        assert [u for u, _ in readonly.requests] == [BASE]
        (headers, variables), = readonly.queries
        assert headers["Authorization"] == f"Bearer {TOKEN}"
        assert variables == {"owner": "owner", "name": "repo-a"}

    def test_a_full_rest_answer_makes_no_query(self, api, monkeypatch):
        monkeypatch.setenv("CICD_READ_TOKEN", TOKEN)
        for fact in MERGE_FACTS:
            assert read(fact) == MERGE_FACTS[fact]
        assert len(api.requests) == 1
        assert api.queries == []

    def test_only_the_missing_settings_come_from_graphql(self, readonly):
        readonly.routes[""] = {"allow_merge_commit": True,
                               "allow_squash_merge": False}
        readonly.graphql = {"data": {"repository": {
            "mergeCommitAllowed": False, "squashMergeAllowed": True,
            "rebaseMergeAllowed": True}}}
        assert read("merge.methods") == ["merge", "rebase"]

    def test_graphql_answers_when_rest_does_not(self, readonly):
        readonly.routes[""] = (500, b"oops")
        assert read("merge.methods") == ["squash"]

    @pytest.mark.parametrize("fact", list(MERGE_FACTS))
    @pytest.mark.parametrize("answer,words", [
        ({"data": {"repository": {}}}, "answered without it"),
        ({"data": {"repository": None}}, "answered without it"),
        ({"data": None}, "answered without it"),
        ("graphql_not_found",
         "answered an error: Could not resolve to a Repository with the "
         "name 'owner/repo-a'."),
        ({"errors": ["odd"]}, "answered an error: odd"),
        ({"errors": "odd"}, "answered an error: odd"),
        ((401, {"message": "Bad credentials"}),
         "failed: github.com answered HTTP 401 (github.com said: Bad "
         "credentials)"),
        ((502, b"<html>\nbad</html>"),
         "failed: github.com answered HTTP 502 (github.com said: <html> "
         "bad</html>)"),
        (b"<html>", "answered something that is not JSON"),
        ([], "answered something that is not an object"),
        (urllib.error.URLError("no route to host"),
         "could not be reached: no route to host")])
    def test_neither_carries_it(self, readonly, fact, answer, words):
        readonly.graphql = answer
        got = read(fact)
        assert got == unknown(fact, "does not carry it", words)
        assert ": read" not in got.reason   # names no permission

    @pytest.mark.parametrize("answer,words", [
        ((403, {"message": "Forbidden"}),
         "github.com answered HTTP 403 (github.com said: Forbidden)"),
        ((404, {"message": "Not Found"}),
         "github.com answered HTTP 404 (github.com said: Not Found)"),
        ((500, b""), "github.com answered HTTP 500"),
        ([], "the host's answer reading the repository is not an object"),
        (urllib.error.URLError("no route to host"),
         "the host could not be reached reading the repository: no route to "
         "host")])
    def test_rest_fails_and_graphql_lacks_it(self, readonly, answer, words):
        readonly.routes[""] = answer
        readonly.graphql = {"data": {"repository": None}}
        assert read("merge.auto_merge_allowed") == unknown(
            "merge.auto_merge_allowed", f"was not read: {words}",
            "answered without it")

    def test_a_failed_query_is_not_repeated(self, readonly):
        readonly.graphql = (500, b"")
        for fact in MERGE_FACTS:
            read(fact)
        assert len(readonly.queries) == 1

    def test_without_a_token_graphql_is_not_asked(self, api):
        api.routes[""] = "repo_read_only"
        assert read("merge.auto_merge_allowed") == unknown(
            "merge.auto_merge_allowed", "does not carry it",
            "was not asked (it takes a token, and CICD_READ_TOKEN is not "
            "set)")
        assert api.queries == []

    @pytest.mark.parametrize("answer", [
        (401, {"message": f"bad {TOKEN}"}),
        (502, f"bad {TOKEN}".encode()),
        {"errors": [{"message": f"bad {TOKEN}"}]},
        urllib.error.URLError(f"bad {TOKEN}")])
    def test_the_token_is_in_no_reason(self, readonly, answer):
        readonly.graphql = answer
        got = read("merge.methods")
        assert "bad ***" in got.reason
        assert TOKEN not in got.reason
        readonly.routes[""] = (403, {"message": f"bad {TOKEN}"})
        github_facts._GITHUB_CLIENTS.clear()
        assert TOKEN not in read("merge.methods").reason

    def test_they_need_what_every_token_has(self):
        for fact in MERGE_FACTS:
            assert github_facts.GITHUB_NEEDS[fact] == "Metadata: read"

    def test_the_request_through_the_one_boundary(self, monkeypatch):
        """The real github_query: one POST of the fixed query to /graphql
        through http_send, the token in its header only."""
        sent = []

        def send(method, url, headers, body, timeout=60):
            sent.append((method, url, headers, body))
            if method == "GET":
                return 200, json.dumps(fixture("repo_read_only"))
            return 200, json.dumps(fixture("graphql_merge_settings"))

        monkeypatch.setenv("CICD_READ_TOKEN", TOKEN)
        monkeypatch.setattr(github_host, "http_send", send)
        monkeypatch.setattr(github_facts, "_GITHUB_CLIENTS", {})
        for fact in MERGE_FACTS:
            assert read(fact) == MERGE_FACTS[fact]
        assert [(m, u) for m, u, _, _ in sent] == [
            ("GET", BASE), ("POST", "https://api.github.com/graphql")]
        _, url, headers, body = sent[1]
        assert headers["Authorization"] == f"Bearer {TOKEN}"
        assert TOKEN not in url and TOKEN.encode() not in body
        data = json.loads(body)
        assert data["variables"] == {"owner": "owner", "name": "repo-a"}
        assert data["query"] == (
            "query($owner: String!, $name: String!) { repository(owner: "
            "$owner, name: $name) { mergeCommitAllowed squashMergeAllowed "
            "rebaseMergeAllowed deleteBranchOnMerge autoMergeAllowed } }")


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

        monkeypatch.setattr(github_host.urllib.request, "urlopen", urlopen)
        monkeypatch.setattr(github_facts, "_GITHUB_CLIENTS", {})
        for fact, (path, scope) in SETTINGS.items():
            read(fact, scope)
        fake.routes[""] = (403, "forbidden")
        monkeypatch.setattr(github_facts, "_GITHUB_CLIENTS", {})
        assert isinstance(read("repository.visibility"), git_cicd.Unknown)
        assert methods and set(methods) == {"GET"}

    # The reader's GET-only source check and its section check moved to
    # tests/test_adapters.py.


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
        scratch_git(ws, "init", "--quiet")   # the workspace's checkout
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

    @pytest.mark.parametrize("routes,write,exactly,approval,outcomes,code", [
        ({}, WRITERS, True, "external", ["met", "met"], 0),
        ({}, WRITERS[1:], True, "external", ["differs", "met"], 1),
        ({}, WRITERS[1:], False, "external", ["met", "met"], 0),
        ({"/actions/permissions/fork-pr-contributor-approval": {
            "approval_policy": "first_time_contributors_new_to_github"}},
         WRITERS, True, "new", ["met", "differs"], 1),
        ({f"/collaborators?{P1}": (403, "forbidden"),
          "/actions/permissions/fork-pr-contributor-approval":
              (403, "forbidden")},
         WRITERS, True, "external", ["unknown", "unknown"], 3),
        ({"": {"visibility": "public", "owner": PERSONAL}},
         WRITERS[2:], True, "external", ["unknown", "met"], 3),
    ])
    def test_who_can_write_and_whose_runs_need_approval(
            self, api, capsys, tmp_path, make_source, git_urls, routes, write,
            exactly, approval, outcomes, code):
        git_urls(URL, make_source("repo-a").write("a", "x").commit())
        api.routes.update(routes)
        file = tmp_path / "git-cicd.workspace.json"
        file.write_text(json.dumps({
            "format": 1, "repositories": {"repo-a": {"url": URL}},
            "policy": [
                {"fact": "access.write", "is": write, "exactly": exactly,
                 "why": "w"},
                {"fact": "ci.contributors_requiring_run_approval",
                 "is": approval, "why": "w"}]}))
        assert git_cicd.main(["workspace", "check", "--json", "--file",
                              str(file)]) == code
        results = json.loads(capsys.readouterr().out)["repositories"][0][
            "results"]
        assert [r["outcome"] for r in results] == outcomes
        assert results[0]["expected"] == {"is": sorted(write),
                                          "exactly": exactly}

    def test_another_host_has_no_adapter(self, capsys, tmp_path, monkeypatch,
                                         make_source, git_urls):
        src = make_source("repo-a").write("a", "x").commit()
        url = git_urls("https://git.example/owner/repo-a", src)
        ws = tmp_path / "ws"
        ws.mkdir()
        scratch_git(ws, "init", "--quiet")   # the workspace's checkout
        monkeypatch.chdir(ws)
        (ws / "git-cicd.workspace.json").write_text(json.dumps({
            "format": 1, "repositories": {"repo-a": {"url": url}},
            "requirements": [], "policy": [
                {"fact": "ci.schedules_enabled", "is": True, "why": "w"}]}))
        assert git_cicd.main(["workspace", "check", "--json"]) == 3
        data = json.loads(capsys.readouterr().out)
        assert data["repositories"][0]["results"][0]["reason"] == \
            git_cicd.ADAPTERS["host"].missing("git.example")
