"""Which files `files` selects: the matcher is shared/common.py's."""

import importlib.machinery
import importlib.util
import sys

import pytest

import git_semver
from tests.conftest import ROOT


def selects(pattern, path):
    return bool(git_semver.check_files_changed([path], [pattern]))


# Where the matcher git-semver had until 0.17.1 said the opposite.
CHANGED = [
    ("src/**/x/*.js", "src/q/x/a.js", True),
    ("src/**/x/*.js", "src/x/a.js", True),
    ("**/tests/**", "a/tests/b/c.py", True),
    ("**/tests/**", "tests/c.py", True),
    ("src/**/a*.py", "src/a/b/c.py", False),
    ("src/**/*/a.py", "src/q/w/a.py", True),
    ("[ab].py", "a.py", False),
    ("[ab].py", "[ab].py", True),
    ("docs/**", "docs", False),
]
SAME = [
    ("*.py", "foo.py", True), ("*.py", "foo.js", False),
    ("*.py", "src/foo.py", False), ("?.py", "a.py", True),
    ("?.py", "ab.py", False), ("Makefile", "Makefile", True),
    ("src/*.py", "src/foo.py", True), ("src/*.py", "src/sub/foo.py", False),
    ("src/**/*.py", "src/foo.py", True),
    ("src/**/*.py", "src/a/b/c/foo.py", True),
    ("src/**/*.py", "lib/foo.py", False), ("src/**", "src/any/here", True),
    ("**/*.py", "foo.py", True), ("**/*.py", "a/b/c.py", True),
    ("**", "any/path/file.txt", True),
]


@pytest.mark.parametrize("pattern,path,selected", CHANGED + SAME)
def test_files_selects(pattern, path, selected):
    assert selects(pattern, path) is selected


def test_a_pattern_selects_the_same_files_in_git_cicds_paths(monkeypatch):
    """One pattern, `paths` of a git-cicd job and `files` here."""
    path = str(ROOT.parent / "git-cicd" / "git-cicd")
    loader = importlib.machinery.SourceFileLoader("git_cicd_paths", path)
    git_cicd = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(loader.name, loader))
    monkeypatch.setitem(sys.modules, loader.name, git_cicd)
    monkeypatch.setattr("sys.dont_write_bytecode", True)
    loader.exec_module(git_cicd)
    cases = CHANGED + SAME
    files = sorted({path for _, path, _ in cases})
    for pattern in sorted({pattern for pattern, _, _ in cases}):
        config = git_cicd.validate_config({"jobs": {"a": {
            "on": ["open"], "branches": ["**"], "paths": [pattern],
            "steps": ["ci/test.sh"]}}}, str(ROOT.parent))
        assert [f for f in files if git_cicd.matches_any(
            config["jobs"]["a"]["paths"], f)] == [
                f for f, _ in git_semver.check_files_changed(
                    files, [pattern])], pattern


class TestCheckFilesChanged:
    def test_matching_files(self):
        changed = ["src/main.py", "README.md"]
        patterns = ["src/**/*.py"]
        matches = git_semver.check_files_changed(changed, patterns)
        assert len(matches) == 1
        assert matches[0] == ("src/main.py", "src/**/*.py")

    def test_no_matches(self):
        changed = ["README.md", "docs/guide.md"]
        patterns = ["src/**/*.py"]
        assert git_semver.check_files_changed(changed, patterns) == []

    def test_multiple_patterns(self):
        changed = ["src/app.py", "lib/util.js"]
        patterns = ["src/**/*.py", "lib/**/*.js"]
        matches = git_semver.check_files_changed(changed, patterns)
        assert len(matches) == 2

    def test_one_match_per_file(self):
        """A file matching multiple patterns should only appear once."""
        changed = ["src/main.py"]
        patterns = ["src/**/*.py", "**/*.py"]
        matches = git_semver.check_files_changed(changed, patterns)
        assert len(matches) == 1

    def test_empty_changed(self):
        assert git_semver.check_files_changed([], ["*.py"]) == []

    def test_empty_patterns(self):
        assert git_semver.check_files_changed(["foo.py"], []) == []
