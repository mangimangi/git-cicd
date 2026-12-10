"""Moving an install to the packages (gcd-478d.1).

`.vendored/install <repo>:<package>` for a vendor registered under the
package's name as the root vendor of a repository named after it (as
mangimangi/git-semver is the vendor git-semver) moves that vendor to the
package: the package is installed in its place, its registry becomes the
one the package ships (the repository's own fields kept), its config keeps
the repository's values, and the files of the old install the package does
not list are removed. Each test builds its scratch vendor repositories and
reads them through file:// URLs; nothing reaches the network.
"""

import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


def _import_install():
    filepath = str(ROOT / "templates" / "install")
    loader = importlib.machinery.SourceFileLoader("vendored_install_move",
                                                  filepath)
    spec = importlib.util.spec_from_file_location("vendored_install_move",
                                                  filepath, loader=loader)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = filepath
    spec.loader.exec_module(module)
    return module


inst = _import_install()

# The installer of the old repository's root vendor and of the package:
# copies tool.sh (and old.yml, a workflow, when it has one), creates the
# config (.vendored/configs/<vendor>.json) from config.json beside it only
# when it is missing (so it ships its registry, in `_vendor`, only then, as
# git-semver does), and writes its manifest; with a file `fail` beside it,
# it fails before the config.
INSTALL_SH = """#!/bin/bash
set -euo pipefail
here="$VENDOR_CHECKOUT${VENDOR_PACKAGE:+/$VENDOR_PACKAGE}"
mkdir -p "$VENDOR_INSTALL_DIR"
cp "$here/tool.sh" "$VENDOR_INSTALL_DIR/tool.sh"
files=("$VENDOR_INSTALL_DIR/tool.sh")
if [ -f "$here/old.yml" ]; then
    mkdir -p .github/workflows
    cp "$here/old.yml" .github/workflows/old.yml
    files+=(.github/workflows/old.yml)
fi
if [ -f "$here/fail" ]; then
    exit 1
fi
name="$(basename "$VENDOR_INSTALL_DIR")"
mkdir -p .vendored/configs
if [ ! -f ".vendored/configs/$name.json" ]; then
    cp "$here/config.json" ".vendored/configs/$name.json"
fi
printf '%s\\n' "${files[@]}" > "$VENDOR_MANIFEST"
"""


def _config(registry, **keys):
    return json.dumps({**keys, "_vendor": registry}, indent=2) + "\n"


def old_repo(vendor_repo, name="tool", versions=("1.0.0",)):
    """A repository `name` whose root vendor installs tool.sh and old.yml."""
    repo = vendor_repo(name)
    for version in versions:
        repo.write("install.sh", INSTALL_SH)
        repo.write("tool.sh", f"echo old {version}\n")
        repo.write("old.yml", "name: old\n")
        repo.write("config.json", _config(
            {"repo": repo.url, "install_branch": f"chore/install-{name}",
             "protected": [f".vendored/pkg/{name}/**",
                           ".github/workflows/old.yml"],
             "allowed": [f".vendored/configs/{name}.json"]},
            mode="old", shared="old"))
        repo.commit(version)
        repo.tag(f"v{version}")
    return repo


def package_repo(vendor_repo, name="tools", package="tool",
                 versions=("2.0.0",), root=False):
    """A repository `name` with the package `package` (and a root vendor
    like old_repo's when `root`), tagged <package>/vX.Y.Z (and vX.Y.Z)."""
    repo = vendor_repo(name)
    for version in versions:
        repo.write(f"{package}/install.sh", INSTALL_SH)
        repo.write(f"{package}/tool.sh", f"echo package {version}\n")
        repo.write(f"{package}/config.json", _config(
            {"repo": repo.url, "package": package,
             "install_branch": f"chore/install-{package}",
             "protected": [f".vendored/pkg/{package}/**"],
             "allowed": [f".vendored/configs/{package}.json"]},
            mode="package", added="package"))
        if root:
            repo.write("install.sh", INSTALL_SH)
            repo.write("tool.sh", f"echo old {version}\n")
            repo.write("old.yml", "name: old\n")
            repo.write("config.json", _config(
                {"repo": repo.url, "install_branch": f"chore/install-{name}",
                 "protected": [f".vendored/pkg/{name}/**",
                               ".github/workflows/old.yml"]},
                mode="old"))
        repo.commit(version)
        repo.tag(f"{package}/v{version}")
        if root:
            repo.tag(f"v{version}")
    return repo


@pytest.fixture
def adopter(tmp_path, monkeypatch):
    path = tmp_path / "adopter"
    (path / ".vendored").mkdir(parents=True)
    (path / ".vendored" / "config.json").write_text('{"vendors": {}}\n')
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    monkeypatch.chdir(path)
    monkeypatch.delenv("GIT_DEPS_OVERRIDES", raising=False)
    monkeypatch.delenv("VENDORED_OVERRIDES", raising=False)
    return path


def _main(monkeypatch, *args):
    inst._LABELS_READ.clear()
    inst._OVERRIDE_SHAS.clear()
    monkeypatch.setattr(sys, "argv", ["install", *args])
    inst.main()


def read(adopter, relpath):
    path = adopter / relpath
    return path.read_text() if path.exists() else None


def manifest(adopter, name, kind):
    text = read(adopter, f".vendored/manifests/{name}.{kind}")
    return text.strip() if text is not None else None


def registry(adopter, name="tool"):
    return json.loads(read(adopter, f".vendored/manifests/{name}.registry"))


def config(adopter, name="tool"):
    return json.loads(read(adopter, f".vendored/configs/{name}.json"))


def tree(adopter):
    """Every file of the adopter but .git, with its content."""
    return {str(p.relative_to(adopter)): p.read_bytes()
            for p in sorted(adopter.rglob("*"))
            if p.is_file() and ".git" not in p.relative_to(adopter).parts}


def install_old(adopter, monkeypatch, old, **repository_fields):
    """The old repository's root vendor installed; the repository's own
    config value and registry fields set as a repository sets them."""
    _main(monkeypatch, old.url)
    assert manifest(adopter, "tool", "version") == "1.0.0"
    assert (adopter / ".github/workflows/old.yml").is_file()
    path = adopter / ".vendored/configs/tool.json"
    path.write_text(json.dumps({**config(adopter), "mode": "mine"},
                               indent=2) + "\n")
    if repository_fields:
        reg = {**registry(adopter), **repository_fields}
        inst.write_registry("tool", reg)


class TestMove:
    def test_moves_a_root_vendor_of_another_repository_to_the_package(
            self, vendor_repo, adopter, monkeypatch, capsys):
        old = old_repo(vendor_repo)
        new = package_repo(vendor_repo)
        install_old(adopter, monkeypatch, old, automerge=True)
        config_before = read(adopter, ".vendored/configs/tool.json")
        capsys.readouterr()

        _main(monkeypatch, f"{new.url}:tool")

        out = capsys.readouterr().out
        assert (f"tool is registered for {old.url}; moving it to "
                f"{new.url}:tool") in out
        assert "tool: 1.0.0 -> 2.0.0" in out
        assert ("  .vendored/configs/tool.json set aside while the "
                "package's installer runs") in out
        assert ("  removed .github/workflows/old.yml (the old install's; "
                "the package does not install it)") in out
        assert "changed=true" in out
        # The registry the package ships, the repository's field kept.
        assert registry(adopter) == {
            "repo": new.url, "package": "tool",
            "install_branch": "chore/install-tool",
            "protected": [".vendored/pkg/tool/**"],
            "allowed": [".vendored/configs/tool.json"],
            "automerge": True}
        # The repository's config as it was, byte for byte (the package's
        # template, with its key "added", only lent the registry).
        assert read(adopter, ".vendored/configs/tool.json") == config_before
        assert config(adopter) == {"mode": "mine", "shared": "old"}
        assert manifest(adopter, "tool", "version") == "2.0.0"
        assert manifest(adopter, "tool", "commit") == new.rev("tool/v2.0.0")
        assert manifest(adopter, "tool", "files") == ".vendored/pkg/tool/tool.sh"
        assert read(adopter, ".vendored/pkg/tool/tool.sh") == \
            "echo package 2.0.0\n"
        assert not (adopter / ".github/workflows/old.yml").exists()

    def test_after_the_move_all_and_the_address_change_nothing(
            self, vendor_repo, adopter, monkeypatch, capsys):
        old = old_repo(vendor_repo)
        new = package_repo(vendor_repo)
        install_old(adopter, monkeypatch, old)
        _main(monkeypatch, f"{new.url}:tool")
        before = tree(adopter)
        capsys.readouterr()
        _main(monkeypatch, "all")
        assert "tool: already at tool/v2.0.0, skipping" in \
            capsys.readouterr().out
        _main(monkeypatch, f"{new.url}:tool")
        out = capsys.readouterr().out
        assert f"{new.url}:tool is registered as vendor 'tool'" in out
        assert "moving" not in out
        assert tree(adopter) == before

    def test_moves_even_to_the_same_version(self, vendor_repo, adopter,
                                            monkeypatch, capsys):
        old = old_repo(vendor_repo, versions=("1.0.0",))
        new = package_repo(vendor_repo, versions=("1.0.0",))
        install_old(adopter, monkeypatch, old)
        capsys.readouterr()
        _main(monkeypatch, f"{new.url}:tool")
        assert "tool: 1.0.0 -> 1.0.0" in capsys.readouterr().out
        assert registry(adopter)["repo"] == new.url
        assert read(adopter, ".vendored/pkg/tool/tool.sh") == \
            "echo package 1.0.0\n"

    def test_moves_at_the_version_given(self, vendor_repo, adopter,
                                        monkeypatch):
        old = old_repo(vendor_repo)
        new = package_repo(vendor_repo, versions=("2.0.0", "2.1.0"))
        install_old(adopter, monkeypatch, old)
        _main(monkeypatch, f"{new.url}:tool", "--version", "2.0.0")
        assert manifest(adopter, "tool", "version") == "2.0.0"
        assert registry(adopter)["package"] == "tool"

    def test_moves_the_root_vendor_of_the_same_repository_to_its_package(
            self, vendor_repo, adopter, monkeypatch, capsys):
        repo = package_repo(vendor_repo, name="tool", package="tool",
                            versions=("1.0.0",), root=True)
        _main(monkeypatch, repo.url)
        assert "package" not in registry(adopter)
        assert (adopter / ".github/workflows/old.yml").is_file()
        capsys.readouterr()
        _main(monkeypatch, f"{repo.url}:tool")
        assert (f"tool is registered for {repo.url}; moving it to "
                f"{repo.url}:tool") in capsys.readouterr().out
        assert registry(adopter)["package"] == "tool"
        assert registry(adopter)["protected"] == [".vendored/pkg/tool/**"]
        assert manifest(adopter, "tool", "commit") == repo.rev("tool/v1.0.0")
        assert not (adopter / ".github/workflows/old.yml").exists()

    def test_moves_under_the_name_given(self, vendor_repo, adopter,
                                        monkeypatch, capsys):
        old = old_repo(vendor_repo)
        new = package_repo(vendor_repo)
        install_old(adopter, monkeypatch, old)
        capsys.readouterr()
        _main(monkeypatch, f"{new.url}:tool", "--name", "tool")
        assert "moving it to" in capsys.readouterr().out
        assert registry(adopter)["package"] == "tool"

    def test_an_override_keyed_by_the_new_address_is_used(
            self, vendor_repo, adopter, monkeypatch, capsys):
        old = old_repo(vendor_repo)
        new = package_repo(vendor_repo)
        install_old(adopter, monkeypatch, old)
        new.write("tool/tool.sh", "echo package head\n")
        head = new.commit("head")
        monkeypatch.setenv("VENDORED_OVERRIDES", f"{new.url}:tool={head}")
        capsys.readouterr()
        _main(monkeypatch, f"{new.url}:tool")
        out = capsys.readouterr().out
        assert "names no vendor of this run" not in out
        assert manifest(adopter, "tool", "version") == head
        assert read(adopter, ".vendored/pkg/tool/tool.sh") == \
            "echo package head\n"

    def test_a_failed_install_puts_the_config_back(
            self, vendor_repo, adopter, monkeypatch):
        old = old_repo(vendor_repo)
        new = package_repo(vendor_repo)
        new.write("tool/fail", "")
        new.commit("fails")
        new.tag("tool/v3.0.0")
        install_old(adopter, monkeypatch, old)
        config_before = read(adopter, ".vendored/configs/tool.json")
        registry_before = read(adopter, ".vendored/manifests/tool.registry")
        with pytest.raises(SystemExit):
            _main(monkeypatch, f"{new.url}:tool")
        assert read(adopter, ".vendored/configs/tool.json") == config_before
        assert read(adopter, ".vendored/manifests/tool.registry") == \
            registry_before
        assert manifest(adopter, "tool", "version") == "1.0.0"

    def test_a_vendor_with_no_config_is_moved(self, vendor_repo, adopter,
                                              monkeypatch):
        old = old_repo(vendor_repo)
        new = package_repo(vendor_repo)
        _main(monkeypatch, old.url)
        # Its registry lives in its .registry; no config file of its own.
        (adopter / ".vendored/configs/tool.json").unlink()
        (adopter / ".vendored/configs").rmdir()
        (adopter / ".vendored/config.json").write_text(json.dumps(
            {"vendors": {"tool": registry(adopter)}}) + "\n")
        _main(monkeypatch, f"{new.url}:tool")
        assert registry(adopter)["repo"] == new.url
        assert manifest(adopter, "tool", "version") == "2.0.0"


class TestNotMoved:
    def test_a_vendor_not_named_after_the_package_is_refused(
            self, vendor_repo, adopter, monkeypatch, capsys):
        old = old_repo(vendor_repo, name="other")
        new = package_repo(vendor_repo, package="other-tool")
        _main(monkeypatch, old.url, "--name", "other-tool")
        before = tree(adopter)
        capsys.readouterr()
        with pytest.raises(SystemExit):
            _main(monkeypatch, f"{new.url}:other-tool")
        out = capsys.readouterr().out
        assert (f"::error::Vendor 'other-tool' is already registered for "
                f"{old.url}, not {new.url}:other-tool.") in out
        assert "moving" not in out
        assert tree(adopter) == before

    def test_a_package_of_another_repository_is_refused(
            self, vendor_repo, adopter, monkeypatch, capsys):
        first = package_repo(vendor_repo, name="first")
        second = package_repo(vendor_repo, name="second")
        _main(monkeypatch, f"{first.url}:tool")
        capsys.readouterr()
        with pytest.raises(SystemExit):
            _main(monkeypatch, f"{second.url}:tool")
        assert (f"::error::Vendor 'tool' is already registered for "
                f"{first.url}:tool, not {second.url}:tool.") in \
            capsys.readouterr().out

    def test_a_root_address_is_refused_as_before(
            self, vendor_repo, adopter, monkeypatch, capsys):
        old = old_repo(vendor_repo)
        other = vendor_repo("elsewhere")
        _main(monkeypatch, old.url)
        capsys.readouterr()
        with pytest.raises(SystemExit):
            _main(monkeypatch, other.url, "--name", "tool")
        assert "::error::Vendor 'tool' is already registered for" in \
            capsys.readouterr().out


class TestHelpers:
    def test_vendor_to_move(self):
        vendors = {"tool": {"repo": "o/tool"},
                   "pkg": {"repo": "o/x", "package": "pkg"},
                   "norepo": {}}
        assert inst.vendor_to_move("n/r", vendors, None, "tool") == "tool"
        assert inst.vendor_to_move("o/tool", vendors, None, "tool") == "tool"
        assert inst.vendor_to_move("n/r", vendors, None, None) is None
        assert inst.vendor_to_move("n/r", vendors, None, "pkg") is None
        assert inst.vendor_to_move("n/r", vendors, None, "norepo") is None
        assert inst.vendor_to_move("n/r", vendors, None, "absent") is None
        assert inst.vendor_to_move("n/r", vendors, "tool", "other") is None
        # (repo, package) registered already: that vendor is updated.
        assert inst.vendor_to_move("o/x", vendors, None, "pkg") is None

    def test_remove_unlisted(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        for name in ("kept", "gone"):
            (tmp_path / name).write_text(name)
        (tmp_path / "dir").mkdir()
        (tmp_path / "link").symlink_to(tmp_path / "absent")
        inst.remove_unlisted(["kept", "gone", "dir", "link", "missing"],
                             ["kept"])
        assert sorted(p.name for p in tmp_path.iterdir()) == ["dir", "kept"]
        out = capsys.readouterr().out
        assert "removed gone" in out and "removed link" in out
        inst.remove_unlisted(None, None)

    @pytest.mark.parametrize("moved, runs", [(False, False), (True, True)])
    def test_regenerates_after_a_moved_git_cicd(self, monkeypatch, moved,
                                                runs):
        calls = []
        monkeypatch.setattr(inst, "git_cicd_installed", lambda: True)
        monkeypatch.setattr(inst, "regenerate_workflows",
                            lambda: calls.append(1))
        result = {"vendor": "git-cicd", "changed": True}
        if moved:
            result["moved"] = True
        inst.regenerate_after_install([result])
        assert bool(calls) == runs
