"""`install check-vendor-contract`: whether a vendor can be installed, by an
install's own steps up to the first that writes."""

import base64
import importlib.machinery
import importlib.util
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import subprocess as _real_subprocess

import pytest

from conftest import install_json

ROOT = Path(__file__).parent.parent
INSTALL = ROOT / "templates" / "install"


def _load_install():
    loader = importlib.machinery.SourceFileLoader("contract_install",
                                                  str(INSTALL))
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


inst = _load_install()
validate = inst.check_vendor_contract

SHA_A = "a" * 40
SHA_B = "b" * 40


def lines(tags, version="latest", address="owner/tool"):
    """What the check says of a repository with `tags`, up to its fetch."""
    said = []
    repo, package = inst.parse_address(address)
    with patch.object(inst, "ls_remote", return_value=(tags, None)), \
            patch.object(inst, "fetch_vendor", side_effect=SystemExit(1)):
        inst.check_steps(repo, package, version,
                         lambda what, *why, held=None: said.append(
                             (what, held or "; ".join(why))) or not why)
    return dict(said)


# ── The version ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("tags,version,address,resolved", [
    (["v0.0.9", "v0.0.10"], "latest", "o/tool", "0.0.10"),
    (["1.0.0"], "", "o/tool", "1.0.0"),
    (["latest", "v2.0.0", "nightly-3", "v9.x", "v", "v3.0", "v3.0.0.1",
      "v03.0.0"], "latest", "o/tool", "2.0.0"),
    (["v1.0.0", "sub/v9.9.9"], "latest", "o/tool", "1.0.0"),
    (["v1.0.0", "sub/v9.9.9"], "latest", "o/tool:sub", "9.9.9"),
    (["v1.0.0", "sub/v9.9.9"], "9.9.9", "o/tool:sub", "9.9.9"),
    (["1.2.3"], "1.2.3", "o/tool", "1.2.3"),
    (["v1.2.3"], "v1.2.3", "o/tool", "1.2.3"),
    (["v1.0.0"], "2.0.0", "o/tool", "no tag for 2.0.0"),
    (["latest"], "latest", "o/tool", "no version tags found"),
    (["v1.0.0"], "latest", "o/tool:sub",
     "no version tags found in the series sub/vX.Y.Z"),
])
def test_the_version(tags, version, address, resolved):
    said = lines(dict.fromkeys(tags, SHA_A), version, address)
    assert said["Version resolvable"] == resolved


@pytest.mark.parametrize("version", ["latest", "1.0.0"])
@pytest.mark.parametrize("tags", [
    {"1.0.0": SHA_B, "v1.0.0": SHA_A}, {"v1.0.0": SHA_A, "1.0.0": SHA_B}])
def test_the_tag_with_a_v_is_the_one_fetched(tags, version):
    fetched = []

    def fetch(repo, tag, token, commit):
        fetched.append((tag, commit))
        raise SystemExit(1)
    with patch.object(inst, "ls_remote", return_value=(tags, None)), \
            patch.object(inst, "fetch_vendor", fetch):
        assert validate("owner/tool", version) == 1
    assert fetched == [("v1.0.0", SHA_A)]


# ── The token ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("env, expected", [
    # the installer's order (docs/tokens.md): private names, then public
    ({"GH_TOKEN": "gh-tok"}, "gh-tok"),
    ({"GH_TOKEN": "gh-tok", "GITHUB_TOKEN": "github-tok"}, "github-tok"),
    ({"CICD_WRITE_TOKEN": "w", "GITHUB_TOKEN": "github-tok"}, "w"),
    ({"CICD_READ_TOKEN": "r", "CICD_WRITE_TOKEN": "w",
      "GITHUB_TOKEN": "github-tok", "GH_TOKEN": "gh-tok"}, "r"),
    ({"CICD_READ_TOKEN": "", "GITHUB_TOKEN": "", "GH_TOKEN": "gh-tok"},
     "gh-tok"),
    ({"VENDOR_PAT": "o"}, ""), ({}, "")])
def test_the_token(monkeypatch, env, expected):
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    with patch.object(inst, "ls_remote",
                      return_value=(None, "gone")) as listed:
        assert validate("owner/tool") == 1
    listed.assert_called_once_with("owner/tool", expected)


def test_a_token_for_a_host_without_an_adapter(hosts_as_they_are, monkeypatch,
                                               capsys):
    """The form it is sent in is not known: said as a check that failed."""
    monkeypatch.setenv("CICD_READ_TOKEN", "made-up")
    assert validate("https://nowhere.example/o/r.git") == 1
    out = capsys.readouterr().out
    assert "[FAIL] Repo exists -- cannot access https://nowhere.example/o/r" \
        ".git: no host adapter for nowhere.example: " in out
    assert "Result: FAIL (1/1 checks failed)" in out


# ── The command line ──────────────────────────────────────────────────────

@pytest.mark.parametrize("argv,asked", [
    (["owner/repo"], ("owner/repo", "latest")),
    (["owner/repo", "--version", "1.0.0"], ("owner/repo", "1.0.0")),
    (["--version", "1.0.0", "owner/repo"], ("owner/repo", "1.0.0"))])
@pytest.mark.parametrize("code", [0, 1])
def test_the_command_line(monkeypatch, argv, asked, code):
    given = []

    def check(address, version):
        given.append((address, version))
        return code
    monkeypatch.setitem(inst.INSTALLS_NOTHING, "check-vendor-contract", (
        check, *inst.INSTALLS_NOTHING["check-vendor-contract"][1:]))
    with pytest.raises(SystemExit) as stopped:
        inst.run_command(["check-vendor-contract", *argv])
    assert stopped.value.code == code
    assert given == [asked]


@pytest.mark.parametrize("name", inst.INSTALLS_NOTHING)
def test_a_command_and_a_vendor_of_that_name(name, monkeypatch):
    assert inst.asked_command([name]) == name
    assert inst.asked_command([name, "x"]) == name
    for argv in ([], ["all"], ["all", name], ["--force", name], ["tool"]):
        assert inst.asked_command(argv) is None
    # a vendor that is registered under it is updated as before
    inst.write_registry(name, {"repo": "o/r"})
    assert inst.asked_command([name]) is None
    assert inst.asked_command([name, "--pr"]) is None
    assert inst.asked_command([name, "x"]) == name
    # a run that was handed over is an install, whatever its arguments
    monkeypatch.setenv("GIT_VENDORED_HANDOVER", "9.9.9")
    assert inst.asked_command([name, "x"]) is None
    assert inst.run_command([name, "x"]) is None


# ── Tests: end-to-end validate against local git vendors ────────────────

FILES = (("tool", ".vendored/pkg/{vendor}/tool", True),
         ("templates", ".vendored/pkg/{vendor}/templates"))
GOOD = install_json(*FILES, config={"template": "config.json"})


def _vendor(vendor_repo, shipped=GOOD, tag="v1.2.0", name="tool"):
    repo = vendor_repo(name)
    repo.write("install.json", shipped)
    repo.write("config.json", "{}\n")
    repo.write("tool", "#!/bin/bash\necho tool\n")
    repo.write("templates/a.txt", "a\n")
    repo.commit("v1")
    if tag:
        repo.tag(tag)
    return repo


def _tmp_entries():
    return {p for p in os.listdir(tempfile.gettempdir())
            if p.startswith("gv-vendor-")}


def _no_tmp_left(before):
    return _tmp_entries() <= before


@pytest.fixture(autouse=True)
def own_tmp(tmp_path, monkeypatch):
    """A temp dir of each test's own, for tempfile here and TMPDIR in the
    processes it starts: the leak checks (_tmp_entries, _no_tmp_left) then
    read only this test's entries, not another test's (another pytest-xdist
    worker's, or another checkout's suite) in the shared system temp dir."""
    own = tmp_path / "tmp"
    own.mkdir()
    monkeypatch.setenv("TMPDIR", str(own))
    monkeypatch.setattr(tempfile, "tempdir", str(own))
    return own


class TestValidateEndToEnd:
    def test_compliant_repo_passes_every_check(self, vendor_repo, capsys, own_tmp):
        repo = _vendor(vendor_repo)
        before = _tmp_entries()
        assert tempfile.gettempdir() == str(own_tmp)
        assert validate(repo.url) == 0
        out = capsys.readouterr().out
        assert f"Validating vendor contract: {repo.url}" in out
        assert [l for l in out.splitlines() if l.startswith("  [")] == [
            "  [PASS] Repo exists",
            "  [PASS] Version resolvable (1.2.0)",
            "  [PASS] install.json exists (install.json)",
            "  [PASS] install.json matches its schema",
            "  [PASS] Every `from` exists (2 entries)",
            "  [PASS] Every `to` is permitted (2 files)",
            "  [PASS] Its config is valid",
        ]
        assert "Result: PASS (7/7 checks passed)" in out
        assert _no_tmp_left(before)

    def test_a_vendor_that_still_ships_registry_protected_passes(
            self, vendor_repo, capsys):
        repo = _vendor(vendor_repo, shipped=install_json(
            *FILES, registry={"protected": [".vendored/pkg/tool/**"]}))
        assert validate(repo.url) == 0
        out = capsys.readouterr().out
        assert "  [PASS] install.json matches its schema\n" in out
        assert "protected" not in out

    @pytest.mark.parametrize("shipped,said", [
        ("{", ["install.json matches its schema -- install.json cannot be "
               "read"]),
        (install_json(*FILES, hooks=["x"]),
         ["install.json matches its schema -- install.json: unknown field "
          "hooks"]),
        (install_json(("gone", ".vendored/pkg/tool/gone"),
                      ("tool", "bin/tool"),
                      config={"schema": "config.json"},
                      generates={"paths": ["docs/**"], "command": ["make"]}),
         ["Every `from` exists -- gone: no such file",
          "Every `to` is permitted -- bin/tool: it is neither",
          "Its config is valid -- schema config.json: not a JSON Schema",
          "What it generates is within the limits -- command: make is not a "
          "file"]),
    ])
    def test_each_failure_is_said(self, vendor_repo, capsys, shipped, said):
        repo = _vendor(vendor_repo, shipped=shipped)
        assert validate(repo.url) == 1
        out = capsys.readouterr().out
        for line in said:
            assert f"  [FAIL] {line}" in out
        assert out.count("[FAIL]") == len(said)

    def test_inaccessible_repo_stops_early(self, vendor_repo, tmp_path, capsys):
        url = (tmp_path / "missing").as_uri()
        assert validate(url) == 1
        out = capsys.readouterr().out
        assert f"[FAIL] Repo exists -- cannot access {url}" in out
        assert "Result: FAIL (1/1 checks failed)" in out

    def test_no_version_tags_stops_early(self, vendor_repo, capsys):
        repo = _vendor(vendor_repo, tag="latest")
        assert validate(repo.url) == 1
        out = capsys.readouterr().out
        assert "[FAIL] Version resolvable -- no version tags found" in out
        assert "Result: FAIL (1/2 checks failed)" in out

    def test_explicit_version_without_tag(self, vendor_repo, capsys):
        repo = _vendor(vendor_repo)
        assert validate(repo.url, "9.9.9") == 1
        assert "[FAIL] Version resolvable -- no tag for 9.9.9" in \
            capsys.readouterr().out

    def test_no_install_json_at_tag(self, vendor_repo, capsys):
        repo = vendor_repo()
        repo.write("README", "x\n")
        repo.commit("one")
        repo.tag("v1.0.0")
        repo.write("install.json", GOOD)
        repo.commit("install.json after the tag")
        before = _tmp_entries()
        assert validate(repo.url) == 1
        out = capsys.readouterr().out
        assert "[FAIL] install.json exists -- no install.json" in out
        assert "Result: FAIL (1/3 checks failed)" in out
        assert _no_tmp_left(before)

    def test_fetch_failure_fails(self, vendor_repo, capsys):
        repo = _vendor(vendor_repo)
        with patch.object(inst, "choose_version", return_value=inst.Choice(
                "1.2.0", "v-gone", SHA_A)):
            assert validate(repo.url) == 1
        assert "[FAIL] install.json exists" in capsys.readouterr().out

    def test_an_inaccessible_repo_says_why_in_one_line(
            self, tmp_path, capsys, monkeypatch):
        monkeypatch.setenv("GH_TOKEN", "a-token")
        url = (tmp_path / "missing").as_uri()
        assert validate(url) == 1
        line, = [l for l in capsys.readouterr().out.splitlines()
                 if "[FAIL]" in l]
        assert line.startswith(f"  [FAIL] Repo exists -- cannot access {url}")
        assert "does not appear to be a git repository" in line

    def test_what_passes_is_installed_at_the_same_version(
            self, vendor_repo, capsys, monkeypatch):
        repo = _vendor(vendor_repo)
        repo.commit("two")
        repo.tag("v1.10.0", annotated=True)
        assert validate(repo.url) == 0
        assert "Version resolvable (1.10.0)" in capsys.readouterr().out
        assert os.listdir(".") == []        # nothing was written
        monkeypatch.setattr(sys, "argv", ["install", repo.url])
        inst.main()
        assert inst.read_manifest_version("tool") == "1.10.0"
        assert inst.read_manifest_commit("tool") == \
            repo.rev("v1.10.0^{commit}")


class TestValidateNoGh:
    def test_program_passes_with_gh_absent(self, vendor_repo, tmp_path):
        repo = _vendor(vendor_repo)
        bindir = tmp_path / "bin-no-gh"
        bindir.mkdir()
        for d in os.environ.get("PATH", "").split(os.pathsep):
            if not os.path.isdir(d):
                continue
            for entry in os.listdir(d):
                src = os.path.join(d, entry)
                dst = bindir / entry
                if entry != "gh" and not dst.exists() and os.path.isfile(src) \
                        and os.access(src, os.X_OK):
                    dst.symlink_to(src)
        env = dict(os.environ, PATH=str(bindir))
        proc = _real_subprocess.run(
            [sys.executable, str(INSTALL), "check-vendor-contract", repo.url],
            cwd=str(tmp_path), capture_output=True, text=True, env=env,
            timeout=120)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "Result: PASS (7/7 checks passed)" in proc.stdout


class TestTokenSelection:
    def _envs(self, monkeypatch):
        calls = []
        real = inst.subprocess.run

        def spy(cmd, **kwargs):
            calls.append((cmd, kwargs))
            return real(cmd, **kwargs)
        monkeypatch.setattr(inst.subprocess, "run", spy)
        return calls

    @pytest.fixture(autouse=True)
    def _no_ambient_git_config(self, monkeypatch):
        for key in list(os.environ):
            if key.startswith("GIT_CONFIG_") and key not in (
                    "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"):
                monkeypatch.delenv(key)

    def test_gh_token_goes_to_git_as_header(self, vendor_repo,
                                            monkeypatch, capsys):
        repo = _vendor(vendor_repo)
        monkeypatch.setenv("GH_TOKEN", "gh-tok")
        calls = self._envs(monkeypatch)
        assert validate(repo.url) == 0
        git_calls = [(c, k) for c, k in calls if c[0] == "git" and "-C" not in c
                     and c[1] != "init"]
        assert git_calls
        for cmd, kw in git_calls:
            assert not any("gh-tok" in part for part in cmd)
            env = kw["env"]
            value = env[f"GIT_CONFIG_VALUE_{int(env['GIT_CONFIG_COUNT']) - 1}"]
            assert base64.b64decode(value.split()[-1]).decode() == \
                "x-access-token:gh-tok"
        assert "gh-tok" not in capsys.readouterr().out

    def test_no_token_reads_anonymously(self, vendor_repo, monkeypatch):
        repo = _vendor(vendor_repo)
        calls = self._envs(monkeypatch)
        assert validate(repo.url) == 0
        envs = [k["env"] for c, k in calls if "env" in k and k["env"]]
        assert envs
        assert not any("Authorization" in value
                       for env in envs for key, value in env.items()
                       if key.startswith("GIT_CONFIG_VALUE_"))


# ── Tests: a package of a repository (gv-38d8.5) ────────────────────────

def _suite(vendor_repo, with_installer=True):
    """Root vendor at v1.0.0 and package pkg at pkg/v1.0.0, pkg/v2.0.0."""
    repo = vendor_repo("suite")
    repo.write("install.json", GOOD)
    repo.write("config.json", "{}\n")
    repo.write("templates/a", "a\n")
    repo.write("tool", "root\n")
    repo.write("pkg/tool", "package\n")
    if with_installer:
        repo.write("pkg/install.json", install_json(FILES[0]))
    repo.commit("one")
    repo.tag("v1.0.0")
    repo.tag("pkg/v1.0.0")
    repo.write("pkg/tool", "package 2\n")
    repo.commit("two")
    repo.tag("pkg/v2.0.0")
    return repo


class TestValidatePackage:
    def test_package_passes(self, vendor_repo, capsys):
        repo = _suite(vendor_repo)
        assert validate(f"{repo.url}:pkg") == 0, capsys.readouterr().out
        out = capsys.readouterr().out
        assert f"Validating vendor contract: {repo.url}:pkg" in out
        assert "  [PASS] install.json exists (pkg/install.json)" in out
        assert "  [PASS] Version resolvable (2.0.0)" in out
        assert "Result: PASS (6/6 checks passed)" in out

    @pytest.mark.parametrize("version", ["1.0.0", "v1.0.0"])
    def test_package_named_version(self, vendor_repo, capsys, version):
        repo = _suite(vendor_repo)
        assert validate(f"{repo.url}:pkg", version) == 0, \
            capsys.readouterr().out
        assert "  [PASS] Version resolvable (1.0.0)" in capsys.readouterr().out

    def test_root_of_the_same_repository_is_unaffected(self, vendor_repo,
                                                       capsys):
        repo = _suite(vendor_repo)
        assert validate(repo.url) == 0, capsys.readouterr().out
        assert "  [PASS] Version resolvable (1.0.0)" in capsys.readouterr().out

    def test_package_without_install_json_fails_naming_it(self, vendor_repo,
                                                        capsys):
        repo = _suite(vendor_repo, with_installer=False)
        assert validate(f"{repo.url}:pkg") == 1
        out = capsys.readouterr().out
        assert "  [FAIL] install.json exists -- no pkg/install.json" in out

    def test_package_without_tags_fails_naming_the_series(self, vendor_repo,
                                                          capsys):
        repo = _suite(vendor_repo)
        assert validate(f"{repo.url}:other") == 1
        out = capsys.readouterr().out
        assert "no version tags found in the series other/vX.Y.Z" in out

    def test_invalid_address(self, capsys):
        assert validate("owner/repo:-x") == 1
        assert "Invalid vendor address" in capsys.readouterr().out
