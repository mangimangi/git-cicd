"""`git-semver release`: the one place that creates and pushes a version tag.

Real temporary repositories whose origin is a local bare one, reached by the
host's address (tests/hosted.py), so tags really are pushed; the host's
command line is a stand-in. No token, no network.
"""

import json
import os
import subprocess
from pathlib import Path

import pytest

import git_semver as gs
from tests.hosted import ADDRESS, Pages, on_the_host
from tests.test_default_branch import (
    CONFIG, commit, g, remote_tags, semver, tags, write)

TWO = {"files": ["src/**"],
       "backend": {"version_file": "backend/VERSION", "files": ["backend/**"],
                   "updates": {"backend/app.py": ["VERSION = "]}},
       "frontend": {"version_file": "frontend/VERSION",
                    "files": ["frontend/**"]}}


class World:
    """A clone at 1.0.0, tagged v1.0.0 with a page, and its bare origin."""

    def __init__(self, tmp, monkeypatch):
        self.tmp, self.monkeypatch = tmp, monkeypatch
        self.origin, self.repo = tmp / "origin.git", tmp / "repo"
        self.pages = Pages(tmp)
        for key, value in self.pages.env.items():
            monkeypatch.setenv(key, value)
        self.pages.add("v1.0.0")
        g(tmp, "init", "-q", "--bare", "-b", "main", str(self.origin))
        g(tmp, "init", "-q", "-b", "main", str(self.repo))
        g(self.repo, "remote", "add", "origin", str(self.origin))
        on_the_host(self.repo, self.origin)
        self.config(files=["src/**"])
        write(self.repo, "VERSION", "1.0.0\n")
        write(self.repo, "src/app.py", "a\n")
        commit(self.repo, "initial")
        g(self.repo, "tag", "-a", "v1.0.0", "-m", "v1.0.0")
        g(self.repo, "push", "-q", "origin", "main", "v1.0.0")

    def config(self, **keys):
        write(self.repo, CONFIG, json.dumps(keys))

    def land(self, version=None, **files):
        """Land a change on main, as the merge's run is told of it."""
        base = g(self.repo, "rev-parse", "HEAD")
        if version:
            files["VERSION"] = version
        for path, content in files.items():
            write(self.repo, path.replace("__", "/"), content + "\n")
        landed = commit(self.repo, "feat: a change")
        g(self.repo, "push", "-q", "origin", "HEAD:refs/heads/main")
        self.told("merge", base, landed)
        return landed

    def told(self, trigger, base, head):
        for name, value in (("TRIGGER", trigger), ("BASE", base),
                            ("HEAD", head)):
            self.monkeypatch.setenv(f"CICD_{name}", value)

    def tagged_elsewhere(self, tag, version=None):
        """Tag a commit main does not hold; returns it."""
        g(self.repo, "checkout", "-q", "-b", "other")
        if version:
            write(self.repo, "VERSION", version + "\n")
        other = commit(self.repo, "other")
        g(self.repo, "tag", "-f", "-a", tag, "-m", tag, other)
        g(self.repo, "checkout", "-q", "main")
        return other

    def remote(self, tag):
        """The commit the origin's `tag` is at."""
        return g(self.origin, "rev-parse", f"{tag}^{{commit}}")


@pytest.fixture
def world(tmp_path, monkeypatch):
    for key in [k for k in os.environ
                if k.startswith(("CICD_", "GITHUB_", "INPUT_"))]:
        monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    world = World(tmp_path, monkeypatch)
    monkeypatch.chdir(world.repo)
    return world


@pytest.fixture
def release(world, monkeypatch, capsys):
    """Run `git-semver release`; returns (exit code, stdout, stderr)."""
    def _run():
        capsys.readouterr()
        monkeypatch.setattr("sys.argv", ["git-semver", "release"])
        with pytest.raises(SystemExit) as exc:
            gs.main()
        return (exc.value.code, *capsys.readouterr())
    return _run


# ── From the bump to the release ──────────────────────────────────────────

def through_a_pull_request(world, files, *bumps):
    """Change `files` on a branch, bump, commit, and merge into main."""
    base = g(world.repo, "rev-parse", "main")
    g(world.repo, "checkout", "-q", "-b", "feature")
    for path, content in files.items():
        write(world.repo, path, content)
    commit(world.repo, "feat: a change")
    refused = semver(world.repo, "check-bump", "--no-fix", "--base", "main")
    assert refused.returncode == 1
    head, had = g(world.repo, "rev-parse", "HEAD"), tags(world.repo)
    for bump in bumps:
        result = semver(world.repo, "bump", *bump)
        assert result.returncode == 0, result.stderr
    # files only: no commit, no tag, nothing pushed
    assert g(world.repo, "rev-parse", "HEAD") == head
    assert tags(world.repo) == had
    assert g(world.origin, "branch", "--format=%(refname:short)") == "main"
    assert g(world.repo, "status", "--porcelain") != ""
    commit(world.repo, "raise the version")
    checked = semver(world.repo, "check-bump", "--no-fix", "--base", "main")
    assert checked.returncode == 0, checked.stdout
    g(world.repo, "checkout", "-q", "main")
    g(world.repo, "merge", "-q", "--no-ff", "-m", "merge", "feature")
    g(world.repo, "push", "-q", "origin", "main")
    landed = g(world.repo, "rev-parse", "HEAD")
    assert tags(world.repo) == had
    world.told("merge", base, landed)
    return landed


def test_one_component_from_bump_to_release(world, release):
    landed = through_a_pull_request(world, {"src/app.py": "b\n"}, ["minor"])
    code, out, err = release()
    assert (code, err) == (0, "")
    assert f"Released v1.1.0 at {landed[:12]}" in out
    assert remote_tags(world.origin) == ["v1.0.0", "v1.1.0"]
    assert world.remote("v1.1.0") == landed
    assert world.pages.there() == ["v1.0.0", "v1.1.0"]
    # a second run finds nothing to do
    code, out, err = release()
    assert (code, err) == (0, "")
    assert "root: v1.1.0 is already released" in out
    assert out.endswith("Nothing to release: every version is already "
                        "tagged\n")
    assert remote_tags(world.origin) == ["v1.0.0", "v1.1.0"]
    assert world.pages.there() == ["v1.0.0", "v1.1.0"]


def test_several_components_from_bump_to_release(world, release):
    world.config(**TWO)
    landed = world.land(backend__VERSION="0.1.0", frontend__VERSION="0.1.0",
                        **{"backend/app.py": 'VERSION = "0.1.0"'})
    assert release()[0] == 0
    first = ["backend/v0.1.0", "frontend/v0.1.0", "v1.0.0"]
    assert remote_tags(world.origin) == first
    landed = through_a_pull_request(
        world, {"src/app.py": "b\n", "backend/x.py": "b\n"},
        ["patch"], ["major", "--subdir", "backend"])
    assert (world.repo / "backend/app.py").read_text() == 'VERSION = "1.0.0"\n'
    code, out, err = release()
    assert (code, err) == (0, "")
    assert f"Released v1.0.1, backend/v1.0.0 at {landed[:12]}" in out
    assert "frontend: frontend/v0.1.0 is already released" in out
    everything = sorted([*first, "backend/v1.0.0", "v1.0.1"])
    assert remote_tags(world.origin) == everything
    assert world.remote("backend/v1.0.0") == world.remote("v1.0.1") == landed
    assert world.pages.there() == everything
    code, out, _ = release()
    assert code == 0 and "Nothing to release" in out
    assert remote_tags(world.origin) == everything


# ── Which tags ────────────────────────────────────────────────────────────

def test_the_tag_is_annotated_by_the_hosts_identity_and_nothing_is_committed(
        world, release):
    landed = world.land("1.1.0")
    assert release()[0] == 0
    assert g(world.origin, "cat-file", "-t", "v1.1.0") == "tag"
    name, email = gs.HOSTS.load("github.com")["identity"]()
    assert g(world.origin, "for-each-ref", "refs/tags/v1.1.0",
             "--format=%(taggername) %(taggeremail)") == f"{name} <{email}>"
    assert g(world.repo, "rev-parse", "HEAD") == landed
    assert g(world.origin, "rev-parse", "main") == landed
    # the identity is not left in the repository's config
    assert "user." not in g(world.repo, "config", "--local", "--list")


def test_a_configured_identity_is_used(world, release):
    g(world.repo, "config", "user.name", "Someone")
    g(world.repo, "config", "user.email", "someone@example.com")
    world.land("1.1.0")
    assert release()[0] == 0
    assert g(world.origin, "for-each-ref", "refs/tags/v1.1.0",
             "--format=%(taggeremail)") == "<someone@example.com>"


def test_a_merge_that_raised_nothing_releases_nothing(world, release):
    world.land(**{"README.md": "docs"})
    code, out, _ = release()
    assert code == 0
    assert "root: v1.0.0 is already released" in out
    assert "Nothing to release" in out
    assert world.pages.calls() == []


def test_a_version_tagged_elsewhere_that_the_merge_did_not_set(world, release):
    world.tagged_elsewhere("v1.0.0")
    world.land(**{"README.md": "docs"})
    code, out, _ = release()
    assert code == 0
    assert "did not change VERSION; nothing to release" in out
    # without a base it cannot be told, and counts as set by the merge
    world.monkeypatch.setenv("CICD_BASE", "0" * 40)
    code, _, err = release()
    assert code == 1 and "already tagged at" in err


def test_a_version_already_tagged_elsewhere_fails(world, release):
    other = world.tagged_elsewhere("v1.1.0", "1.1.0")
    landed = world.land("1.1.0")
    code, out, err = release()
    assert code == 1
    assert err.startswith("error: root: this merge set VERSION to 1.1.0, but "
                          f"v1.1.0 is already tagged at {other}")
    assert "(`git-semver bump patch`)" in err
    assert "Nothing was tagged or pushed." in out
    assert g(world.repo, "tag", "--points-at", landed) == ""
    assert remote_tags(world.origin) == ["v1.0.0"]


def test_a_failure_in_one_component_tags_none(world, release):
    world.config(**TWO)
    world.land("1.1.0", backend__VERSION="not-a-version")
    code, out, err = release()
    assert code == 1
    assert err == ("error: backend: backend/VERSION holds 'not-a-version', "
                   "not a valid X.Y.Z version\n")
    assert "frontend: no frontend/VERSION at" in out
    assert remote_tags(world.origin) == ["v1.0.0"]
    assert world.pages.calls() == []


def test_a_push_that_fails_is_said_and_makes_no_page(world, release):
    hook = world.origin / "hooks" / "pre-receive"
    world.land("1.1.0")
    hook.write_text("#!/bin/sh\necho no tags today >&2; exit 1\n")
    hook.chmod(0o755)
    code, _, err = release()
    assert code == 1
    assert err.startswith("error: git push origin v1.1.0 failed: ")
    assert "no tags today" in err
    assert world.pages.calls() == []


# ── The facts of the run ──────────────────────────────────────────────────

@pytest.mark.parametrize("trigger, said", [
    ("open", "is 'open'"), ("cron", "is 'cron'"), ("", "is not set")])
def test_another_trigger_or_none_is_refused(world, release, trigger, said):
    landed = world.land("1.1.0")
    world.told(trigger, "", landed)
    # the host's own variables are no answer
    world.monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    world.monkeypatch.setenv("GITHUB_SHA", landed)
    code, out, err = release()
    assert (code, out) == (1, "")
    assert err == ("error: release runs on a merge or by hand: CICD_TRIGGER "
                   f"must be merge or manual, and {said}\n")
    assert tags(world.repo) == ["v1.0.0"]


def test_by_hand_it_releases_the_current_commit(world, release):
    landed = world.land("1.2.0")
    world.told("manual", "", "")
    world.monkeypatch.setenv("CICD_INPUT_BUMP_TYPE", "")  # offered, not given
    assert release()[0] == 0
    assert world.remote("v1.2.0") == landed


def test_a_manual_input_is_refused(world, release):
    world.land("1.2.0")
    world.monkeypatch.setenv("CICD_INPUT_BUMP_TYPE", "minor")
    code, _, err = release()
    assert code == 1
    assert "input(s) bump_type do not apply" in err
    assert tags(world.repo) == ["v1.0.0"]


def test_without_a_config_it_is_refused(world, release):
    world.told("manual", "", "")
    (world.repo / CONFIG).unlink()
    code, _, err = release()
    assert (code, err) == (1, f"error: config: cannot read {CONFIG}: "
                           "No such file or directory\n")


def test_a_key_the_tool_does_not_know_stops_a_release(world, release):
    """bump_on, which 0.9.0 to 0.11.0 ignored, is one."""
    world.config(files=["src/**"], bump_on="pull_request")
    world.land("1.1.0")
    code, _, err = release()
    assert code == 1
    assert err.startswith(f"error: {CONFIG}: unknown key bump_on: delete ")
    assert tags(world.repo) == ["v1.0.0"]


# ── The release page, apart from the tag ──────────────────────────────────

def test_the_page_is_asked_for_and_made_after_the_push(world, release):
    world.land("1.1.0")
    assert release()[0] == 0
    assert world.pages.calls() == [
        "gh release view v1.1.0 --repo owner/repo",
        "gh release create v1.1.0 --repo owner/repo --title v1.1.0 "
        "--generate-notes"]


def test_a_page_that_fails_leaves_the_tag_and_the_next_run_makes_it(
        world, release):
    landed = world.land("1.1.0")
    world.pages.fail("create", "HTTP 500\n")
    code, _, err = release()
    assert code == 1
    assert err == (
        "error: no release page for v1.1.0 (the tag is pushed and stays; run "
        "release again at this commit for the page): `gh release create "
        "v1.1.0 --repo owner/repo` failed (exit 1): HTTP 500\n")
    assert world.remote("v1.1.0") == landed
    assert world.pages.there() == ["v1.0.0"]
    world.pages.heal("create")
    code, out, _ = release()
    assert code == 0
    assert "root: v1.1.0 is already tagged, no release page: creating it" in out
    assert f"Released v1.1.0 at {landed[:12]}" in out
    assert world.pages.there() == ["v1.0.0", "v1.1.0"]


def test_a_host_that_cannot_say_whether_there_is_a_page(world, release):
    landed = world.land("1.1.0")
    world.pages.fail("view", "HTTP 401: Bad credentials\n")
    code, _, err = release()
    assert code == 1
    assert "cannot tell whether v1.1.0 has a release page" in err
    assert "HTTP 401: Bad credentials" in err
    assert world.remote("v1.1.0") == landed
    assert world.pages.there() == ["v1.0.0"]


def test_without_the_hosts_command_line(world, release):
    landed = world.land("1.1.0")
    only_git = world.tmp / "only-git"
    only_git.mkdir()
    git = subprocess.run(["sh", "-c", "command -v git"], check=True,
                         capture_output=True, text=True).stdout.strip()
    (only_git / "git").symlink_to(git)
    world.monkeypatch.setenv("PATH", str(only_git))
    code, _, err = release()
    assert code == 1 and "gh could not be run" in err
    assert world.remote("v1.1.0") == landed


def test_a_new_tag_that_has_a_page_already(world, release):
    world.land("1.1.0")
    world.pages.add("v1.1.0")
    code, out, _ = release()
    assert code == 0
    assert "v1.1.0 already has a release page" in out
    assert "Released v1.1.0" in out


def test_no_page_when_the_config_asks_for_none(world, release):
    world.config(files=["src/**"], release_page=False)
    landed = world.land("1.1.0")
    code, out, _ = release()
    assert code == 0 and f"Released v1.1.0 at {landed[:12]}" in out
    assert world.remote("v1.1.0") == landed
    assert world.pages.calls() == []
    code, out, _ = release()
    assert code == 0 and "Nothing to release" in out


def test_a_release_page_that_is_no_boolean_is_refused(world, release):
    world.config(release_page="no")
    world.land("1.1.0")
    code, _, err = release()
    assert code == 1
    assert err == ('error: .vendored/configs/git-semver.json: release_page is '
                   '"no"; it must be true or false\n')
    assert remote_tags(world.origin) == ["v1.0.0"]


def test_a_repository_without_a_host_gets_the_tag(world, release):
    landed = world.land("1.1.0")
    g(world.repo, "remote", "set-url", "origin", str(world.origin))
    code, out, err = release()
    assert (code, err) == (0, "")
    assert "No release page: origin names no host" in out
    assert world.remote("v1.1.0") == landed
    assert world.pages.calls() == []
