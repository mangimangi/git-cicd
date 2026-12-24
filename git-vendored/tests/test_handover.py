"""The update hands over to the target git-vendored before installing.

The installed .vendored/install, run for the normal update (`all`, or
git-vendored by name or repo), resolves the target git-vendored through git
and runs that version's templates/install with the same arguments, so a
defect in the installed installer proper cannot stop the update.

git-vendored here is a local repository (the ``vendor_repo`` fixture's
file:// URLs): nothing reaches the network and no real token is read.
"""

import base64
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from conftest import REPO_ROOT, labels_file, printed, released_commit

ROOT = Path(__file__).resolve().parent.parent
INSTALL = ROOT / "templates" / "install"


def _load():
    loader = importlib.machinery.SourceFileLoader("vendored_install_handover",
                                                  str(INSTALL))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(INSTALL)
    loader.exec_module(module)
    return module


inst = _load()

SENTINEL = "sentinel-token-deff"

# A stand-in for the target version's templates/install: records its argv,
# cwd and the handover variable, and exits with HANDOVER_TEST_EXIT.
RECORDER = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["HANDOVER_TEST_LOG"], "w") as f:
    json.dump({"argv": sys.argv[1:], "cwd": os.getcwd(),
               "handover": os.environ.get("GIT_VENDORED_HANDOVER"),
               "script": os.path.abspath(__file__)}, f)
sys.exit(int(os.environ.get("HANDOVER_TEST_EXIT", "0")))
"""


@pytest.fixture
def adopter(tmp_path, monkeypatch):
    """cwd: a repository with git-vendored installed at 0.0.1."""
    path = tmp_path / "adopter"
    (path / ".vendored" / "manifests").mkdir(parents=True)
    (path / ".vendored" / "configs").mkdir()
    (path / ".vendored" / "install").write_text("# installed\n")
    (path / ".vendored" / "manifests" / "git-vendored.version").write_text(
        "0.0.1\n")
    monkeypatch.chdir(path)
    # The running module is the installed .vendored/install.
    monkeypatch.setattr(inst, "__file__", str(path / ".vendored" / "install"))
    monkeypatch.setenv("HANDOVER_TEST_LOG", str(tmp_path / "handover.json"))
    monkeypatch.delenv(inst.HANDOVER_ENV, raising=False)
    monkeypatch.delenv("VENDORED_VENDOR", raising=False)
    monkeypatch.delenv("VENDORED_VERSION", raising=False)
    return path


@pytest.fixture
def gv(vendor_repo, adopter):
    """A git-vendored repo tagged v0.0.1 and v0.2.0, registered in adopter."""
    repo = vendor_repo("git-vendored")
    repo.write("templates/install", RECORDER)
    repo.commit("one")
    repo.tag("v0.0.1")
    repo.commit("two")
    repo.tag("v0.2.0", annotated=True)
    repo.tag("v0.10.0-rc1")
    repo.tag("latest")
    repo.tag("component/v9.0.0")
    register(adopter, repo.url)
    return repo


def register(adopter, repo, **fields):
    registry = {"repo": repo, **fields}
    (adopter / ".vendored" / "manifests" / "git-vendored.registry").write_text(
        json.dumps(registry))


def log(adopter):
    path = Path(os.environ["HANDOVER_TEST_LOG"])
    return json.loads(path.read_text()) if path.exists() else None


def spy_run(monkeypatch):
    calls = []
    real = subprocess.run

    def spy(cmd, *args, **kwargs):
        calls.append((cmd, kwargs.get("env")))
        return real(cmd, *args, **kwargs)
    monkeypatch.setattr(inst.subprocess, "run", spy)
    return calls


def spy_mkdtemp(monkeypatch):
    made = []
    real = tempfile.mkdtemp

    def spy(*args, **kwargs):
        path = real(*args, **kwargs)
        made.append(path)
        return path
    monkeypatch.setattr(inst.tempfile, "mkdtemp", spy)
    return made


def run_handover(argv):
    with pytest.raises(SystemExit) as exc_info:
        inst.handover(argv)
    return exc_info.value.code


# ── when it hands over ────────────────────────────────────────────────────

class TestHandsOver:
    def test_all_hands_over_to_latest_with_same_argv(self, gv, adopter,
                                                     monkeypatch, capsys):
        made = spy_mkdtemp(monkeypatch)
        argv = ["all", "--pr", "--name", "x", "--force"]
        assert run_handover(argv) == 0
        rec = log(adopter)
        assert rec["argv"] == argv
        assert rec["handover"] == "0.2.0"
        assert os.path.realpath(rec["cwd"]) == os.path.realpath(adopter)
        # One scratch to read the labels, one checkout; both removed.
        assert len(made) == 2
        assert os.path.basename(made[0]).startswith("gv-labels-")
        checkout = made[1]
        assert os.path.basename(checkout).startswith("gv-handover-")
        assert rec["script"] == os.path.join(checkout, "templates", "install")
        assert not os.path.realpath(checkout).startswith(
            os.path.realpath(adopter))
        assert not any(os.path.exists(p) for p in made)
        assert "0.0.1 -> 0.2.0" in capsys.readouterr().out

    def test_git_vendored_by_name(self, gv, adopter):
        assert run_handover(["git-vendored"]) == 0
        assert log(adopter)["argv"] == ["git-vendored"]

    def test_git_vendored_by_repo(self, gv, adopter):
        assert run_handover([gv.url, "--version=0.2.0"]) == 0
        assert log(adopter)["handover"] == "0.2.0"

    def test_requested_version(self, gv, adopter):
        (adopter / ".vendored/manifests/git-vendored.version").write_text(
            "0.2.0\n")
        assert run_handover(["all", "--version", "v0.0.1"]) == 0
        rec = log(adopter)
        assert rec["handover"] == "0.0.1"
        assert rec["argv"] == ["all", "--version", "v0.0.1"]

    def test_exit_code_propagated_and_checkout_removed(self, gv, adopter,
                                                       monkeypatch):
        monkeypatch.setenv("HANDOVER_TEST_EXIT", "3")
        made = spy_mkdtemp(monkeypatch)
        assert run_handover(["all", "--pr"]) == 3
        assert made and not os.path.exists(made[0])

    def test_env_arguments(self, gv, adopter, monkeypatch):
        monkeypatch.setenv("VENDORED_VENDOR", " all ")
        monkeypatch.setenv("VENDORED_VERSION", "0.2.0")
        assert run_handover(["--name", "x"]) == 0
        assert log(adopter)["handover"] == "0.2.0"

    def test_not_installed_before(self, gv, adopter, capsys):
        os.remove(".vendored/manifests/git-vendored.version")
        assert run_handover(["all"]) == 0
        assert "(none) -> 0.2.0" in capsys.readouterr().out
        assert log(adopter)["handover"] == "0.2.0"

    def test_force_hands_over_at_installed_version(self, gv, adopter):
        (adopter / ".vendored/manifests/git-vendored.version").write_text(
            "0.2.0\n")
        assert run_handover(["all", "--force"]) == 0
        assert log(adopter)["handover"] == "0.2.0"
        assert run_handover(["all", "--force", "--version", "0.2.0"]) == 0


# ── when it does not ──────────────────────────────────────────────────────

class TestNoHandover:
    @pytest.mark.parametrize("text", [None, "[]", "{}"])
    def test_no_registry_that_names_a_repo(self, gv, adopter, monkeypatch,
                                           text):
        path = adopter / ".vendored/manifests/git-vendored.registry"
        path.unlink()
        if text is not None:
            path.write_text(text)
        (adopter / ".vendored/configs/git-vendored.json").write_text(
            json.dumps({"_vendor": {"repo": gv.url}, "repo": gv.url}))
        calls = spy_run(monkeypatch)
        assert inst.handover(["all"]) is None
        assert calls == []

    @pytest.mark.parametrize("argv", [
        ["--list"], ["tool"], ["owner/tool"], [], ["  "],
    ])
    def test_skipped(self, gv, adopter, monkeypatch, argv):
        calls = spy_run(monkeypatch)
        assert inst.handover(argv) is None
        assert calls == []

    @pytest.mark.parametrize("flag", ["--help", "-h"])
    def test_help_is_the_installed_installers(self, gv, adopter, monkeypatch,
                                              capsys, flag):
        calls = spy_run(monkeypatch)
        assert run_handover(["all", flag]) == 0
        assert capsys.readouterr().out.startswith("usage: ")
        assert calls == []

    def test_handover_variable_set(self, gv, adopter, monkeypatch):
        monkeypatch.setenv(inst.HANDOVER_ENV, "0.2.0")
        calls = spy_run(monkeypatch)
        assert inst.handover(["all"]) is None
        assert calls == []

    def test_not_the_installed_script(self, gv, adopter, monkeypatch):
        monkeypatch.setattr(inst, "__file__", str(INSTALL))
        calls = spy_run(monkeypatch)
        assert inst.handover(["all"]) is None
        assert calls == []

    def test_installed_is_requested_version(self, gv, adopter, monkeypatch):
        calls = spy_run(monkeypatch)
        made = spy_mkdtemp(monkeypatch)
        assert inst.handover(["all", "--version", "0.0.1"]) is None
        assert calls == [] and made == []

    def test_installed_is_latest(self, gv, adopter, monkeypatch):
        (adopter / ".vendored/manifests/git-vendored.version").write_text(
            "0.2.0\n")
        calls = spy_run(monkeypatch)
        made = spy_mkdtemp(monkeypatch)
        assert inst.handover(["all"]) is None
        # The tags are listed and the labels read; nothing is cloned.
        assert [c[0][:2] for c in calls][0] == ["git", "ls-remote"]
        assert not any("clone" in c[0] for c in calls)
        assert all(os.path.basename(p).startswith("gv-labels-") for p in made)
        assert not any(os.path.exists(p) for p in made)
        assert log(adopter) is None

    def test_default_argv_is_sys_argv(self, gv, adopter, monkeypatch):
        monkeypatch.setattr(inst.sys, "argv", ["x", "--list"])
        assert inst.handover() is None


# ── failures: no fallback to the installed installer ──────────────────────

class TestFailure:
    def test_unreadable_repo(self, vendor_repo, adopter, tmp_path, capsys,
                             monkeypatch):
        monkeypatch.setenv("GH_TOKEN", SENTINEL)
        missing = (tmp_path / "nowhere").as_uri()
        register(adopter, missing)
        assert run_handover(["all"]) == 1
        out = printed(capsys)
        assert f"error: git-vendored handover: cannot list the tags of " \
               f"{missing}" in out
        assert "install.sh <X.Y.Z>" in out
        assert "not used in its place" in out
        assert SENTINEL not in out
        assert log(adopter) is None

    def test_no_such_version(self, gv, adopter, capsys):
        assert run_handover(["all", "--version", "7.7.7"]) == 1
        assert "cannot find version 7.7.7 in" in printed(capsys)

    def test_no_version_tags(self, vendor_repo, adopter, capsys):
        repo = vendor_repo("empty-gv")
        repo.commit("one")
        repo.tag("latest")
        register(adopter, repo.url)
        assert run_handover(["all"]) == 1
        assert "cannot find version latest" in printed(capsys)

    def test_clone_fails(self, gv, adopter, monkeypatch, capsys):
        monkeypatch.setenv("GH_TOKEN", SENTINEL)
        real = subprocess.run

        def run(cmd, *args, **kwargs):
            if cmd[:2] == ["git", "clone"]:
                return subprocess.CompletedProcess(
                    cmd, 128, "", f"fatal: denied {SENTINEL}\n")
            return real(cmd, *args, **kwargs)
        monkeypatch.setattr(inst.subprocess, "run", run)
        made = spy_mkdtemp(monkeypatch)
        assert run_handover(["all"]) == 1
        out = printed(capsys)
        assert "cannot fetch v0.2.0 of" in out
        assert "fatal: denied ***" in out and SENTINEL not in out
        assert made and not os.path.exists(made[0])

    def test_no_installer_at_tag(self, vendor_repo, adopter, capsys,
                                 monkeypatch):
        repo = vendor_repo("bare-gv")
        repo.write("README", "x")
        repo.commit("one")
        repo.tag("v1.0.0")
        register(adopter, repo.url)
        made = spy_mkdtemp(monkeypatch)
        assert run_handover(["all"]) == 1
        assert "cannot find templates/install at v1.0.0" in \
            printed(capsys)
        assert made and not os.path.exists(made[0])


# ── pieces ────────────────────────────────────────────────────────────────

class TestPieces:
    def test_parse(self, monkeypatch):
        monkeypatch.delenv("VENDORED_VENDOR", raising=False)
        monkeypatch.delenv("VENDORED_VERSION", raising=False)

        def parsed(*argv):
            args, unknown = inst.parse_command_line(list(argv))
            return (args.target, args.version, args.force,
                    args.allow_labelled, unknown)
        assert parsed("all", "--version", " ") == \
            ("all", "latest", False, False, [])
        assert parsed("--version", " 1.2.3", "all", "x", "--new") == \
            ("all", "1.2.3", False, False, ["x", "--new"])
        assert parsed("all", "--allow-labelled", "--version", "1.0.0") == \
            ("all", "1.0.0", False, True, [])

    def test_a_wrong_command_line_stops_before_any_read(
            self, gv, adopter, monkeypatch, capsys):
        calls = spy_run(monkeypatch)
        assert run_handover(["all", "--version"]) == 2
        assert "--version: expected one argument" in capsys.readouterr().err
        assert calls == []

    def test_an_unknown_option_is_the_targets_to_judge(self, gv, adopter):
        argv = ["all", "--of-a-later-release", "--pr"]
        assert run_handover(argv) == 0
        assert log(adopter)["argv"] == argv

    def test_url(self):
        assert inst.vendor_git_url("o/r") == "https://github.com/o/r.git"
        assert inst.vendor_git_url("git@h:o/r.git") == "git@h:o/r.git"
        assert inst.vendor_git_url("a/b/c") == "a/b/c"

    def test_a_registry_that_is_not_json_stops_the_run(self, gv, adopter,
                                                       monkeypatch):
        """As it stops load_config, before anything is read or changed."""
        (adopter / ".vendored/manifests/git-vendored.registry").write_text(
            "not json")
        calls = spy_run(monkeypatch)
        with pytest.raises(ValueError):
            inst.handover(["all"])
        with pytest.raises(ValueError):
            inst.read_registry("git-vendored")
        assert calls == []

    # The one token order (docs/tokens.md): private CICD_READ_TOKEN,
    # CICD_WRITE_TOKEN; public GITHUB_TOKEN, GH_TOKEN. An install needs a
    # read token for a private vendor; the handover goes on without one.
    @pytest.mark.parametrize("env, private, public", [
        ({}, None, ""),
        ({"GH_TOKEN": "gh"}, None, "gh"),
        ({"GITHUB_TOKEN": "gt", "GH_TOKEN": "gh"}, None, "gt"),
        ({"GITHUB_TOKEN": "", "GH_TOKEN": "gh"}, None, "gh"),
        ({"CICD_WRITE_TOKEN": "w", "GITHUB_TOKEN": "gt"}, "w", "gt"),
        ({"CICD_WRITE_TOKEN": "w"}, "w", ""),
        ({"CICD_READ_TOKEN": "r", "CICD_WRITE_TOKEN": "w",
          "GITHUB_TOKEN": "gt", "GH_TOKEN": "gh"},
         "r", "gt"),
    ])
    def test_token_order(self, monkeypatch, env, private, public):
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        registry = {"private": True}
        assert inst.get_auth_token() == public
        assert inst.get_auth_token(registry, required=False) == \
            (private or public)
        if private is not None:
            assert inst.get_auth_token(registry) == private
        else:
            with pytest.raises(inst.VendorUnreadable):
                inst.get_auth_token(registry)

    def test_old_name_vendor_pat_is_ignored(self, monkeypatch, capsys):
        # VENDOR_PAT is retired (gcd-56ee.3): never read, nothing said.
        monkeypatch.setenv("VENDOR_PAT", "vp")
        assert inst.get_auth_token(private=True, required=False) == ""
        monkeypatch.setenv("GITHUB_TOKEN", "gt")
        assert inst.get_auth_token(private=True, required=False) == "gt"
        assert inst.get_auth_token() == "gt"
        assert capsys.readouterr().err == ""

    def test_private_registry_reads_with_read_token(self, gv, adopter,
                                                    monkeypatch):
        register(adopter, gv.url, private=True)
        monkeypatch.setenv("CICD_READ_TOKEN", SENTINEL)
        calls = spy_run(monkeypatch)
        assert run_handover(["all"]) == 0
        git_envs = [env for cmd, env in calls if cmd[0] == "git"]
        assert git_envs
        for env in git_envs:
            n = int(env["GIT_CONFIG_COUNT"])
            assert env[f"GIT_CONFIG_VALUE_{n - 2}"] == ""
            assert env[f"GIT_CONFIG_VALUE_{n - 1}"].startswith(
                "Authorization: Basic ")
        for cmd, _ in calls:
            assert not any(SENTINEL in part for part in cmd)
        # The target's run gets the plain environment, not the header.
        child_env = calls[-1][1]
        assert child_env[inst.HANDOVER_ENV] == "0.2.0"
        assert not any("Authorization" in v for v in child_env.values())

    def test_git_env_resets_inherited(self, monkeypatch):
        monkeypatch.setenv("GIT_CONFIG_PARAMETERS", "'http.extraheader'='x'")
        monkeypatch.setenv("GIT_CONFIG_COUNT", "bogus")
        env = inst._git_env("", "file:///x")
        assert "GIT_CONFIG_PARAMETERS" not in env
        assert env["GIT_CONFIG_COUNT"] == "1"
        assert env["GIT_CONFIG_KEY_0"] == "http.file:///x.extraHeader"
        assert env["GIT_CONFIG_VALUE_0"] == ""
        assert env["GIT_TERMINAL_PROMPT"] == "0"

    def test_scrub(self):
        assert inst._scrub(None, "t") == ""
        assert inst._scrub(" a t b ", "t") == "a *** b"
        assert inst._scrub("a t", "") == "a t"


# ── acceptance: a broken installed installer still updates ────────────────

BROKEN = '''

def _broken(*args, **kwargs):
    print("error: broken installer proper: vendor read")
    sys.exit(97)


resolve_version = fetch_vendor = install_existing_vendor = _broken
download_and_run_install = create_pull_request = _broken
'''

TOOL_INSTALL_SH = """#!/bin/bash
set -euo pipefail
mkdir -p "$VENDOR_INSTALL_DIR"
cp "$VENDOR_CHECKOUT/tool.sh" "$VENDOR_INSTALL_DIR/tool.sh"
printf '%s\\n' "$VENDOR_INSTALL_DIR/tool.sh" > "$VENDOR_MANIFEST"
"""

GV_REGISTRY = {
    "package": "git-vendored",
    "install_branch": "chore/install-git-vendored",
    "protected": [".vendored/**", ".github/workflows/install-vendored.yml",
                  ".github/workflows/check-vendor.yml"],
    "allowed": [".vendored/config.json"],
}


def broken_candidate():
    """The candidate with all it does after the handover failing at once."""
    text = INSTALL.read_text()
    marker = '\nif __name__ == "__main__":'
    assert text.count(marker) == 1
    return text.replace(marker, BROKEN + marker)


def git_vendored_release(vendor_repo, version):
    """A file:// git-vendored at `version`: this commit's code."""
    repo = vendor_repo("git-vendored")
    package = repo.path / "git-vendored"
    package.mkdir()
    shutil.copy(ROOT / "install.sh", package / "install.sh")
    shutil.copy(ROOT / "git-host.requires.json",
                package / "git-host.requires.json")
    shutil.copytree(ROOT / "templates", package / "templates",
                    ignore=shutil.ignore_patterns("__pycache__"))
    repo.commit("release")
    repo.tag(f"git-vendored/v{version}")
    return repo


def run_program(script, args, cwd):
    return subprocess.run([sys.executable, str(script), *args], cwd=str(cwd),
                          capture_output=True, text=True, timeout=120,
                          env=dict(os.environ))


@pytest.fixture
def consumer(vendor_repo, tmp_path, monkeypatch):
    """A repository with git-vendored 0.0.1 (broken) and tool at 1.0.0."""
    monkeypatch.delenv(inst.HANDOVER_ENV, raising=False)
    tool = vendor_repo("tool")
    tool.write("install.sh", TOOL_INSTALL_SH)
    tool.write("tool.sh", "echo one\n")
    tool.commit("v1")
    tool.tag("v1.0.0")
    gv = git_vendored_release(vendor_repo, "9.0.0")

    path = tmp_path / "consumer"
    (path / ".vendored").mkdir(parents=True)
    (path / ".vendored" / "config.json").write_text('{"vendors": {}}\n')
    added = run_program(INSTALL, [tool.url, "--version", "1.0.0"], path)
    assert added.returncode == 0, added.stdout + added.stderr
    tool.write("tool.sh", "echo two\n")
    tool.commit("v1.1")
    tool.tag("v1.1.0")

    manifests = path / ".vendored" / "manifests"
    (manifests / "git-vendored.registry").write_text(
        json.dumps({"repo": gv.url, **GV_REGISTRY}))
    (path / ".vendored" / "configs" / "git-vendored.json").write_text("{}\n")
    (manifests / "git-vendored.version").write_text("0.0.1\n")
    (path / ".vendored" / "install").write_text(broken_candidate())
    return path, gv


class TestBrokenInstalledInstaller:
    def test_broken_without_handover(self, consumer, monkeypatch):
        path, _ = consumer
        monkeypatch.setenv(inst.HANDOVER_ENV, "skip")
        result = run_program(".vendored/install", ["all"], path)
        assert result.returncode == 97
        assert "broken installer proper" in result.stdout

    @pytest.mark.parametrize("target", ["all", "git-vendored"])
    def test_update_command_brings_target_version(self, consumer, target):
        path, _ = consumer
        result = run_program(".vendored/install", [target], path)
        out = result.stdout + result.stderr
        assert result.returncode == 0, out
        assert ("handing the update over to git-vendored "
                "git-vendored/v9.0.0") in out
        assert "broken installer proper" not in out
        manifests = path / ".vendored" / "manifests"
        assert (manifests / "git-vendored.version").read_text().strip() == \
            "9.0.0"
        assert (path / ".vendored" / "install").read_text() == \
            INSTALL.read_text()
        # The upgrade installs what git-vendored requires of its host, under
        # .vendored/pkg/git-vendored/, and lists it in the manifest.
        requires = ".vendored/pkg/git-vendored/git-host.requires.json"
        assert (path / requires).read_text() == \
            (ROOT / "git-host.requires.json").read_text()
        assert requires in \
            (manifests / "git-vendored.files").read_text().splitlines()
        tool_version = (manifests / "tool.version").read_text().strip()
        if target == "all":
            assert tool_version == "1.1.0"
            assert (path / ".vendored/pkg/tool/tool.sh").read_text() == \
                "echo two\n"
        else:
            assert tool_version == "1.0.0"
        assert not (path / ".github/workflows/install-vendored.yml").exists()


# ── the protocol, between releases ────────────────────────────────────────

# The release before this source; its own installer is read from this
# repository's history.
PREVIOUS = "0.12.0"


def released_package(version, dest):
    """git-vendored's package as released at `version`, below `dest`."""
    commit = released_commit(version)
    assert commit, (f"git-vendored's release {version} is not in this "
                    "repository's history (a shallow checkout?)")
    archive = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "archive", commit, "git-vendored"],
        capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(dest)], input=archive.stdout,
                   check=True)


class TestBetweenReleases:
    """Each side run as a program, as a repository runs it."""

    def _installed(self, tmp_path, monkeypatch, source, version):
        """A repository with git-vendored `version` of `source` installed by
        its own install.sh."""
        for name in (inst.HANDOVER_ENV, "VENDORED_OVERRIDES",
                     "VENDORED_VENDOR", "VENDORED_VERSION"):
            monkeypatch.delenv(name, raising=False)
        path = tmp_path / "repository"
        path.mkdir()
        subprocess.run(["git", "init", "-q", str(path)], check=True)
        subprocess.run(
            ["bash", str(source.path / "git-vendored" / "install.sh"),
             version, source.url], cwd=path, check=True, capture_output=True,
            env=dict(os.environ, VENDOR_CHECKOUT=str(source.path)))
        return path

    def test_the_previous_release_hands_over_to_this_source(
            self, vendor_repo, tmp_path, monkeypatch):
        source = vendor_repo("source")
        released_package(PREVIOUS, source.path)
        source.commit(PREVIOUS)
        source.tag(f"git-vendored/v{PREVIOUS}")
        path = self._installed(tmp_path, monkeypatch, source, PREVIOUS)
        installed = (path / ".vendored/install").read_bytes()
        assert installed != INSTALL.read_bytes()

        shutil.rmtree(source.path / "git-vendored")
        for name in ("install.sh", "git-host.requires.json", "templates"):
            copy = shutil.copytree if (ROOT / name).is_dir() else shutil.copy
            (source.path / "git-vendored").mkdir(exist_ok=True)
            copy(ROOT / name, source.path / "git-vendored" / name)
        source.commit("this source")
        source.tag("git-vendored/v99.0.0")

        result = run_program(".vendored/install", ["all"], path)
        out = result.stdout + result.stderr
        assert result.returncode == 0, out
        assert (f"git-vendored {PREVIOUS} -> 99.0.0: handing the update over "
                "to git-vendored git-vendored/v99.0.0") in out
        manifests = path / ".vendored/manifests"
        assert (manifests / "git-vendored.version").read_text() == "99.0.0\n"
        assert (path / ".vendored/install").read_bytes() == \
            INSTALL.read_bytes()
        again = run_program(".vendored/install", ["all"], path)
        assert again.returncode == 0 and "handing" not in again.stdout

    def test_this_source_hands_over_to_a_later_release(
            self, vendor_repo, tmp_path, monkeypatch):
        source = git_vendored_release(vendor_repo, "99.0.0")
        path = self._installed(tmp_path, monkeypatch, source, "99.0.0")
        source.write("git-vendored/templates/install", RECORDER)
        source.commit("a later release")
        source.tag("git-vendored/v99.1.0")
        monkeypatch.setenv("HANDOVER_TEST_LOG", str(tmp_path / "log.json"))
        monkeypatch.setenv("HANDOVER_TEST_EXIT", "7")

        argv = ["all", "--pr", "--an-option-of-the-later-one", "value"]
        result = run_program(".vendored/install", argv, path)
        assert result.returncode == 7, result.stdout + result.stderr
        ran = json.loads((tmp_path / "log.json").read_text())
        assert ran["argv"] == argv and ran["handover"] == "99.1.0"
        assert os.path.realpath(ran["cwd"]) == os.path.realpath(path)
        assert ran["script"].endswith("/git-vendored/templates/install")
        assert not os.path.exists(ran["script"])
        assert (path / ".vendored/install").read_bytes() == \
            INSTALL.read_bytes()


# ── the target resolved from labels, or at an override ────────────────────



@pytest.fixture
def fresh_run(monkeypatch):
    """A new run: no labels or override refs read yet."""
    inst._LABELS_READ.clear()
    inst._OVERRIDE_SHAS.clear()
    monkeypatch.delenv(OV, raising=False)


OV = "VENDORED_OVERRIDES"
LABELS = "release-labels.json"


def label_gv(gv, labels, name=LABELS):
    """Commit git-vendored's labels file: {tag: [(name, reason, fixed_in)]}."""
    gv.write(name, labels_file(**{
        tag: [(n, r, f, "0" * 40) for n, r, f in entries]
        for tag, entries in labels.items()}))
    gv.commit("labels")


class TestLabels:
    def test_latest_passes_over_a_labelled_newest(self, gv, adopter,
                                                  fresh_run, capsys):
        gv.commit("three")
        gv.tag("v0.3.0")
        label_gv(gv, {"v0.3.0": [("defect", "bad", "0.4.0")]})
        assert run_handover(["all"]) == 0
        assert log(adopter)["handover"] == "0.2.0"
        out = capsys.readouterr().out
        assert ("git-vendored: passed over 0.3.0 (newer than 0.2.0): "
                "defect: bad (fixed in 0.4.0)") in out
        assert "labels were not consulted" not in out

    def test_no_labels_file_hands_over_to_the_newest(self, gv, adopter,
                                                     fresh_run, capsys):
        assert run_handover(["all"]) == 0
        assert log(adopter)["handover"] == "0.2.0"
        assert "passed over" not in capsys.readouterr().out

    def test_latest_at_installed_version(self, gv, adopter, fresh_run):
        label_gv(gv, {"v0.2.0": [("eol", "old", None)]})
        assert inst.handover(["all"]) is None
        assert log(adopter) is None

    def test_refused_by_name_without_cloning(self, gv, adopter, fresh_run,
                                             monkeypatch, capsys):
        label_gv(gv, {"v0.2.0": [("defect", "no install works", "0.3.0")]})
        made = []
        real = inst.tempfile.mkdtemp
        monkeypatch.setattr(inst.tempfile, "mkdtemp", lambda *a, **k: (
            made.append(k.get("prefix")) or real(*a, **k)))
        before = sorted(p.name for p in adopter.rglob("*"))
        for requested in ("0.2.0", "v0.2.0"):
            assert run_handover(["all", "--version", requested]) == 1
            out = printed(capsys)
            assert (f"cannot install version {requested} (ruled out by a "
                    "label) of") in out
            assert "  defect: no install works (fixed in 0.3.0)" in out
            assert (f"--version {requested} --allow-labelled. Nothing was "
                    "changed.") in out
        assert "gv-handover-" not in made and log(adopter) is None
        assert sorted(p.name for p in adopter.rglob("*")) == before

    def test_allow_labelled_hands_over_and_forwards_the_flag(
            self, gv, adopter, fresh_run, capsys):
        label_gv(gv, {"v0.2.0": [("defect", "no install works", "0.3.0")]})
        argv = ["all", "--version", "0.2.0", "--allow-labelled"]
        assert run_handover(argv) == 0
        rec = log(adopter)
        assert rec["handover"] == "0.2.0" and rec["argv"] == argv
        out = printed(capsys)
        assert ("warning: git-vendored 0.2.0 is ruled out by a label; "
                "handing over to it because --allow-labelled was given:") in out
        assert "warning:   defect: no install works (fixed in 0.3.0)" in out

    def test_latest_all_ruled_out_fails_with_the_flag(self, gv, adopter,
                                                      fresh_run, capsys):
        label_gv(gv, {"v0.2.0": [("eol", "old", None)],
                      "v0.0.1": [("defect", "older", None)]})
        for argv in (["all"], ["all", "--allow-labelled"]):
            assert run_handover(argv) == 1
            out = printed(capsys)
            assert "cannot find a version no label rules out of" in out
            assert "  0.2.0: eol: old" in out
            assert "  0.0.1: defect: older" in out
            assert log(adopter) is None

    def test_unreadable_labels_fail(self, gv, adopter, fresh_run,
                                    monkeypatch, capsys):
        monkeypatch.setenv("GH_TOKEN", SENTINEL)
        gv.write(LABELS, f'{{"format": 2, "x": "{SENTINEL}"}}')
        gv.commit("format 2")
        assert run_handover(["all"]) == 1
        out = printed(capsys)
        assert ("error: git-vendored handover: cannot read the labels "
                "(release-labels.json) of") in out
        assert "has format 2" in out
        assert "The installed installer is not used in its place." in out
        assert log(adopter) is None

    def test_labels_read_with_the_token_in_env_only(self, gv, adopter,
                                                    fresh_run, monkeypatch):
        monkeypatch.setenv("GH_TOKEN", SENTINEL)
        calls = spy_run(monkeypatch)
        assert run_handover(["all"]) == 0
        basic = base64.b64encode(f"x-access-token:{SENTINEL}".encode()).decode()
        fetch = [env for cmd, env in calls if "fetch" in cmd and "HEAD" in cmd]
        assert fetch
        n = int(fetch[0]["GIT_CONFIG_COUNT"])
        assert f"Authorization: Basic {basic}" in [
            fetch[0][f"GIT_CONFIG_VALUE_{i}"] for i in range(n)]
        assert not any(SENTINEL in " ".join(cmd) or basic in " ".join(cmd)
                       for cmd, _ in calls)


class TestOverride:
    def _next(self, gv):
        gv.git("checkout", "-q", "-b", "next")
        gv.write("templates/install", RECORDER + "# next\n")
        sha = gv.commit("next")
        gv.git("checkout", "-q", "main")
        return sha

    @pytest.mark.parametrize("ref_kind", ["branch", "sha"])
    def test_hands_over_to_the_override_commit(self, gv, adopter, fresh_run,
                                               monkeypatch, capsys, ref_kind):
        sha = self._next(gv)
        ref = "next" if ref_kind == "branch" else sha
        # Labels do not matter under an override.
        label_gv(gv, {"v0.2.0": [("defect", "bad", None)]})
        monkeypatch.setenv(OV, f"git-vendored={ref}")
        made = spy_mkdtemp(monkeypatch)
        assert run_handover(["all"]) == 0
        rec = log(adopter)
        assert rec["handover"] == ref
        out = printed(capsys)
        assert (f"warning: git-vendored: handing over to override {ref} "
                f"({sha}), not a release; labels not consulted") in out
        assert f"handing the update over to git-vendored {ref} ({sha})" in out
        assert made and not any(os.path.exists(p) for p in made)

    def test_by_url_with_git_prefix(self, gv, adopter, fresh_run,
                                    monkeypatch):
        self._next(gv)
        monkeypatch.setenv(OV, f"git:{gv.url}=next")
        assert run_handover(["all"]) == 0
        assert log(adopter)["handover"] == "next"

    def test_tag_override_hands_over_as_its_version(self, gv, adopter,
                                                    fresh_run, monkeypatch):
        monkeypatch.setenv(OV, "git-vendored=v0.2.0")
        assert run_handover(["all"]) == 0
        assert log(adopter)["handover"] == "0.2.0"

    def test_already_at_the_override(self, gv, adopter, fresh_run,
                                     monkeypatch):
        sha = self._next(gv)
        (adopter / ".vendored/manifests/git-vendored.version").write_text(
            "next\n")
        (adopter / ".vendored/manifests/git-vendored.commit").write_text(
            sha + "\n")
        monkeypatch.setenv(OV, "git-vendored=next")
        assert inst.handover(["all"]) is None
        # The branch moved: the recorded commit is not the ref's.
        (adopter / ".vendored/manifests/git-vendored.commit").write_text(
            "0" * 40 + "\n")
        assert run_handover(["all"]) == 0
        assert log(adopter)["handover"] == "next"

    @pytest.mark.parametrize("value, why", [
        ("git-vendored=gone", "has no tag or branch gone"),
        ("git-vendored=" + "2" * 40, "has no commit " + "2" * 40),
        ("git-vendored=next,x", "'x' is not a <name-or-source>=<ref> pair"),
    ])
    def test_bad_override_fails(self, gv, adopter, fresh_run, monkeypatch,
                                capsys, value, why):
        monkeypatch.setenv(OV, value)
        assert run_handover(["all"]) == 1
        out = printed(capsys)
        assert ("error: git-vendored handover: cannot use "
                "VENDORED_OVERRIDES for") in out
        assert why in out
        assert log(adopter) is None

    def test_other_vendor_override_resolves_as_usual(self, gv, adopter,
                                                     fresh_run, monkeypatch):
        monkeypatch.setenv(OV, "tool=next")
        assert run_handover(["all"]) == 0
        assert log(adopter)["handover"] == "0.2.0"

    def test_override_commit_that_cannot_be_fetched(self, gv, adopter,
                                                    fresh_run, monkeypatch,
                                                    capsys):
        sha = self._next(gv)
        monkeypatch.setenv(OV, "git-vendored=next")
        monkeypatch.setattr(inst, "_fetch_commit", lambda *a: (
            subprocess.CompletedProcess([], 128, "", "fatal: gone")))
        assert run_handover(["all"]) == 1
        assert f"cannot fetch next ({sha}) of" in printed(capsys)
        assert log(adopter) is None

    def test_fetch_commit_failure_is_returned(self, gv, adopter, tmp_path):
        result = inst._fetch_commit(gv.url, "3" * 40, str(tmp_path / "co"),
                                    "")
        assert result.returncode != 0

    def test_pr_refused_while_overrides_set(self, gv, adopter, fresh_run,
                                            monkeypatch, capsys):
        monkeypatch.setenv(OV, "git-vendored=next")
        assert run_handover(["all", "--pr"]) == 1
        out = printed(capsys)
        assert "--pr is refused while VENDORED_OVERRIDES is set" in out
        assert log(adopter) is None

    def test_pr_not_refused_when_empty(self, gv, adopter, fresh_run,
                                       monkeypatch):
        monkeypatch.setenv(OV, " ")
        assert run_handover(["all", "--pr"]) == 0
        assert log(adopter)["handover"] == "0.2.0"


# ── git-vendored as a package of a repository (gcd-ab12.3) ────────────────

@pytest.fixture
def gv_package(vendor_repo, adopter):
    """A repository holding git-vendored as its package `git-vendored`:
    tags git-vendored/v0.5.0 and git-vendored/v0.5.1 (annotated), a root
    series of its own (v9.9.9) and another package's tag; the registry
    names the repository and the package."""
    repo = vendor_repo("suite")
    repo.write("git-vendored/templates/install", RECORDER)
    repo.write("templates/install", "raise SystemExit('the root ran')\n")
    repo.commit("one")
    repo.tag("git-vendored/v0.5.0")
    repo.commit("two")
    repo.tag("git-vendored/v0.5.1", annotated=True)
    repo.tag("v9.9.9")
    repo.tag("git-semver/v1.0.0")
    register(adopter, repo.url, package="git-vendored")
    return repo


class TestPackage:
    def test_latest_of_the_package_series_runs_its_installer(
            self, gv_package, adopter, monkeypatch, capsys, fresh_run):
        made = spy_mkdtemp(monkeypatch)
        assert run_handover(["all"]) == 0
        rec = log(adopter)
        assert rec["handover"] == "0.5.1"
        assert rec["argv"] == ["all"]
        assert rec["script"] == os.path.join(made[-1], "git-vendored",
                                             "templates", "install")
        assert ("0.0.1 -> 0.5.1: handing the update over to git-vendored "
                "git-vendored/v0.5.1") in capsys.readouterr().out

    @pytest.mark.parametrize("named", ["0.5.0", "v0.5.0"])
    def test_a_named_version_with_or_without_v(self, gv_package, adopter, named,
                                         fresh_run):
        assert run_handover(["git-vendored", "--version", named]) == 0
        assert log(adopter)["handover"] == "0.5.0"

    def test_named_installed_version_does_nothing(self, gv_package, adopter,
                                                  fresh_run):
        (adopter / ".vendored/manifests/git-vendored.version").write_text(
            "0.5.0\n")
        assert inst.handover(["all", "--version", "v0.5.0"]) is None
        assert log(adopter) is None

    def test_by_its_address(self, gv_package, adopter, fresh_run):
        assert run_handover([f"{gv_package.url}:git-vendored"]) == 0
        assert log(adopter)["handover"] == "0.5.1"

    def test_the_repository_alone_is_its_root_vendor_not_git_vendored(
            self, gv_package, adopter, fresh_run):
        assert inst.handover([gv_package.url]) is None
        assert inst.handover([f"{gv_package.url}:git-semver"]) is None
        assert log(adopter) is None

    def test_a_root_version_is_not_one_of_the_package(self, gv_package,
                                                      adopter, capsys,
                                                      fresh_run):
        assert run_handover(["all", "--version", "9.9.9"]) == 1
        out = printed(capsys)
        assert "cannot find version 9.9.9 in" in out
        assert ("--branch git-vendored/v<X.Y.Z> <repository URL>" in out
                and "<tmpdir>/git-vendored/install.sh" in out)

    def test_a_label_on_the_package_tag_rules_it_out(self, gv_package,
                                                     adopter, capsys,
                                                     fresh_run):
        label_gv(gv_package, {"git-vendored/v0.5.1": [
            ("defect", "broken update", "0.5.2")]})
        assert run_handover(["all"]) == 0
        assert log(adopter)["handover"] == "0.5.0"
        assert "passed over 0.5.1" in capsys.readouterr().out
        os.remove(os.environ["HANDOVER_TEST_LOG"])
        assert run_handover(["all", "--version", "0.5.1"]) == 1
        assert "--allow-labelled" in capsys.readouterr().out
        assert log(adopter) is None
        assert run_handover(["all", "--version", "0.5.1",
                             "--allow-labelled"]) == 0
        assert log(adopter)["handover"] == "0.5.1"

    def test_an_override_by_the_repository_runs_the_package_installer(
            self, gv_package, adopter, monkeypatch, fresh_run, capsys):
        sha = gv_package.rev("git-vendored/v0.5.0^{commit}")
        monkeypatch.setenv(OV, f"{gv_package.url}={sha}")
        made = spy_mkdtemp(monkeypatch)
        assert run_handover(["git-vendored"]) == 0
        rec = log(adopter)
        assert rec["handover"] == sha
        assert rec["script"] == os.path.join(made[-1], "git-vendored",
                                             "templates", "install")

    def test_a_branch_override_whose_install_fails_exits_non_zero(
            self, gv_package, adopter, monkeypatch, fresh_run):
        """A branch override of the package hands over to the branch's
        commit; an install that fails there fails the run (gcd-42c1.3)."""
        gv_package.git("branch", "next", "git-vendored/v0.5.0")
        sha = gv_package.rev("next")
        monkeypatch.setenv(OV, f"{gv_package.url}=next")
        monkeypatch.setenv("HANDOVER_TEST_EXIT", "1")
        assert run_handover(["all"]) == 1
        assert log(adopter)["handover"] == "next"
        assert sha

    def test_an_override_by_the_package_tag_records_its_version(
            self, gv_package, adopter, monkeypatch, fresh_run):
        monkeypatch.setenv(OV, f"{gv_package.url}:git-vendored="
                               "git-vendored/v0.5.0")
        assert run_handover(["all"]) == 0
        assert log(adopter)["handover"] == "0.5.0"

    def test_a_bad_override_names_the_package_repair(
            self, gv_package, adopter, monkeypatch, fresh_run, capsys):
        monkeypatch.setenv(OV, f"{gv_package.url}=no-such-ref")
        assert run_handover(["all"]) == 1
        out = capsys.readouterr().out
        assert "no tag or branch no-such-ref" in out
        assert "<tmpdir>/git-vendored/install.sh" in out

    def test_no_package_installer_at_the_tag(self, vendor_repo, adopter,
                                             capsys, fresh_run):
        repo = vendor_repo("suite")
        repo.write("templates/install", RECORDER)
        repo.commit("root only")
        repo.tag("git-vendored/v0.5.0")
        register(adopter, repo.url, package="git-vendored")
        assert run_handover(["all"]) == 1
        out = printed(capsys)
        assert ("cannot find git-vendored/templates/install at "
                "git-vendored/v0.5.0 of") in out
        assert log(adopter) is None

    def test_unreadable_repository_names_the_package_repair(
            self, adopter, tmp_path, capsys, fresh_run):
        register(adopter, (tmp_path / "missing").as_uri(),
                 package="git-vendored")
        assert run_handover(["all"]) == 1
        out = printed(capsys)
        assert "cannot list the tags of" in out
        assert "--branch git-vendored/v<X.Y.Z>" in out

    def test_unreadable_labels_name_the_package_repair(
            self, gv_package, adopter, capsys, fresh_run):
        gv_package.write(LABELS, "{not json")
        gv_package.commit("bad labels")
        assert run_handover(["all"]) == 1
        out = printed(capsys)
        assert "cannot read the labels" in out
        assert "<tmpdir>/git-vendored/install.sh" in out

    def test_every_version_ruled_out_names_the_package_repair(
            self, gv_package, adopter, capsys, fresh_run):
        label_gv(gv_package, {
            "git-vendored/v0.5.1": [("defect", "one", None)],
            "git-vendored/v0.5.0": [("eol", "two", None)]})
        assert run_handover(["all"]) == 1
        out = printed(capsys)
        assert "find a version no label rules out" in out
        assert "<tmpdir>/git-vendored/install.sh" in out

    def test_clone_failure_names_the_package_repair(
            self, gv_package, adopter, monkeypatch, capsys, fresh_run):
        real = subprocess.run

        def failing_clone(cmd, *args, **kwargs):
            if cmd[:2] == ["git", "clone"]:
                return subprocess.CompletedProcess(cmd, 128, "", "no clone")
            return real(cmd, *args, **kwargs)
        monkeypatch.setattr(inst.subprocess, "run", failing_clone)
        assert run_handover(["all"]) == 1
        out = printed(capsys)
        assert "cannot fetch git-vendored/v0.5.1 of" in out
        assert "<tmpdir>/git-vendored/install.sh" in out

    def test_a_registry_without_a_package_is_as_before(self, gv, adopter,
                                                       monkeypatch,
                                                       fresh_run):
        made = spy_mkdtemp(monkeypatch)
        assert run_handover(["all"]) == 0
        assert log(adopter)["script"] == os.path.join(made[-1], "templates",
                                                      "install")
