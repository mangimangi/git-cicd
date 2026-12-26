"""Suite-wide test setup.

Coverage of subprocess runs: ci/test.sh exports COVERAGE_PROCESS_START and
GIT_VENDORED_ROOT, and the .pth hook ci/setup.sh installs starts coverage in
any Python process that inherits them. A test that passes its own ``env=``
dict to subprocess would drop them, so that child's run would silently not be
counted. This wraps ``subprocess.Popen`` (which ``run``, ``call`` and
``check_output`` all use) to copy those variables into such an env when the
test did not set them itself.

Tokens: no test may read a token from the ambient environment. In CI the
job's environment holds real secrets (CICD_WRITE_TOKEN, CICD_READ_TOKEN,
VENDOR_PAT), and a failed assertion that compares against one prints part of
it, which GitHub does not mask. So CICD_WRITE_TOKEN, CICD_READ_TOKEN,
VENDOR_PAT, GH_TOKEN and GITHUB_TOKEN are removed from os.environ when
this file is imported (before collection and any session fixture), and again
before every test by an autouse fixture; a test that needs one sets a fake
value with monkeypatch. The override variable VENDORED_OVERRIDES is unset
the same way.

Network: every test runs with GIT_ALLOW_PROTOCOL=file, so git reads only
local repositories (the ``vendor_repo`` fixture's file:// URLs) and a test
that would reach a real host fails.

Current directory: every test starts in an empty directory of its own, so
nothing of this checkout (its .vendored/, its manifests) is read by a test
that did not set it up.

CI marker: GITHUB_ACTIONS is set in CI, and the installer's --pr mode refuses
to run there without a write token and prints an error in the form a run's
page shows. Each test starts without it, so a test behaves the same locally and
in CI; a test of the CI behaviour sets it.
"""

import importlib.machinery
import json
import os
import shutil
import subprocess
import sys
import types
import weakref
from pathlib import Path

import pytest

# The marker installed_tools and its guard: a test that reads the tools
# installed under this repository's .vendored/ unmarked fails.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ci" / "pytest-plugins"))
import installed_tools  # noqa: E402, F401 - first, to see what is read below
import adapter_cases  # noqa: E402
pytest_plugins = ["installed_tools"]

TOKEN_ENV_VARS = ("CICD_WRITE_TOKEN", "CICD_READ_TOKEN", "VENDOR_PAT",
                  "GH_TOKEN", "GITHUB_TOKEN")
OVERRIDE_ENV_VARS = ("VENDORED_OVERRIDES",)


def clear_token_env():
    """Remove every token variable from os.environ."""
    for name in TOKEN_ENV_VARS:
        os.environ.pop(name, None)


clear_token_env()

# The scripts the tests load with SourceFileLoader (not in sys.modules), so
# the per-test reset below reaches every loaded copy.
_LOADED_SCRIPTS = weakref.WeakSet()
_original_exec_module = importlib.machinery.SourceFileLoader.exec_module


def _exec_module(self, module):
    _LOADED_SCRIPTS.add(module)
    return _original_exec_module(self, module)


importlib.machinery.SourceFileLoader.exec_module = _exec_module


def _loaded_scripts():
    """Every loaded copy of a script, with the installer that `check` and
    `remove` read from its text (their load_installer)."""
    found = [*_LOADED_SCRIPTS, *sys.modules.values()]
    return found + [module.install for module in found if isinstance(
        getattr(module, "install", None), types.ModuleType)]


@pytest.fixture(autouse=True)
def _no_ambient_tokens(monkeypatch):
    """Each test starts with no token variable set."""
    for name in TOKEN_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    # No override from the caller's shell.
    for name in OVERRIDE_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    # The URLs read without the token's header are remembered for one run
    # (gcd-2354.1): each test starts as a new process would, in every
    # loaded copy of the installer.
    for module in _loaded_scripts():
        refused = getattr(module, "_HEADER_REFUSED", None)
        if isinstance(refused, set):
            refused.clear()
    _file_vendors_have_a_host(monkeypatch)
    # git may only read local repositories: a test that would reach a real
    # host (an owner/repo shorthand means github.com) fails instead.
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")


def _file_vendors_have_a_host(monkeypatch):
    """The suite's vendors and origins are local repositories, or behind a
    server on this machine. They stand for ones on github.com: in every loaded
    copy of the installer an address is taken as if the repository's config
    stated that for its host. on_a_host does the same for one that is run as a
    process. A test of a host without an adapter, or of an address without a
    host, asks for the fixture `hosts_as_they_are`."""
    for module in _loaded_scripts():
        common = getattr(module, "common", None)
        real = getattr(common, "stated_host", None)
        if callable(real) and getattr(module, "OWN_CONFIG", None):
            real = getattr(real, "real", real)

            def stated(root, config, address, real=real):
                return real(root, config, address) or "github.com"
            stated.real = real
            monkeypatch.setattr(common, "stated_host", stated)


@pytest.fixture
def hosts_as_they_are(monkeypatch):
    """A host is what the address and the config say, as outside the tests."""
    for module in _loaded_scripts():
        common = getattr(module, "common", None)
        real = getattr(getattr(common, "stated_host", None), "real", None)
        if real:
            monkeypatch.setattr(common, "stated_host", real)


@pytest.fixture(autouse=True)
def _empty_cwd(monkeypatch, tmp_path_factory):
    """Each test starts in an empty current directory of its own."""
    monkeypatch.chdir(tmp_path_factory.mktemp("cwd"))


def printed(capsys):
    """All that was printed: what goes to stdout, then what goes to stderr
    (outside a run of the host's CI an error or a warning goes there)."""
    captured = capsys.readouterr()
    return captured.out + captured.err


COVERAGE_ENV_VARS = ("COVERAGE_PROCESS_START", "GIT_VENDORED_ROOT", "COVERAGE_RCFILE")


def with_coverage_env(env):
    """Return ``env`` with the coverage variables from os.environ added."""
    if env is None:
        return None
    merged = dict(env)
    for name in COVERAGE_ENV_VARS:
        if name in os.environ and name not in merged:
            merged[name] = os.environ[name]
    return merged


_original_popen_init = subprocess.Popen.__init__


def _popen_init(self, *args, **kwargs):
    if kwargs.get("env") is not None:
        kwargs["env"] = with_coverage_env(kwargs["env"])
    _original_popen_init(self, *args, **kwargs)


subprocess.Popen.__init__ = _popen_init


def on_a_host(path, server=None):
    """State in the repository at `path` that its own host is an instance of
    github.com, for an installer that is run as a process: for the addresses
    without a host, as its origin is, or for the ones at `server`, which its
    origin then is."""
    config = Path(path) / ".vendored/configs/git-vendored.json"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text('{"host": "github.com"}\n')
    if server:
        subprocess.run(["git", "-C", str(path), "remote", "add", "origin",
                        f"{server}/own.git"], check=True)


# ── Local git repositories used as vendors ────────────────────────────────

GIT_ISOLATION_ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

# git-vendored is the package git-vendored/ of mangimangi/git-cicd: PACKAGE is
# its directory, REPO_ROOT the repository holding it (its .vendored/, its
# configs, the git-cicd package beside it).
PACKAGE = Path(__file__).resolve().parent.parent
REPO_ROOT = PACKAGE.parent


def released_commit(version):
    """The commit of this repository that is git-vendored's release `version`.

    git-vendored's releases before 0.5.0 were tagged vX.Y.Z in
    mangimangi/git-vendored; that history was brought into this repository
    under git-vendored/ (gcd-ab12.1), where the root vX.Y.Z tags are
    git-cicd's. Each such release is the first commit whose
    git-vendored/VERSION reads `version` (each was the squash-merged pull
    request that raised it, the commit the old tag named). None when the
    history is not in this checkout (a shallow clone).

    --full-history: the brought history joins this repository's through a
    merge that changes no file (5b719d6), and git log's default history
    simplification follows only that merge's TREESAME first parent, so
    without it the log lists none of the pre-move releases.
    """
    log = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "log", "--reverse", "--full-history",
         "--format=%H", "HEAD", "--", "git-vendored/VERSION"],
        capture_output=True, text=True)
    for commit in log.stdout.split():
        shown = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "show",
             f"{commit}:git-vendored/VERSION"],
            capture_output=True, text=True)
        if shown.returncode == 0 and shown.stdout.strip() == version:
            return commit
    return None


class VendorRepo:
    """A local git repository used as a vendor, addressed by a file:// URL.

    Nothing reaches the network: the installer and the tests read it with git the way they would read a vendor on any host.
    """

    def __init__(self, path):
        self.path = path
        self.url = path.as_uri()
        path.mkdir(parents=True)
        self.git("init", "-q", "-b", "main")

    def git(self, *args):
        env = dict(os.environ, **GIT_ISOLATION_ENV)
        result = subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t",
             "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
            cwd=str(self.path), capture_output=True, text=True, env=env,
        )
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    def write(self, relpath, content, mode=None):
        target = self.path / relpath
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content)
        if mode is not None:
            target.chmod(mode)
        return target

    def remove(self, relpath):
        self.git("rm", "-q", "-r", relpath)

    def commit(self, message="change"):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.rev("HEAD")

    def tag(self, name, annotated=False, ref="HEAD"):
        """Tag `ref`; returns the commit the tag points at."""
        if annotated:
            self.git("tag", "-a", name, "-m", name, ref)
        else:
            self.git("tag", name, ref)
        return self.rev(f"{name}^{{commit}}")

    def move_tag(self, name, ref="HEAD"):
        self.git("tag", "-f", name, ref)
        return self.rev(f"{name}^{{commit}}")

    def rev(self, ref):
        return self.git("rev-parse", ref)


@pytest.fixture
def vendor_repo(tmp_path_factory, monkeypatch):
    """Factory for local git vendor repositories (file:// URLs).

    Also isolates every git command the test runs from the user's and the
    system's git config.
    """
    for key, value in GIT_ISOLATION_ENV.items():
        monkeypatch.setenv(key, value)
    base = tmp_path_factory.mktemp("vendors")

    def _make(name="tool"):
        return VendorRepo(base / name)
    return _make


def install_json(*files, **fields):
    """An install.json: `files` as (from, to) or (from, to, True for
    executable), by default tool.sh in the vendor's directory; `fields` are
    its other fields."""
    files = files or (("tool.sh", ".vendored/pkg/{vendor}/tool.sh"),)
    return json.dumps({"files": [
        {"from": f[0], "to": f[1], **({"executable": True} if f[2:] else {})}
        for f in files], **fields}, indent=2) + "\n"


# What git-vendored ships, as its directory in its repository holds it.
GIT_VENDORED_FILES = ("install.json", "git-host.requires.json", "VERSION",
                      "templates")


def install_common(repository):
    """Put the shared helpers and the adapters where git-vendored's install puts them, for a
    test that copies single commands into a repository."""
    package = repository / ".vendored/pkg/git-vendored"
    adapter_cases.copy_shared(package)


def copy_git_vendored(dest):
    """This checkout's git-vendored, as a repository holds it, at `dest`,
    with shared/ beside it."""
    adapter_cases.copy_shared(dest.parent / "shared")
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    for name in GIT_VENDORED_FILES:
        if (PACKAGE / name).is_dir():
            shutil.copytree(PACKAGE / name, dest / name,
                            ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy(PACKAGE / name, dest / name)


def labels_file(**versions):
    """A release-labels.json (format 1).

    {tag: [(name, reason, fixed_in, commit)]}, as git-semver writes it.
    """
    return json.dumps({"format": 1, "versions": {
        tag: [{"name": n, "reason": r, "date": "2026-11-28", "commit": c,
               "fixed_in": f} for n, r, f, c in labels]
        for tag, labels in versions.items()}})


# ── A repository with packages ────────────────────────────────────────────

def make_suite(vendor_repo, packages=("a", "b"), versions=("1.0.0",),
               root=True, name="suite"):
    """A repository with packages and, when `root`, a root vendor.

    Each package <p> has <p>/install.json and <p>/tool.sh; the root has
    install.json and tool.sh. `versions` is a sequence of commits, each
    either a version (every series is tagged at it) or a dict
    {series: version} ("" for the root) tagging only those series. Returns
    the VendorRepo.
    """
    repo = vendor_repo(name)
    series = ([""] if root else []) + list(packages)
    for step in versions:
        tagged = step if isinstance(step, dict) else {s: step for s in series}
        for s in series:
            where = f"{s}/" if s else ""
            repo.write(f"{where}install.json", install_json())
            version = tagged.get(s)
            if version is not None:
                repo.write(f"{where}tool.sh", f"echo {s or 'root'} {version}\n")
        repo.commit(str(step))
        for s, version in tagged.items():
            repo.tag(f"{s}/v{version}" if s else f"v{version}")
    return repo
