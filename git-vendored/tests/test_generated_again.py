"""What installed vendors generate is written again when another vendor changed.

After the installs or updates of a run, or a removal, `.vendored/install` and
`.vendored/remove` run the `generates` command of each installed vendor that
declares one, before the commit `--pr` makes, and that commit carries what it
wrote or removed. Without such a vendor nothing is run and nothing is said. A
failing command is printed, the pull request is still opened with a section
saying why, and the run exits non-zero.

Each test builds its own scratch repository with a stand-in named git-cicd that
records its arguments and working directory and writes, removes or fails as the
test says. Vendors are local repositories (file:// URLs), git is real; `gh` is
replaced at the boundary the other tests replace.
"""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from conftest import install_json, printed


ROOT = Path(__file__).resolve().parent.parent
INSTALL = ROOT / "templates" / "install"
REMOVE = ROOT / "templates" / "remove"


def _load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(path)
    loader.exec_module(module)
    return module


inst = _load("vendored_install_regenerate", INSTALL)
rem = _load("vendored_remove_regenerate", REMOVE)

GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@t",
       "-c", "commit.gpgsign=false"]
TOKEN = "fake-regenerate-write-token"
PR_URL = "https://github.com/o/r/pull/11"
WORKFLOW = ".github/workflows/git-cicd-manual-tool.yml"
OLD_WORKFLOW = ".github/workflows/git-cicd-old.yml"
FAIL_MESSAGE = ("include .vendored/pkg/tool/jobs.json: job tool asks for "
                "secret NEW_SECRET, which the include does not allow")

# The fake git-cicd: records "<the directory's name>|<args>" in $HOME/cicd.log
# (it sees HOME and no variable of the test's), then, by $HOME/mode, writes WORKFLOW from what the vendor installed, removes
# OLD_WORKFLOW, changes nothing, or fails (with or without a message).
FAKE_CICD = f"""#!/bin/bash
printf '%s|%s\\n' "$(basename "$PWD")" "$*" >> "$HOME/cicd.log"
case "$(cat "$HOME/mode")" in
    write)
        mkdir -p .github/workflows
        cat .vendored/pkg/*/tool.sh > {WORKFLOW} 2>/dev/null || true ;;
    remove) rm -f {OLD_WORKFLOW} ;;
    same) ;;
    fail) echo "{FAIL_MESSAGE}" >&2; exit 2 ;;
    silent) exit 3 ;;
esac
"""


def mode(name):
    """What the fake git-cicd does from now on."""
    (Path(os.environ["HOME"]) / "mode").write_text(name)


def git(*args):
    return subprocess.run([*GIT, *args], capture_output=True, text=True,
                          check=True).stdout.strip()


@pytest.fixture(autouse=True)
def _fresh_run(monkeypatch, tmp_path):
    inst._LABELS_READ.clear()
    for name in (inst.HANDOVER_ENV, "GITHUB_HEAD_REF", "CICD_SOURCE_BRANCH"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    mode("write")


@pytest.fixture
def adopter(tmp_path, monkeypatch, vendor_repo):
    path = tmp_path / "adopter"
    (path / ".vendored").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(path)], check=True)
    monkeypatch.chdir(path)
    return path


PROGRAM = ".vendored/pkg/git-cicd/git-cicd"
WORKFLOWS = ".github/workflows/git-cicd-*.yml"
COMMAND = f"{PROGRAM} generate"


def with_git_cicd(adopter):
    """The stand-in as an install leaves it, at a version of its own."""
    (adopter / PROGRAM).parent.mkdir(parents=True)
    (adopter / PROGRAM).write_text(FAKE_CICD)
    (adopter / PROGRAM).chmod(0o755)
    (adopter / ".vendored/configs").mkdir(exist_ok=True)
    (adopter / ".vendored/configs/git-cicd.json").write_text("{}\n")
    inst.write_manifest("git-cicd", [PROGRAM])
    (adopter / ".vendored/manifests/git-cicd.version").write_text("1.0.0\n")
    source = adopter.parent / "cicd-source"
    git("init", "-q", str(source))
    git("-C", str(source), "commit", "-q", "--allow-empty", "-m", "one")
    git("-C", str(source), "tag", "v1.0.0")
    inst.write_registry("git-cicd", {
        "repo": source.as_uri(), "allowed": [WORKFLOWS],
        "generates": {"paths": [WORKFLOWS], "command": [PROGRAM, "generate"]}})


def calls(tmp_path):
    log = tmp_path / "cicd.log"
    return log.read_text().splitlines() if log.exists() else []


def make_vendor(vendor_repo, name, versions=("1.0.0", "1.1.0")):
    repo = vendor_repo(name)
    repo.write("install.json", install_json())
    for v in versions:
        repo.write("tool.sh", f"echo {name} {v}\n")
        repo.commit(v)
        repo.tag(f"v{v}")
    return repo


def make_cicd_vendor(vendor_repo, versions=("1.0.0", "1.1.0")):
    repo = vendor_repo("git-cicd")
    repo.write("install.json", install_json(
        ("git-cicd", PROGRAM, True),
        ("tool.sh", ".vendored/pkg/git-cicd/tool.sh"),
        registry={"allowed": ["{workflows}git-cicd-*.yml"]},
        generates={"paths": ["{workflows}git-cicd-*.yml"],
                   "command": [PROGRAM, "generate"]}))
    repo.write("git-cicd", FAKE_CICD)
    for v in versions:
        repo.write("tool.sh", f"echo git-cicd {v}\n")
        repo.commit(v)
        repo.tag(f"v{v}")
    return repo


def install(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["install", *args])
    inst.main()


def base_commit(tmp_path):
    """Commit everything and push it to a scratch bare origin."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    git("remote", "add", "origin", str(origin))
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    git("push", "-q", "origin", "main")
    return origin


def pushed(origin, branch, path):
    """`path` on `branch` of the origin, or None when it is not there."""
    result = subprocess.run(["git", "--git-dir", str(origin), "show",
                             f"{branch}:{path}"], capture_output=True,
                            text=True)
    return result.stdout if result.returncode == 0 else None


def gh_double(monkeypatch, module):
    """Replace `gh`; returns the recorded calls."""
    recorded = []
    real = subprocess.run

    def run(cmd, *args, **kwargs):
        if cmd[0] == "gh":
            recorded.append(cmd)
            return MagicMock(returncode=0, stderr="", stdout=PR_URL + "\n")
        return real(cmd, *args, **kwargs)
    monkeypatch.setattr(subprocess, "run", run)
    return recorded


def body_of(recorded):
    (create,) = [c for c in recorded if c[:3] == ["gh", "pr", "create"]]
    return create[create.index("--body") + 1]


# ── install and update ────────────────────────────────────────────────────

class TestInstall:
    def test_an_install_runs_generate_once_from_the_root(
            self, vendor_repo, adopter, monkeypatch, tmp_path, capsys):
        with_git_cicd(adopter)
        repo = make_vendor(vendor_repo, "tool")
        install(monkeypatch, repo.url, "--version", "1.0.0")
        assert calls(tmp_path) == ["adopter|generate"]
        assert (adopter / WORKFLOW).read_text() == "echo tool 1.0.0\n"
        out = capsys.readouterr().out
        assert f"git-cicd: generated again, files changed: {WORKFLOW}" in out

    def test_an_unchanged_workflow_is_said(
            self, vendor_repo, adopter, monkeypatch, tmp_path, capsys):
        with_git_cicd(adopter)
        mode("same")
        repo = make_vendor(vendor_repo, "tool")
        install(monkeypatch, repo.url)
        assert calls(tmp_path) == ["adopter|generate"]
        assert "git-cicd: generated again, no file changed" in \
            capsys.readouterr().out

    def test_a_removed_workflow_is_said(
            self, vendor_repo, adopter, monkeypatch, tmp_path, capsys):
        with_git_cicd(adopter)
        (adopter / OLD_WORKFLOW).parent.mkdir(parents=True)
        (adopter / OLD_WORKFLOW).write_text("old\n")
        (adopter / ".github" / "workflows" / "sub").mkdir()
        mode("remove")
        repo = make_vendor(vendor_repo, "tool")
        install(monkeypatch, repo.url)
        assert not (adopter / OLD_WORKFLOW).exists()
        assert f"git-cicd: generated again, files changed: {OLD_WORKFLOW}" in \
            capsys.readouterr().out

    def test_an_update_of_several_vendors_runs_it_once_into_the_commit(
            self, vendor_repo, adopter, monkeypatch, tmp_path):
        with_git_cicd(adopter)
        alpha = make_vendor(vendor_repo, "alpha")
        beta = make_vendor(vendor_repo, "beta")
        install(monkeypatch, alpha.url, "--version", "1.0.0")
        install(monkeypatch, beta.url, "--version", "1.0.0")
        origin = base_commit(tmp_path)
        (tmp_path / "cicd.log").unlink()
        monkeypatch.setenv("CICD_WRITE_TOKEN", TOKEN)
        recorded = gh_double(monkeypatch, inst)
        install(monkeypatch, "all", "--pr")
        assert calls(tmp_path) == ["adopter|generate"]
        branch = inst.MULTI_VENDOR_INSTALL_BRANCH
        assert pushed(origin, branch, WORKFLOW) == \
            "echo alpha 1.1.0\necho beta 1.1.0\n"
        assert pushed(origin, branch, ".vendored/pkg/beta/tool.sh") == \
            "echo beta 1.1.0\n"
        assert "Files not generated again" not in body_of(recorded)

    def test_without_git_cicd_nothing_is_run_or_said(
            self, vendor_repo, adopter, monkeypatch, tmp_path, capsys):
        repo = make_vendor(vendor_repo, "tool")
        install(monkeypatch, repo.url)
        assert calls(tmp_path) == []
        assert "git-cicd" not in capsys.readouterr().out

    def test_nothing_changed_nothing_is_run(
            self, vendor_repo, adopter, monkeypatch, tmp_path):
        with_git_cicd(adopter)
        repo = make_vendor(vendor_repo, "tool")
        install(monkeypatch, repo.url)
        (tmp_path / "cicd.log").unlink()
        install(monkeypatch, "tool")       # already at 1.1.0
        install(monkeypatch, "all")
        assert calls(tmp_path) == []

class TestGitCicdItself:
    def test_git_cicd_installed_last_is_not_run_again(
            self, vendor_repo, adopter, monkeypatch, tmp_path, capsys):
        repo = make_cicd_vendor(vendor_repo)
        install(monkeypatch, repo.url)
        # Once: by git-cicd's own installer.
        assert calls(tmp_path) == ["adopter|generate"]
        assert "git-cicd: not generated again" in capsys.readouterr().out

    def test_a_vendor_after_git_cicd_gets_it_run(
            self, vendor_repo, adopter, monkeypatch, tmp_path):
        cicd = make_cicd_vendor(vendor_repo)
        zeta = make_vendor(vendor_repo, "zeta")
        install(monkeypatch, cicd.url, "--version", "1.0.0")
        install(monkeypatch, zeta.url, "--version", "1.0.0")
        (tmp_path / "cicd.log").unlink()
        install(monkeypatch, "all")
        # git-cicd's installer, then once after zeta, the last to change,
        # with the git-cicd installed now.
        assert calls(tmp_path) == ["adopter|generate"] * 2
        assert (adopter / WORKFLOW).read_text() == \
            "echo git-cicd 1.1.0\necho zeta 1.1.0\n"


class TestInstallFailure:
    def test_failing_generate_opens_the_pr_and_says_why(
            self, vendor_repo, adopter, monkeypatch, tmp_path, capsys):
        with_git_cicd(adopter)
        repo = make_vendor(vendor_repo, "tool")
        install(monkeypatch, repo.url, "--version", "1.0.0")
        origin = base_commit(tmp_path)
        mode("fail")
        monkeypatch.setenv("CICD_WRITE_TOKEN", TOKEN)
        recorded = gh_double(monkeypatch, inst)
        with pytest.raises(SystemExit) as exc:
            install(monkeypatch, "tool", "--pr")
        assert exc.value.code == 1
        err = capsys.readouterr().err
        assert FAIL_MESSAGE in err
        assert ("error: What the vendors generate could not be written again: "
                f"{COMMAND} failed: {FAIL_MESSAGE}") in err
        assert pushed(origin, "chore/install-tool-v1.1.0",
                      ".vendored/pkg/tool/tool.sh") == "echo tool 1.1.0\n"
        body = body_of(recorded)
        assert "### Files not generated again" in body
        assert FAIL_MESSAGE in body and f"- `{COMMAND}`" in body

    def test_failing_generate_without_pr_exits_non_zero(
            self, vendor_repo, adopter, monkeypatch, tmp_path, capsys):
        with_git_cicd(adopter)
        mode("silent")
        repo = make_vendor(vendor_repo, "tool")
        with pytest.raises(SystemExit) as exc:
            install(monkeypatch, repo.url)
        assert exc.value.code == 1
        assert (adopter / ".vendored/pkg/tool/tool.sh").exists()
        assert "generate failed: exit 3" in capsys.readouterr().err

    def test_failing_generate_in_an_all_run_with_a_skipped_vendor(
            self, vendor_repo, adopter, monkeypatch, tmp_path, capsys):
        with_git_cicd(adopter)
        alpha = make_vendor(vendor_repo, "alpha")
        beta = make_vendor(vendor_repo, "beta")
        install(monkeypatch, alpha.url, "--version", "1.0.0")
        install(monkeypatch, beta.url, "--version", "1.0.0")
        registry = adopter / ".vendored/manifests/beta.registry"
        reg = json.loads(registry.read_text())
        reg["repo"] = (tmp_path / "no-such-beta").as_uri()
        registry.write_text(json.dumps(reg))
        base_commit(tmp_path)
        mode("fail")
        monkeypatch.setenv("CICD_WRITE_TOKEN", TOKEN)
        recorded = gh_double(monkeypatch, inst)
        with pytest.raises(SystemExit) as exc:
            install(monkeypatch, "all", "--pr")
        assert exc.value.code == 1
        body = body_of(recorded)
        assert "- beta: could not be read" in body
        assert "### Files not generated again" in body

# ── removal ───────────────────────────────────────────────────────────────

@pytest.fixture
def installed(vendor_repo, adopter, monkeypatch, tmp_path):
    """git-cicd (fake) and vendor tool installed, committed, pushed."""
    with_git_cicd(adopter)
    repo = make_vendor(vendor_repo, "tool")
    install(monkeypatch, repo.url)
    (adopter / OLD_WORKFLOW).write_text("old\n")
    origin = base_commit(tmp_path)
    (tmp_path / "cicd.log").unlink()
    monkeypatch.setattr("builtins.input", lambda *_: "y")
    return origin


def remove(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["remove", *args])
    rem.main()


class TestRemove:
    def test_a_removal_runs_generate_once(
            self, installed, adopter, monkeypatch, tmp_path, capsys):
        mode("remove")
        remove(monkeypatch, "tool", "--force")
        assert calls(tmp_path) == ["adopter|generate"]
        assert not (adopter / OLD_WORKFLOW).exists()
        assert f"git-cicd: generated again, files changed: {OLD_WORKFLOW}" in \
            capsys.readouterr().out

    def test_a_removal_pr_carries_the_change(
            self, installed, adopter, monkeypatch, tmp_path):
        mode("remove")
        monkeypatch.setenv("CICD_WRITE_TOKEN", TOKEN)
        recorded = gh_double(monkeypatch, rem)
        remove(monkeypatch, "tool", "--pr")
        assert calls(tmp_path) == ["adopter|generate"]
        branch = "chore/remove-tool"
        assert pushed(installed, branch, OLD_WORKFLOW) is None
        assert pushed(installed, branch, ".vendored/pkg/tool/tool.sh") is None
        assert pushed(installed, "main", OLD_WORKFLOW) == "old\n"
        assert "Files not generated again" not in body_of(recorded)

    def test_without_git_cicd_a_removal_runs_nothing(
            self, vendor_repo, adopter, monkeypatch, tmp_path, capsys):
        repo = make_vendor(vendor_repo, "tool")
        install(monkeypatch, repo.url)
        remove(monkeypatch, "tool", "--force")
        assert calls(tmp_path) == []
        assert "git-cicd" not in capsys.readouterr().out

    def test_failing_generate_still_opens_the_removal_pr(
            self, installed, adopter, monkeypatch, tmp_path, capsys):
        mode("fail")
        monkeypatch.setenv("CICD_WRITE_TOKEN", TOKEN)
        recorded = gh_double(monkeypatch, rem)
        with pytest.raises(SystemExit) as exc:
            remove(monkeypatch, "tool", "--pr")
        assert exc.value.code == 1
        assert pushed(installed, "chore/remove-tool",
                      ".vendored/pkg/tool/tool.sh") is None
        body = body_of(recorded)
        assert "### Files not generated again" in body
        assert FAIL_MESSAGE in body
        err = capsys.readouterr().err
        assert FAIL_MESSAGE in err
        assert "error: What the vendors generate could not be" in err

    def test_failing_generate_without_pr_exits_non_zero(
            self, installed, adopter, monkeypatch):
        mode("fail")
        with pytest.raises(SystemExit) as exc:
            remove(monkeypatch, "tool", "--force")
        assert exc.value.code == 1
        assert not (adopter / ".vendored/pkg/tool/tool.sh").exists()


# ── several vendors, and the limits of an install ─────────────────────────

def generator(repo, name, body, version="1.0.0"):
    """A release of a vendor whose program (bash) may write out/<name>.txt."""
    program = f".vendored/pkg/{name}/gen"
    repo.write("install.json", install_json(
        ("gen", program, True),
        registry={"allowed": [f"out/{name}.txt"]},
        generates={"paths": [f"out/{name}.txt"], "command": [program]}))
    repo.write("gen", f"""#!/bin/bash
echo {name} >> "$HOME/cicd.log"
mkdir -p out
{body}
""")
    repo.commit(version)
    repo.tag(f"v{version}")


def files(path):
    return {str(p.relative_to(path)): p.read_bytes()
            for p in sorted(path.rglob("*"))
            if p.is_file() and ".git" not in p.parts}


@pytest.fixture
def two(vendor_repo, adopter, monkeypatch, tmp_path):
    """Vendors one and two that generate, and tool, which does not, at 1.0.0;
    by $HOME/mode `two` writes what it may, or outside its `paths` too."""
    repos = {}
    writes = 'cat .vendored/pkg/tool/tool.sh > out/{}.txt 2>/dev/null\n'
    for name in ("one", "two"):
        repo = repos[name] = vendor_repo(name)
        generator(repo, name, writes.format(name) + """
[ "$(cat "$HOME/mode")" != env ] || env > out/%s.txt
[ "$(cat "$HOME/mode")" != outside ] || [ %s = one ] || echo x > README
true""" % (name, name))
        install(monkeypatch, repo.url)
    install(monkeypatch, make_vendor(vendor_repo, "tool").url,
            "--version", "1.0.0")
    (tmp_path / "cicd.log").unlink()
    (adopter / "README").write_text("ours\n")
    return types.SimpleNamespace(path=adopter, repos=repos)


class TestEveryVendor:
    def test_one_changed_both_are_run_again(self, two, monkeypatch, tmp_path,
                                            capsys):
        install(monkeypatch, "tool")
        assert calls(tmp_path) == ["one", "two"]
        out = capsys.readouterr().out
        for name in ("one", "two"):
            assert (two.path / f"out/{name}.txt").read_text() == "echo tool 1.1.0\n"
            assert (f"{name}: generated again, files changed: out/{name}.txt\n"
                    in out)

    def test_the_one_that_changed_last_is_not_run_twice(
            self, two, monkeypatch, tmp_path, capsys):
        generator(two.repos["one"], "one", "true", "1.1.0")
        install(monkeypatch, "one")
        assert calls(tmp_path) == ["one", "two"]
        assert "one: not generated again (its own install did" in \
            capsys.readouterr().out

    def test_a_removal_runs_the_others(self, two, monkeypatch, tmp_path):
        remove(monkeypatch, "one", "--force")
        assert calls(tmp_path) == ["two"]
        remove(monkeypatch, "tool", "--force")
        assert calls(tmp_path) == ["two", "two"]
        assert (two.path / "out/two.txt").read_text() == ""

    def test_one_that_writes_outside_its_paths_leaves_all_as_it_was(
            self, two, monkeypatch, tmp_path, capsys):
        """Also what `one`, run before it, wrote; the update of tool stays."""
        before = files(two.path)
        mode("outside")
        with pytest.raises(SystemExit) as exc:
            install(monkeypatch, "tool")
        assert exc.value.code == 1
        assert calls(tmp_path) == ["one", "two"]
        after = files(two.path)
        assert {path for path in before | after
                if before.get(path) != after.get(path)} == {
            ".vendored/pkg/tool/tool.sh", ".vendored/manifests/tool.version",
            ".vendored/manifests/tool.commit"}
        assert ("changed what it may not (`paths` of generates): README"
                in capsys.readouterr().err)

    def test_none_sees_a_token(self, two, monkeypatch):
        tokens = ("CICD_WRITE_TOKEN", "CICD_READ_TOKEN", "GITHUB_TOKEN",
                  "GH_TOKEN", "SOME_OTHER_SECRET")
        for name in tokens:
            monkeypatch.setenv(name, "s3cret-value")
        mode("env")
        install(monkeypatch, "tool")
        for name in ("one", "two"):
            seen = (two.path / f"out/{name}.txt").read_text()
            assert "PATH=" in seen and "s3cret" not in seen
            assert not [token for token in tokens if token in seen]


class TestRegenerate:
    def test_nothing_changed(self, adopter, tmp_path, capsys):
        with_git_cicd(adopter)
        assert inst.regenerate([]) is None
        assert calls(tmp_path) == [] and printed(capsys) == ""

    def test_a_program_that_cannot_run(self, adopter, capsys):
        with_git_cicd(adopter)
        (adopter / PROGRAM).chmod(0o644)
        assert "Permission denied" in inst.regenerate(["tool"])
        assert "error: What the vendors generate could not be" in \
            capsys.readouterr().err


# ── the programs name no other vendor ─────────────────────────────────────

# (file, line) -> why it stays. None does.
NAMED = {}


def test_no_command_names_another_vendor():
    vendors = [path.parent.name for path in ROOT.parent.glob("*/install.json")
               if path.parent != ROOT]
    assert len(vendors) == 3
    found = {(name, line.strip()) for name in ("install", "check", "remove")
             for line in (ROOT / "templates" / name).read_text().splitlines()
             if any(vendor in line.lower().replace("_", "-")
                    for vendor in vendors)}
    assert found == set(NAMED)
