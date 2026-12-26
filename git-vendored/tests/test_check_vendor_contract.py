"""Tests for the check-vendor-contract script."""

import base64
import importlib.machinery
import importlib.util
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import subprocess as _real_subprocess

import pytest

from conftest import install_json

# ── Import check-vendor-contract script as module ─────────────────────────────────────

ROOT = Path(__file__).parent.parent


def _import_validate():
    filepath = str(ROOT / "check-vendor-contract")
    loader = importlib.machinery.SourceFileLoader("vendored_validate", filepath)
    spec = importlib.util.spec_from_file_location("vendored_validate", filepath, loader=loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules["vendored_validate"] = module
    spec.loader.exec_module(module)
    return module


val = _import_validate()

SHA_A = "a" * 40
SHA_B = "b" * 40


# ── Tests: pick_version ──────────────────────────────────────────────────

class TestPickVersion:
    def test_latest_is_numeric_max(self):
        tags = {"v0.0.9": SHA_A, "v0.0.10": SHA_B}
        resolved, reason = val.pick_version(tags, "latest")
        assert resolved == val.INSTALL.Resolved("0.0.10", "v0.0.10", SHA_B)
        assert reason is None

    def test_empty_request_means_latest(self):
        resolved, _ = val.pick_version({"1.0.0": SHA_A}, "")
        assert resolved == val.INSTALL.Resolved("1.0.0", "1.0.0", SHA_A)

    def test_non_version_tags_ignored(self):
        tags = {"latest": SHA_B, "v2.0.0": SHA_A, "nightly-3": SHA_B,
                "v9.x": SHA_B, "v": SHA_B,
                "v3.0": SHA_B, "v3.0.0.1": SHA_B, "v03.0.0": SHA_B}
        resolved, _ = val.pick_version(tags, "latest")
        assert resolved.tag == "v2.0.0"

    def test_component_series_separate(self):
        tags = {"v1.0.0": SHA_A, "sub/v9.9.9": SHA_B}
        root, _ = val.pick_version(tags, "latest")
        assert root.version == "1.0.0"
        sub, _ = val.pick_version(tags, "latest", prefix="sub/")
        assert sub == val.INSTALL.Resolved("9.9.9", "sub/v9.9.9", SHA_B)
        explicit, _ = val.pick_version(tags, "9.9.9", prefix="sub/")
        assert explicit.tag == "sub/v9.9.9"

    def test_v_tag_preferred_over_bare(self):
        tags = {"1.0.0": SHA_B, "v1.0.0": SHA_A}
        latest, _ = val.pick_version(tags, "latest")
        assert latest.tag == "v1.0.0"
        explicit, _ = val.pick_version(tags, "1.0.0")
        assert explicit == val.INSTALL.Resolved("1.0.0", "v1.0.0", SHA_A)

    def test_v_tag_preferred_in_either_order(self):
        tags = {"v1.0.0": SHA_A, "1.0.0": SHA_B}
        latest, _ = val.pick_version(tags, "latest")
        assert latest == val.INSTALL.Resolved("1.0.0", "v1.0.0", SHA_A)

    def test_explicit_bare_tag(self):
        resolved, _ = val.pick_version({"1.2.3": SHA_A}, "1.2.3")
        assert resolved == val.INSTALL.Resolved("1.2.3", "1.2.3", SHA_A)

    def test_explicit_missing(self):
        assert val.pick_version({"v1.0.0": SHA_A}, "2.0.0") == \
            (None, "no tag for 2.0.0")

    def test_no_version_tags(self):
        assert val.pick_version({"latest": SHA_A}, "latest") == \
            (None, "no version tags found")


# ── Tests: get_auth_token ────────────────────────────────────────────────

class TestGetAuthToken:
    # The installer's order (docs/tokens.md): private names, then public.
    @pytest.mark.parametrize("env, expected", [
        ({"GH_TOKEN": "gh-tok"}, "gh-tok"),
        ({"GH_TOKEN": "gh-tok", "GITHUB_TOKEN": "github-tok"}, "github-tok"),
        ({"CICD_WRITE_TOKEN": "w", "GITHUB_TOKEN": "github-tok"}, "w"),
        ({"CICD_READ_TOKEN": "r", "CICD_WRITE_TOKEN": "w",
          "GITHUB_TOKEN": "github-tok", "GH_TOKEN": "gh-tok"}, "r"),
        ({"CICD_READ_TOKEN": "", "GITHUB_TOKEN": "", "GH_TOKEN": "gh-tok"},
         "gh-tok"),
    ])
    def test_token_order(self, monkeypatch, env, expected):
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        assert val.get_auth_token() == expected

    def test_returns_none_when_no_token(self):
        assert val.get_auth_token() is None

    def test_only_new_read_name(self, monkeypatch, capsys):
        monkeypatch.setenv("CICD_READ_TOKEN", "r")
        assert val.get_auth_token() == "r"
        assert capsys.readouterr().err == ""

    def test_old_name_vendor_pat_is_ignored(self, monkeypatch, capsys):
        # VENDOR_PAT is retired (gcd-56ee.3): never read, nothing said.
        monkeypatch.setenv("VENDOR_PAT", "o")
        assert val.get_auth_token() is None
        monkeypatch.setenv("GITHUB_TOKEN", "github-tok")
        assert val.get_auth_token() == "github-tok"
        assert capsys.readouterr().err == ""


# ── Tests: ValidationResult ──────────────────────────────────────────────

class TestValidationResult:
    def test_empty_result(self):
        r = val.ValidationResult()
        assert r.pass_count == 0
        assert r.fail_count == 0
        assert r.total == 0
        assert r.all_passed is True

    def test_all_pass(self):
        r = val.ValidationResult()
        r.passed("Check A")
        r.passed("Check B", "detail")
        assert r.pass_count == 2
        assert r.fail_count == 0
        assert r.all_passed is True
        assert "PASS (2/2" in r.summary()

    def test_mixed_results(self):
        r = val.ValidationResult()
        r.passed("Check A")
        r.failed("Check B", "reason")
        assert r.pass_count == 1
        assert r.fail_count == 1
        assert r.all_passed is False
        assert "FAIL (1/2" in r.summary()

    def test_all_fail(self):
        r = val.ValidationResult()
        r.failed("Check A")
        r.failed("Check B")
        assert r.pass_count == 0
        assert r.fail_count == 2
        assert r.all_passed is False


SHA = "a" * 40


def _resolved(version="1.0.0", tag=None, commit=SHA):
    return val.INSTALL.Resolved(version, tag or f"v{version}", commit)


# ── Tests: check_repo_exists (Check 1) ──────────────────────────────────

class TestCheckRepoExists:
    def test_pass(self, vendor_repo):
        repo = vendor_repo()
        commit = repo.commit("one")
        repo.tag("v1.0.0")
        r = val.ValidationResult()
        assert val.check_repo_exists(repo.url, None, r) == {"v1.0.0": commit}
        assert r.checks == [("PASS", "  [PASS] Repo exists")]

    def test_fail(self, vendor_repo, tmp_path):
        url = (tmp_path / "missing").as_uri()
        r = val.ValidationResult()
        assert val.check_repo_exists(url, "tok", r) is None
        assert len(r.checks) == 1
        status, msg = r.checks[0]
        assert status == "FAIL"
        assert msg.startswith(f"  [FAIL] Repo exists -- cannot access {url}: ")
        assert "does not appear to be a git repository" in msg
        assert "\n" not in msg and "tok" not in msg.split(url)[-1]


# ── Tests: check_version_resolvable (Check 3) ───────────────────────────

class TestCheckVersionResolvable:
    def test_explicit_version(self):
        r = val.ValidationResult()
        resolved, reason = val.resolve({"v1.2.3": SHA}, "1.2.3")
        assert val.check_version_resolvable(resolved, reason, r) == "1.2.3"
        assert r.checks == [("PASS", "  [PASS] Version resolvable (1.2.3)")]

    def test_latest_is_highest_version_tag(self):
        resolved, _ = val.resolve({"v0.0.9": SHA, "v0.0.10": "b" * 40,
                                   "latest": SHA}, "latest")
        assert resolved == _resolved("0.0.10", commit="b" * 40)

    def test_none_version_treated_as_latest(self):
        resolved, _ = val.resolve({"v1.0.0": SHA}, None)
        assert resolved.version == "1.0.0"

    def test_fail_no_version_tags(self):
        r = val.ValidationResult()
        resolved, reason = val.resolve({"latest": SHA}, "latest")
        assert val.check_version_resolvable(resolved, reason, r) is None
        assert r.checks == [("FAIL", "  [FAIL] Version resolvable -- "
                                     "no version tags found")]

    def test_fail_explicit_without_tag(self):
        r = val.ValidationResult()
        resolved, reason = val.resolve({"v1.0.0": SHA}, "2.0.0")
        val.check_version_resolvable(resolved, reason, r)
        assert r.checks == [("FAIL", "  [FAIL] Version resolvable -- "
                                     "no tag for 2.0.0")]


# ── Tests: main / CLI ───────────────────────────────────────────────────

class TestMain:
    @patch("vendored_validate.validate", return_value=0)
    def test_main_calls_validate(self, mock_validate):
        with patch("sys.argv", ["validate", "owner/repo"]):
            with pytest.raises(SystemExit) as exc_info:
                val.main()
            assert exc_info.value.code == 0
        mock_validate.assert_called_once_with("owner/repo", "latest")

    @patch("vendored_validate.validate", return_value=0)
    def test_main_with_version(self, mock_validate):
        with patch("sys.argv", ["validate", "owner/repo", "--version", "1.0.0"]):
            with pytest.raises(SystemExit) as exc_info:
                val.main()
            assert exc_info.value.code == 0
        mock_validate.assert_called_once_with("owner/repo", "1.0.0")

    @patch("vendored_validate.validate", return_value=1)
    def test_main_propagates_exit_code(self, mock_validate):
        with patch("sys.argv", ["validate", "owner/repo"]):
            with pytest.raises(SystemExit) as exc_info:
                val.main()
            assert exc_info.value.code == 1


# ── Tests: empty/large manifests ─────────────────────────────────────────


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
        assert val.validate(repo.url) == 0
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
        assert val.validate(repo.url) == 1
        out = capsys.readouterr().out
        for line in said:
            assert f"  [FAIL] {line}" in out
        assert out.count("[FAIL]") == len(said)

    def test_inaccessible_repo_stops_early(self, vendor_repo, tmp_path, capsys):
        url = (tmp_path / "missing").as_uri()
        assert val.validate(url) == 1
        out = capsys.readouterr().out
        assert f"[FAIL] Repo exists -- cannot access {url}" in out
        assert "Result: FAIL (1/1 checks failed)" in out

    def test_no_version_tags_stops_early(self, vendor_repo, capsys):
        repo = _vendor(vendor_repo, tag="latest")
        assert val.validate(repo.url) == 1
        out = capsys.readouterr().out
        assert "[FAIL] Version resolvable -- no version tags found" in out
        assert "Result: FAIL (1/2 checks failed)" in out

    def test_explicit_version_without_tag(self, vendor_repo, capsys):
        repo = _vendor(vendor_repo)
        assert val.validate(repo.url, "9.9.9") == 1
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
        assert val.validate(repo.url) == 1
        out = capsys.readouterr().out
        assert "[FAIL] install.json exists -- no install.json" in out
        assert "Result: FAIL (1/3 checks failed)" in out
        assert _no_tmp_left(before)

    def test_fetch_failure_fails(self, vendor_repo, capsys):
        repo = _vendor(vendor_repo)
        with patch.object(val, "resolve",
                          return_value=(_resolved("1.2.0", tag="v-gone"), None)):
            assert val.validate(repo.url) == 1
        assert "[FAIL] install.json exists" in capsys.readouterr().out

    def test_same_resolution_as_the_installer(self, vendor_repo):
        repo = _vendor(vendor_repo)
        repo.commit("two")
        repo.tag("v1.10.0", annotated=True)
        tags = val.check_repo_exists(repo.url, None, val.ValidationResult())
        resolved, _ = val.resolve(tags, "latest")
        installed = val.INSTALL.resolve_version("tool", repo.url, "latest", "")
        assert resolved == installed
        assert resolved.commit == repo.rev("v1.10.0^{commit}")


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
            [sys.executable, str(ROOT / "check-vendor-contract"), repo.url],
            cwd=str(tmp_path), capture_output=True, text=True, env=env,
            timeout=120)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "Result: PASS (7/7 checks passed)" in proc.stdout


class TestTokenSelection:
    def _envs(self, monkeypatch):
        calls = []
        real = val.INSTALL.subprocess.run

        def spy(cmd, **kwargs):
            calls.append((cmd, kwargs))
            return real(cmd, **kwargs)
        monkeypatch.setattr(val.INSTALL.subprocess, "run", spy)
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
        assert val.validate(repo.url) == 0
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
        assert val.validate(repo.url) == 0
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
        assert val.validate(f"{repo.url}:pkg") == 0, capsys.readouterr().out
        out = capsys.readouterr().out
        assert f"Validating vendor contract: {repo.url}:pkg" in out
        assert "  [PASS] install.json exists (pkg/install.json)" in out
        assert "  [PASS] Version resolvable (2.0.0)" in out
        assert "Result: PASS (6/6 checks passed)" in out

    @pytest.mark.parametrize("version", ["1.0.0", "v1.0.0"])
    def test_package_named_version(self, vendor_repo, capsys, version):
        repo = _suite(vendor_repo)
        assert val.validate(f"{repo.url}:pkg", version) == 0, \
            capsys.readouterr().out
        assert "  [PASS] Version resolvable (1.0.0)" in capsys.readouterr().out

    def test_root_of_the_same_repository_is_unaffected(self, vendor_repo,
                                                       capsys):
        repo = _suite(vendor_repo)
        assert val.validate(repo.url) == 0, capsys.readouterr().out
        assert "  [PASS] Version resolvable (1.0.0)" in capsys.readouterr().out

    def test_package_without_install_json_fails_naming_it(self, vendor_repo,
                                                        capsys):
        repo = _suite(vendor_repo, with_installer=False)
        assert val.validate(f"{repo.url}:pkg") == 1
        out = capsys.readouterr().out
        assert "  [FAIL] install.json exists -- no pkg/install.json" in out

    def test_package_without_tags_fails_naming_the_series(self, vendor_repo,
                                                          capsys):
        repo = _suite(vendor_repo)
        assert val.validate(f"{repo.url}:other") == 1
        out = capsys.readouterr().out
        assert "no version tags found in the series other/vX.Y.Z" in out

    def test_invalid_address(self, capsys):
        assert val.validate("owner/repo:-x") == 1
        assert "Invalid vendor address" in capsys.readouterr().out
