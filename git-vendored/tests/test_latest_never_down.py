"""An update to latest never installs a lower version (gcd-dd2d.2).

On a copy of madreperla, after the bootstrap installed git-vendored 0.7.0
from the package, `.vendored/install all` resolved latest in the old
repository (0.4.1), still named by its registry, and installed it over
0.7.0. When latest resolves lower than the installed version, nothing is
installed for that vendor: one line names the installed version, the
resolved one and the source, and the run goes on with the others. A version
named with --version is installed as asked. Each test builds its scratch
vendor repositories and reads them through file:// URLs; nothing reaches
the network.
"""

import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import printed  # noqa: E402

ROOT = Path(__file__).parent.parent


def _import_install():
    filepath = str(ROOT / "templates" / "install")
    loader = importlib.machinery.SourceFileLoader("vendored_install_down",
                                                  filepath)
    spec = importlib.util.spec_from_file_location("vendored_install_down",
                                                  filepath, loader=loader)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = filepath
    spec.loader.exec_module(module)
    return module


inst = _import_install()

# Copies tool.sh (from <package>/ for a package) and writes its manifest.
INSTALL_SH = """#!/bin/bash
set -euo pipefail
here="$VENDOR_CHECKOUT${VENDOR_PACKAGE:+/$VENDOR_PACKAGE}"
mkdir -p "$VENDOR_INSTALL_DIR"
cp "$here/tool.sh" "$VENDOR_INSTALL_DIR/tool.sh"
printf '%s\\n' "$VENDOR_INSTALL_DIR/tool.sh" > "$VENDOR_MANIFEST"
"""

LINE = ("not installed: an update to latest never goes down a version "
        "(name it with --version to install it)")


def release(repo, version, package=None):
    """Commit and tag `version` of `repo` (in `package`'s series)."""
    where = f"{package}/" if package else ""
    repo.write(f"{where}install.sh", INSTALL_SH)
    repo.write(f"{where}tool.sh", f"echo {version}\n")
    repo.commit(version)
    return repo.tag(f"{where}v{version}")


@pytest.fixture
def adopter(tmp_path, monkeypatch):
    path = tmp_path / "adopter"
    (path / ".vendored").mkdir(parents=True)
    (path / ".vendored" / "config.json").write_text('{"vendors": {}}\n')
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    monkeypatch.chdir(path)
    for name in ("VENDORED_OVERRIDES", "VENDORED_VERSION",
                 "VENDORED_VENDOR", "GITHUB_OUTPUT"):
        monkeypatch.delenv(name, raising=False)
    return path


def _main(monkeypatch, *args):
    inst._LABELS_READ.clear()
    inst._OVERRIDE_SHAS.clear()
    monkeypatch.setattr(sys, "argv", ["install", *args])
    inst.main()


def state(adopter, name="tool"):
    """The vendor's installed files and manifests, byte for byte."""
    paths = [f".vendored/pkg/{name}/tool.sh"] + [
        f".vendored/manifests/{name}.{kind}"
        for kind in ("files", "version", "commit", "registry")] + [
        f".vendored/configs/{name}.json"]
    return {p: (adopter / p).read_bytes() if (adopter / p).exists() else None
            for p in paths}


def version_of(adopter, name="tool"):
    return (adopter / f".vendored/manifests/{name}.version").read_text().strip()


def installed_at_070(vendor_repo, adopter, monkeypatch, name="tool",
                     package=None):
    """`name` (or `package` of it) installed at 0.7.0; then its 0.7.0 tag
    is deleted, so its newest release is 0.4.1."""
    repo = vendor_repo(name)
    release(repo, "0.4.1", package)
    release(repo, "0.7.0", package)
    address = f"{repo.url}:{package}" if package else repo.url
    _main(monkeypatch, address)
    vendor = package or name
    assert version_of(adopter, vendor) == "0.7.0"
    repo.git("tag", "-d", f"{package}/v0.7.0" if package else "v0.7.0")
    return repo


class TestInstallerProper:
    @pytest.mark.parametrize("package", [None, "tool"])
    def test_latest_lower_than_installed_installs_nothing(
            self, vendor_repo, adopter, monkeypatch, capsys, package):
        repo = installed_at_070(vendor_repo, adopter, monkeypatch, "tools",
                                package)
        vendor = package or "tools"
        before = state(adopter, vendor)
        capsys.readouterr()
        _main(monkeypatch, vendor)
        out = printed(capsys)
        shown = "tool/v0.4.1 (0.4.1)" if package else "0.4.1"
        assert (f"warning: {vendor}: installed 0.7.0, latest of "
                f"{repo.url} is {shown}; {LINE}") in out
        assert out.count(LINE) == 1
        assert state(adopter, vendor) == before
        assert "0.7.0 -> 0.4.1" not in out

    def test_result_is_unchanged(self, vendor_repo, adopter, monkeypatch):
        installed_at_070(vendor_repo, adopter, monkeypatch)
        before = state(adopter)
        inst._LABELS_READ.clear()
        result = inst.install_existing_vendor(
            "tool", inst.read_registry("tool"), "latest")
        assert result == {"vendor": "tool", "old_version": "0.7.0",
                          "new_version": "0.4.1", "changed": False}
        assert state(adopter) == before

    def test_all_goes_on_with_the_other_vendors(self, vendor_repo, adopter,
                                                monkeypatch, capsys,
                                                tmp_path):
        installed_at_070(vendor_repo, adopter, monkeypatch, "atool")
        other = vendor_repo("zed")
        release(other, "1.0.0")
        _main(monkeypatch, other.url)
        release(other, "1.1.0")
        before = state(adopter, "atool")
        output = tmp_path / "github-output"
        monkeypatch.setenv("GITHUB_OUTPUT", str(output))
        capsys.readouterr()
        try:
            _main(monkeypatch, "all")
        except SystemExit as exc:  # pragma: no cover - a failure
            assert not exc.code, printed(capsys)
        out = printed(capsys)
        assert "atool: installed 0.7.0" in out and LINE in out
        assert state(adopter, "atool") == before
        assert version_of(adopter, "zed") == "1.1.0"
        assert "changed_count=1" in output.read_text()

    def test_a_named_version_is_installed_as_asked(
            self, vendor_repo, adopter, monkeypatch, capsys):
        installed_at_070(vendor_repo, adopter, monkeypatch)
        _main(monkeypatch, "tool", "--version", "0.4.1")
        assert LINE not in capsys.readouterr().out
        assert version_of(adopter) == "0.4.1"
        assert (adopter / ".vendored/pkg/tool/tool.sh").read_text() == \
            "echo 0.4.1\n"

    def test_a_version_named_by_the_environment_is_installed_as_asked(
            self, vendor_repo, adopter, monkeypatch):
        installed_at_070(vendor_repo, adopter, monkeypatch)
        monkeypatch.setenv("VENDORED_VERSION", "0.4.1")
        _main(monkeypatch, "tool")
        assert version_of(adopter) == "0.4.1"

    def test_force_does_not_lift_the_rule_for_latest(
            self, vendor_repo, adopter, monkeypatch, capsys):
        installed_at_070(vendor_repo, adopter, monkeypatch)
        before = state(adopter)
        _main(monkeypatch, "tool", "--force")
        assert LINE in printed(capsys)
        assert state(adopter) == before

    def test_an_override_is_not_compared(self, vendor_repo, adopter,
                                         monkeypatch, capsys):
        installed_at_070(vendor_repo, adopter, monkeypatch)
        monkeypatch.setenv("VENDORED_OVERRIDES", "tool=v0.4.1")
        _main(monkeypatch, "tool")
        assert LINE not in capsys.readouterr().out
        assert version_of(adopter) == "0.4.1"

    def test_an_installed_commit_id_is_not_compared(
            self, vendor_repo, adopter, monkeypatch, capsys):
        installed_at_070(vendor_repo, adopter, monkeypatch)
        (adopter / ".vendored/manifests/tool.version").write_text(
            "0" * 40 + "\n")
        _main(monkeypatch, "tool")
        assert LINE not in capsys.readouterr().out
        assert version_of(adopter) == "0.4.1"


class TestGoesDown:
    @pytest.mark.parametrize("installed, resolved, down", [
        ("0.7.0", "0.4.1", True),
        ("0.7.0", "0.7.0", False),
        ("0.7.0", "0.10.0", False),
        ("0.10.0", "0.9.9", True),
        (None, "0.4.1", False),
        ("", "0.4.1", False),
        ("abc123" * 6 + "abcd", "0.4.1", False),
        ("0.7.0", None, False),
    ])
    def test_goes_down(self, installed, resolved, down):
        assert inst.goes_down(installed, resolved) is down


# ── the handover (the path madreperla's downgrade took) ───────────────────

from test_handover import (INSTALL, git_vendored_release,  # noqa: E402
                           run_program)


@pytest.fixture
def consumer(vendor_repo, tmp_path, monkeypatch):
    """A repository with git-vendored 0.7.0 installed (this commit's code)
    whose registry names a git-vendored whose newest release is 0.4.1."""
    monkeypatch.delenv("GIT_VENDORED_HANDOVER", raising=False)
    for name in ("VENDORED_OVERRIDES", "VENDORED_VERSION",
                 "VENDORED_VENDOR"):
        monkeypatch.delenv(name, raising=False)
    gv = git_vendored_release(vendor_repo, "0.4.1")
    path = tmp_path / "consumer"
    manifests = path / ".vendored" / "manifests"
    manifests.mkdir(parents=True)
    (path / ".vendored" / "configs").mkdir()
    (path / ".vendored" / "config.json").write_text('{"vendors": {}}\n')
    (manifests / "git-vendored.registry").write_text(
        json.dumps({"repo": gv.url, "package": "git-vendored",
                    "protected": [".vendored/**"]}))
    (path / ".vendored" / "configs" / "git-vendored.json").write_text("{}\n")
    (manifests / "git-vendored.version").write_text("0.7.0\n")
    (manifests / "git-vendored.files").write_text(".vendored/install\n")
    (path / ".vendored" / "install").write_text(INSTALL.read_text())
    return path, gv


class TestHandover:
    @pytest.mark.parametrize("args", [["all"], ["git-vendored"],
                                      ["all", "--force"]])
    def test_latest_lower_is_not_handed_over(self, consumer, args):
        path, gv = consumer
        before = (path / ".vendored/install").read_bytes()
        result = run_program(".vendored/install", args, path)
        out = result.stdout + result.stderr
        assert result.returncode == 0, out
        assert "handing the update over" not in out
        assert (f"warning: git-vendored: installed 0.7.0, latest of "
                f"{gv.url} is git-vendored/v0.4.1 (0.4.1); {LINE}") in out
        assert out.count(LINE) == 1
        assert (path / ".vendored/manifests/git-vendored.version") \
            .read_text() == "0.7.0\n"
        assert (path / ".vendored/install").read_bytes() == before

    def test_a_named_version_is_handed_over(self, consumer):
        path, _ = consumer
        result = run_program(".vendored/install",
                             ["git-vendored", "--version", "0.4.1"], path)
        out = result.stdout + result.stderr
        assert result.returncode == 0, out
        assert ("handing the update over to git-vendored "
                "git-vendored/v0.4.1") in out
        assert (path / ".vendored/manifests/git-vendored.version") \
            .read_text().strip() == "0.4.1"


class TestHandoverInProcess:
    """handover() itself: None (no clone) for a lower latest."""

    @pytest.fixture
    def gv(self, vendor_repo, tmp_path, monkeypatch):
        import test_handover as th
        monkeypatch.delenv("GIT_VENDORED_HANDOVER", raising=False)
        for name in ("VENDORED_OVERRIDES", "VENDORED_VERSION",
                     "VENDORED_VENDOR"):
            monkeypatch.delenv(name, raising=False)
        path = tmp_path / "adopter"
        (path / ".vendored" / "manifests").mkdir(parents=True)
        (path / ".vendored" / "install").write_text("# installed\n")
        (path / ".vendored/manifests/git-vendored.version").write_text(
            "0.7.0\n")
        monkeypatch.chdir(path)
        monkeypatch.setattr(th.inst, "__file__",
                            str(path / ".vendored" / "install"))
        monkeypatch.setenv("HANDOVER_TEST_LOG", str(tmp_path / "log.json"))
        repo = vendor_repo("git-vendored")
        repo.write("templates/install", th.RECORDER)
        repo.commit("one")
        repo.tag("v0.4.1")
        th.register(path, repo.url)
        th.inst._LABELS_READ.clear()
        th.inst._OVERRIDE_SHAS.clear()
        return th, path, tmp_path

    def test_no_clone_for_a_lower_latest(self, gv, monkeypatch):
        th, path, tmp_path = gv
        calls = th.spy_run(monkeypatch)
        assert th.inst.handover(["all"]) is None
        assert th.inst.handover(["all", "--force"]) is None
        assert not any("clone" in c[0] for c in calls)
        assert not (tmp_path / "log.json").exists()

    def test_named_version_and_override_still_hand_over(self, gv,
                                                         monkeypatch):
        th, path, tmp_path = gv
        assert th.run_handover(["all", "--version", "0.4.1"]) == 0
        assert json.loads((tmp_path / "log.json").read_text())[
            "handover"] == "0.4.1"
        (tmp_path / "log.json").unlink()
        th.inst._LABELS_READ.clear()
        monkeypatch.setenv("VENDORED_OVERRIDES", "git-vendored=v0.4.1")
        assert th.run_handover(["all"]) == 0
        assert json.loads((tmp_path / "log.json").read_text())[
            "handover"] == "0.4.1"
