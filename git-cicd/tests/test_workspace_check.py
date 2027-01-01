"""git-host check: gathering requirement files through git, joining them
with the policy, comparing with host facts read through an adapter, and the
report (text and --json) with its exit codes.

Covered repositories are local git repositories made in tmp_path; a URL on a
named host is rewritten by git to one of them (the git_urls fixture), and
the host's facts come from a fake adapter: a table of facts. No network.
"""

import json
import os
import stat
import subprocess

import pytest

import git_cicd
from tests.conftest import (github_facts, register_facts, register_host,
                            scratch_git)

HOST = "host.example"
REQ_PATH = ".vendored/pkg/tool-a/git-host.requires.json"
GLOB = ".vendored/pkg/*/git-host.requires.json"


NOTHING = "nothing to check: no requirement files named, no policy\n"


def requires(tool, *statements):
    return {"format": 1, "tool": tool, "requires": list(statements)}


def st(fact, why="because", **keys):
    return {"fact": fact, **keys, "why": why}


class FakeHost:
    """A fake adapter: a table (fact, scope) -> value or Unknown, and a log
    of what was asked."""

    def __init__(self, table):
        self.table = table
        self.asked = []

    def adapter(self):
        def read_fact(url, fact, scope, token, matches):
            self.asked.append((url.rsplit("/", 1)[1], fact, scope))
            value = self.table.get((fact, scope),
                                   git_cicd.Unknown("not in the table"))
            if isinstance(value, Exception):
                raise value
            if isinstance(value, git_cicd.Unknown):
                return None, value.reason
            return value, None
        return {"read_fact": read_fact}


@pytest.fixture
def host(monkeypatch):
    """Register a fake adapter for HOST; returns a setter for its table."""
    fake = FakeHost({})
    register_facts(monkeypatch, HOST, fake.adapter())
    return fake


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """A private workspace repository (cwd: its root, a git checkout) where
    the test writes git-cicd.workspace.json, read there by default."""
    ws = tmp_path / "workspace"
    ws.mkdir()
    scratch_git(ws, "init", "--quiet")
    monkeypatch.chdir(ws)

    def write(repositories, statements=(), globs=(GLOB,)):
        (ws / "git-cicd.workspace.json").write_text(json.dumps({
            "format": 1,
            "repositories": {n: {"url": u} for n, u in repositories.items()},
            "requirements": list(globs), "policy": list(statements)}))
        return ws / "git-cicd.workspace.json"
    return write


@pytest.fixture
def repo(make_source, git_urls):
    """A covered repository on HOST holding the given requirement files."""
    def make(name, files):
        src = make_source(name)
        for path, doc in files.items():
            src.write(path, doc)
        src.write("README", "x").commit()
        return git_urls(f"https://{HOST}/owner/{name}", src)
    return make


def run(capsys, *args):
    code = git_cicd.main(["workspace", "check", *args])
    out, err = capsys.readouterr()
    return code, out, err


def run_json(capsys, *args):
    code, out, err = run(capsys, "--json", *args)
    data = json.loads(out)
    assert data["exit"] == code
    assert data["format"] == 1
    return code, data


def results(data, name=None):
    reps = data["repositories"]
    rep = reps[0] if name is None else next(r for r in reps
                                            if r["name"] == name)
    return rep["results"]


# ── Outcomes ────────────────────────────────────────────────────────────────

class TestOutcomes:
    def test_met(self, capsys, workspace, repo, host):
        url = repo("repo-a", {REQ_PATH: requires(
            "tool-a", st("tag.protected", pattern="v*", move=False,
                         why="tags never move"))})
        workspace({"repo-a": url})
        host.table[("tag.protected", "v*")] = {
            "create": True, "move": False, "delete": False}
        code, data = run_json(capsys)
        assert code == 0
        assert results(data) == [{
            "fact": "tag.protected", "scope": "v*", "outcome": "met",
            "expected": {"move": False},
            "found": {"create": True, "move": False, "delete": False},
            "sources": [{"source": f"tool-a ({REQ_PATH})",
                         "why": "tags never move"}],
            "reason": None}]
        code, out, _ = run(capsys)
        assert code == 0
        assert f"repo-a (https://{HOST}/owner/repo-a)" in out
        assert '  met       tag.protected v*: {"move": false}' in out

    def test_differs_names_expected_found_source_and_why(
            self, capsys, workspace, repo, host):
        url = repo("repo-a", {REQ_PATH: requires(
            "tool-a", st("branch.up_to_date_before_merge", pattern="main",
                         **{"is": True}, why="no two bumps to one version"))})
        workspace({"repo-a": url})
        host.table[("branch.up_to_date_before_merge", "main")] = False
        code, data = run_json(capsys)
        assert code == 1
        [r] = results(data)
        assert (r["outcome"], r["expected"], r["found"]) == \
            ("differs", True, False)
        assert r["sources"] == [{"source": f"tool-a ({REQ_PATH})",
                                 "why": "no two bumps to one version"}]
        code, out, _ = run(capsys)
        assert code == 1
        assert ("  differs   branch.up_to_date_before_merge main\n"
                "      expected: true\n"
                "      found:    false\n"
                f"      source:   tool-a ({REQ_PATH})\n"
                "      why:      no two bumps to one version\n") in out

    def test_unknown_names_the_reason(self, capsys, workspace, repo, host):
        url = repo("repo-a", {})
        workspace({"repo-a": url}, [st("ci.schedules_enabled", **{"is": True},
                                       why="cron runs")])
        host.table[("ci.schedules_enabled", None)] = git_cicd.Unknown(
            "the token may not read workflow settings")
        code, data = run_json(capsys)
        assert code == 3
        [r] = results(data)
        assert r["outcome"] == "unknown"
        assert r["reason"] == "the token may not read workflow settings"
        assert r["sources"] == [{"source": "git-cicd.workspace.json",
                                 "why": "cron runs"}]
        code, out, _ = run(capsys)
        assert ("  unknown   ci.schedules_enabled: the token may not read "
                "workflow settings\n      source:   git-cicd.workspace.json\n") in out

    def test_conflict_names_both_sources_and_whys_and_is_not_compared(
            self, capsys, workspace, repo, host):
        url = repo("repo-a", {REQ_PATH: requires(
            "tool-a", st("merge.methods", **{"is": ["merge"]},
                         why="the tool reads merge commits"))})
        workspace({"repo-a": url}, [st("merge.methods", **{"is": ["squash"]},
                                       why="one commit per request")])
        host.table[("merge.methods", None)] = ["squash"]
        code, data = run_json(capsys)
        assert code == 1
        [r] = results(data)
        assert r["outcome"] == "conflict"
        assert r["expected"] == [["merge"], ["squash"]]
        assert r["sources"] == [
            {"source": f"tool-a ({REQ_PATH})",
             "why": "the tool reads merge commits", "expected": ["merge"]},
            {"source": "git-cicd.workspace.json", "why": "one commit per request",
             "expected": ["squash"]}]
        assert r["found"] is None
        assert host.asked == []
        code, out, _ = run(capsys)
        assert ("  conflict  merge.methods: these statements cannot all hold\n"
                '      expected: ["merge"]\n'
                f"      source:   tool-a ({REQ_PATH})\n"
                "      why:      the tool reads merge commits\n"
                '      expected: ["squash"]\n'
                "      source:   git-cicd.workspace.json\n"
                "      why:      one commit per request\n") in out

    def test_identical_statements_compared_once_listing_every_source(
            self, capsys, workspace, repo, host):
        url = repo("repo-a", {
            REQ_PATH: requires("tool-a", st("branch.force_push",
                                            pattern="main", **{"is": False},
                                            why="history stays")),
            ".vendored/pkg/tool-b/git-host.requires.json": requires(
                "tool-b", st("branch.force_push", pattern="main",
                             **{"is": False}, why="tags stay reachable"))})
        workspace({"repo-a": url})
        host.table[("branch.force_push", "main")] = False
        code, data = run_json(capsys)
        assert code == 0
        [r] = results(data)
        assert [s["why"] for s in r["sources"]] == ["history stays",
                                                    "tags stay reachable"]
        assert host.asked == [("repo-a", "branch.force_push", "main")]

    def test_one_read_per_fact_and_scope(self, capsys, workspace, repo, host):
        url = repo("repo-a", {})
        workspace({"repo-a": url}, [
            st("tag.protected", pattern="v*", move=False),
            st("tag.protected", pattern="v*", delete=False),
            st("tag.protected", pattern="release-*", delete=False)])
        host.table[("tag.protected", "v*")] = {"create": True, "move": False,
                                               "delete": True}
        code, data = run_json(capsys)
        assert code == 1
        assert [r["outcome"] for r in results(data)] == ["met", "differs",
                                                         "unknown"]
        assert host.asked == [("repo-a", "tag.protected", "v*"),
                              ("repo-a", "tag.protected", "release-*")]

    def test_secret_scope_is_the_name_and_only_presence_is_reported(
            self, capsys, workspace, repo, host):
        url = repo("repo-a", {})
        workspace({"repo-a": url}, [
            st("secret.present", name="CICD_WRITE_TOKEN", **{"is": True}),
            st("secret.present", name="OTHER", **{"is": True})])
        host.table[("secret.present", "CICD_WRITE_TOKEN")] = True
        host.table[("secret.present", "OTHER")] = False
        code, data = run_json(capsys)
        assert code == 1
        assert [(r["scope"], r["outcome"], r["found"])
                for r in results(data)] == [
            ("CICD_WRITE_TOKEN", "met", True), ("OTHER", "differs", False)]
        code, out, _ = run(capsys)
        assert '  met       secret.present "CICD_WRITE_TOKEN": true' in out

    def test_an_adapter_failure_is_unknown_not_a_crash(
            self, capsys, workspace, repo, host):
        url = repo("repo-a", {})
        workspace({"repo-a": url}, [st("ci.schedules_enabled",
                                       **{"is": True})])
        host.table[("ci.schedules_enabled", None)] = RuntimeError("boom")
        code, data = run_json(capsys)
        assert code == 3
        assert results(data)[0]["reason"] == "the host adapter failed: boom"

    def test_an_adapter_without_the_fact_is_unknown(
            self, capsys, workspace, repo, monkeypatch):
        register_facts(monkeypatch, HOST, github_facts.ADAPTER)
        monkeypatch.setattr(github_facts, "GITHUB_FACTS", {})
        url = repo("repo-a", {})
        workspace({"repo-a": url}, [st("ci.schedules_enabled",
                                       **{"is": True})])
        code, data = run_json(capsys)
        assert code == 3
        assert results(data)[0]["reason"] == \
            "the host adapter cannot read ci.schedules_enabled"


# ── A license, from the host's answer to the report ─────────────────────────

class TestLicense:
    """A policy of MIT, through the reader of github.com with a stand-in
    transport: what the host answers, and the report's lines."""

    @pytest.fixture
    def check(self, capsys, workspace, make_source, git_urls, monkeypatch):
        def run_check(answer):
            src = make_source("repo-a")
            src.write("README", "x").commit()
            url = git_urls("https://github.com/owner/repo-a", src)
            workspace({"repo-a": url, "repo-b": url}, [
                st("repository.license", **{"is": "MIT"},
                   repositories=["repo-a"], why="public code is MIT")])
            monkeypatch.setattr(github_facts, "_GITHUB_CLIENTS", {})
            monkeypatch.setattr(
                github_facts, "github_transport",
                lambda path, token: (200, json.dumps(answer).encode()))
            code, out, _ = run(capsys)
            assert out.count("repository.license") == 1  # repo-a's only
            return code, out
        return run_check

    def test_met(self, check):
        code, out = check({"license": {"key": "mit", "spdx_id": "MIT"}})
        assert code == 0
        assert '  met       repository.license: "MIT"\n' in out

    @pytest.mark.parametrize("answer,found", [
        (None, "none"),
        ({"key": "other", "spdx_id": "NOASSERTION"}, "other"),
        ({"key": "apache-2.0", "spdx_id": "Apache-2.0"}, "Apache-2.0"),
    ])
    def test_not_met(self, check, answer, found):
        code, out = check({"license": answer})
        assert code == 1
        assert ("  differs   repository.license\n"
                '      expected: "MIT"\n'
                f'      found:    "{found}"\n'
                "      source:   git-cicd.workspace.json\n"
                "      why:      public code is MIT\n") in out

    def test_unknown_when_it_cannot_be_read(self, check):
        code, out = check({})
        assert code == 3
        assert ("  unknown   repository.license: the repository's license is "
                "not in the host's answer\n") in out


# ── A site, from the host's answers to the report ───────────────────────────

class TestSite:
    """A site from the branch docs, and none from a private repository,
    through the reader of github.com with a stand-in transport."""

    BUILT = {"status": "built", "build_type": "legacy",
             "source": {"branch": "docs", "path": "/"}, "public": True}
    NOT_FOUND = (404, {"message": "Not Found"})

    @pytest.fixture
    def check(self, capsys, workspace, make_source, git_urls, monkeypatch):
        def run_check(fact, expected, site, has_pages):
            src = make_source("repo-a")
            src.write("README", "x").commit()
            url = git_urls("https://github.com/owner/repo-a", src)
            workspace({"repo-a": url},
                      [st(fact, **{"is": expected}, why="as decided")])
            answers = {"/pages": site,
                       "/repo-a": (200, {"has_pages": has_pages})}

            def transport(url, token):
                status, body = answers[url[url.rindex("/"):]]
                return status, json.dumps(body).encode()

            monkeypatch.setattr(github_facts, "_GITHUB_CLIENTS", {})
            monkeypatch.setattr(github_facts, "github_transport", transport)
            code, out, _ = run(capsys)
            return code, out
        return run_check

    @pytest.mark.parametrize("fact,expected,site,has_pages", [
        ("site.served", True, (200, BUILT), True),
        ("site.served", False, NOT_FOUND, False),
        ("site.source_branch", "docs", (200, BUILT), True),
        ("site.source_branch", "none", NOT_FOUND, False),
        ("site.source_branch", "other",
         (200, {**BUILT, "build_type": "workflow"}), True),
    ])
    def test_met(self, check, fact, expected, site, has_pages):
        code, out = check(fact, expected, site, has_pages)
        assert code == 0
        assert f"  met       {fact}: {json.dumps(expected)}\n" in out

    @pytest.mark.parametrize("fact,expected,site,has_pages,found", [
        ("site.served", False, (200, BUILT), True, True),
        ("site.served", True, NOT_FOUND, False, False),
        ("site.source_branch", "main", (200, BUILT), True, "docs"),
        ("site.source_branch", "docs", NOT_FOUND, False, "none"),
        ("site.source_branch", "docs",
         (200, {**BUILT, "build_type": "workflow"}), True, "other"),
    ])
    def test_not_met(self, check, fact, expected, site, has_pages, found):
        code, out = check(fact, expected, site, has_pages)
        assert code == 1
        assert (f"  differs   {fact}\n"
                f"      expected: {json.dumps(expected)}\n"
                f"      found:    {json.dumps(found)}\n"
                "      source:   git-cicd.workspace.json\n"
                "      why:      as decided\n") in out

    @pytest.mark.parametrize("fact,expected", [
        ("site.served", False), ("site.source_branch", "none")])
    @pytest.mark.parametrize("site,has_pages,reason", [
        (NOT_FOUND, True, "(HTTP 404): it needs Pages: read; the "
         "repository's own answer says there is a site"),
        ((403, {"message": "Resource not accessible by personal access "
                           "token"}), False,
         "(HTTP 403): it needs Pages: read"),
    ])
    def test_a_refusal_is_never_not_served(self, check, fact, expected, site,
                                           has_pages, reason):
        code, out = check(fact, expected, site, has_pages)
        assert code == 3
        assert (f"  unknown   {fact}: the token may not read the site served "
                f"from the repository {reason}\n") in out


# ── Comparison rules ────────────────────────────────────────────────────────

def S(fact, expected, scope=None, exactly=False, source="src"):
    return git_cicd.Statement(fact=fact, scope=scope, expected=expected,
                              why="w", source=source, exactly=exactly)


class TestMet:
    @pytest.mark.parametrize("fact,expected,found,outcome", [
        ("ci.schedules_enabled", True, True, True),
        ("ci.schedules_enabled", True, False, False),
        ("ci.schedules_enabled", False, 0, False),
        ("repository.visibility", "private", "private", True),
        ("repository.visibility", "private", "public", False),
        ("repository.license", "MIT", "MIT", True),
        ("repository.license", "MIT", "none", False),
        ("site.source_branch", "docs", "docs", True),
        ("site.source_branch", "docs", "none", False),
        ("branch.required_approvals", 0, 0, True),
        ("branch.required_approvals", 0, 1, False),
        ("branch.required_approvals", 1, True, False),
        ("merge.methods", ["merge", "squash"], ["squash", "merge"], True),
        ("merge.methods", ["squash"], ["squash", "merge"], False),
        ("merge.methods", ["squash"], "squash", False),
        ("branch.bypass", [], [], True),
        ("branch.bypass", ["role:admin"], {"role:admin"}, True),
        ("branch.bypass", [], ["role:admin"], False),
        ("tag.protected", {"move": False}, {"create": True, "move": False,
                                            "delete": True}, True),
        ("tag.protected", {"move": False}, {"move": True}, False),
        ("tag.protected", {"move": False}, None, False),
    ])
    def test_met(self, fact, expected, found, outcome):
        assert git_cicd.met(S(fact, expected), found) is outcome

    def test_statuses_found_contains_every_listed(self):
        s = S("branch.required_statuses", ["Test"])
        assert git_cicd.met(s, ["Test", "Lint"])
        assert not git_cicd.met(s, ["Lint"])
        assert not git_cicd.met(s, "Test")

    def test_statuses_exactly_contains_no_others(self):
        s = S("branch.required_statuses", ["Test"], exactly=True)
        assert git_cicd.met(s, ["Test"])
        assert not git_cicd.met(s, ["Test", "Lint"])


class TestConflicts:
    @pytest.mark.parametrize("statements,conflict", [
        ([S("ci.schedules_enabled", True), S("ci.schedules_enabled", False)],
         True),
        ([S("repository.license", "MIT"),
          S("repository.license", "Apache-2.0")], True),
        ([S("site.source_branch", "docs"),
          S("site.source_branch", "main")], True),
        ([S("branch.required_approvals", 0), S("branch.required_approvals", 1)],
         True),
        ([S("tag.protected", {"move": False}),
          S("tag.protected", {"delete": False})], False),
        ([S("tag.protected", {"move": False}),
          S("tag.protected", {"move": True, "delete": False})], True),
        ([S("branch.required_statuses", ["A"]),
          S("branch.required_statuses", ["B"])], False),
        ([S("branch.required_statuses", ["A", "B"], exactly=True),
          S("branch.required_statuses", ["B"])], False),
        ([S("branch.required_statuses", ["A"], exactly=True),
          S("branch.required_statuses", ["B"])], True),
        ([S("access.write", ["user:a"], exactly=True),
          S("access.write", ["user:b"])], True),
        ([S("access.write", ["user:a"]), S("access.write", ["user:b"])],
         False),
        ([S("branch.required_statuses", ["A"], exactly=True),
          S("branch.required_statuses", ["A", "B"], exactly=True)], True),
    ])
    def test_conflicts(self, statements, conflict):
        assert git_cicd.conflicts(statements) is conflict

    def test_non_conflicting_statements_are_each_compared(self):
        adapter = {"read_fact": lambda *asked: (["A", "B"], None)}
        repo = git_cicd.Repository("r", "u")
        out = git_cicd.compare(repo, [
            S("branch.required_statuses", ["A"], scope="main"),
            S("branch.required_statuses", ["A", "C"], scope="main",
              exactly=False)], adapter)
        assert [r.outcome for r in out] == ["met", "differs"]
        assert out[0].to_json()["expected"] == {"is": ["A"],
                                                "exactly": False}

    def test_different_patterns_are_different_scopes(self):
        adapter = {"read_fact": lambda url, fact, scope, *_: (
            scope == "main", None)}
        repo = git_cicd.Repository("r", "u")
        out = git_cicd.compare(repo, [
            S("branch.force_push", True, scope="main"),
            S("branch.force_push", False, scope="ma*")], adapter)
        assert [r.outcome for r in out] == ["met", "met"]

    def test_a_set_found_is_reported_sorted(self):
        adapter = {"read_fact": lambda *asked: ({"squash", "merge"}, None)}
        out = git_cicd.compare(git_cicd.Repository("r", "u"),
                               [S("merge.methods", ["merge"])], adapter)
        assert out[0].found == ["merge", "squash"]


# ── Gathering ───────────────────────────────────────────────────────────────

class TestGathering:
    @pytest.mark.parametrize("glob,path,read", [
        (GLOB, REQ_PATH, True),
        (GLOB, ".vendored/pkg/a/b/git-host.requires.json", False),
        (GLOB, "git-host.requires.json", False),
        ("tools/?/x.json", "tools/a/x.json", True),
        # other than up to 0.32
        ("tools/**/x.json", "tools/a/b/x.json", True),
        ("tools/**/x.json", "tools/x.json", True),
        ("**", "tools/a/x.json", True),
        ("tools/[ab]/x.json", "tools/a/x.json", False),
        ("tools/[ab]/x.json", "tools/[ab]/x.json", True),
        ("/tools/x.json", "tools/x.json", False),
        ("tools/x.json/", "tools/x.json", False)])
    def test_the_files_a_requirement_glob_reads(self, monkeypatch, glob, path,
                                                read):
        class Fetched:
            def __init__(self, url):
                pass

            def paths(self):
                return [path]

            def read(self, path):
                return json.dumps({"format": 1, "requirements": []})

            def close(self):
                pass
        monkeypatch.setattr(git_cicd, "Fetched", Fetched)
        found, errors = git_cicd.gather(git_cicd.Repository("r", "u"), [glob])
        assert len(found) + len(errors) == read

    def test_gathers_matching_files_only_from_the_default_branch(
            self, capsys, workspace, repo, host, make_source):
        root_file = requires("tool-root", st("ci.schedules_enabled",
                                             **{"is": True}))
        url = repo("repo-a", {
            REQ_PATH: requires("tool-a", st("branch.deletion",
                                            pattern="main", **{"is": False})),
            "git-host.requires.json": root_file,
            ".vendored/pkg/x/y/git-host.requires.json": root_file,
            "other/git-host.requires.json": root_file})
        workspace({"repo-a": url})
        host.table[("branch.deletion", "main")] = False
        code, data = run_json(capsys)
        assert code == 0
        assert [r["fact"] for r in results(data)] == ["branch.deletion"]

    def test_a_root_file_is_gathered_when_a_path_names_it(
            self, capsys, workspace, repo, host):
        url = repo("repo-a", {"git-host.requires.json": requires(
            "tool-root", st("ci.schedules_enabled", **{"is": True}))})
        workspace({"repo-a": url}, globs=["git-host.requires.json"])
        host.table[("ci.schedules_enabled", None)] = True
        code, data = run_json(capsys)
        assert code == 0
        assert results(data)[0]["sources"][0]["source"] == \
            "tool-root (git-host.requires.json)"

    def test_reads_the_default_branch_head_not_older_commits(
            self, capsys, workspace, make_source, git_urls, host):
        src = make_source("repo-a")
        src.write(REQ_PATH, requires("tool-a", st("branch.deletion",
                                                  pattern="main",
                                                  **{"is": True})))
        src.commit("old")
        src.write(REQ_PATH, requires("tool-a", st("branch.deletion",
                                                  pattern="main",
                                                  **{"is": False})))
        src.commit("new")
        workspace({"repo-a": git_urls(f"https://{HOST}/o/repo-a", src)})
        host.table[("branch.deletion", "main")] = False
        code, data = run_json(capsys)
        assert code == 0

    def test_no_matching_file_is_noted(self, capsys, workspace, repo, host):
        url = repo("repo-a", {})
        workspace({"repo-a": url})
        code, data = run_json(capsys)
        assert code == 0
        assert data["repositories"][0]["notes"] == [
            f"no requirement file matched {GLOB}"]
        code, out, _ = run(capsys)
        assert f"  note      no requirement file matched {GLOB}" in out
        assert "  (nothing is stated about this repository)" in out

    def test_no_requirement_paths_is_noted(self, capsys, workspace, repo,
                                           host):
        workspace({"repo-a": repo("repo-a", {})}, globs=[])
        run_json(capsys)
        code, data = run_json(capsys)
        assert data["repositories"][0]["notes"] == [
            "no requirement file matched (no paths)"]

    def test_an_invalid_requirements_file_is_an_error_for_its_repository(
            self, capsys, workspace, repo, host):
        url = repo("repo-a", {
            REQ_PATH: requires("tool-a", st("branch.deletion",
                                            **{"is": False})),
            ".vendored/pkg/tool-b/git-host.requires.json": requires(
                "tool-b", st("ci.schedules_enabled", **{"is": True}))})
        bad = repo("repo-b", {REQ_PATH: "{not json"})
        workspace({"repo-a": url, "repo-b": bad})
        host.table[("ci.schedules_enabled", None)] = True
        code, data = run_json(capsys)
        assert code == 2
        rep = data["repositories"][0]
        assert rep["errors"] == [
            f"tool-a ({REQ_PATH}): requires[0] (branch.deletion): "
            '"pattern" is missing: branch.deletion is about the branches '
            "matching a pattern"]
        # The other file is still compared.
        assert [r["outcome"] for r in rep["results"]] == ["met"]
        assert data["repositories"][1]["errors"][0].startswith(
            f"{REQ_PATH}: not valid JSON")
        code, out, _ = run(capsys)
        assert code == 2
        assert f"  error     tool-a ({REQ_PATH}): requires[0]" in out

    def test_the_temporary_directories_are_removed(
            self, capsys, workspace, repo, host, tmp_path, monkeypatch):
        tmp = tmp_path / "tmp"
        tmp.mkdir()
        monkeypatch.setattr(git_cicd.tempfile, "tempdir", str(tmp))
        workspace({"repo-a": repo("repo-a", {}), "gone": "/nonexistent/x"})
        run(capsys)
        assert list(tmp.iterdir()) == []

    def test_writes_nothing_to_the_repository(self, capsys, workspace,
                                              make_source, git_urls, host):
        src = make_source("repo-a")
        src.write(REQ_PATH, requires("tool-a", st("ci.schedules_enabled",
                                                  **{"is": True}))).commit()
        before = subprocess.run(["git", "-C", str(src.path), "for-each-ref"],
                                capture_output=True, text=True).stdout
        status = subprocess.run(["git", "-C", str(src.path), "status",
                                 "--porcelain"],
                                capture_output=True, text=True).stdout
        workspace({"repo-a": git_urls(f"https://{HOST}/o/a", src)})
        run(capsys)
        assert subprocess.run(["git", "-C", str(src.path), "for-each-ref"],
                              capture_output=True, text=True).stdout == before
        assert subprocess.run(["git", "-C", str(src.path), "status",
                               "--porcelain"],
                              capture_output=True, text=True).stdout == status

    def test_runs_outside_any_enclosing_repository(
            self, capsys, workspace, repo, host, monkeypatch, tmp_path):
        enclosing = tmp_path / "workspace"
        url = repo("repo-a", {REQ_PATH: requires(
            "tool-a", st("ci.schedules_enabled", **{"is": True}))})
        workspace({"repo-a": url})
        subprocess.run(["git", "init", "--quiet", str(enclosing)], check=True)
        monkeypatch.setenv("GIT_DIR", str(enclosing / ".git"))
        host.table[("ci.schedules_enabled", None)] = True
        code, _, _ = run(capsys)
        assert code == 0
        assert subprocess.run(["git", "--git-dir", str(enclosing / ".git"),
                               "for-each-ref"], capture_output=True,
                              text=True).stdout == ""

    def test_a_git_failure_reading_a_file_is_a_fetch_error(
            self, tmp_path, make_source, monkeypatch):
        src = make_source("repo-a").write("a", "x").commit()
        fetched = git_cicd.Fetched(src.url)
        try:
            with pytest.raises(git_cicd.FetchError) as caught:
                fetched.read("missing")
            assert "missing" in str(caught.value)
        finally:
            fetched.close()

    def test_a_silent_git_failure_names_its_exit_status(self, make_source,
                                                        monkeypatch):
        src = make_source("repo-a").write("a", "x").commit()
        fetched = git_cicd.Fetched(src.url)
        real = subprocess.run
        monkeypatch.setattr(git_cicd.subprocess, "run", lambda *a, **k:
                            subprocess.CompletedProcess(a, 5, b"", b""))
        try:
            with pytest.raises(git_cicd.FetchError) as caught:
                fetched.paths()
            assert str(caught.value) == "git exited 5"
        finally:
            monkeypatch.setattr(git_cicd.subprocess, "run", real)
            fetched.close()


# ── Repositories that cannot be fetched, and the token ────────────────────

class TestUnreachable:
    def test_unknown_for_its_facts_and_exit_3(self, capsys, workspace, host):
        workspace({"gone": "/nonexistent/repo"},
                  [st("ci.schedules_enabled", **{"is": True}),
                   st("merge.methods", **{"is": ["squash"]})])
        code, data = run_json(capsys)
        assert code == 3
        rep = data["repositories"][0]
        assert [r["outcome"] for r in rep["results"]] == ["unknown",
                                                          "unknown"]
        reason = rep["results"][0]["reason"]
        assert reason.startswith("the repository could not be fetched: ")
        assert "/nonexistent/repo" in reason
        assert "Please make sure" not in reason
        assert rep["notes"][0].startswith(
            "its requirement files could not be gathered: ")
        assert host.asked == []

    def test_unreachable_with_a_difference_elsewhere_exits_1(
            self, capsys, workspace, repo, host):
        url = repo("repo-a", {})
        workspace({"gone": "/nonexistent/repo", "repo-a": url},
                  [st("ci.schedules_enabled", **{"is": True})])
        host.table[("ci.schedules_enabled", None)] = False
        code, data = run_json(capsys)
        assert code == 1

    def test_the_token_appears_in_no_output(self, capsys, workspace,
                                            monkeypatch, tmp_path):
        token = "tok_SECRET_0123456789abcdef"
        monkeypatch.setenv("CICD_READ_TOKEN", token)
        # A fetch that fails on purpose, with git's message carrying the
        # token (it is in the URL): only scrubbing keeps it out.
        workspace({"gone": f"/nonexistent/{token}/repo"},
                  [st("ci.schedules_enabled", **{"is": True})])
        code, out, err = run(capsys)
        assert code == 3
        assert token not in out + err
        assert "/nonexistent/***/repo" in out
        code, out, err = run(capsys, "--json")
        assert token not in out + err
        # (git-host 0.1.2 named an unknown --repository here; git-cicd has
        # no --repository, so a --file naming the token stands for it.)
        code, out, err = run(capsys, "--file", f"/nonexistent/{token}.json")
        assert code == 2
        assert token not in out + err

    def test_the_askpass_helper_answers_without_holding_the_token(
            self, tmp_path, make_source, monkeypatch):
        token = "tok_SECRET_askpass"
        monkeypatch.setenv("CICD_READ_TOKEN", token)
        src = make_source("repo-a").write("a", "x").commit()
        fetched = git_cicd.Fetched(src.url)
        try:
            askpass = fetched.env["GIT_ASKPASS"]
            assert fetched.env["GIT_TERMINAL_PROMPT"] == "0"
            assert token not in open(askpass).read()
            assert os.stat(askpass).st_mode & stat.S_IXUSR

            def ask(prompt):
                return subprocess.run([askpass, prompt], env=fetched.env,
                                      capture_output=True, text=True).stdout
            assert ask("Username for 'https://h': ") == "git-cicd\n"
            assert ask("Password for 'https://git-cicd@h': ") == token + "\n"
        finally:
            fetched.close()
        assert not os.path.exists(askpass)

    def test_no_askpass_without_a_token(self, make_source):
        src = make_source("repo-a").write("a", "x").commit()
        fetched = git_cicd.Fetched(src.url)
        try:
            assert "GIT_ASKPASS" not in fetched.env
        finally:
            fetched.close()

    def test_scrub(self, monkeypatch):
        monkeypatch.delenv("CICD_READ_TOKEN", raising=False)
        assert git_cicd.hide("a tok b") == "a tok b"
        monkeypatch.setenv("CICD_READ_TOKEN", "tok")
        assert git_cicd.hide("a tok b") == "a *** b"


# ── Hosts and adapters ──────────────────────────────────────────────────────

class TestHosts:
    @pytest.mark.parametrize("url,host", [
        ("https://Host.Example/o/r.git", "host.example"),
        ("https://user:pw@host.example:8443/o/r", "host.example"),
        ("ssh://git@host.example:22/o/r.git", "host.example"),
        ("git://host.example/o/r", "host.example"),
        ("git@host.example:o/r.git", "host.example"),
        ("host.example:o/r.git", "host.example"),
        ("/srv/git/r", None),
        ("./r", None),
        ("r", None),
        ("file:///srv/git/r", None),
        ("file://localhost/srv/git/r", None),
    ])
    def test_whose_host_an_address_names(self, url, host):
        reason = git_cicd.facts_file(url).reason
        assert (f"no host adapter for {host}: " in reason) if host else (
            "names no host" in reason)

    def test_an_existing_local_path_with_a_colon_has_no_host(self, tmp_path,
                                                             monkeypatch):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "a:b").mkdir()
        assert git_cicd.facts_file("a:b").reason.startswith(
            "a:b names no host")

    def test_no_adapter_for_an_unregistered_host(self, capsys, workspace,
                                                 repo, monkeypatch):
        register_host(monkeypatch, "other.example", {})
        url = repo("repo-a", {})
        workspace({"repo-a": url}, [st("ci.schedules_enabled",
                                       **{"is": True})])
        code, data = run_json(capsys)
        assert code == 3
        assert results(data)[0]["reason"] == \
            git_cicd.ADAPTERS["host"].missing(HOST)

    def test_no_adapter_for_a_url_without_a_host(self, capsys, workspace,
                                                 make_source):
        src = make_source("repo-a").write("a", "x").commit()
        workspace({"repo-a": src.url}, [st("ci.schedules_enabled",
                                           **{"is": True})])
        code, data = run_json(capsys)
        assert code == 3
        assert results(data)[0]["reason"] == \
            f"{src.url} names no host, so no host adapter can read its facts"


# ── The policy's statements, files and exit codes ──────────────────────────

class TestPolicy:
    def test_a_limited_statement_applies_only_to_its_repositories(
            self, capsys, workspace, repo, host):
        a, b = repo("repo-a", {}), repo("repo-b", {})
        workspace({"repo-a": a, "repo-b": b}, [
            st("branch.required_approvals", pattern="main", **{"is": 0},
               repositories=["repo-b"]),
            st("ci.schedules_enabled", **{"is": True})])
        host.table[("branch.required_approvals", "main")] = 0
        host.table[("ci.schedules_enabled", None)] = True
        code, data = run_json(capsys)
        assert code == 0
        assert [r["fact"] for r in results(data, "repo-a")] == [
            "ci.schedules_enabled"]
        assert [r["fact"] for r in results(data, "repo-b")] == [
            "branch.required_approvals", "ci.schedules_enabled"]

    def test_file_names_the_policy(self, capsys, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "other.json").write_text(json.dumps({
            "format": 1, "repositories": {}, "requirements": [],
            "policy": []}))
        code, out, _ = run(capsys, "--file", "other.json")
        assert (code, out) == (0, NOTHING)

    def test_a_missing_policy_file_exits_2(self, capsys, tmp_path,
                                           monkeypatch):
        scratch_git(tmp_path, "init", "--quiet")   # a checkout's root
        monkeypatch.chdir(tmp_path)
        code, out, err = run(capsys)
        assert code == 2
        assert err == ("git-cicd: git-cicd.workspace.json: cannot be read: "
                       "No such file or directory\n")

    def test_an_invalid_policy_exits_2_with_json_too(self, capsys,
                                                     workspace):
        path = workspace({"repo-a": "/x"}, [st("branch.deletion",
                                               **{"is": True})])
        code, data = run_json(capsys)
        assert code == 2
        assert data["repositories"] == []
        assert data["error"].startswith(
            f"{path.name}: policy[0] (branch.deletion): \"pattern\" is "
            "missing")

    def test_a_bad_option_exits_2(self, capsys):
        with pytest.raises(SystemExit) as caught:
            git_cicd.main(["workspace", "check", "--frobnicate"])
        assert caught.value.code == 2

    def test_check_help(self, capsys):
        with pytest.raises(SystemExit) as caught:
            git_cicd.main(["workspace", "check", "--help"])
        assert caught.value.code == 0
        out = capsys.readouterr().out
        for word in ("--file", "--json", "CICD_READ_TOKEN", "FILES",
                     "git-cicd.workspace.json", "git-host.requires.json",
                     "EXIT STATUS"):
            assert word in out


class TestAbsentKeys:
    """"requirements" and "policy" are optional; absent is the empty list."""

    POLICY = [st("ci.schedules_enabled", **{"is": True})]

    def outputs(self, capsys, path, absent):
        """(code, text, json) of the check, the same with the `absent` keys
        left out of the file and with them empty."""
        doc = json.loads(path.read_text())
        seen = []
        for change in ({k: v for k, v in doc.items() if k not in absent},
                       {**doc, **{k: [] for k in absent}}):
            path.write_text(json.dumps(change))
            code, out, err = run(capsys)
            assert err == ""
            json_code, data = run_json(capsys)
            assert json_code == code
            seen.append((code, out, data))
        assert seen[0] == seen[1]
        return seen[0]

    def test_neither_is_one_line_and_fetches_nothing(self, capsys, workspace,
                                                     monkeypatch):
        monkeypatch.setattr(git_cicd, "Fetched", None)   # a fetch would fail
        path = workspace({"repo-a": "/nonexistent/repo-a"})
        code, out, data = self.outputs(capsys, path,
                                       ("requirements", "policy"))
        assert (code, out) == (0, NOTHING)
        assert data == {
            "format": 1, "repositories": [
                {"name": "repo-a", "url": "/nonexistent/repo-a",
                 "results": [],
                 "notes": ["no requirement file matched (no paths)"],
                 "errors": []}],
            "notes": [NOTHING.strip()], "exit": 0}

    def test_only_policy(self, capsys, workspace, repo, host):
        url = repo("repo-a", {REQ_PATH: requires(
            "tool-a", st("merge.methods", **{"is": ["merge"]}))})
        path = workspace({"repo-a": url}, self.POLICY)
        host.table[("ci.schedules_enabled", None)] = False
        code, out, data = self.outputs(capsys, path, ("requirements",))
        note = ('"requirements" is absent or empty: no requirement files '
                "named, only the policy is checked")
        assert code == 1
        assert out.startswith(f"{note}\nrepo-a ({url})\n")
        assert data["notes"] == [note]
        assert [(r["fact"], r["outcome"]) for r in results(data)] == [
            ("ci.schedules_enabled", "differs")]

    def test_only_requirements(self, capsys, workspace, repo, host):
        url = repo("repo-a", {REQ_PATH: requires(
            "tool-a", st("merge.methods", **{"is": ["merge"]}))})
        path = workspace({"repo-a": url})
        host.table[("merge.methods", None)] = ["merge"]
        code, out, data = self.outputs(capsys, path, ("policy",))
        note = ('"policy" is absent or empty: no policy, only the '
                "requirement files are checked")
        assert code == 0
        assert out == (f"{note}\nrepo-a ({url})\n"
                       '  met       merge.methods: ["merge"]\n')
        assert data["notes"] == [note]

    def test_both_present_has_no_notes(self, capsys, workspace, repo, host):
        workspace({"repo-a": repo("repo-a", {})}, self.POLICY)
        host.table[("ci.schedules_enabled", None)] = True
        code, data = run_json(capsys)
        assert (code, "notes" in data) == (0, False)

    @pytest.mark.parametrize("key,problem", [
        ("requirements", '"requirements" must be a list of path globs '
                         "(non-empty strings)"),
        ("policy", '"policy" must be a list of statements, not null')])
    def test_a_present_invalid_value_is_refused(self, key, problem, capsys,
                                                workspace):
        path = workspace({"repo-a": "/x"})
        path.write_text(json.dumps({**json.loads(path.read_text()),
                                    key: None}))
        code, out, err = run(capsys)
        assert (code, out) == (2, "")
        assert err == f"git-cicd: git-cicd.workspace.json: {problem}\n"


class TestExitCodes:
    def rep(self, *outcomes, errors=()):
        return git_cicd.RepositoryReport(
            git_cicd.Repository("r", "u"),
            [git_cicd.Result("f", None, o, None, []) for o in outcomes],
            [], list(errors))

    @pytest.mark.parametrize("outcomes,code", [
        ((), 0), (("met",), 0), (("met", "unknown"), 3),
        (("differs", "unknown"), 1), (("conflict",), 1),
        (("met", "differs"), 1)])
    def test_exit_code(self, outcomes, code):
        assert git_cicd.exit_code([self.rep(*outcomes)]) == code

    def test_an_error_is_2(self):
        assert git_cicd.exit_code([self.rep("differs"),
                                   self.rep(errors=["bad"])]) == 2
