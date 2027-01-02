"""git-docs publish: the site, built and pushed to a branch of origin.

No test reaches the network: origin is an https:// URL that git rewrites to a
local bare repository of the test's own (`url.<path>.insteadOf`). That the token reaches a host is shown by what git is
given in its environment, never against a live host.
"""

import base64
import json
import os
import shutil
import stat
import subprocess
from types import SimpleNamespace

import pytest

from tests.conftest import git, git_docs

TOKEN = "ghp_secret-token-value"
BASIC = base64.b64encode(f"x-access-token:{TOKEN}".encode()).decode()
URL = "https://github.com/acme/this.git"


def write_config(repo, **docs):
    repo.config({"title": "My tools", "packages": [package()], **docs})


def package(**fields):
    return {"name": "tool", "summary": "Does a thing.",
            "documents": ["tool/README.md", "tool/docs/guide.md"], **fields}


@pytest.fixture
def site(repo, tmp_path):
    """A repository with a config, on the branch `work`, whose origin
    is an https:// URL served from a bare repository with the default branch
    `trunk`."""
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
    result = site.repo.run("publish", *args, env=env)
    said = result.stdout + result.stderr
    assert TOKEN not in said and BASIC not in said
    return result


def refs(site):
    return git(site.remote, "for-each-ref", "--format=%(refname) %(objectname)")


def tree(site, rev="docs"):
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
    """{path: bytes} build writes."""
    out = site.tmp / "built"
    result = site.repo.run("build", "--out", str(out))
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
    head = git(site.remote, "rev-parse", "docs")
    source = site.repo.git("rev-parse", "--short", "HEAD")
    assert result.stdout == (f"published the site of {source} to docs "
                             f"({head[:12]})\n")
    assert git(site.remote, "rev-list", "--count", "docs") == "1"
    assert tree(site) == {**built(site), ".nojekyll": b""}
    assert ".git-docs" in tree(site)
    assert git(site.remote, "log", "-1", "--format=%an <%ae> %cn <%ce>",
               "docs") == ("git-docs <git-docs@invalid> "
                           "git-docs <git-docs@invalid>")


def test_a_second_publish_adds_one_commit(site):
    assert publish(site).returncode == 0
    first = git(site.remote, "rev-parse", "docs")
    assert "tool/docs/guide.html" in tree(site)
    write_config(site.repo, packages=[package(
        summary="Does more.", documents=["tool/README.md"])])
    site.repo.commit("change")
    assert publish(site).returncode == 0
    assert git(site.remote, "rev-parse", "docs^") == first
    assert git(site.remote, "rev-list", "--count", "docs") == "2"
    assert "tool/docs/guide.html" not in tree(site)
    assert b"Does more." in tree(site)["index.html"]


def test_an_unchanged_site_is_not_pushed(site):
    assert publish(site).returncode == 0
    before = refs(site)
    site.repo.commit("a commit the site does not show")
    result = publish(site)
    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout == ("nothing to publish: docs already holds "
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


# ── Two sites in one branch ────────────────────────────────────────────────

STATE = {"branch": "docs", "directory": "state"}
OLD_LIST = b"a site written by git-docs build\n"


def configure(site, documents=("tool/README.md", "tool/docs/guide.md"),
              pages=("a", "b"), state=STATE, **docs):
    """A config of two sites: the documents of the one, the pages of the
    other's tool."""
    site.repo.script("ci/state.sh", "".join(
        f"printf -- '---\\nname: {page}\\ndescription: D.\\n---\\n' "
        f'> "$1/{page}.md"\n' for page in pages))
    write_config(site.repo, packages=[package(documents=list(documents))],
                 state={"tools": [{"name": "t", "command": ["ci/state.sh"]}],
                        **state}, **docs)


def publish_state(site):
    result = site.repo.run("publish-state", env={"CICD_WRITE_TOKEN": TOKEN})
    assert TOKEN not in result.stdout + result.stderr
    return result


def count(site):
    return int(git(site.remote, "rev-list", "--count", "docs"))


def below(files, at):
    return {path: data for path, data in files.items() if path.startswith(at)}


def put(site, files, branch="docs"):
    """Commit files to a branch of the remote, as its whole content."""
    work = site.tmp / "work"
    git(site.tmp, "init", "-q", "-b", "x", str(work))
    for path, data in files.items():
        (work / path).parent.mkdir(parents=True, exist_ok=True)
        (work / path).write_bytes(data)
    git(work, "add", "-Af")
    git(work, "-c", "user.name=a", "-c", "user.email=a@b", "commit", "-qm",
        "by hand")
    git(work, "push", "-q", "-f", str(site.remote), f"x:{branch}")
    shutil.rmtree(work)


@pytest.mark.parametrize("docs_at,state_at", [
    (".", "state"), ("site", "state"), ("docs/site", ".")])
def test_each_site_replaces_only_its_own_files(site, docs_at, state_at):
    """Several publishes of each, in turns: a page added, a page removed."""
    def at(directory, path):
        return os.path.normpath(os.path.join(directory, path))

    def turn(run, mine, documents, pages):
        """One publish: one commit, and what changed is in `mine` alone."""
        configure(site, documents, pages, directory=docs_at,
                  state={"branch": "docs", "directory": state_at})
        before = tree(site) if count_before else {}
        result = run(site)
        assert result.returncode == 0, result.stderr
        after = tree(site)
        changed = {p for p in {*before, *after}
                   if before.get(p) != after.get(p)} - {".nojekyll"}
        listed = {at(mine, name) for commit in (before, after)
                  for name in commit.get(at(mine, ".git-docs"), b"")
                  .decode().split("\n")[1:-1]}
        assert changed and changed <= listed
        return after

    readme, guide = "tool/README.md", "tool/docs/guide.md"
    count_before = 0
    for run, mine, documents, pages in (
            (publish, docs_at, [readme], ["a"]),
            (publish_state, state_at, [readme], ["a"]),
            (publish, docs_at, [readme, guide], ["a", "b"]),
            (publish_state, state_at, [readme, guide], ["a", "b"]),
            (publish, docs_at, [guide], ["b"]),
            (publish_state, state_at, [guide], ["b"])):
        after = turn(run, mine, documents, pages)
        count_before += 1
        assert count(site) == count_before
    assert at(docs_at, "tool/docs/guide.html") in after
    assert at(docs_at, "tool/README.html") not in after
    assert at(state_at, "t/b.html") in after
    assert at(state_at, "t/a.html") not in after
    assert after[".nojekyll"] == b""
    for directory in (docs_at, state_at):
        assert at(directory, "index.html") in after


def test_what_others_put_in_the_branch_stays(site):
    put(site, {"CNAME": b"docs.example.com\n", "tool/mine.txt": b"x"})
    for documents in (["tool/README.md"], ["tool/docs/guide.md"]):
        configure(site, documents)
        assert publish(site).returncode == 0
        held = tree(site)
        assert held["CNAME"] == b"docs.example.com\n"
        assert held["tool/mine.txt"] == b"x"
    assert "tool/README.html" not in held


@pytest.mark.parametrize("first,second", [
    (publish, publish_state), (publish_state, publish)])
def test_a_branch_an_older_version_published(site, first, second):
    """It has the one line without a list: the whole branch was that site's.
    What it has no longer goes, the other site's directory stays, whichever
    of the two is published first. state/old.html is a page of a package that
    was named state."""
    put(site, {".git-docs": OLD_LIST, ".nojekyll": b"", "index.html": b"old",
               "gone/index.html": b"old", "state/old.html": b"old"})
    configure(site)
    assert first(site).returncode == 0
    assert ("gone/index.html" in tree(site)) is (first is publish_state)
    assert second(site).returncode == 0
    held = tree(site)
    state = below(held, "state/")
    assert {path: data for path, data in held.items() if path not in state} \
        == {**built(site), ".nojekyll": b""}
    assert sorted(state) == sorted(
        f"state/{name}" for name in
        state["state/.git-docs"].decode().split("\n")[1:-1])
    assert "state/t/a.html" in state


def test_another_sites_directory_without_a_list_stays(site):
    """A state site of an older version that was put there by hand."""
    put(site, {".git-docs": OLD_LIST, "gone.html": b"old",
               "state/.git-docs": OLD_LIST, "state/t/old.html": b"old"})
    configure(site)
    assert publish(site).returncode == 0
    assert "gone.html" not in tree(site)
    assert tree(site)["state/t/old.html"] == b"old"
    assert publish_state(site).returncode == 0
    assert "state/t/old.html" not in tree(site)
    assert "tool/README.html" in tree(site)


def test_a_place_that_was_the_other_sites(site):
    """The list of the reference site still names state/index.html, of a
    package that was named state, when the state site has written its own."""
    write_config(site.repo, packages=[package(name="state")])
    assert publish(site).returncode == 0
    assert "state/tool/README.html" in tree(site)
    configure(site)
    assert publish_state(site).returncode == 0
    mine = tree(site)["state/index.html"]
    assert publish(site).returncode == 0
    assert tree(site)["state/index.html"] == mine
    assert "state/tool/README.html" not in tree(site)


def test_the_state_goes_to_a_branch_of_its_own(site):
    configure(site, state={"branch": "site/state"})
    result = publish_state(site)
    assert result.returncode == 0, result.stderr
    assert "to site/state (" in result.stdout
    assert b"Repository state" in tree(site, "site/state")["index.html"]
    assert ".nojekyll" in tree(site, "site/state")
    assert "docs" not in git(site.remote, "branch", "--list", "docs")


# ── Refusals ───────────────────────────────────────────────────────────────

def test_the_default_branch_is_refused(site):
    before = refs(site)
    write_config(site.repo, branch="trunk")
    result = publish(site)
    assert result.returncode == 2
    assert result.stderr == (
        "git-docs publish: the branch trunk: refused: it is the "
        "repository's default branch (name another in the config's "
        "branch)\n")
    assert refs(site) == before


@pytest.mark.parametrize("env", [{}, {"CICD_TARGET_BRANCH": "work"}])
def test_the_branch_it_runs_on_is_refused(site, env):
    """Checked out, or, in a job whose checkout is detached, the branch
    CICD_TARGET_BRANCH names. Before the build: no command runs."""
    site.repo.script("ci/one.sh", "touch ran\n")
    write_config(site.repo, branch="work",
                 packages=[package(commands=[["ci/one.sh"]])])
    if env:
        site.repo.git("checkout", "-q", "--detach")
    before = refs(site)
    result = publish(site, **env)
    assert result.returncode == 2
    assert ("the branch work: refused: it is the branch this runs on"
            in result.stderr)
    assert refs(site) == before
    assert not (site.repo.path / "ran").exists()


def test_an_unreadable_default_branch_is_refused(site):
    before = refs(site)
    git(site.remote, "symbolic-ref", "HEAD", "refs/heads/gone")
    result = publish(site)
    assert result.returncode == 2
    assert result.stderr == (
        "git-docs publish: the branch docs: refused: could not "
        f"read the default branch of {URL}, so it could be the default "
        "branch\n")
    assert refs(site) == before


@pytest.mark.parametrize("branch,why", [
    ("trunk", "it is the repository's default branch"),
    ("work", "it is the branch this runs on")])
def test_publish_state_refuses_them_too(site, branch, why):
    before = refs(site)
    configure(site, state={"branch": branch})
    result = publish_state(site)
    assert (result.returncode, result.stdout) == (2, "")
    assert result.stderr == (
        f"git-docs publish-state: the branch {branch}: refused: {why} "
        "(name another in the config's state.branch)\n")
    assert refs(site) == before


def test_publish_state_without_a_branch(site):
    """The reference site's is not taken in its place."""
    before = refs(site)
    configure(site, state={"directory": "state"})
    result = publish_state(site)
    assert (result.returncode, result.stdout, result.stderr) == (
        2, "", "git-docs: publish-state: the config names no state.branch "
        "and no state.bucket, so there is nowhere to publish\n")
    assert refs(site) == before


def test_a_state_that_does_not_build_is_not_published(site):
    before = refs(site)
    configure(site, pages=())
    result = publish_state(site)
    assert (result.returncode, result.stdout) == (1, "")
    assert "it wrote no document" in result.stderr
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
        "git-docs publish: the branch docs: no token: CICD_WRITE_TOKEN is "
        "not set (a git-cicd job gets only the secrets that its include line "
        "grants in \"secrets\", or that a job of your own declares)\n")
    assert refs(site) == before


# ── Failures ───────────────────────────────────────────────────────────────

def test_a_branch_that_moves_is_read_again(site):
    """The branch moves after it was read, as when two sites are published at
    once: a git on PATH moves it when the site's commit is made, before the
    push. That is not forced, and the site is put on what is there now."""
    assert publish(site).returncode == 0
    site.repo.write("tool/README.md", "# tool, again\n")
    real = shutil.which("git")
    wrapper = site.tmp / "bin" / "git"
    wrapper.parent.mkdir()
    wrapper.write_text(
        '#!/bin/sh\nif [ "$1" = commit-tree ]; then\n'
        f"    '{real}' -C '{site.remote}' update-ref refs/heads/docs "
        f"refs/heads/trunk\nfi\nexec '{real}' \"$@\"\n")
    wrapper.chmod(0o755)
    result = publish(site, PATH=f"{wrapper.parent}{os.pathsep}"
                     f"{os.environ['PATH']}")
    assert (result.returncode, result.stderr) == (0, "")
    assert git(site.remote, "rev-parse", "docs^") == git(
        site.remote, "rev-parse", "trunk")
    # of trunk nothing is this site's, so all of it stays
    assert tree(site) == {**tree(site, "trunk"), **built(site),
                          ".nojekyll": b""}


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
        "git-docs publish: the branch docs: could not read docs: fatal: ")
    assert result.stderr.count("\n") == 1


def test_no_origin(site):
    site.repo.git("remote", "remove", "origin")
    result = publish(site)
    assert result.returncode == 1
    assert result.stderr == ("git-docs publish: the branch docs: this "
                             "repository has no origin remote\n")


def test_a_failing_command_publishes_nothing(site):
    before = refs(site)
    site.repo.script("ci/one.sh", "exit 3\n")
    write_config(site.repo, packages=[package(commands=[["ci/one.sh"]])])
    result = publish(site)
    assert result.returncode == 1
    assert "command 1 (ci/one.sh) failed (exit 3)" in result.stderr
    assert refs(site) == before


def test_markdown_missing(site, monkeypatch, capsys):
    import sys
    monkeypatch.setitem(sys.modules, "markdown", None)
    monkeypatch.setenv("CICD_WRITE_TOKEN", TOKEN)
    before = refs(site)
    assert git_docs.main(["publish"]) == 2
    assert capsys.readouterr().err == git_docs.DOCS_MARKDOWN_MISSING + "\n"
    assert refs(site) == before


@pytest.mark.parametrize("stderr,line", [
    ("remote: x\nerror: a  b\nfatal: c\n", "error: a b"),
    ("something\nelse\n", "else"),
    ("", "git gave no reason"),
])
def test_the_line_shown_of_gits_messages(stderr, line):
    assert git_docs._git_reason(stderr) == line
