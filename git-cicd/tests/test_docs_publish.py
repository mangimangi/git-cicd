"""git-cicd docs publish: the site, built and pushed to a branch of origin.

No test reaches the network: origin is an https:// URL that git rewrites to a
local bare repository of the test's own (`url.<path>.insteadOf`), as in
tests/test_start.py. That the token reaches a host is shown by what git is
given in its environment, never against a live host.
"""

import base64
import json
import os
import shutil
import stat
import subprocess
from types import SimpleNamespace

import markdown  # noqa: F401  (docs publish needs it, as docs build does)
import pytest

from tests.conftest import git, git_cicd

TOKEN = "ghp_secret-token-value"
BASIC = base64.b64encode(f"x-access-token:{TOKEN}".encode()).decode()
URL = "https://host.example/acme/this.git"


def write_config(repo, **docs):
    section = {"title": "My tools", "contracts": ["tool/contract.json"]}
    section.update(docs)
    repo.config({"jobs": {"test": {"on": ["open"], "branches": ["**"],
                                   "steps": ["ci/test.sh"]}},
                 "docs": section})


@pytest.fixture
def site(repo, tmp_path):
    """A repository with a docs section, on the branch `work`, whose origin
    is an https:// URL served from a bare repository with the default branch
    `trunk`."""
    repo.script("ci/test.sh")
    repo.write("tool/contract.json", json.dumps(
        {"format": 1, "name": "tool", "summary": "Does a thing.",
         "docs": ["README.md", "docs/guide.md"]}))
    repo.write("tool/README.md", "# tool\n")
    repo.write("tool/docs/guide.md", "# Guide\n")
    write_config(repo)
    repo.commit("init")
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "trunk", str(remote))
    repo.git("push", "-q", str(remote), "main:trunk")
    repo.git("checkout", "-q", "-b", "work")
    repo.git("remote", "add", "origin", URL)
    repo.git("config", f"url.{remote}.insteadOf", URL)
    return SimpleNamespace(repo=repo, remote=remote, tmp=tmp_path)


def publish(site, *args, token=TOKEN, **env):
    if token:
        env["CICD_WRITE_TOKEN"] = token
    result = site.repo.run("docs", "publish", *args, env=env)
    said = result.stdout + result.stderr
    assert TOKEN not in said and BASIC not in said
    return result


def refs(site):
    return git(site.remote, "for-each-ref", "--format=%(refname) %(objectname)")


def tree(site, rev="gh-pages"):
    """{path: bytes} of a commit of the remote."""
    out = {}
    listed = git(site.remote, "ls-tree", "-r", "-z", rev)
    for entry in filter(None, listed.split("\0")):
        meta, path = entry.split("\t")
        mode, _, blob = meta.split()
        assert mode == "100644"
        out[path] = subprocess.run(["git", "cat-file", "blob", blob],
                                   cwd=site.remote, capture_output=True,
                                   check=True).stdout
    return out


def built(site):
    """{path: bytes} docs build writes."""
    out = site.tmp / "built"
    result = site.repo.run("docs", "build", "--out", str(out))
    assert result.returncode == 0, result.stderr
    return {str(p.relative_to(out)): p.read_bytes()
            for p in out.rglob("*") if p.is_file()}


# ── What the branch holds ──────────────────────────────────────────────────

def test_the_first_publish_makes_the_branch(site):
    # neither an ignore rule nor an attribute changes what is published
    site.repo.write(".gitignore", "*.css\nfonts/\n")
    site.repo.write(".gitattributes", "* text eol=crlf\n")
    site.repo.commit("rules")
    result = publish(site)
    assert result.returncode == 0, result.stderr
    head = git(site.remote, "rev-parse", "gh-pages")
    source = site.repo.git("rev-parse", "--short", "HEAD")
    assert result.stdout == (f"published the site of {source} to gh-pages "
                             f"({head[:12]})\n")
    assert git(site.remote, "rev-list", "--count", "gh-pages") == "1"
    assert tree(site) == {**built(site), ".nojekyll": b""}
    assert ".git-cicd-docs" in tree(site)
    assert git(site.remote, "log", "-1", "--format=%an <%ae> %cn <%ce>",
               "gh-pages") == ("git-cicd <git-cicd@invalid> "
                               "git-cicd <git-cicd@invalid>")


def test_a_second_publish_adds_one_commit(site):
    assert publish(site).returncode == 0
    first = git(site.remote, "rev-parse", "gh-pages")
    assert "tool/docs/guide.html" in tree(site)
    site.repo.write("tool/contract.json", json.dumps(
        {"format": 1, "name": "tool", "summary": "Does more.",
         "docs": ["README.md"]}))
    site.repo.commit("change")
    assert publish(site).returncode == 0
    assert git(site.remote, "rev-parse", "gh-pages^") == first
    assert git(site.remote, "rev-list", "--count", "gh-pages") == "2"
    assert "tool/docs/guide.html" not in tree(site)
    assert b"Does more." in tree(site)["index.html"]


def test_an_unchanged_site_is_not_pushed(site):
    assert publish(site).returncode == 0
    before = refs(site)
    site.repo.commit("a commit the site does not show")
    result = publish(site)
    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout == ("nothing to publish: gh-pages already holds "
                             "this site\n")
    assert refs(site) == before


def test_another_branch(site):
    write_config(site.repo, branch="site/pages")
    assert publish(site).returncode == 0
    assert "index.html" in tree(site, "site/pages")
    assert git(site.remote, "rev-list", "--count",
               "site/pages") == "1"


def test_the_checkout_is_left_as_it_is(site):
    repo = site.repo
    repo.write("staged.txt", "staged\n")
    repo.git("add", "staged.txt")
    repo.write("tool/README.md", "# tool, edited\n")
    repo.write("untracked.txt", "x\n")

    def state():
        return (repo.git("symbolic-ref", "HEAD"),
                repo.git("rev-parse", "HEAD"),
                repo.git("ls-files", "--stage"),
                repo.git("status", "--porcelain"),
                repo.git("for-each-ref"),
                (repo.path / ".git/config").read_text(),
                (repo.path / ".git/FETCH_HEAD").exists(),
                (repo.path / "_site").exists())
    before = state()
    assert publish(site).returncode == 0  # this one makes the branch
    assert state() == before
    repo.write("tool/docs/guide.md", "# Guide, longer\n")
    before = state()
    assert publish(site).returncode == 0  # this one fetches the branch
    assert state() == before


# ── Refusals ───────────────────────────────────────────────────────────────

def test_the_default_branch_is_refused(site):
    before = refs(site)
    write_config(site.repo, branch="trunk")
    result = publish(site)
    assert result.returncode == 2
    assert result.stderr == (
        "git-cicd: docs publish: refusing to publish to trunk: it is the "
        "repository's default branch (name another in the config's "
        "docs.branch)\n")
    assert refs(site) == before


@pytest.mark.parametrize("env", [{}, {"CICD_TARGET_BRANCH": "work"}])
def test_the_branch_it_runs_on_is_refused(site, env):
    """Checked out, or, in a job whose checkout is detached, the branch
    CICD_TARGET_BRANCH names. Before the build: its step does not run."""
    site.repo.script("ci/step.sh", "touch ran\n")
    write_config(site.repo, branch="work", steps=["ci/step.sh"])
    if env:
        site.repo.git("checkout", "-q", "--detach")
    before = refs(site)
    result = publish(site, **env)
    assert result.returncode == 2
    assert ("refusing to publish to work: it is the branch this runs on"
            in result.stderr)
    assert refs(site) == before
    assert not (site.repo.path / "ran").exists()


def test_an_unreadable_default_branch_is_refused(site):
    before = refs(site)
    git(site.remote, "symbolic-ref", "HEAD", "refs/heads/gone")
    result = publish(site)
    assert result.returncode == 2
    assert result.stderr == (
        "git-cicd: docs publish: refusing to publish to gh-pages: could not "
        f"read the default branch of {URL}, so it could be the default "
        "branch\n")
    assert refs(site) == before


# ── The token ──────────────────────────────────────────────────────────────

@pytest.fixture
def watched(site):
    """git replaced on PATH by a script that records its arguments and what
    its environment configures, then runs git."""
    log = site.tmp / "git.log"
    bin_dir = site.tmp / "bin"
    bin_dir.mkdir()
    wrapper = bin_dir / "git"
    wrapper.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, sys\n"
        f"with open({str(log)!r}, 'a') as f:\n"
        "    f.write(json.dumps({'argv': sys.argv[1:], 'env': {k: v for k, "
        "v in os.environ.items() if k.startswith('GIT_CONFIG_')}}) + '\\n')\n"
        f"os.execv({shutil.which('git')!r}, ['git'] + sys.argv[1:])\n")
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR)

    def calls():
        return [json.loads(line) for line in log.read_text().splitlines()]
    return SimpleNamespace(
        PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}", calls=calls)


def test_the_token_goes_only_through_gits_environment(site, watched):
    # a URL's own credentials are not used, shown or passed on either
    site.repo.git("remote", "set-url", "origin",
                  URL.replace("https://", "https://me:pw@"))
    assert publish(site, PATH=watched.PATH).returncode == 0
    site.repo.write("tool/README.md", "# tool, again\n")
    result = publish(site, PATH=watched.PATH)
    assert result.returncode == 0
    assert "pw" not in result.stdout + result.stderr
    offered = {}
    for call in watched.calls():
        text = " ".join(call["argv"])
        assert TOKEN not in text and BASIC not in text
        assert "me:pw" not in text
        env = call["env"]
        pairs = [(env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"])
                 for i in range(int(env.get("GIT_CONFIG_COUNT", 0)))]
        if (f"http.{URL}.extraHeader", f"Authorization: Basic {BASIC}") \
                in pairs:
            offered[call["argv"][0]] = call["argv"]
            if call["argv"][0] == "push":
                remotes = [p for p in pairs if p[0].startswith("remote.")]
    assert set(offered) == {"ls-remote", "fetch", "push"}
    # the push names a remote of its own with a URL and no fetch refspec: with
    # the URL as argument, git 2.56 updates origin's tracking ref, which an
    # older git running these tests would not show
    assert URL not in offered["push"]
    assert remotes == [(f"remote.{offered['push'][2]}.url", URL)]
    assert not any(a.startswith(("-f", "--force", "+"))
                   for a in offered["push"])
    config = (site.repo.path / ".git/config").read_text()
    assert TOKEN not in config and BASIC not in config


def test_a_remote_that_is_not_https_is_not_offered_the_token(site, watched):
    site.repo.git("remote", "set-url", "origin", str(site.remote))
    before = site.repo.git("for-each-ref")
    assert publish(site, PATH=watched.PATH).returncode == 0
    assert site.repo.git("for-each-ref") == before
    assert "index.html" in tree(site)
    calls = json.dumps(watched.calls())
    assert '"push"' in calls
    assert "extraHeader" not in calls and BASIC not in calls


def test_without_the_token_nothing_is_pushed(site):
    before = refs(site)
    result = publish(site, token=None)
    assert (result.returncode, result.stdout) == (1, "")
    assert result.stderr == (
        "git-cicd docs publish: no token: CICD_WRITE_TOKEN is not set (a "
        "git-cicd job holds it only when it declares the secret)\n")
    assert refs(site) == before


# ── Failures ───────────────────────────────────────────────────────────────

def test_a_refused_push_is_not_forced(site):
    """The branch moves after it was read: a git on PATH moves it when the
    site's commit is made, before the push."""
    assert publish(site).returncode == 0
    site.repo.write("tool/README.md", "# tool, again\n")
    real = shutil.which("git")
    wrapper = site.tmp / "bin" / "git"
    wrapper.parent.mkdir()
    wrapper.write_text(
        '#!/bin/sh\nif [ "$1" = commit-tree ]; then\n'
        f"    '{real}' -C '{site.remote}' update-ref refs/heads/gh-pages "
        f"refs/heads/trunk\nfi\nexec '{real}' \"$@\"\n")
    wrapper.chmod(0o755)
    result = publish(site, PATH=f"{wrapper.parent}{os.pathsep}"
                     f"{os.environ['PATH']}")
    assert (result.returncode, result.stdout) == (1, "")
    assert result.stderr.startswith(
        "git-cicd docs publish: could not push to gh-pages: ! [rejected]")
    assert result.stderr.count("\n") == 1
    assert git(site.remote, "rev-parse", "gh-pages") == git(
        site.remote, "rev-parse", "trunk")


def test_a_push_the_remote_declines(site):
    before = refs(site)
    hook = site.remote / "hooks" / "pre-receive"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\necho no >&2\nexit 1\n")
    hook.chmod(0o755)
    result = publish(site)
    assert result.returncode == 1
    assert "! [remote rejected]" in result.stderr
    assert refs(site) == before


def test_an_origin_that_cannot_be_read(site):
    # origin/HEAD is known, so the first read of the remote is the branch's
    site.repo.git("update-ref", "refs/remotes/origin/trunk", "HEAD")
    site.repo.git("symbolic-ref", "refs/remotes/origin/HEAD",
                  "refs/remotes/origin/trunk")
    shutil.move(site.remote, site.tmp / "moved.git")
    result = publish(site)
    assert result.returncode == 1
    assert result.stderr.startswith(
        "git-cicd docs publish: could not read gh-pages: fatal: ")
    assert result.stderr.count("\n") == 1


def test_no_origin(site):
    site.repo.git("remote", "remove", "origin")
    result = publish(site)
    assert result.returncode == 1
    assert result.stderr == ("git-cicd docs publish: this repository has no "
                             "origin remote\n")


def test_a_failing_step_publishes_nothing(site):
    before = refs(site)
    site.repo.script("ci/step.sh", "exit 3\n")
    write_config(site.repo, steps=["ci/step.sh"])
    result = publish(site)
    assert result.returncode == 1
    assert "step 1 (ci/step.sh) failed (exit 3)" in result.stderr
    assert refs(site) == before


def test_no_docs_section(site):
    site.repo.config({"jobs": {}})
    result = publish(site)
    assert result.returncode == 2
    assert "docs publish: the config has no docs section" in result.stderr


def test_markdown_missing(site, monkeypatch, capsys):
    import sys
    monkeypatch.setitem(sys.modules, "markdown", None)
    monkeypatch.setenv("CICD_WRITE_TOKEN", TOKEN)
    before = refs(site)
    assert git_cicd.main(["docs", "publish"]) == 2
    assert capsys.readouterr().err == git_cicd.DOCS_MARKDOWN_MISSING + "\n"
    assert refs(site) == before


@pytest.mark.parametrize("stderr,line", [
    ("remote: x\nerror: a  b\nfatal: c\n", "error: a b"),
    ("something\nelse\n", "else"),
    ("", "git gave no reason"),
])
def test_the_line_shown_of_gits_messages(stderr, line):
    assert git_cicd._git_reason(stderr) == line
