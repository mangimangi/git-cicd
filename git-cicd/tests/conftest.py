"""Shared fixtures for git-cicd tests."""

import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

# ROOT is the package directory (git-cicd/: the script, its templates, its
# tests); REPO_ROOT is the repository that holds it (.vendored/, .github/,
# ci/ and the repository's config stay there).
ROOT = Path(__file__).parent.parent
REPO_ROOT = ROOT.parent
SCRIPT = ROOT / "git-cicd"

# The marker installed_tools and its guard: a test that reads the tools
# installed under this repository's .vendored/ unmarked fails.
sys.path.insert(0, str(REPO_ROOT / "ci" / "pytest-plugins"))
import installed_tools  # noqa: E402, F401 - first, to see what is read below
import adapter_cases  # noqa: E402
pytest_plugins = ["installed_tools"]


def _import_extensionless(name, filename):
    """Import a script without .py extension as a Python module."""
    filepath = str(ROOT / filename)  # an absolute filename stays as it is
    loader = importlib.machinery.SourceFileLoader(name, filepath)
    spec = importlib.util.spec_from_loader(name, loader, origin=filepath)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = filepath
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


git_cicd = _import_extensionless("git_cicd", "git-cicd")


def adapter_module(kind, name, **given):
    """The file of an adapter as a module: the one git_cicd loaded and
    calls, so a test can read and replace what is in it."""
    git_cicd.ADAPTERS[kind].load(name, **given)
    return git_cicd.ADAPTERS[kind].modules[name, name]


github_actions = adapter_module("runner", "github-actions")
github_host = adapter_module("host", "github.com")
github_facts = adapter_module("facts", "github.com",
                              access=github_host.ADAPTER)



def answering(transport):
    """A stand-in for github_facts.github_transport made of `transport`, a
    function of the whole address and the headers that raises what cannot be
    reached."""
    def get(path, token):
        headers = github_host._github_headers(token)
        try:
            return transport(github_host.GITHUB_API + path, headers)
        except OSError as e:
            return None, git_cicd.hide(str(getattr(e, "reason", e)))
    return get


def answering_query(query):
    """The same for github_facts.github_query."""
    return lambda token, variables: answering(
        lambda url, headers: query(headers, variables))("", token)


# The workflow templates of the GitHub Actions runner.
WORKFLOW_TEMPLATES = ROOT / "runners" / "github-actions"


def register_host(monkeypatch, name, adapter):
    """Make `adapter` the one of the host `name`, as if its file were
    installed, for a test that needs a host of its own making."""
    hosts = git_cicd.ADAPTERS["host"]
    real = hosts.find
    monkeypatch.setattr(hosts, "find", lambda host, stated=None: adapter
                        if host == name else real(host, stated))


def register_facts(monkeypatch, name, facts):
    """Make `facts` the facts file of the host `name`, as if it and the host's
    adapter were installed."""
    real = git_cicd.facts_file
    monkeypatch.setattr(git_cicd, "facts_file", lambda address, root=None: (
        facts if (git_cicd.remote_location(address) or [""])[0] == name
        else real(address, root)))


# where git-vendored installs git-cicd in this repository
INSTALLED_SCRIPT = REPO_ROOT / ".vendored" / "pkg" / "git-cicd" / "git-cicd"


def own_tool_path():
    """The tool path this repository's own workflows are generated with.

    generate writes the path of the copy that runs it (tool_path), and this
    repository runs the installed release when there is one (rule 7): the
    copy under .vendored/pkg/git-cicd/ when installed, the package's script
    otherwise. The path is that copy's own tool_path, so the tests follow
    git-cicd's rule instead of stating where the tool is."""
    if INSTALLED_SCRIPT.is_file():
        installed = _import_extensionless("git_cicd_installed",
                                          INSTALLED_SCRIPT)
        return installed.tool_path(str(REPO_ROOT))
    return git_cicd.tool_path(str(REPO_ROOT))


def own_tool():
    """The git-cicd this repository's own workflows are generated with, as
    a module: the installed release when there is one (rule 7), the
    package's script otherwise. Its templates are the ones the committed
    workflows come from, so a test comparing them renders with it: a change
    to the package's templates reaches .github/workflows/ only once released
    and installed, as `verify` (run by the installed copy) checks."""
    if INSTALLED_SCRIPT.is_file():
        return _import_extensionless("git_cicd_installed", INSTALLED_SCRIPT)
    return git_cicd


def git(repo, *args):
    """Run git in repo, raise on failure, return stdout."""
    result = subprocess.run(["git", *args], cwd=repo, capture_output=True,
                            text=True)
    if result.returncode != 0:
        raise AssertionError(f"git {args} failed: {result.stderr}")
    return result.stdout.strip()


# gh or jq as a word of its own (not a path or part of a name)
GH_OR_JQ = re.compile(r"(?<![\w./-])(?:gh|jq)(?![\w./-])")


class Repo:
    """A temporary git repository with helpers to write files and commit."""

    # Whether run() checks what `generate` wrote for gh and jq: False for a
    # test that generates with the templates of an earlier release.
    own_templates = True

    def __init__(self, path):
        self.path = path
        git(path, "init", "-q", "-b", "main")
        git(path, "config", "user.email", "test@example.com")
        git(path, "config", "user.name", "Test")
        git(path, "config", "commit.gpgsign", "false")

    def write(self, rel, content="", executable=False):
        p = self.path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        if executable:
            p.chmod(0o755)
        return p

    def script(self, rel, body="exit 0\n"):
        """Write an executable shell script."""
        return self.write(rel, "#!/bin/sh\n" + body, executable=True)

    def config(self, data):
        return self.write(".vendored/configs/git-cicd.json",
                          json.dumps(data, indent=2) + "\n")

    def commit(self, message="commit"):
        git(self.path, "add", "-A")
        git(self.path, "commit", "-q", "--allow-empty", "-m", message)
        return git(self.path, "rev-parse", "HEAD")

    def git(self, *args):
        return git(self.path, *args)

    def install_tool(self, rel=".vendored/pkg/git-cicd"):
        """Copy the script, what it loads and its adapters into the
        repository, as the installer does. Return the tool path relative to the root."""
        dest = self.path / rel
        for adapters in ("runners", "facts"):
            shutil.copytree(ROOT / adapters, dest / adapters,
                            dirs_exist_ok=True)
        shutil.copy2(SCRIPT, dest / "git-cicd")
        adapter_cases.copy_shared(dest, "hosts")
        self.tool = dest / "git-cicd"
        return f"{rel}/git-cicd"

    def run(self, *args, env=None, cwd=None):
        """Run the git-cicd script as a subprocess in the repository (the
        installed copy when install_tool was called)."""
        run_env = os.environ.copy()
        for key in list(run_env):
            if key.startswith(("GITHUB_", "CICD_")):
                del run_env[key]
        if env:
            run_env.update(env)
        script = getattr(self, "tool", SCRIPT)
        result = subprocess.run([sys.executable, str(script), *args],
                                cwd=cwd or self.path, capture_output=True,
                                text=True, env=run_env)
        if args[:1] == ("generate",) and self.own_templates:
            # For every config of the suite: no workflow runs gh or jq.
            for path in self.path.glob(".github/workflows/git-cicd-*.yml"):
                assert not GH_OR_JQ.search(path.read_text()), path
        return result


def vendor_check(repo_path, base, branch):
    """Run the scratch repository's own `.vendored/check --base <base>` (its
    documented command) as the change from `branch` would be checked: with
    CICD_SOURCE_BRANCH and GITHUB_HEAD_REF set to that branch, and no other
    GITHUB_*, CICD_* or token variable from the caller's environment."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITHUB_", "CICD_")) and k not in TOKEN_NAMES}
    env["CICD_SOURCE_BRANCH"] = branch
    env["GITHUB_HEAD_REF"] = branch
    return subprocess.run([sys.executable, ".vendored/check", "--base", base],
                          cwd=repo_path, capture_output=True, text=True,
                          env=env)


def copy_committed_vendored(dest):
    """Copy `.vendored/` as this repository's HEAD commits it into dest."""
    archive = subprocess.run(["git", "archive", "HEAD", ".vendored"],
                             cwd=REPO_ROOT, capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(dest)], input=archive.stdout,
                   check=True)


# The token names no test may read from the caller's environment. ci/test.sh
# sets each to a sentinel value; the autouse fixture below removes them before
# every test, and tests/test_token_guard.py fails while one is set.
TOKEN_NAMES = ("CICD_WRITE_TOKEN", "CICD_READ_TOKEN", "GH_TOKEN",
               "GITHUB_TOKEN")


@pytest.fixture(autouse=True)
def no_tokens(monkeypatch):
    """Before every test, remove the tokens and every GITHUB_* and CICD_*
    variable the caller's environment holds (a test sets its own with
    monkeypatch), so no test passes locally and fails in CI, where Actions
    sets GITHUB_REPOSITORY, GITHUB_ACTIONS and the rest, or the other way
    round."""
    for key in TOKEN_NAMES:
        monkeypatch.delenv(key, raising=False)
    for key in list(os.environ):
        if key.startswith(("GITHUB_", "CICD_")):
            monkeypatch.delenv(key)


class ConnectionRefusedByTests(AssertionError):
    """A test tried to open a network connection."""


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """No test reaches the network: every IP connection made in the pytest
    process fails the test (git-cicd start's request is replaced at its one
    boundary, github_host.http_send). Local sockets (AF_UNIX) still work."""
    import socket
    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex

    def refuse(self, address, real):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            raise ConnectionRefusedByTests(
                f"a test tried to connect to {address!r}")
        return real(self, address)

    monkeypatch.setattr(socket.socket, "connect",
                        lambda self, a: refuse(self, a, real_connect))
    monkeypatch.setattr(socket.socket, "connect_ex",
                        lambda self, a: refuse(self, a, real_connect_ex))


@pytest.fixture
def repo(tmp_path, monkeypatch):
    path = tmp_path / "repo"
    path.mkdir()
    for key in list(os.environ):
        if key.startswith(("GITHUB_", "CICD_")):
            monkeypatch.delenv(key)
    monkeypatch.chdir(path)
    return Repo(path)


def copy_working_tree(dest):
    """Copy this repository's working tree into dest as git would commit it
    (tracked and untracked files not ignored; deleted files left out)."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "-co", "--exclude-standard"], cwd=REPO_ROOT,
        capture_output=True, check=True).stdout.decode().split("\0")
    for rel in sorted({rel for rel in listed if rel}):
        source = REPO_ROOT / rel
        if not source.is_file():
            continue
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


# ── Workspace check: covered repositories (moved from git-host 0.1.2) ───────

def source_git(*args, cwd=None):
    """git with no host config, for making covered repositories in tests."""
    env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull)
    return subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgsign=false", *args],
        cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout


class Source:
    """A git repository in tmp_path standing in for a covered repository.

    Its default branch is named trunk (not main), so the check is shown to
    read the default branch (HEAD) rather than a branch name.
    """

    def __init__(self, path):
        self.path = path
        self.url = str(path)
        path.mkdir(parents=True)
        source_git("init", "--quiet", "--initial-branch=trunk", cwd=path)

    def write(self, relpath, content):
        target = self.path / relpath
        target.parent.mkdir(parents=True, exist_ok=True)
        if not isinstance(content, str):
            content = json.dumps(content)
        target.write_text(content)
        return self

    def commit(self, message="commit"):
        source_git("add", "-A", cwd=self.path)
        source_git("commit", "--quiet", "--allow-empty", "-m", message,
                   cwd=self.path)
        return self


@pytest.fixture
def make_source(tmp_path):
    count = [0]

    def make(name=None):
        count[0] += 1
        return Source(tmp_path / "sources" / (name or f"source{count[0]}"))
    return make


@pytest.fixture
def git_urls(tmp_path, monkeypatch):
    """Let a test give a local repository a URL on a named host.

    git_urls(url, source) makes git fetch `url` from the source's path
    (url.<path>.insteadOf in a global config of the test's own), so the
    check sees the URL's host and git reads a local repository: no network.
    """
    config = tmp_path / "gitconfig"
    config.write_text("")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")

    def add(url, source):
        with config.open("a") as f:
            f.write(f'[url "{source.path}"]\n\tinsteadOf = {url}\n')
        return url
    return add
