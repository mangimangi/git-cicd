"""No release path creates, moves or force-pushes a `latest` tag.

Real local repositories: a bare `origin` whose pre-receive hook refuses any
change to an existing tag (what a forced tag push would be) and the creation
of `latest`, logging every ref update it accepts; and a clone that releases
into it. The host's API is a stand-in that records what it is asked. No
network.
"""

import json
import stat
import subprocess
from pathlib import Path

import pytest

from tests.hosted import on_the_host, run_release

ROOT = Path(__file__).parent.parent
GIT_SEMVER = str(ROOT / "git-semver")
CONFIG = ".vendored/configs/git-semver.json"
ZERO = "0" * 40

PRE_RECEIVE = """#!/bin/sh
while read old new ref; do
    case "$ref" in
        refs/tags/latest)
            echo "refused: $ref" >&2; exit 1 ;;
        refs/tags/*)
            if [ "$old" != "%s" ]; then
                echo "refused: $ref moved" >&2; exit 1
            fi ;;
    esac
    echo "$old $new $ref" >> "$GIT_DIR/pushes.log"
done
""" % ZERO


def g(repo, *args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=repo, check=True, capture_output=True, text=True,
    ).stdout.strip()


def write(repo, path, content):
    p = Path(repo) / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)


def commit(repo, message="change"):
    g(repo, "add", "-A")
    g(repo, "commit", "-q", "-m", message)
    return g(repo, "rev-parse", "HEAD")


def tag_sha(repo, tag):
    result = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}^{{commit}}"],
        cwd=repo, capture_output=True, text=True)
    return result.stdout.strip() or None


@pytest.fixture
def world(tmp_path, monkeypatch):
    """(origin, clone) for a repo at 1.0.0 tagged v1.0.0."""
    origin = tmp_path / "origin.git"
    clone = tmp_path / "clone"
    g(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    g(tmp_path, "clone", "-q", str(origin), str(clone))
    g(clone, "checkout", "-q", "-b", "main")
    on_the_host(clone, origin)
    write(clone, CONFIG, json.dumps({
        "version_file": "VERSION", "files": ["src/**"], "changelog": {"enabled": False},
    }))
    write(clone, "VERSION", "1.0.0\n")
    write(clone, "src/app.py", "a\n")
    commit(clone, "initial")
    g(clone, "tag", "-a", "v1.0.0", "-m", "v1.0.0")
    g(clone, "push", "-q", "origin", "main", "v1.0.0")
    hook = origin / "hooks" / "pre-receive"
    hook.write_text(PRE_RECEIVE)
    hook.chmod(hook.stat().st_mode | stat.S_IEXEC)

    for name in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{name}_NAME", "t")
        monkeypatch.setenv(f"GIT_{name}_EMAIL", "t@example.com")
    return origin, clone


def stale_latest(origin, clone):
    """A `latest` tag at v1.0.0 on origin and at a different commit in the
    clone, as an older git-semver left them: a `git push --tags` would fail
    and a forced one would move origin's."""
    hook = origin / "hooks" / "pre-receive"
    hook.rename(origin / "hooks" / "off")
    g(clone, "tag", "latest", "v1.0.0^{commit}")
    g(clone, "push", "-q", "origin", "refs/tags/latest")
    (origin / "hooks" / "off").rename(hook)
    old = tag_sha(origin, "latest")
    g(clone, "commit", "-q", "--allow-empty", "-m", "elsewhere")
    g(clone, "tag", "-f", "latest")
    g(clone, "reset", "-q", "--hard", "HEAD~1")
    local = tag_sha(clone, "latest")
    assert local != old
    return old, local


def release(clone, base, landed):
    """Release on the merge; all that the host was asked, as a text."""
    result = run_release(clone, CICD_TRIGGER="merge", CICD_BASE=base,
                         CICD_HEAD=landed, CICD_TARGET_BRANCH="main")
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.api.pages == ["v1.1.0"]
    return json.dumps(result.api.asked)


def pushed_refs(origin):
    log = origin / "pushes.log"
    return [line.split()[2] for line in log.read_text().splitlines()] if log.exists() else []


def assert_no_latest(origin, clone, asked):
    assert tag_sha(origin, "latest") is None
    assert tag_sha(clone, "latest") is None
    assert "latest" not in asked


class TestTagOnMerge:
    def test_release_tags_landed_commit_no_latest(self, world):
        origin, clone = world
        before = g(clone, "rev-parse", "HEAD")
        write(clone, "VERSION", "1.1.0\n")
        landed = commit(clone, "feat: change (bumped)")
        g(clone, "push", "-q", "origin", "main")
        asked = release(clone, before, landed)
        assert tag_sha(origin, "v1.1.0") == landed
        assert pushed_refs(origin)[-1] == "refs/tags/v1.1.0"
        assert_no_latest(origin, clone, asked)

    def test_existing_latest_left_alone(self, world):
        origin, clone = world
        old, local = stale_latest(origin, clone)
        before = g(clone, "rev-parse", "HEAD")
        write(clone, "VERSION", "1.1.0\n")
        landed = commit(clone, "feat: change (bumped)")
        g(clone, "push", "-q", "origin", "main")
        asked = release(clone, before, landed)
        assert tag_sha(origin, "v1.1.0") == landed
        assert tag_sha(origin, "latest") == old
        assert tag_sha(clone, "latest") == local
        assert "latest" not in asked


def test_the_script_never_force_or_move_latest():
    """No `tag -f`, `--force` push or `latest` tag call is left in the code."""
    text = Path(GIT_SEMVER).read_text()
    assert '"tag", "-f"' not in text
    assert '"--force"' not in text
    assert '"push", "--tags"' not in text
