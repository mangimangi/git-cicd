"""A version exists only for a commit on the default branch; build names.

Real temporary repositories with a local bare `origin`: no token, no
network. Covers the refusal of release and releasable, the default branch's
resolution (config, origin/HEAD, the remote's HEAD), a shallow clone and a
detached HEAD as the release job checks them out, and `build-name`.
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import clean_environment
import pytest

import git_semver as gs
from tests.hosted import Pages, on_the_host

ROOT = Path(__file__).parent.parent
GIT_SEMVER = str(ROOT / "git-semver")
CONFIG = ".vendored/configs/git-semver.json"
IDENTITY = ["-c", "user.name=t", "-c", "user.email=t@example.com"]


def g(repo, *args):
    return subprocess.run(
        ["git", *IDENTITY, *args],
        cwd=repo, check=True, capture_output=True, text=True,
    ).stdout.strip()


def write(repo, path, content):
    p = Path(repo) / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)


def commit(repo, message="change"):
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "--allow-empty", "-m", message)
    return g(repo, "rev-parse", "HEAD")


def tags(repo):
    return sorted(t for t in g(repo, "tag", "-l").split("\n") if t)


def remote_tags(origin):
    return sorted(t for t in g(origin, "tag", "-l").split("\n") if t)


def clean_env(**extra):
    """A shell's environment: without what a test told a job of its run."""
    told = clean_environment.of_a_run()
    env = {k: v for k, v in os.environ.items() if k not in told}
    env.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
    env.update(extra)
    return env


def semver(repo, *args, **env):
    return subprocess.run([sys.executable, GIT_SEMVER, *args], cwd=repo,
                          env=clean_env(**env), capture_output=True,
                          text=True, check=False)


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A clone `repo` of a bare `origin` whose main holds two commits.

    VERSION is 1.0.0 and untagged; `older` is main's first commit; the
    clone has origin/HEAD (as `git clone` sets it).
    """
    origin = tmp_path / "origin.git"
    seed = tmp_path / "seed"
    g(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    g(tmp_path, "init", "-q", "-b", "main", str(seed))
    write(seed, CONFIG, json.dumps({"version_file": "VERSION",
                                    "files": ["src/**"]}))
    write(seed, "VERSION", "1.0.0\n")
    write(seed, "src/app.py", "a\n")
    older = commit(seed, "initial")
    write(seed, "src/app.py", "b\n")
    tip = commit(seed, "second")
    g(seed, "push", "-q", str(origin), "main")
    repo = tmp_path / "repo"
    g(tmp_path, "clone", "-q", str(origin), str(repo))
    on_the_host(repo, origin)
    monkeypatch.chdir(repo)
    return SimpleNamespace(repo=repo, origin=origin, older=older, tip=tip,
                           tmp=tmp_path)


def on_branch(world, name="feature"):
    """Check out a new branch with a commit main does not have."""
    g(world.repo, "checkout", "-q", "-b", name)
    write(world.repo, "VERSION", "1.1.0\n")
    return commit(world.repo, "on a branch")


# ── Resolving the default branch ───────────────────────────────────────────

class TestDefaultBranch:
    def test_config_wins(self, world):
        assert gs.default_branch({"default_branch": "release"}) == "release"

    def test_origin_head_symbolic_ref(self, world):
        assert gs.default_branch({}) == "main"

    def test_remote_head_when_no_local_origin_head(self, world):
        g(world.repo, "remote", "set-head", "origin", "--delete")
        assert gs.default_branch({}) == "main"

    def test_remote_head_follows_the_remote(self, world):
        g(world.origin, "branch", "trunk", "main")
        g(world.origin, "symbolic-ref", "HEAD", "refs/heads/trunk")
        g(world.repo, "remote", "set-head", "origin", "--delete")
        assert gs.default_branch({}) == "trunk"

    def test_cannot_tell_refuses_and_says_what_to_set(self, world):
        g(world.repo, "remote", "set-head", "origin", "--delete")
        g(world.repo, "remote", "set-url", "origin", str(world.tmp / "gone"))
        with pytest.raises(gs.SemverError) as exc:
            gs.default_branch({})
        assert 'set "default_branch"' in str(exc.value)

    @pytest.mark.parametrize("value", ["", " ", "refs/heads/main", "a b",
                                       "main\n"])
    def test_invalid_setting_refused(self, value, tmp_path):
        path = tmp_path / "c.json"
        path.write_text(json.dumps({"default_branch": value}))
        with pytest.raises(gs.SemverError) as exc:
            gs.load_config(path)
        assert "default_branch: expected text that matches" in str(exc.value)

    def test_reserved_key_is_not_a_subdirectory(self):
        assert "default_branch" in gs.RESERVED_KEYS


class TestDefaultBranchTip:
    def test_tip_as_the_remote_has_it(self, world):
        assert gs.default_branch_tip("main") == world.tip

    def test_branch_missing_on_remote(self, world):
        with pytest.raises(gs.SemverError) as exc:
            gs.default_branch_tip("nope")
        assert "nope is not on origin" in str(exc.value)

    def test_unreachable_remote_uses_tracking_ref(self, world):
        g(world.repo, "remote", "set-url", "origin", str(world.tmp / "gone"))
        assert gs.default_branch_tip("main") == world.tip

    def test_unreachable_remote_and_never_fetched(self, world):
        g(world.repo, "remote", "set-url", "origin", str(world.tmp / "gone"))
        with pytest.raises(gs.SemverError) as exc:
            gs.default_branch_tip("other")
        assert "was never fetched" in str(exc.value)


class TestReachable:
    def test_tip_older_commit_and_branch(self, world):
        assert gs.require_on_default_branch({}, world.tip) == "main"
        assert gs.require_on_default_branch({}, world.older) == "main"
        sha = on_branch(world)
        with pytest.raises(gs.SemverError) as exc:
            gs.require_on_default_branch({}, "HEAD")
        message = str(exc.value)
        assert "\n" not in message
        assert sha[:12] in message and "default branch main" in message

    def test_tip_not_fetched_yet_is_fetched(self, world):
        """The remote moved on since the clone fetched: the tip is fetched."""
        seed = world.tmp / "seed"
        write(seed, "src/app.py", "c\n")
        newer = commit(seed, "third")
        g(seed, "push", "-q", str(world.origin), "main")
        assert gs.run_git("cat-file", "-e", newer, check=False).returncode
        assert gs.require_on_default_branch({}, world.tip) == "main"

    def test_shallow_clone_is_deepened(self, world):
        shallow = world.tmp / "shallow"
        g(world.tmp, "clone", "-q", "--depth=1", f"file://{world.origin}",
          str(shallow))
        os.chdir(shallow)
        g(shallow, "fetch", "-q", "origin", world.older)
        assert gs.require_on_default_branch({}, world.older) == "main"

    def test_shallow_clone_still_refuses_a_branch(self, world):
        sha = on_branch(world)
        g(world.repo, "push", "-q", "origin", "feature")
        shallow = world.tmp / "shallow"
        g(world.tmp, "clone", "-q", "--depth=1", "-b", "feature",
          f"file://{world.origin}", str(shallow))
        os.chdir(shallow)
        with pytest.raises(gs.SemverError) as exc:
            gs.require_on_default_branch({}, sha)
        assert "not on the default branch main" in str(exc.value)

    def test_not_a_commit(self, world):
        with pytest.raises(gs.SemverError) as exc:
            gs.require_on_default_branch({}, "nope")
        assert "not a commit: nope" in str(exc.value)


# ── releasable ─────────────────────────────────────────────────────────────

class TestReleasable:
    def test_on_main(self, world):
        result = semver(world.repo, "releasable", world.older)
        assert result.returncode == 0
        assert result.stdout.strip() == \
            f"{world.older[:12]} is on the default branch main"

    def test_branch_refused(self, world):
        on_branch(world)
        result = semver(world.repo, "releasable")
        assert result.returncode == 1
        assert result.stderr.count("\n") == 1

    def test_without_config(self, world):
        (world.repo / CONFIG).unlink()
        assert semver(world.repo, "releasable").returncode == 0

    def test_explicit_config(self, world):
        cfg = world.tmp / "cfg.json"
        cfg.write_text(json.dumps({"default_branch": "nope"}))
        result = semver(world.repo, "--config", str(cfg), "releasable")
        assert result.returncode == 1
        assert "nope is not on origin" in result.stderr


# ── build-name ─────────────────────────────────────────────────────────────

class TestBuildName:
    def test_dev_name(self, world):
        result = semver(world.repo, "build-name")
        assert result.returncode == 0
        assert result.stdout == f"dev-{world.tip[:12]}\n"

    def test_semver_form(self, world):
        result = semver(world.repo, "build-name", "--semver", world.older)
        assert result.stdout == f"0.0.0-dev.{world.older[:12]}\n"

    def test_same_on_a_branch_from_the_commit_alone(self, world):
        sha = on_branch(world)
        result = semver(world.repo, "build-name", VERSION="9.9.9",
                        USER="someone")
        assert result.stdout == f"dev-{sha[:12]}\n"

    def test_released_commit_refused(self, world):
        g(world.repo, "tag", "-a", "v1.0.0", "-m", "v1.0.0")
        result = semver(world.repo, "build-name")
        assert result.returncode == 1
        assert result.stdout == ""
        assert "released as v1.0.0" in result.stderr

    def test_non_version_tag_is_not_released(self, world):
        g(world.repo, "tag", "latest")
        assert semver(world.repo, "build-name").returncode == 0

    def test_not_a_commit(self, world):
        result = semver(world.repo, "build-name", "nope")
        assert result.returncode == 1
        assert "not a commit: nope" in result.stderr

    def test_never_creates_a_tag(self, world):
        semver(world.repo, "build-name")
        assert tags(world.repo) == []


# ── release ───────────────────────────────────────────────────────────────

def run_release(cwd, *args, **env):
    """`git-semver release` with the host's stand-in; `.pages` is it."""
    pages = Pages(Path(cwd).parent)
    result = semver(cwd, *args, "release", **{**pages.env, **env})
    result.pages = pages
    return result


class TestRelease:
    def test_branch_refused_nothing_tagged_or_released(self, world):
        sha = on_branch(world)
        result = run_release(world.repo, CICD_TRIGGER="manual")
        assert result.returncode == 1
        assert f"refusing to tag or release {sha[:12]}" in result.stderr
        assert tags(world.repo) == [] and remote_tags(world.origin) == []
        assert result.pages.calls() == []

    def test_release_job_checkout_tags(self, world):
        """As the Merge workflow checks out: detached at the landed commit."""
        write(world.repo, "VERSION", "1.1.0\n")
        base = g(world.repo, "rev-parse", "HEAD")
        landed = commit(world.repo, "feat: land")
        g(world.repo, "push", "-q", "origin", "main")
        ci = world.tmp / "ci"
        g(world.tmp, "init", "-q", str(ci))
        g(ci, "remote", "add", "origin", f"file://{world.origin}")
        on_the_host(ci, f"file://{world.origin}")
        g(ci, "fetch", "-q", "--tags", "origin",
          "+refs/heads/*:refs/remotes/origin/*")
        g(ci, "checkout", "-q", "--detach", landed)
        result = run_release(ci, CICD_TRIGGER="merge", CICD_BASE=base,
                             CICD_HEAD=landed)
        assert result.returncode == 0, result.stderr
        assert remote_tags(world.origin) == ["v1.1.0"]
        assert result.pages.there() == ["v1.1.0"]

    def test_shallow_detached_checkout_tags(self, world):
        write(world.repo, "VERSION", "1.1.0\n")
        landed = commit(world.repo, "feat: land")
        g(world.repo, "push", "-q", "origin", "main")
        ci = world.tmp / "ci"
        g(world.tmp, "init", "-q", str(ci))
        g(ci, "remote", "add", "origin", f"file://{world.origin}")
        on_the_host(ci, f"file://{world.origin}")
        g(ci, "fetch", "-q", "--depth=1", "origin", landed)
        g(ci, "checkout", "-q", "--detach", landed)
        result = run_release(ci, CICD_TRIGGER="merge", CICD_HEAD=landed)
        assert result.returncode == 0, result.stderr
        assert remote_tags(world.origin) == ["v1.1.0"]

    def test_older_commit_of_main_tags(self, world):
        result = run_release(world.repo, CICD_TRIGGER="manual",
                             CICD_HEAD=world.older)
        assert result.returncode == 0, result.stderr
        assert g(world.origin, "rev-parse", "v1.0.0^{commit}") == world.older

    def test_nothing_to_tag_needs_no_check(self, world):
        g(world.repo, "tag", "-a", "v1.1.0", "-m", "v1.1.0")
        on_branch(world)
        result = run_release(world.repo, CICD_TRIGGER="manual")
        assert result.returncode == 0, result.stderr
        assert "Nothing to release" in result.stdout

    def test_configured_default_branch(self, world):
        on_branch(world, "stable")
        write(world.repo, CONFIG, json.dumps({"default_branch": "stable"}))
        commit(world.repo, "the config")
        g(world.repo, "push", "-q", "origin", "stable")
        result = run_release(world.repo, CICD_TRIGGER="manual")
        assert result.returncode == 0, result.stderr
        assert remote_tags(world.origin) == ["v1.1.0"]

    def test_a_config_named_with_config(self, world):
        cfg = world.tmp / "cfg.json"
        cfg.write_text(json.dumps({"default_branch": "nope"}))
        result = run_release(world.repo, "--config", str(cfg),
                             CICD_TRIGGER="manual")
        assert result.returncode == 1
        assert "nope is not on origin" in result.stderr
