"""An install from before the packages is refused, with nothing changed
(gcd-4051).

git-vendored, git-semver and git-cicd are installed only as the packages of
mangimangi/git-cicd. A vendor registered to a repository they were released
from before (mangimangi/git-vendored, mangimangi/git-semver,
mangimangi/git-host: retired) or to the root of mangimangi/git-cicd, and a
git-vendored that is installed but not registered, stop the run in one line
naming the state and the remedy. Every run here is .vendored/install as a
program with a `git` first on PATH that records each call, so a test shows
no repository was read; nothing reaches the network.
"""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
INSTALL = ROOT / "templates" / "install"


def _load():
    loader = importlib.machinery.SourceFileLoader("vendored_install_refused",
                                                  str(INSTALL))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(INSTALL)
    loader.exec_module(module)
    return module


inst = _load()

REMEDY = ("Remove the registration, if there is one, and bootstrap from "
          "mangimangi/git-cicd (git-vendored's README, \"An install that is "
          "refused\")")
ROOT_STATE = ("the root of mangimangi/git-cicd, which is installed only by "
              "package")
PACKAGE = {"repo": "mangimangi/git-cicd", "package": "git-vendored"}


def retired(name):
    return f"the retired repository mangimangi/{name}"


@pytest.fixture
def adopter(tmp_path, monkeypatch):
    """cwd: git-vendored installed (this commit's .vendored/install)."""
    path = tmp_path / "adopter"
    (path / ".vendored" / "manifests").mkdir(parents=True)
    (path / ".vendored" / "configs").mkdir()
    (path / ".vendored" / "config.json").write_text('{"vendors": {}}\n')
    (path / ".vendored" / "install").write_text(INSTALL.read_text())
    (path / ".vendored/manifests/git-vendored.version").write_text("0.7.7\n")
    stubs = tmp_path / "bin"
    stubs.mkdir()
    (stubs / "git").write_text(
        f'#!/bin/sh\necho "$@" >> "{tmp_path}/git.log"\nexit 1\n')
    (stubs / "git").chmod(0o755)
    monkeypatch.setenv("PATH", f"{stubs}{os.pathsep}{os.environ['PATH']}")
    for name in ("GIT_VENDORED_HANDOVER", "VENDORED_OVERRIDES",
                 "VENDORED_VENDOR", "VENDORED_VERSION", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(path)
    return path


@pytest.fixture
def handed_over(monkeypatch):
    """The run the handover starts (or one at the latest version): with
    git-vendored registered to its package, `all` first reads that package's
    tags, and the installer it ends in is the one that refuses."""
    monkeypatch.setenv("GIT_VENDORED_HANDOVER", "0.8.0")


def register(path, name, registry):
    (path / f".vendored/manifests/{name}.registry").write_text(
        json.dumps(registry) + "\n")
    (path / f".vendored/configs/{name}.json").write_text("{}\n")


def tree(path):
    return {str(p.relative_to(path)): p.read_bytes() if p.is_file() else None
            for p in sorted(path.rglob("*"))}


def refused(path, *args):
    """The one line `.vendored/install <args>` stops with, having changed
    nothing and run no git."""
    before = tree(path)
    result = subprocess.run([sys.executable, ".vendored/install", *args],
                            cwd=str(path), capture_output=True, text=True,
                            timeout=60)
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stderr == ""
    assert tree(path) == before
    assert not (path.parent / "git.log").exists()
    lines = result.stdout.splitlines()
    assert len(lines) == 1, result.stdout
    return lines[0]


def line(state):
    return f"::error::{state}. Nothing was changed. {REMEDY}"


class TestRegistered:
    @pytest.mark.parametrize("target", [
        "all", "git-vendored", "mangimangi/git-vendored",
        "mangimangi/git-cicd:git-vendored"])
    @pytest.mark.parametrize("package", [{}, {"package": "git-vendored"}])
    def test_git_vendored_to_its_retired_repository(self, adopter, target,
                                                    package):
        register(adopter, "git-vendored",
                 {"repo": "mangimangi/git-vendored", **package})
        assert refused(adopter, target) == line(
            f"git-vendored is registered to {retired('git-vendored')}")

    @pytest.mark.parametrize("name", ["git-semver", "git-host"])
    def test_another_vendor(self, adopter, handed_over, name):
        register(adopter, "git-vendored", PACKAGE)
        register(adopter, name, {"repo": f"git@github.com:mangimangi/{name}"})
        want = line(f"{name} is registered to {retired(name)}")
        for target in ("all", name, f"mangimangi/git-cicd:{name}"):
            assert refused(adopter, target) == want

    @pytest.mark.parametrize("target", ["all", "git-cicd",
                                        "mangimangi/git-cicd",
                                        "mangimangi/git-cicd:git-cicd"])
    def test_the_root_of_git_cicd(self, adopter, handed_over, target):
        register(adopter, "git-vendored", PACKAGE)
        register(adopter, "git-cicd", {"repo": "mangimangi/git-cicd"})
        assert refused(adopter, target) == line(
            f"git-cicd is registered to {ROOT_STATE}")

    def test_all_names_every_one_in_one_line(self, adopter):
        register(adopter, "git-semver", {"repo": "mangimangi/git-semver"})
        register(adopter, "git-cicd", {"repo": "mangimangi/git-cicd"})
        assert refused(adopter, "all") == line(
            f"git-cicd is registered to {ROOT_STATE}; git-semver is "
            f"registered to {retired('git-semver')}; git-vendored is "
            "installed but not registered")

class TestNotRegistered:
    STATE = "git-vendored is installed but not registered"

    @pytest.mark.parametrize("target", ["all", "git-vendored",
                                        "mangimangi/git-cicd:git-vendored"])
    def test_refused(self, adopter, target):
        assert refused(adopter, target) == line(self.STATE)

    def test_only_the_version_manifest(self, adopter, monkeypatch, capsys):
        (adopter / ".vendored/install").unlink()
        with pytest.raises(SystemExit) as exc_info:
            inst.refuse_unsupported("all", {})
        assert exc_info.value.code == 1
        assert capsys.readouterr().out == line(self.STATE) + "\n"

    def test_not_installed(self, adopter):
        (adopter / ".vendored/install").unlink()
        (adopter / ".vendored/manifests/git-vendored.version").unlink()
        assert inst.refuse_unsupported("all", {}) is None

    def test_registered_under_another_name(self, adopter):
        assert inst.refuse_unsupported("all", {"gv": PACKAGE}) is None

    def test_a_run_for_another_vendor_goes_on(self, adopter):
        vendors = {"tool": {"repo": "o/tool"},
                   "git-semver": {"repo": "mangimangi/git-semver"}}
        assert inst.refuse_unsupported("tool", vendors) is None
        assert inst.refuse_unsupported("o/tool", vendors) is None
        assert inst.refuse_unsupported("o/new:pkg", vendors) is None
        assert inst.refuse_unsupported("unknown", vendors) is None


class TestConfigJson:
    """.vendored/config.json, the vendor list of older installs."""

    def write(self, adopter, text):
        (adopter / ".vendored/config.json").write_text(text)

    @pytest.mark.parametrize("target", ["all", "git-vendored", "git-semver",
                                        "o/new"])
    def test_one_that_lists_vendors(self, adopter, handed_over, target):
        register(adopter, "git-vendored", PACKAGE)
        self.write(adopter, json.dumps(
            {"vendors": {"tool": {"repo": "o/tool"}, "a": {}}}))
        assert refused(adopter, target) == line(
            ".vendored/config.json lists vendors (a, tool), a registry no "
            "longer read")

    def test_the_line(self, adopter, capsys):
        self.write(adopter, json.dumps({"vendors": {"tool": {}}}))
        with pytest.raises(SystemExit) as exc_info:
            inst.refuse_unsupported("tool", {"git-vendored": PACKAGE})
        assert exc_info.value.code == 1
        assert capsys.readouterr().out == line(
            ".vendored/config.json lists vendors (tool), a registry no "
            "longer read") + "\n"

    def test_a_repository_registered_only_there(self, adopter):
        self.write(adopter, json.dumps(
            {"vendors": {"git-vendored": PACKAGE}}))
        assert refused(adopter, "all") == line(
            "git-vendored is installed but not registered; "
            ".vendored/config.json lists vendors (git-vendored), a registry "
            "no longer read")

    @pytest.mark.parametrize("text", [
        None, "{}", '{"vendors": {}}', '{"vendors": null, "x": 1}', "[]",
        '{"vendors": ["tool"]}', "not json"])
    def test_one_that_lists_none_is_ignored(self, adopter, text):
        path = adopter / ".vendored/config.json"
        path.unlink()
        if text is not None:
            path.write_text(text)
        assert inst.refuse_unsupported("all", {"git-vendored": PACKAGE}) \
            is None
        assert (path.read_text() if path.exists() else None) == text


class TestSources:
    @pytest.mark.parametrize("name", ["git-vendored", "git-semver",
                                      "git-host"])
    def test_adding_from_a_retired_repository(self, adopter, name):
        register(adopter, "git-vendored", PACKAGE)
        target = f"https://github.com/mangimangi/{name}.git"
        assert refused(adopter, target, "--name", "x") == line(
            f"{target} is {retired(name)}")

    def test_adding_the_root_of_git_cicd(self, adopter):
        register(adopter, "git-vendored", PACKAGE)
        assert refused(adopter, "mangimangi/git-cicd") == line(
            f"mangimangi/git-cicd is {ROOT_STATE}")

    @pytest.mark.parametrize("repo", [
        "mangimangi/git-semver", "Mangimangi/Git-Semver",
        "https://github.com/mangimangi/git-semver.git/",
        "https://x:y@github.com/mangimangi/git-semver",
        "ssh://git@github.com:22/mangimangi/git-semver",
        "git://github.com/mangimangi/git-semver",
        "git@github.com:mangimangi/git-semver.git",
        "github.com:mangimangi/git-semver"])
    def test_every_spelling(self, repo):
        assert inst.refused_source(repo) == retired("git-semver")
        assert inst.refused_source(repo, "git-semver") == \
            retired("git-semver")

    @pytest.mark.parametrize("repo, package", [
        ("mangimangi/git-cicd", "git-semver"), ("mangimangi/pearls", None),
        ("someone/git-semver", None), (None, None),
        ("file:///srv/mangimangi/git-semver", None),
        ("https://gitlab.com/mangimangi/git-semver", None)])
    def test_other_sources(self, repo, package):
        assert inst.refused_source(repo, package) is None

    def test_a_missing_dependency_is_not_installed_from_one(
            self, adopter, monkeypatch, capsys):
        """Refused before any missing dependency is installed."""
        added = []
        monkeypatch.setattr(inst, "install_new_vendor",
                            lambda *a, **k: added.append(a))
        with pytest.raises(SystemExit) as exc_info:
            inst.resolve_deps({"a": {"repo": "o/a"}, "git-semver": {
                "repo": "mangimangi/git-semver"}}, "", "install")
        assert exc_info.value.code == 1
        assert added == []
        assert capsys.readouterr().out == (
            "::error::Dependency 'git-semver' names "
            f"{retired('git-semver')}; it was not installed. {REMEDY}\n")


class TestHandover:
    @pytest.mark.parametrize("registry", [
        None, {"repo": "mangimangi/git-vendored"},
        {"repo": "mangimangi/git-cicd"}])
    def test_none_and_nothing_read(self, adopter, monkeypatch, registry):
        if registry:
            register(adopter, "git-vendored", registry)
        monkeypatch.setattr(inst, "__file__",
                            str(adopter / ".vendored/install"))
        assert inst.handover(["all"]) is None
        assert not (adopter.parent / "git.log").exists()


def test_install_sh_says_the_same_of_a_source(adopter):
    """install.sh's refused_source (bash) and templates/install's agree."""
    text = (ROOT / "install.sh").read_text()
    start = text.index("refused_source() {")
    function = text[start:text.index("\n}\n", start) + 3]
    for repo in ("mangimangi/git-vendored", "Mangimangi/git-host/",
                 "https://github.com/mangimangi/git-semver.git",
                 "git@github.com:mangimangi/git-cicd.git", "o/r",
                 "mangimangi/git-cicd", "file:///mangimangi/git-semver"):
        for package in ("", "git-vendored"):
            result = subprocess.run(
                ["bash", "-c", function + 'refused_source "$1" "$2"', "-",
                 repo, package], capture_output=True, text=True, check=True)
            assert result.stdout.strip() == \
                (inst.refused_source(repo, package) or ""), repo
