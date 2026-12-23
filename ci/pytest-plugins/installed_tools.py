"""The marker `installed_tools`, and the guard that no test escapes it.

A test that reads what a release installs under this repository's .vendored/
(its tools, their jobs.json, manifests: everything but .vendored/configs/,
which is edited here) depends on the release installed, not only on the
source beside it. It is marked `installed_tools` (the test, or its module
with `pytestmark`), and ci/check-installed-tools.sh runs the marked tests in
a scratch copy of the repository with the commit under test installed.

The marker is not left to memory. Every suite's conftest.py loads this
plugin, which watches (sys.addaudithook) what each test reads, and fails a
test that reads the installed tools without the marker. It sees:

- a file opened or a directory listed under .vendored/, by the test, its
  fixtures, its module's import (then every test of the module counts) or a
  conftest.py's import (then every test of the suite counts);
- a command that names such a path in an argument;
- a command other than git started at the repository's root while a test
  runs: what it reads there cannot be seen, so it counts.

It does not see a bare existence check, nor a child of a child. What a
fixture of a wider scope reads counts for the test that set it up. The bats
tests cannot carry the marker: ci/tests/test_installed_tools.py refuses one
that names the installed tools.

A conftest.py imports this module itself, before anything it reads, and then
names it in pytest_plugins (PYTEST_DONT_REWRITE: so pytest does not warn that
it is imported already).
"""

import os
import re
import sys
from pathlib import Path

import pytest

MARKER = "installed_tools"
ROOT = str(Path(__file__).resolve().parent.parent.parent)
VENDORED = os.path.join(ROOT, ".vendored")
CONFIGS = os.path.join(VENDORED, "configs")

# Kept, so that a test replacing them changes nothing here.
_getcwd, _join, _normpath = os.getcwd, os.path.join, os.path.normpath
_fsdecode, _basename = os.fsdecode, os.path.basename


class Reads:
    """What was read, by who was running: the suite (a conftest.py's
    import), a module (its import) or the test that runs now."""

    def __init__(self):
        self.suite = set()
        self.modules = {}
        self.current = self.suite
        self.in_test = False


READS = Reads()


def under(path, directory):
    return path == directory or path.startswith(directory + os.sep)


def installed(path):
    return under(path, VENDORED) and not under(path, CONFIGS)


def note(path):
    if installed(path):
        READS.current.add(os.path.relpath(path, ROOT))


def command_reads(command, cwd):
    """Note what a command names, and one that runs at the root."""
    words = [_fsdecode(word) for word in
             ([command] if isinstance(command, (str, bytes, os.PathLike))
              else command)]
    cwd = _normpath(_join(_getcwd(), _fsdecode(cwd))) if cwd else _getcwd()
    is_git = bool(words) and _basename(words[0]) == "git"
    if is_git and "-C" in words[:-1]:
        cwd = _normpath(_join(cwd, words[words.index("-C") + 1]))
    for word in words:
        for part in re.split(r"[\s'\":=;]+", word):
            if part:
                note(_normpath(_join(cwd, part)))
    if READS.in_test and cwd == ROOT and not is_git:
        READS.current.add(f"a command at the root: {' '.join(words)[:80]}")


def watch(event, args):
    if event not in ("open", "os.listdir", "os.scandir", "subprocess.Popen"):
        return
    try:
        if event == "subprocess.Popen":
            command_reads(args[1], args[2])
        elif isinstance(args[0], (str, bytes, os.PathLike)):
            note(_normpath(_join(_getcwd(), _fsdecode(args[0]))))
    except (OSError, TypeError, ValueError):
        # the working directory is gone, or no path at all: the call itself
        # says so
        pass


sys.addaudithook(watch)


def pytest_configure(config):
    config.addinivalue_line(
        "markers", f"{MARKER}: reads what a release installs under "
        ".vendored/; ci/check-installed-tools.sh runs it with the commit "
        "under test installed")


@pytest.hookimpl(wrapper=True)
def pytest_make_collect_report(collector):
    if isinstance(collector, pytest.Module):
        READS.current = READS.modules.setdefault(collector.path, set())
    try:
        return (yield)
    finally:
        READS.current = READS.suite


@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item):
    READS.current, READS.in_test = set(), True
    try:
        return (yield)
    finally:
        # what runs between tests belongs to none
        READS.current, READS.in_test = set(), False


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    result = yield
    if item.get_closest_marker(MARKER) is None:
        read = READS.suite | READS.modules.get(item.path, set()) | READS.current
        if read:
            names = sorted(read)
            more = f" and {len(names) - 3} more" if len(names) > 3 else ""
            pytest.fail(
                f"{item.nodeid} reads the installed tools "
                f"({', '.join(names[:3])}{more}) and is not marked "
                f"{MARKER}: mark it (@pytest.mark.{MARKER}, or pytestmark "
                "when the module reads them), so that "
                "ci/check-installed-tools.sh runs it with the commit under "
                "test installed", pytrace=False)
    return result
