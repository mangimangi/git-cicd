"""Tests for the unified templates/install script."""

import contextlib
import importlib.machinery
import importlib.util
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from conftest import install_json, printed

# ── Import install script as module ───────────────────────────────────────

ROOT = Path(__file__).parent.parent


def _import_install():
    filepath = str(ROOT / "templates" / "install")
    loader = importlib.machinery.SourceFileLoader("vendored_install", filepath)
    spec = importlib.util.spec_from_file_location("vendored_install", filepath, loader=loader)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = filepath
    sys.modules["vendored_install"] = module
    spec.loader.exec_module(module)
    return module


inst = _import_install()


# ── Fixtures ──────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def fake_fetch(tmp_path_factory, monkeypatch):
    """Stand in for fetch_vendor: yields a checkout with an install.json that
    copies tool.sh.

    Tests that stub resolve_version and the readers need no git; the real
    fetch is tested against local repositories in tests/test_git_install.py.
    Returns the list of (repo, tag, commit) fetched.
    """
    calls = []

    @contextlib.contextmanager
    def _fetch(repo, tag, token, commit=None, by_commit=False):
        calls.append((repo, tag, commit))
        checkout = tmp_path_factory.mktemp("checkout")
        (checkout / "install.json").write_text(install_json())
        (checkout / "tool.sh").write_text(f"echo {tag}\n")
        yield str(checkout)

    monkeypatch.setattr(inst, "fetch_vendor", _fetch)
    return calls


@pytest.fixture
def tmp_repo(tmp_path, monkeypatch):
    """Create a temporary directory with .vendored/ and chdir into it."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".vendored").mkdir()
    return tmp_path


def register(root, name, registry, config=None):
    """Register a vendor in `root`: its .registry file and its config."""
    for path, data in ((f"manifests/{name}.registry", registry),
                       (f"configs/{name}.json", config or {})):
        file = root / ".vendored" / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(data, indent=2) + "\n")


@pytest.fixture
def make_config(tmp_repo):
    """Register the vendors of {"vendors": {name: registry}}."""
    def _make(config_dict):
        for name, registry in config_dict["vendors"].items():
            register(tmp_repo, name, registry)
    return _make


SAMPLE_VENDOR = {
    "repo": "owner/tool",
    "install_branch": "chore/install-tool",
    "protected": [".tool/**"],
    "allowed": [".tool/config.json", ".tool/.version"]
}

PRIVATE_VENDOR = {
    "repo": "owner/private-tool",
    "private": True,
    "install_branch": "chore/install-private-tool",
    "protected": [".private-tool/**"],
    "allowed": [".private-tool/.version"]
}

EXISTING_VENDOR = {
    "repo": "owner/existing-tool",
    "install_branch": "chore/install-existing-tool",
    "protected": [".existing-tool/**"],
}


# ── Tests: load_config ────────────────────────────────────────────────────

class TestLoadConfig:
    def test_no_configs_directory_is_no_vendor(self, tmp_repo):
        assert inst.load_config() == {"vendors": {}}

    def test_reads_each_vendors_registry_file(self, tmp_repo):
        register(tmp_repo, "tool", SAMPLE_VENDOR, config={"custom_key": 1})
        register(tmp_repo, "other", EXISTING_VENDOR)
        assert inst.load_config() == {"vendors": {"other": EXISTING_VENDOR,
                                                  "tool": SAMPLE_VENDOR}}

    @pytest.mark.parametrize("config", [
        {"_vendor": SAMPLE_VENDOR}, SAMPLE_VENDOR, {"jobs": {}}],
        ids=["vendor-block", "top-level-repo", "own-config"])
    def test_a_config_without_a_registry_file_is_no_vendor(self, tmp_repo,
                                                           config):
        configs = tmp_repo / ".vendored" / "configs"
        configs.mkdir()
        (configs / "tool.json").write_text(json.dumps(config))
        assert inst.load_config() == {"vendors": {}}

    def test_config_json_and_the_dot_directorys_config_are_not_read(
            self, tmp_repo):
        (tmp_repo / ".vendored" / "config.json").write_text(
            json.dumps({"vendors": {"old": SAMPLE_VENDOR}}))
        (tmp_repo / ".tool").mkdir()
        dot = tmp_repo / ".tool" / "config.json"
        dot.write_text('{"mine": 1}')
        register(tmp_repo, "tool", SAMPLE_VENDOR)
        assert list(inst.load_config()["vendors"]) == ["tool"]
        assert dot.read_text() == '{"mine": 1}'


# ── Tests: get_auth_token ─────────────────────────────────────────────────

class TestGetAuthToken:
    def test_public_uses_github_token(self, monkeypatch):
        monkeypatch.setenv("GITHUB_TOKEN", "gh-token-123")
        token = inst.get_auth_token(SAMPLE_VENDOR)
        assert token == "gh-token-123"

    def test_public_falls_back_to_gh_token(self, monkeypatch):
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        monkeypatch.setenv("GH_TOKEN", "gh-token-456")
        token = inst.get_auth_token(SAMPLE_VENDOR)
        assert token == "gh-token-456"

    def test_private_uses_read_token(self, monkeypatch):
        monkeypatch.setenv("CICD_READ_TOKEN", "read-secret-789")
        token = inst.get_auth_token(PRIVATE_VENDOR)
        assert token == "read-secret-789"

    def test_private_missing_read_token_exits(self, monkeypatch):
        with pytest.raises(SystemExit) as exc_info:
            inst.get_auth_token(PRIVATE_VENDOR)
        assert exc_info.value.code == 1

    def test_no_config_returns_env_token(self, monkeypatch):
        """get_auth_token with no vendor_config (add path)."""
        monkeypatch.setenv("GH_TOKEN", "my-token")
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        token = inst.get_auth_token()
        assert token == "my-token"

    def test_private_flag_uses_read_token(self, monkeypatch):
        """get_auth_token with private=True (new private vendor)."""
        monkeypatch.setenv("CICD_READ_TOKEN", "read-secret-new")
        monkeypatch.setenv("GITHUB_TOKEN", "gh-token-123")
        token = inst.get_auth_token(private=True)
        assert token == "read-secret-new"

    def test_private_flag_missing_read_token_exits(self, monkeypatch):
        """get_auth_token with private=True but no read or write token."""
        with pytest.raises(SystemExit) as exc_info:
            inst.get_auth_token(private=True)
        assert exc_info.value.code == 1


# ── Tests: Manifest helpers ───────────────────────────────────────────────

class TestManifestHelpers:
    def test_write_and_read_manifest(self, tmp_repo):
        files = [".tool/script.sh", ".tool/config.json"]
        inst.write_manifest("tool", files)
        result = inst.read_manifest("tool")
        assert sorted(result) == sorted(files)

    def test_read_missing_manifest_returns_none(self, tmp_repo):
        assert inst.read_manifest("nonexistent") is None

    def test_read_missing_manifest_version_returns_none(self, tmp_repo):
        assert inst.read_manifest_version("nonexistent") is None

    def test_manifest_creates_directory(self, tmp_repo):
        """write_manifest creates .vendored/manifests/ if it doesn't exist."""
        inst.write_manifest("tool", [".tool/script.sh"])
        assert (tmp_repo / ".vendored" / "manifests" / "tool.files").is_file()

    def test_manifest_files_sorted(self, tmp_repo):
        """Manifest files are written in sorted order."""
        files = [".tool/z.sh", ".tool/a.sh", ".tool/m.sh"]
        inst.write_manifest("tool", files)
        content = (tmp_repo / ".vendored" / "manifests" / "tool.files").read_text()
        lines = [l for l in content.strip().split("\n") if l]
        assert lines == sorted(files)


# ── Tests: SnapshotAndDiff (post-validation) ──────────────────────────────


# ── Tests: resolve_version (git tags) ────────────────────────────────────

SHA_A = "a" * 40
SHA_B = "b" * 40


def res(version, tag=None, commit=SHA_A):
    """A resolve_version result, for tests that stub it."""
    return inst.Resolved(version, tag or f"v{version}", commit)


class TestVendorGitUrl:
    def test_owner_repo_means_github(self):
        assert inst.vendor_git_url("owner/tool") == \
            "https://github.com/owner/tool.git"

    @pytest.mark.parametrize("url", [
        "https://git.example.com/team/tool.git",
        "ssh://git@example.com/team/tool.git",
        "git@example.com:team/tool.git",
        "file:///srv/git/tool",
        "/srv/git/tool",
    ])
    def test_urls_pass_through(self, url):
        assert inst.vendor_git_url(url) == url


class TestGitEnv:
    @pytest.fixture(autouse=True)
    def _no_ambient_git_config(self, monkeypatch):
        for key in list(os.environ):
            if key.startswith("GIT_CONFIG_"):
                monkeypatch.delenv(key)

    def test_token_only_in_git_config_env(self, capsys):
        env = inst._git_env("s3cret")
        assert env["GIT_TERMINAL_PROMPT"] == "0"
        assert env["GIT_CONFIG_COUNT"] == "2"
        assert env["GIT_CONFIG_KEY_0"] == "http.extraHeader"
        assert env["GIT_CONFIG_VALUE_0"] == ""
        assert env["GIT_CONFIG_KEY_1"] == "http.extraHeader"
        value = env["GIT_CONFIG_VALUE_1"]
        assert value.startswith("Authorization: Basic ")
        import base64
        decoded = base64.b64decode(value.split()[-1]).decode()
        assert decoded == "x-access-token:s3cret"
        assert "s3cret" not in value
        assert capsys.readouterr().out == ""

    def test_appends_after_ambient_git_config(self, monkeypatch):
        monkeypatch.setenv("GIT_CONFIG_COUNT", "2")
        monkeypatch.setenv("GIT_CONFIG_KEY_0", "a.b")
        monkeypatch.setenv("GIT_CONFIG_VALUE_0", "1")
        env = inst._git_env("tok")
        assert env["GIT_CONFIG_COUNT"] == "4"
        assert env["GIT_CONFIG_KEY_0"] == "a.b"
        assert env["GIT_CONFIG_KEY_2"] == "http.extraHeader"
        assert env["GIT_CONFIG_VALUE_2"] == ""
        assert env["GIT_CONFIG_KEY_3"] == "http.extraHeader"

    def test_bad_ambient_count_starts_at_zero(self, monkeypatch):
        monkeypatch.setenv("GIT_CONFIG_COUNT", "x")
        env = inst._git_env("tok")
        assert env["GIT_CONFIG_COUNT"] == "2"
        assert env["GIT_CONFIG_KEY_0"] == "http.extraHeader"

    def test_no_token_resets_inherited_headers(self):
        env = inst._git_env("", "https://example.invalid/o/t")
        key = "http.https://example.invalid/o/t.extraHeader"
        assert env["GIT_CONFIG_COUNT"] == "1"
        assert env["GIT_CONFIG_KEY_0"] == key
        assert env["GIT_CONFIG_VALUE_0"] == ""
        assert "GIT_CONFIG_VALUE_1" not in env
        assert env["GIT_TERMINAL_PROMPT"] == "0"

    def test_drops_caller_git_config_parameters(self, monkeypatch):
        monkeypatch.setenv("GIT_CONFIG_PARAMETERS",
                           "'http.extraheader'='Authorization: x'")
        assert "GIT_CONFIG_PARAMETERS" not in inst._git_env("tok")

    @patch("vendored_install.subprocess.run")
    def test_ls_remote_token_not_in_argv(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout="")
        inst.ls_remote("owner/tool", "s3cret")
        cmd = mock_run.call_args[0][0]
        assert cmd == ["git", "ls-remote", "--tags",
                       "https://github.com/owner/tool.git"]
        assert not any("s3cret" in part for part in cmd)
        assert "Authorization: Basic" in \
            mock_run.call_args[1]["env"]["GIT_CONFIG_VALUE_1"]

    @patch("vendored_install.subprocess.run")
    def test_ls_remote_skips_unexpected_lines(self, mock_run):
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout=f"garbage\n{SHA_A}\trefs/heads/main\n{SHA_B}\trefs/tags/v1.0.0\n")
        assert inst.ls_remote("owner/tool", "") == (
            {"v1.0.0": SHA_B}, None)


class TestPickVersion:
    def test_latest_is_numeric_max(self):
        tags = {"v0.0.9": SHA_A, "v0.0.10": SHA_B}
        resolved, reason = inst.pick_version(tags, "latest")
        assert resolved == inst.Resolved("0.0.10", "v0.0.10", SHA_B)
        assert reason is None

    def test_empty_request_means_latest(self):
        resolved, _ = inst.pick_version({"1.0.0": SHA_A}, "")
        assert resolved == inst.Resolved("1.0.0", "1.0.0", SHA_A)

    def test_non_version_tags_ignored(self):
        tags = {"latest": SHA_B, "v2.0": SHA_A, "nightly-3": SHA_B,
                "v9.x": SHA_B, "v": SHA_B}
        resolved, _ = inst.pick_version(tags, "latest")
        assert resolved.tag == "v2.0"

    def test_component_series_separate(self):
        tags = {"v1.0.0": SHA_A, "sub/v9.9.9": SHA_B}
        root, _ = inst.pick_version(tags, "latest")
        assert root.version == "1.0.0"
        sub, _ = inst.pick_version(tags, "latest", prefix="sub/")
        assert sub == inst.Resolved("9.9.9", "sub/v9.9.9", SHA_B)
        explicit, _ = inst.pick_version(tags, "9.9.9", prefix="sub/")
        assert explicit.tag == "sub/v9.9.9"

    def test_v_tag_preferred_over_bare(self):
        tags = {"1.0.0": SHA_B, "v1.0.0": SHA_A}
        latest, _ = inst.pick_version(tags, "latest")
        assert latest.tag == "v1.0.0"
        explicit, _ = inst.pick_version(tags, "1.0.0")
        assert explicit == inst.Resolved("1.0.0", "v1.0.0", SHA_A)

    def test_v_tag_preferred_in_either_order(self):
        tags = {"v1.0.0": SHA_A, "1.0.0": SHA_B}
        latest, _ = inst.pick_version(tags, "latest")
        assert latest == inst.Resolved("1.0.0", "v1.0.0", SHA_A)

    def test_explicit_bare_tag(self):
        resolved, _ = inst.pick_version({"1.2.3": SHA_A}, "1.2.3")
        assert resolved == inst.Resolved("1.2.3", "1.2.3", SHA_A)

    def test_explicit_missing(self):
        assert inst.pick_version({"v1.0.0": SHA_A}, "2.0.0") == \
            (None, "no tag for 2.0.0")

    def test_no_version_tags(self):
        assert inst.pick_version({"latest": SHA_A}, "latest") == \
            (None, "no version tags found")


class TestResolveVersion:
    """resolve_version against a local git repository (file:// URL)."""

    def test_latest_from_tags(self, vendor_repo):
        repo = vendor_repo()
        repo.write("install.sh", "#!/bin/bash\n")
        repo.commit("one")
        repo.tag("v0.0.9")
        repo.commit("two")
        c10 = repo.tag("v0.0.10")
        repo.commit("three")
        repo.tag("latest")
        repo.tag("sub/v9.9.9")
        resolved = inst.resolve_version("tool", repo.url, "latest", "")
        assert resolved == inst.Resolved("0.0.10", "v0.0.10", c10)

    def test_component_prefix(self, vendor_repo):
        repo = vendor_repo()
        repo.commit("one")
        repo.tag("v1.0.0")
        c = repo.tag("sub/v9.9.9")
        resolved = inst.resolve_version("tool", repo.url, "latest", "",
                                        package="sub")
        assert resolved == inst.Resolved("9.9.9", "sub/v9.9.9", c)

    def test_explicit_v_and_bare(self, vendor_repo):
        repo = vendor_repo()
        c1 = repo.commit("one")
        repo.tag("v1.0.0")
        c2 = repo.commit("two")
        repo.tag("2.0.0")
        assert inst.resolve_version("tool", repo.url, "1.0.0", "") == \
            inst.Resolved("1.0.0", "v1.0.0", c1)
        assert inst.resolve_version("tool", repo.url, "2.0.0", "") == \
            inst.Resolved("2.0.0", "2.0.0", c2)

    def test_annotated_tag_records_peeled_commit(self, vendor_repo):
        repo = vendor_repo()
        c = repo.commit("one")
        repo.tag("v1.0.0", annotated=True)
        tag_object = repo.rev("v1.0.0")
        assert tag_object != c
        resolved = inst.resolve_version("tool", repo.url, "latest", "")
        assert resolved.commit == c

    def test_missing_version_has_no_tag(self, vendor_repo, capsys):
        repo = vendor_repo()
        repo.commit("one")
        repo.tag("v1.0.0")
        with pytest.raises(SystemExit) as exc_info:
            inst.resolve_version("tool", repo.url, "3.0.0", "")
        assert exc_info.value.code == 1
        assert (f"error: Version 3.0.0 of tool has no tag in {repo.url}"
                in printed(capsys))

    def test_no_version_tags(self, vendor_repo, capsys):
        repo = vendor_repo()
        repo.commit("one")
        repo.tag("latest")
        with pytest.raises(SystemExit) as exc_info:
            inst.resolve_version("tool", repo.url, "latest", "")
        assert exc_info.value.code == 1
        assert f"error: {repo.url} has no version tags" in \
            printed(capsys)

    def test_nonexistent_repo(self, vendor_repo, tmp_path, capsys):
        vendor_repo  # isolate git config
        url = (tmp_path / "missing").as_uri()
        with pytest.raises(SystemExit) as exc_info:
            inst.resolve_version("tool", url, "latest", "s3cret")
        assert exc_info.value.code == 1
        out = printed(capsys)
        assert f"error: Cannot access repo: {url}" in out
        assert "CICD_READ_TOKEN" in out
        assert "GH_TOKEN" not in out
        assert "s3cret" not in out


# ── Tests: install_existing_vendor (update path) ─────────────────────────

def write_version(name, version, commit=None):
    """Record a vendor as installed at a version (and commit)."""
    manifests = Path(".vendored/manifests")
    manifests.mkdir(exist_ok=True)
    (manifests / f"{name}.version").write_text(version + "\n")
    if commit:
        (manifests / f"{name}.commit").write_text(commit + "\n")


class TestInstallExistingVendor:
    @pytest.fixture(autouse=True)
    def _tool(self, tmp_repo, monkeypatch):
        register(tmp_repo, "tool", SAMPLE_VENDOR)
        monkeypatch.setattr(inst, "get_auth_token", lambda config: "")

    def _update(self, resolved, **kwargs):
        with patch("vendored_install.resolve_version", return_value=resolved):
            return inst.install_existing_vendor("tool", SAMPLE_VENDOR,
                                                "latest", **kwargs)

    def test_skip_when_current(self, fake_fetch, capsys):
        write_version("tool", "1.0.0", SHA_A)
        result = self._update(res("1.0.0"))
        assert (result["changed"], result["old_version"]) == (False, "1.0.0")
        assert fake_fetch == []
        assert "warning" not in printed(capsys)

    @pytest.mark.parametrize("before,force", [
        (None, False), ("1.0.0", False), ("2.0.0", True)])
    def test_installs(self, tmp_repo, before, force):
        if before:
            write_version("tool", before, SHA_A)
        result = self._update(res("2.0.0", commit=SHA_B), force=force)
        assert result == {"vendor": "tool", "old_version": before or "none",
                          "new_version": "2.0.0", "changed": True,
                          "install_branch": SAMPLE_VENDOR["install_branch"]}
        assert inst.read_manifest("tool") == [".vendored/pkg/tool/tool.sh"]
        assert inst.read_manifest_version("tool") == "2.0.0"
        assert inst.read_manifest_commit("tool") == SHA_B
        assert (tmp_repo / ".vendored/pkg/tool/tool.sh").read_text() == \
            "echo v2.0.0\n"

    def test_moved_tag_warns_and_skips(self, fake_fetch, capsys):
        write_version("tool", "1.0.0", SHA_A)
        assert self._update(res("1.0.0", commit=SHA_B))["changed"] is False
        assert fake_fetch == []
        assert (f"warning: tool: tag v1.0.0 now points at {SHA_B}, "
                f"recorded {SHA_A}") in printed(capsys)
        assert inst.read_manifest_commit("tool") == SHA_A

    def test_no_warning_without_a_recorded_commit(self, capsys):
        write_version("tool", "1.0.0")
        self._update(res("1.0.0", commit=SHA_B))
        assert "warning: " not in printed(capsys)


# ── Tests: output_result ──────────────────────────────────────────────────

class TestOutputResult:
    def test_single_result_format(self, make_config, capsys, monkeypatch):
        monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        inst.output_result({
            "vendor": "tool",
            "old_version": "1.0.0",
            "new_version": "2.0.0",
            "changed": True,
        })
        out = capsys.readouterr().out
        assert "vendor=tool" in out
        assert "old_version=1.0.0" in out
        assert "new_version=2.0.0" in out
        assert "changed=true" in out

    def test_output_results_single(self, make_config, capsys, monkeypatch):
        monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        results = [{
            "vendor": "tool",
            "old_version": "1.0.0",
            "new_version": "2.0.0",
            "changed": True,
        }]
        inst.output_results(results)
        out = capsys.readouterr().out
        assert "vendor=tool" in out

    def test_output_results_multiple(self, capsys, monkeypatch):
        monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
        results = [
            {"vendor": "a", "old_version": "1.0", "new_version": "2.0", "changed": True},
            {"vendor": "b", "old_version": "1.0", "new_version": "1.0", "changed": False},
        ]
        inst.output_results(results)
        out = capsys.readouterr().out
        assert "changed_count=1" in out
        assert "results=" in out


# ── Tests: github_output ────────────────────────────────────────────

class TestWriteGithubOutput:
    def test_writes_to_github_output_file(self, tmp_repo, monkeypatch):
        output_file = tmp_repo / "github_output.txt"
        monkeypatch.setenv("GITHUB_OUTPUT", str(output_file))
        inst.give_output({"vendor": "tool", "changed": "true"})
        content = output_file.read_text()
        assert "vendor=tool\n" in content
        assert "changed=true\n" in content

    def test_no_file_when_env_unset(self, tmp_repo, monkeypatch):
        monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
        output_file = tmp_repo / "github_output.txt"
        inst.give_output({"vendor": "tool"})
        assert not output_file.exists()

    def test_single_vendor_writes_github_output(self, make_config, tmp_repo, monkeypatch, capsys):
        output_file = tmp_repo / "github_output.txt"
        monkeypatch.setenv("GITHUB_OUTPUT", str(output_file))
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})

        inst.output_result({
            "vendor": "tool",
            "old_version": "1.0.0",
            "new_version": "2.0.0",
            "changed": True,
        })

        content = output_file.read_text()
        assert "vendor=tool\n" in content
        assert "install_branch=chore/install-tool\n" in content

    def test_multi_vendor_writes_github_output(self, tmp_repo, monkeypatch, capsys):
        output_file = tmp_repo / "github_output.txt"
        monkeypatch.setenv("GITHUB_OUTPUT", str(output_file))

        results = [
            {"vendor": "a", "old_version": "1.0", "new_version": "2.0", "changed": True},
            {"vendor": "b", "old_version": "1.0", "new_version": "1.0", "changed": False},
        ]
        inst.output_results(results)

        content = output_file.read_text()
        assert "changed_count=1\n" in content
        assert "changed=true\n" in content

    def test_appends_to_existing_file(self, tmp_repo, monkeypatch):
        output_file = tmp_repo / "github_output.txt"
        output_file.write_text("existing=value\n")
        monkeypatch.setenv("GITHUB_OUTPUT", str(output_file))
        inst.give_output({"new_key": "new_value"})
        content = output_file.read_text()
        assert "existing=value\n" in content
        assert "new_key=new_value\n" in content


# ── Tests: get_pr_metadata ────────────────────────────────────────────────

class TestGetPrMetadata:
    def test_single_vendor_metadata(self, make_config):
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "2.0.0", "changed": True}]
        meta = inst.get_pr_metadata(results)
        assert meta["branch"] == "chore/install-tool-v2.0.0"
        assert meta["title"] == "chore: install tool v2.0.0"
        assert "1.0.0" in meta["body"]
        assert "2.0.0" in meta["body"]

    def test_single_vendor_automerge_true(self, make_config):
        vendor = dict(SAMPLE_VENDOR, automerge=True)
        make_config({"vendors": {"tool": vendor}})
        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "2.0.0", "changed": True}]
        meta = inst.get_pr_metadata(results)
        assert meta["automerge"] is True

    def test_single_vendor_automerge_default(self, make_config):
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "2.0.0", "changed": True}]
        meta = inst.get_pr_metadata(results)
        assert meta["automerge"] is False

    def test_multi_vendor_metadata(self, make_config):
        make_config({"vendors": {"a": SAMPLE_VENDOR, "b": SAMPLE_VENDOR}})
        results = [
            {"vendor": "a", "old_version": "1.0", "new_version": "2.0", "changed": True},
            {"vendor": "b", "old_version": "1.0", "new_version": "3.0", "changed": True},
        ]
        meta = inst.get_pr_metadata(results)
        assert meta["branch"] == "chore/install-vendors"
        assert "a v2.0" in meta["title"]
        assert "b v3.0" in meta["title"]
        assert meta["automerge"] is False

    def test_multi_vendor_only_changed_in_title(self, make_config):
        make_config({"vendors": {"a": SAMPLE_VENDOR, "b": SAMPLE_VENDOR}})
        results = [
            {"vendor": "a", "old_version": "1.0", "new_version": "2.0", "changed": True},
            {"vendor": "b", "old_version": "1.0", "new_version": "1.0", "changed": False},
        ]
        meta = inst.get_pr_metadata(results)
        assert "a v2.0" in meta["title"]
        assert "b" not in meta["title"]

    def test_no_changes_returns_none(self, make_config):
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "1.0.0", "changed": False}]
        assert inst.get_pr_metadata(results) is None

    def test_fallback_install_branch(self, make_config):
        vendor = {"repo": "owner/tool", "protected": [".tool/**"]}
        make_config({"vendors": {"tool": vendor}})
        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "2.0.0", "changed": True}]
        meta = inst.get_pr_metadata(results)
        assert meta["branch"] == "chore/install-tool-v2.0.0"


# ── Tests: create_pull_request ────────────────────────────────────────────

class TestCreatePullRequest:
    def _mock_subprocess(self, pr_stdout="https://github.com/o/r/pull/1\n",
                         pr_returncode=0, pr_stderr="",
                         diff_returncode=1, edit_returncode=0,
                         edit_stderr=""):
        def side_effect(cmd, **kwargs):
            if cmd[0] == "git" and cmd[1] == "diff":
                return MagicMock(returncode=diff_returncode)
            if cmd[0] == "gh" and cmd[1] == "pr" and cmd[2] == "edit":
                return MagicMock(returncode=edit_returncode, stdout="",
                                 stderr=edit_stderr)
            if cmd[0] == "gh" and cmd[1] == "pr" and cmd[2] == "create":
                return MagicMock(
                    returncode=pr_returncode,
                    stdout=pr_stdout, stderr=pr_stderr,
                )
            if cmd[0] == "gh" and cmd[1] == "pr" and cmd[2] == "merge":
                return MagicMock(returncode=0, stdout="")
            return MagicMock(returncode=0, stdout="")
        return side_effect

    @patch("vendored_install.subprocess.run")
    def test_creates_pr_single_vendor(self, mock_run, make_config, monkeypatch):
        monkeypatch.setenv("GITHUB_TOKEN", "gh-token")
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        mock_run.side_effect = self._mock_subprocess()

        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "2.0.0", "changed": True}]
        pr_url = inst.create_pull_request(results, "main")
        assert pr_url == "https://github.com/o/r/pull/1"

        calls = [c[0][0] for c in mock_run.call_args_list]
        git_cmds = [c for c in calls if c[0] == "git"]
        assert ["git", "config", "user.name", "github-actions[bot]"] in git_cmds
        assert ["git", "add", "-A"] in git_cmds
        # Commit must bypass pre-commit hook (install script is the
        # authorized mechanism; multi-vendor branches wouldn't match
        # any single vendor's install_branch prefix).
        assert ["git", "commit", "--no-verify", "-m",
                "chore: install tool v2.0.0"] in git_cmds

    @patch("vendored_install.subprocess.run")
    def test_push_uses_force_with_lease(self, mock_run, make_config, monkeypatch):
        """Push uses --force-with-lease so stale ephemeral branches don't block."""
        monkeypatch.setenv("GITHUB_TOKEN", "gh-token")
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        mock_run.side_effect = self._mock_subprocess()

        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "2.0.0", "changed": True}]
        inst.create_pull_request(results, "main")

        calls = [c[0][0] for c in mock_run.call_args_list]
        # Should fetch the remote branch first so --force-with-lease
        # has a valid baseline on fresh CI clones.
        fetch_cmds = [c for c in calls
                      if c[0] == "git" and "fetch" in c]
        assert ["git", "fetch", "origin",
                "chore/install-tool-v2.0.0"] in fetch_cmds
        push_cmds = [c for c in calls
                     if c[0] == "git" and "push" in c]
        assert len(push_cmds) == 1
        assert "--force-with-lease" in push_cmds[0]

    @patch("vendored_install.subprocess.run")
    def test_unstages_workflow_files(self, mock_run, make_config, monkeypatch):
        """Workflow files are unstaged so GITHUB_TOKEN without workflows perm works."""
        monkeypatch.setenv("GITHUB_TOKEN", "gh-token")
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        mock_run.side_effect = self._mock_subprocess()

        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "2.0.0", "changed": True}]
        inst.create_pull_request(results, "main")

        calls = [c[0][0] for c in mock_run.call_args_list]
        reset_cmds = [c for c in calls
                      if c[0] == "git" and "reset" in c]
        assert len(reset_cmds) == 1
        assert reset_cmds[0] == ["git", "reset", "HEAD", "--",
                                  ".github/workflows/"]

    @patch("vendored_install.subprocess.run")
    def test_multi_vendor_commit_uses_no_verify(self, mock_run, make_config,
                                                 monkeypatch):
        """Multi-vendor PR commit bypasses pre-commit hook."""
        monkeypatch.setenv("GITHUB_TOKEN", "gh-token")
        make_config({"vendors": {
            "tool-a": {**SAMPLE_VENDOR, "install_branch": "chore/install-a"},
            "tool-b": {**SAMPLE_VENDOR, "install_branch": "chore/install-b"},
        }})
        mock_run.side_effect = self._mock_subprocess()

        results = [
            {"vendor": "tool-a", "old_version": "1.0.0",
             "new_version": "2.0.0", "changed": True},
            {"vendor": "tool-b", "old_version": "1.0.0",
             "new_version": "3.0.0", "changed": True},
        ]
        pr_url = inst.create_pull_request(results, "main")
        assert pr_url == "https://github.com/o/r/pull/1"

        calls = [c[0][0] for c in mock_run.call_args_list]
        commit_cmds = [c for c in calls
                       if c[0] == "git" and "commit" in c]
        assert len(commit_cmds) == 1
        assert "--no-verify" in commit_cmds[0]

    @patch("vendored_install.subprocess.run")
    def test_no_changes_skips_pr(self, mock_run, make_config, capsys):
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "1.0.0", "changed": False}]
        result = inst.create_pull_request(results, "main")
        assert result is None
        out = capsys.readouterr().out
        assert "No vendor changes" in out
        mock_run.assert_not_called()

    @patch("vendored_install.subprocess.run")
    def test_no_staged_changes_returns_early(self, mock_run, make_config, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "gh-token")
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        mock_run.side_effect = self._mock_subprocess(diff_returncode=0)

        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "2.0.0", "changed": True}]
        result = inst.create_pull_request(results, "main")
        assert result is None
        out = printed(capsys)
        assert "No changes to commit" in out

    @patch("vendored_install.subprocess.run")
    def test_pr_already_exists(self, mock_run, make_config, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "gh-token")
        monkeypatch.delenv(inst.WRITE_TOKEN_ENV, raising=False)
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        mock_run.side_effect = self._mock_subprocess(
            pr_returncode=1, pr_stderr="already exists for pull request",
            pr_stdout="",
        )

        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "2.0.0", "changed": True}]
        result = inst.create_pull_request(results, "main")
        assert result is None
        out = printed(capsys)
        assert "PR already exists" in out
        # the reused pull request gets the title and the full body this run
        # would have opened it with, notes included (no write token here, so
        # the no-checks note)
        calls = [c[0][0] for c in mock_run.call_args_list]
        create = next(c for c in calls if c[:3] == ["gh", "pr", "create"])
        edits = [c for c in calls if c[:3] == ["gh", "pr", "edit"]]
        assert len(edits) == 1
        title = create[create.index("--title") + 1]
        body = create[create.index("--body") + 1]
        assert title == "chore: install tool v2.0.0"
        assert inst.NO_CHECKS_NOTE in body
        assert edits[0] == ["gh", "pr", "edit", "chore/install-tool-v2.0.0",
                            "--title", title, "--body", body]
        assert ("Updated PR for chore/install-tool-v2.0.0: title and "
                "description") in out

    @patch("vendored_install.subprocess.run")
    def test_pr_already_exists_edit_failure_exits(self, mock_run, make_config,
                                                  monkeypatch, capsys):
        """A reused pull request whose title and body cannot be updated
        fails the run, naming the branch, the token scrubbed."""
        monkeypatch.setenv("GITHUB_TOKEN", "gh-secret-token")
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        mock_run.side_effect = self._mock_subprocess(
            pr_returncode=1, pr_stderr="already exists for pull request",
            pr_stdout="", edit_returncode=1,
            edit_stderr="HTTP 403 for gh-secret-token",
        )

        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "2.0.0", "changed": True}]
        with pytest.raises(SystemExit) as exc_info:
            inst.create_pull_request(results, "main")
        assert exc_info.value.code == 1
        out = printed(capsys)
        assert ("Failed to update the PR for chore/install-tool-v2.0.0: "
                "HTTP 403 for ***") in out
        assert "gh-secret-token" not in out
        assert "gh pr edit chore/install-tool-v2.0.0 --title" in out
        assert "Updated PR" not in out

    @patch("vendored_install.subprocess.run")
    def test_pr_create_failure_exits(self, mock_run, make_config, monkeypatch):
        monkeypatch.setenv("GITHUB_TOKEN", "gh-token")
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        mock_run.side_effect = self._mock_subprocess(
            pr_returncode=1, pr_stderr="network error", pr_stdout="",
        )

        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "2.0.0", "changed": True}]
        with pytest.raises(SystemExit) as exc_info:
            inst.create_pull_request(results, "main")
        assert exc_info.value.code == 1

    @patch("vendored_install.subprocess.run")
    def test_automerge_when_enabled(self, mock_run, make_config, monkeypatch):
        monkeypatch.setenv("GITHUB_TOKEN", "gh-token")
        vendor = dict(SAMPLE_VENDOR, automerge=True)
        make_config({"vendors": {"tool": vendor}})
        mock_run.side_effect = self._mock_subprocess()

        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "2.0.0", "changed": True}]
        inst.create_pull_request(results, "main")

        merge_calls = [c for c in mock_run.call_args_list
                       if c[0][0][0:3] == ["gh", "pr", "merge"]]
        assert len(merge_calls) == 1

    @patch("vendored_install.subprocess.run")
    def test_no_automerge_by_default(self, mock_run, make_config, monkeypatch):
        monkeypatch.setenv("GITHUB_TOKEN", "gh-token")
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        mock_run.side_effect = self._mock_subprocess()

        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "2.0.0", "changed": True}]
        inst.create_pull_request(results, "main")

        merge_calls = [c for c in mock_run.call_args_list
                       if c[0][0][0:3] == ["gh", "pr", "merge"]]
        assert len(merge_calls) == 0

    @pytest.mark.parametrize("write_token, expected", [
        ("fake-write-token", "fake-write-token"),
        (None, "fake-repo-token"),
    ], ids=["with-write-token", "without-write-token"])
    @patch("vendored_install.subprocess.run")
    def test_pr_token_is_write_token_else_github_token(
            self, mock_run, make_config, monkeypatch, write_token, expected):
        """gh pr create gets CICD_WRITE_TOKEN when set, otherwise
        GITHUB_TOKEN; a caller's GH_TOKEN is overridden either way."""
        monkeypatch.setenv("GITHUB_TOKEN", "fake-repo-token")
        monkeypatch.setenv("GH_TOKEN", "fake-caller-token")
        if write_token:
            monkeypatch.setenv("CICD_WRITE_TOKEN", write_token)
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        mock_run.side_effect = self._mock_subprocess()

        results = [{"vendor": "tool", "old_version": "1.0.0",
                     "new_version": "2.0.0", "changed": True}]
        inst.create_pull_request(results, "main")

        pr_create_calls = [c for c in mock_run.call_args_list
                           if c[0][0][0:3] == ["gh", "pr", "create"]]
        assert len(pr_create_calls) == 1
        env = pr_create_calls[0][1].get("env", {})
        assert env.get("GH_TOKEN") == expected


class TestPullRequestToken:
    """gv-895e: the PR is opened (and auto-merge requested) with the write
    token."""

    PAT = "fake-write-token-456"
    RESULTS = [{"vendor": "tool", "old_version": "1.0.0",
                "new_version": "2.0.0", "changed": True}]

    @pytest.fixture(autouse=True)
    def _env(self, monkeypatch, make_config):
        monkeypatch.setenv("GITHUB_TOKEN", "workflow-token")
        monkeypatch.setenv("GH_TOKEN", "caller-token")
        make_config({"vendors": {"tool": dict(SAMPLE_VENDOR, automerge=True)}})

    def _mock(self, pr_returncode=0, pr_stdout="https://github.com/o/r/pull/3\n",
              pr_stderr=""):
        def side_effect(cmd, **kwargs):
            if cmd[:2] == ["git", "diff"] and "--name-only" in cmd:
                return MagicMock(returncode=0, stdout="")
            if cmd[:2] == ["git", "diff"]:
                return MagicMock(returncode=1)
            if cmd[:3] == ["gh", "pr", "create"]:
                return MagicMock(returncode=pr_returncode, stdout=pr_stdout,
                                 stderr=pr_stderr)
            return MagicMock(returncode=0, stdout="", stderr="")
        return side_effect

    @staticmethod
    def _gh(mock_run, sub):
        return [c for c in mock_run.call_args_list
                if c[0][0][:3] == ["gh", "pr", sub]]

    @staticmethod
    def _body(call):
        cmd = call[0][0]
        return cmd[cmd.index("--body") + 1]

    @patch("vendored_install.subprocess.run")
    def test_write_token_opens_pr_and_automerge(self, mock_run, monkeypatch,
                                                capsys):
        monkeypatch.setenv("CICD_WRITE_TOKEN", self.PAT)
        mock_run.side_effect = self._mock()

        assert inst.create_pull_request(self.RESULTS, "main") == \
            "https://github.com/o/r/pull/3"
        create = self._gh(mock_run, "create")
        merge = self._gh(mock_run, "merge")
        assert len(create) == 1 and len(merge) == 1
        assert create[0][1]["env"]["GH_TOKEN"] == self.PAT
        assert merge[0][1]["env"]["GH_TOKEN"] == self.PAT
        assert merge[0][0][0][3:] == ["https://github.com/o/r/pull/3",
                                      "--auto", "--squash"]
        assert "no checks will run" not in self._body(create[0])
        out = capsys.readouterr()
        assert self.PAT not in out.out + out.err

    @patch("vendored_install.subprocess.run")
    def test_without_write_token_uses_workflow_token_and_notes_it(
            self, mock_run):
        mock_run.side_effect = self._mock()

        inst.create_pull_request(self.RESULTS, "main")
        create = self._gh(mock_run, "create")
        merge = self._gh(mock_run, "merge")
        assert create[0][1]["env"]["GH_TOKEN"] == "workflow-token"
        assert merge[0][1]["env"]["GH_TOKEN"] == "workflow-token"
        body = self._body(create[0])
        assert body.endswith(inst.NO_CHECKS_NOTE)
        note = inst.NO_CHECKS_NOTE.strip()
        assert "\n" not in note
        assert "no checks will run" in note and "`CICD_WRITE_TOKEN`" in note
        assert "VENDOR_PAT" not in note

    @patch("vendored_install.subprocess.run")
    def test_no_token_leaves_callers_gh_token(self, mock_run, monkeypatch):
        monkeypatch.delenv("GITHUB_TOKEN")
        mock_run.side_effect = self._mock()

        inst.create_pull_request(self.RESULTS, "main")
        create = self._gh(mock_run, "create")
        assert create[0][1]["env"]["GH_TOKEN"] == "caller-token"

    @patch("vendored_install.subprocess.run")
    def test_failed_create_after_push_names_branch(self, mock_run, monkeypatch,
                                                   capsys):
        monkeypatch.setenv("CICD_WRITE_TOKEN", self.PAT)
        mock_run.side_effect = self._mock(
            pr_returncode=1, pr_stdout="",
            pr_stderr=f"GraphQL: not permitted (createPullRequest) {self.PAT}")

        with pytest.raises(SystemExit) as exc:
            inst.create_pull_request(self.RESULTS, "main")
        assert exc.value.code == 1
        pushes = [c[0][0] for c in mock_run.call_args_list
                  if "push" in c[0][0]]
        assert len(pushes) == 1
        assert not self._gh(mock_run, "merge")
        out = capsys.readouterr()
        assert self.PAT not in out.out + out.err
        assert "not permitted (createPullRequest) ***" in out.out
        assert "chore/install-tool-v2.0.0 was pushed but has no pull request" \
            in out.out
        assert "gh pr create --head chore/install-tool-v2.0.0 --base main" \
            in out.out
        assert "set a CICD_WRITE_TOKEN" not in out.out

    @patch("vendored_install.subprocess.run")
    def test_failed_create_with_workflow_token_suggests_write_token(
            self, mock_run, capsys):
        mock_run.side_effect = self._mock(
            pr_returncode=1, pr_stdout="",
            pr_stderr="GitHub Actions is not permitted to create or approve "
                      "pull requests (createPullRequest)")

        with pytest.raises(SystemExit) as exc:
            inst.create_pull_request(self.RESULTS, "main")
        assert exc.value.code == 1
        out = capsys.readouterr().out
        assert "chore/install-tool-v2.0.0" in out
        assert "set a CICD_WRITE_TOKEN secret" in out
        assert "VENDOR_PAT" not in out

    @patch("vendored_install.subprocess.run")
    def test_existing_pr_is_reused(self, mock_run, monkeypatch, capsys):
        monkeypatch.setenv("CICD_WRITE_TOKEN", self.PAT)
        mock_run.side_effect = self._mock(
            pr_returncode=1, pr_stdout="",
            pr_stderr="a pull request for branch already exists")

        assert inst.create_pull_request(self.RESULTS, "main") is None
        assert "PR already exists for chore/install-tool-v2.0.0" in \
            capsys.readouterr().out


# ── Tests: registry files ─────────────────────────────────────────────────

class TestRegistryFiles:
    def test_write_and_read_registry(self, tmp_repo):
        """write_registry creates .registry file, read_registry reads it back."""
        registry = {"repo": "owner/tool", "install_branch": "chore/install-tool"}
        inst.write_registry("tool", registry)

        result = inst.read_registry("tool")
        assert result == registry

        # Verify file location
        registry_path = tmp_repo / ".vendored" / "manifests" / "tool.registry"
        assert registry_path.is_file()

    def test_read_registry_returns_none_when_missing(self, tmp_repo):
        """read_registry returns None when no .registry file exists."""
        result = inst.read_registry("nonexistent")
        assert result is None

    def test_registry_overwrite_on_update(self, tmp_repo):
        """write_registry overwrites existing .registry file."""
        old = {"repo": "owner/old", "install_branch": "old"}
        new = {"repo": "owner/new", "install_branch": "new"}
        inst.write_registry("tool", old)
        inst.write_registry("tool", new)

        result = inst.read_registry("tool")
        assert result["repo"] == "owner/new"


# ── Tests: CLI routing ────────────────────────────────────────────────────

class TestCLIRouting:
    def test_is_repo_spec(self):
        assert inst._is_repo_spec("owner/repo") is True
        assert inst._is_repo_spec("all") is False
        assert inst._is_repo_spec("my-tool") is False
        assert inst._is_repo_spec("--version") is False

    @patch("vendored_install.install_new_vendor")
    @patch("vendored_install.output_result")
    @patch("vendored_install.get_auth_token")
    def test_main_routes_repo_spec_to_add(self, mock_token, mock_output,
                                           mock_add, make_config):
        mock_token.return_value = "token"
        mock_add.return_value = {"vendor": "tool", "old_version": "none",
                                  "new_version": "1.0.0", "changed": True}
        make_config({"vendors": {}})

        with patch("sys.argv", ["install", "owner/tool"]):
            inst.main()
        mock_add.assert_called_once()

    @patch("vendored_install.install_existing_vendor")
    @patch("vendored_install.output_result")
    def test_main_routes_vendor_name_to_update(self, mock_output, mock_update, make_config):
        mock_update.return_value = {"vendor": "tool", "old_version": "1.0.0",
                                     "new_version": "2.0.0", "changed": True}
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})

        with patch("sys.argv", ["install", "tool"]):
            inst.main()
        mock_update.assert_called_once()

    @patch("vendored_install.install_existing_vendor")
    @patch("vendored_install.output_results")
    def test_main_routes_all_to_update_all(self, mock_output, mock_update, make_config):
        mock_update.return_value = {"vendor": "tool", "old_version": "1.0.0",
                                     "new_version": "2.0.0", "changed": True}
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})

        with patch("sys.argv", ["install", "all"]):
            inst.main()
        mock_update.assert_called_once()

    def test_main_unknown_vendor_exits(self, make_config):
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})

        with patch("sys.argv", ["install", "nonexistent"]):
            with pytest.raises(SystemExit) as exc_info:
                inst.main()
            assert exc_info.value.code == 1


# ── Tests: list_vendors ──────────────────────────────────────────────────

class TestListVendors:
    def test_lists_vendors_alphabetically(self, tmp_repo, capsys):
        """Lists vendors sorted by name."""
        manifests = tmp_repo / ".vendored" / "manifests"
        manifests.mkdir(parents=True)
        (manifests / "beta.version").write_text("1.0.0\n")
        (manifests / "alpha.version").write_text("2.0.0\n")

        inst.list_vendors()
        output = capsys.readouterr().out.strip().split("\n")
        assert output == ["alpha", "beta"]

    def test_lists_git_vendored_first(self, tmp_repo, capsys):
        manifests = tmp_repo / ".vendored" / "manifests"
        manifests.mkdir(parents=True)
        for name in ("tool", "git-vendored", "a-tool"):
            (manifests / f"{name}.version").write_text("1.0.0\n")

        inst.list_vendors()
        output = capsys.readouterr().out.strip().split("\n")
        assert output == ["git-vendored", "a-tool", "tool"]

    def test_empty_manifests_dir(self, tmp_repo, capsys):
        """Outputs nothing when no vendors installed."""
        manifests = tmp_repo / ".vendored" / "manifests"
        manifests.mkdir(parents=True)

        inst.list_vendors()
        assert capsys.readouterr().out == ""

    def test_no_manifests_dir(self, tmp_repo, capsys):
        """Outputs nothing when manifests dir doesn't exist."""
        inst.list_vendors()
        assert capsys.readouterr().out == ""


# ── Tests: PR push failure ───────────────────────────────────────────────

class TestCreatePullRequestPushFailure:
    @patch("vendored_install.subprocess.run")
    def test_push_failure_exits_without_creating_pr(self, mock_run, make_config,
                                                    monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_TOKEN", "gh-token")
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})

        def side_effect(cmd, **kwargs):
            if cmd[:2] == ["git", "diff"]:
                return MagicMock(returncode=1)
            if cmd[:2] == ["git", "push"]:
                return MagicMock(returncode=128, stdout="out\n",
                                 stderr="rejected\n")
            return MagicMock(returncode=0, stdout="", stderr="")
        mock_run.side_effect = side_effect

        results = [{"vendor": "tool", "old_version": "1.0.0",
                    "new_version": "2.0.0", "changed": True}]
        with pytest.raises(SystemExit) as exc_info:
            inst.create_pull_request(results, "main")
        assert exc_info.value.code == 1
        out = capsys.readouterr().out
        assert "git push failed (exit 128):" in out
        assert "stderr: rejected" in out
        assert not any(c[0][0][:2] == ["gh", "pr"] for c in mock_run.call_args_list)


# ── Tests: main() CLI paths ──────────────────────────────────────────────

class TestMainCLIPaths:
    def test_list_flag_lists_without_target(self, tmp_repo, capsys):
        manifests = tmp_repo / ".vendored" / "manifests"
        manifests.mkdir()
        (manifests / "tool.version").write_text("1.0.0\n")
        with patch("sys.argv", ["install", "--list"]):
            inst.main()
        assert capsys.readouterr().out.strip() == "tool"

    def test_missing_target_is_usage_error(self, tmp_repo, capsys):
        with patch("sys.argv", ["install"]):
            with pytest.raises(SystemExit) as exc_info:
                inst.main()
        assert exc_info.value.code == 2
        assert "target is required (unless using --list)" in capsys.readouterr().err

    def test_all_with_no_vendors_exits_cleanly(self, make_config, capsys):
        make_config({"vendors": {}})
        with patch("sys.argv", ["install", "all"]):
            with pytest.raises(SystemExit) as exc_info:
                inst.main()
        assert exc_info.value.code == 0
        assert "No vendors registered" in capsys.readouterr().out

    @patch("vendored_install.create_pull_request")
    @patch("vendored_install.install_existing_vendor")
    def test_all_with_pr_opens_pr_for_results(self, mock_update, mock_pr,
                                              make_config, capsys):
        r = {"vendor": "tool", "old_version": "1.0.0",
             "new_version": "2.0.0", "changed": True}
        mock_update.return_value = r
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        with patch("sys.argv", ["install", "all", "--pr"]), \
             patch("vendored_install.starting_branch", return_value="main"):
            inst.main()
        mock_pr.assert_called_once_with([r], "main", regen_failure=None)

# ── Tests: registry refresh on update (gv-05c2.2) ─────────────────────────

OLD_CICD_REGISTRY = {
    "repo": "owner/git-cicd",
    "install_branch": "chore/install-git-cicd",
    "protected": [".vendored/pkg/git-cicd/**"],
    "allowed": [".vendored/configs/git-cicd.json",
                ".github/workflows/git-cicd.yml"],
}

NEW_CICD_VENDOR = {
    "repo": "owner/git-cicd",
    "install_branch": "chore/install-git-cicd",
    "protected": [".vendored/pkg/git-cicd/**"],
    "allowed": [".vendored/configs/git-cicd.json",
                ".github/workflows/git-cicd-*.yml"],
}

CICD_PROJECT_CONFIG = '{\n  "jobs": {"test": {"steps": ["ci/test.sh"]}},\n  "needs_nothing": ["*.md"]\n}\n'

NEW_CICD_FILES = [".vendored/pkg/git-cicd/git-cicd",
                  ".github/workflows/git-cicd-open.yml"]


def _setup_cicd_repo(tmp_repo, registry=None, config_text=CICD_PROJECT_CONFIG):
    configs = tmp_repo / ".vendored" / "configs"
    configs.mkdir(parents=True, exist_ok=True)
    (configs / "git-cicd.json").write_text(config_text)
    manifests = tmp_repo / ".vendored" / "manifests"
    manifests.mkdir(parents=True, exist_ok=True)
    if registry is not None:
        (manifests / "git-cicd.registry").write_text(
            json.dumps(registry, indent=2) + "\n")
    (manifests / "git-cicd.files").write_text(
        ".vendored/pkg/git-cicd/git-cicd\n.github/workflows/git-cicd.yml\n")
    (manifests / "git-cicd.version").write_text("0.0.2\n")


def _upgrade(tmp_path_factory, registry, shipped):
    """git-cicd updated to 0.0.4, whose install.json gives `shipped`."""
    checkout = tmp_path_factory.mktemp("cicd")
    (checkout / "install.json").write_text(install_json(
        ("tool.sh", NEW_CICD_FILES[0]), registry={
            k: v for k, v in shipped.items() if k != "repo"}))
    (checkout / "tool.sh").write_text("# git-cicd\n")
    with patch("vendored_install.resolve_version", return_value=res("0.0.4")), \
         patch("vendored_install.get_auth_token", return_value="token"), \
         patch("vendored_install.fetch_vendor",
               return_value=contextlib.nullcontext(str(checkout))):
        return inst.install_existing_vendor("git-cicd", registry, "latest")


def _registry(tmp_repo):
    return json.loads((tmp_repo / ".vendored" / "manifests" /
                       "git-cicd.registry").read_text())


class TestInstallBranchFromBeforeTheUpdate:
    """The pull request branch is named from the registry as it was before
    the update, which is what .vendored/check reads at the base (gv-38d8.6)."""

    MOVED = dict(NEW_CICD_VENDOR, install_branch="chore/update-git-cicd")

    @staticmethod
    def _git(tmp_repo, *args):
        import subprocess
        subprocess.run(["git", "-c", "user.name=t",
                        "-c", "user.email=t@example.invalid",
                        "-c", "commit.gpgsign=false", *args],
                       check=True, capture_output=True, cwd=tmp_repo)

    def _run_check(self, tmp_repo):
        import subprocess
        env = {k: v for k, v in os.environ.items()
               if k not in ("GITHUB_HEAD_REF", "GITHUB_BASE_REF",
                            "CICD_SOURCE_BRANCH")}
        return subprocess.run(
            [sys.executable, str(ROOT / "templates" / "check"),
             "--base", "main"],
            capture_output=True, text=True, cwd=tmp_repo, env=env)

    def _base(self, tmp_repo):
        self._git(tmp_repo, "init", "-q", "-b", "main")
        _setup_cicd_repo(tmp_repo, OLD_CICD_REGISTRY)
        self._git(tmp_repo, "add", "-A")
        self._git(tmp_repo, "commit", "-qm", "base")

    @pytest.mark.parametrize("shipped", [NEW_CICD_VENDOR, MOVED],
                             ids=["same-branch", "moved-branch"])
    def test_update_rewriting_the_registry_is_clean_on_its_branch(
            self, tmp_repo, tmp_path_factory, shipped):
        self._base(tmp_repo)
        result = _upgrade(tmp_path_factory, OLD_CICD_REGISTRY, shipped)
        assert _registry(tmp_repo)["install_branch"] == \
            shipped["install_branch"]
        assert _registry(tmp_repo)["allowed"] == shipped["allowed"]
        meta = inst.get_pr_metadata([result])
        assert meta["branch"] == "chore/install-git-cicd-v0.0.4"
        self._git(tmp_repo, "checkout", "-qb", meta["branch"])
        self._git(tmp_repo, "add", "-A")
        self._git(tmp_repo, "commit", "-qm", meta["title"])
        check = self._run_check(tmp_repo)
        assert check.returncode == 0, check.stdout + check.stderr

    def test_github_output_names_the_branch_from_before(
            self, tmp_repo, tmp_path_factory, monkeypatch):
        self._base(tmp_repo)
        output = tmp_repo / "github-output"
        monkeypatch.setenv("GITHUB_OUTPUT", str(output))
        result = _upgrade(tmp_path_factory, OLD_CICD_REGISTRY, self.MOVED)
        inst.output_result(result)
        assert "install_branch=chore/install-git-cicd\n" in output.read_text()

    def test_new_vendor_uses_the_registry_on_disk(self):
        vendors = {"x": {"install_branch": "chore/get-x"}}
        assert inst.install_branch_for({"vendor": "x"}, vendors) == \
            "chore/get-x"
        assert inst.install_branch_for({"vendor": "y"}, vendors) == \
            "chore/install-y"


# ── Tests: workflow files in --pr mode (gv-05c2.3) ───────────────────────

PAT = "ghp_secretTOKENvalue123"
WF_FILES = [".github/workflows/git-cicd-merge.yml",
            ".github/workflows/git-cicd-open.yml"]


class TestPullRequestWorkflowFiles:
    """create_pull_request carries workflow files when pushed with
    CICD_WRITE_TOKEN."""

    @pytest.fixture(autouse=True)
    def _env(self, monkeypatch):
        monkeypatch.setenv("GITHUB_TOKEN", "gh-token")

    def _mock(self, push_results=None, workflow_files=WF_FILES,
              only_workflows=False):
        """subprocess.run stand-in tracking what is staged."""
        state = {"workflows_staged": True, "pushes": list(push_results or [])}

        def side_effect(cmd, **kwargs):
            if "get-url" in cmd:
                return MagicMock(returncode=0,
                                 stdout="https://github.com/o/r.git\n")
            if cmd[:2] == ["git", "diff"] and "--name-only" in cmd:
                return MagicMock(returncode=0,
                                 stdout="\n".join(workflow_files) + "\n")
            if cmd[:2] == ["git", "diff"]:
                # --cached --quiet: 1 = something staged
                other = not only_workflows
                staged = other or state["workflows_staged"]
                return MagicMock(returncode=1 if staged else 0)
            if cmd[:2] == ["git", "reset"] and ".github/workflows/" in cmd:
                state["workflows_staged"] = False
                return MagicMock(returncode=0)
            if "push" in cmd:
                if state["pushes"]:
                    return state["pushes"].pop(0)
                return MagicMock(returncode=0, stdout="", stderr="")
            if cmd[:3] == ["gh", "pr", "create"]:
                return MagicMock(returncode=0,
                                 stdout="https://github.com/o/r/pull/9\n",
                                 stderr="")
            return MagicMock(returncode=0, stdout="", stderr="")
        return side_effect

    def _calls(self, mock_run):
        return [c[0][0] for c in mock_run.call_args_list]

    def _body(self, mock_run):
        create = [c for c in self._calls(mock_run) if c[:3] == ["gh", "pr", "create"]]
        assert len(create) == 1
        return create[0][create[0].index("--body") + 1]

    def _results(self, vendor="git-cicd"):
        return [{"vendor": vendor, "old_version": "0.0.2",
                 "new_version": "0.0.4", "changed": True}]

    @patch("vendored_install.subprocess.run")
    def test_write_token_keeps_workflow_files(self, mock_run, make_config,
                                              monkeypatch, capsys):
        monkeypatch.setenv("CICD_WRITE_TOKEN", PAT)
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        mock_run.side_effect = self._mock()

        assert inst.create_pull_request(self._results(), "main") == \
            "https://github.com/o/r/pull/9"
        calls = self._calls(mock_run)
        assert not [c for c in calls if c[:2] == ["git", "reset"]]
        push = [c for c in mock_run.call_args_list if "push" in c[0][0]
                and "get-url" not in c[0][0]]
        assert len(push) == 1
        header = inst._auth_header(PAT, "")
        assert push[0][0][0] == ["git", "push", "--force-with-lease", "-u",
                                 "origin", "chore/install-git-cicd-v0.0.4"]
        env = push[0][1]["env"]
        key = "http.https://github.com/o/r.git.extraHeader"
        assert [(env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"])
                for i in range(int(env["GIT_CONFIG_COUNT"]))][-2:] == \
            [(key, ""), (key, header)]
        assert "Workflow files not included" not in self._body(mock_run)
        out = capsys.readouterr()
        assert PAT not in out.out + out.err

    @patch("vendored_install.subprocess.run")
    def test_write_token_pushes_without_workflow_files(self, mock_run,
                                                       make_config,
                                                       monkeypatch):
        """gv-27ec: every push uses the write token, workflows or not.

        A push with the checkout's GITHUB_TOKEN to an install branch whose
        pull request already exists is made as github-actions[bot] and
        starts no checks on the new head.
        """
        monkeypatch.setenv("CICD_WRITE_TOKEN", PAT)
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        mock_run.side_effect = self._mock(workflow_files=[])

        inst.create_pull_request(self._results("tool"), "main")
        push = [c for c in mock_run.call_args_list if "push" in c[0][0]
                and "get-url" not in c[0][0]]
        assert len(push) == 1
        env = push[0][1]["env"]
        assert env is not None
        values = [env[f"GIT_CONFIG_VALUE_{i}"]
                  for i in range(int(env["GIT_CONFIG_COUNT"]))]
        assert values[-1] == inst._auth_header(PAT, "")

    @patch("vendored_install.subprocess.run")
    def test_without_write_token_pushes_with_the_checkout(self, mock_run,
                                                          make_config,
                                                          monkeypatch):
        monkeypatch.delenv("CICD_WRITE_TOKEN", raising=False)
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        mock_run.side_effect = self._mock(workflow_files=[])

        inst.create_pull_request(self._results("tool"), "main")
        push = [c for c in mock_run.call_args_list if "push" in c[0][0]
                and "get-url" not in c[0][0]]
        assert len(push) == 1
        assert push[0][1]["env"] is None

    def test_auth_header_is_basic_x_access_token(self):
        import base64
        header = inst._auth_header(PAT, "")
        assert header.startswith("Authorization: Basic ")
        assert base64.b64decode(header.split()[-1]).decode() == \
            f"x-access-token:{PAT}"

    @patch("vendored_install.subprocess.run")
    def test_without_write_token_unstages_and_lists_git_cicd(self, mock_run,
                                                            make_config):
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        mock_run.side_effect = self._mock()

        inst.create_pull_request(self._results(), "main")
        calls = self._calls(mock_run)
        assert ["git", "reset", "HEAD", "--", ".github/workflows/"] in calls
        push = [c for c in calls if "push" in c]
        assert push == [["git", "push", "--force-with-lease", "-u", "origin",
                         "chore/install-git-cicd-v0.0.4"]]
        body = self._body(mock_run)
        assert "### Workflow files not included" in body
        for path in WF_FILES:
            assert f"- `{path}`" in body
        assert "`.vendored/pkg/git-cicd/git-cicd generate`" in body

    @patch("vendored_install.subprocess.run")
    def test_without_write_token_generic_instruction(self, mock_run,
                                                     make_config):
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        mock_run.side_effect = self._mock(
            workflow_files=[".github/workflows/tool.yml"])

        inst.create_pull_request(self._results("tool"), "main")
        body = self._body(mock_run)
        assert "- `.github/workflows/tool.yml`" in body
        assert "`python3 .vendored/install tool --force`" in body
        assert "git-cicd generate" not in body

    @patch("vendored_install.subprocess.run")
    def test_multi_vendor_note_names_the_owner(self, mock_run, make_config,
                                               tmp_repo):
        make_config({"vendors": {
            "tool": SAMPLE_VENDOR,
            "other": dict(SAMPLE_VENDOR, install_branch="chore/install-other")}})
        inst.write_manifest("tool", [".github/workflows/tool.yml"])
        mock_run.side_effect = self._mock(
            workflow_files=[".github/workflows/tool.yml"])
        results = self._results("tool") + self._results("other")

        inst.create_pull_request(results, "main")
        body = self._body(mock_run)
        assert "install tool --force" in body
        assert "install other --force" not in body

    @patch("vendored_install.subprocess.run")
    def test_refused_workflow_push_retries_without_them(self, mock_run,
                                                        make_config,
                                                        monkeypatch, capsys):
        monkeypatch.setenv("CICD_WRITE_TOKEN", PAT)
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        refused = MagicMock(
            returncode=1, stdout="",
            stderr=("! [remote rejected] (refusing to allow a Personal Access "
                    f"Token to create or update workflow without `workflow` scope) {PAT}"))
        mock_run.side_effect = self._mock(push_results=[refused])

        assert inst.create_pull_request(self._results(), "main") == \
            "https://github.com/o/r/pull/9"
        calls = self._calls(mock_run)
        assert ["git", "reset", "--soft", "HEAD~1"] in calls
        assert ["git", "reset", "HEAD", "--", ".github/workflows/"] in calls
        commits = [c for c in calls if c[:2] == ["git", "commit"]]
        assert len(commits) == 2
        push = [c for c in calls if "push" in c]
        assert len(push) == 2
        assert push[1] == ["git", "push", "--force-with-lease", "-u", "origin",
                           "chore/install-git-cicd-v0.0.4"]
        # The retry, without the workflow files, is made with the token too.
        retry = [c for c in mock_run.call_args_list
                 if c[0][0][:2] == ["git", "push"]][1]
        env = retry[1]["env"]
        assert env[f"GIT_CONFIG_VALUE_{int(env['GIT_CONFIG_COUNT']) - 1}"] \
            == inst._auth_header(PAT, "")
        body = self._body(mock_run)
        assert "### Workflow files not included" in body
        assert "git-cicd generate" in body
        out = capsys.readouterr()
        assert "retrying without them" in out.out
        assert PAT not in out.out + out.err

    @patch("vendored_install.subprocess.run")
    def test_refused_with_only_workflow_changes_creates_no_pr(
            self, mock_run, make_config, monkeypatch, capsys):
        monkeypatch.setenv("CICD_WRITE_TOKEN", PAT)
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        refused = MagicMock(returncode=1, stdout="",
                            stderr="refusing to allow ... workflow")
        mock_run.side_effect = self._mock(push_results=[refused],
                                          only_workflows=True)

        assert inst.create_pull_request(self._results(), "main") is None
        calls = self._calls(mock_run)
        assert not [c for c in calls if c[:3] == ["gh", "pr", "create"]]
        out = capsys.readouterr().out
        assert "Only workflow files changed" in out
        assert WF_FILES[0] in out

    @patch("vendored_install.subprocess.run")
    def test_only_workflow_changes_without_pat_says_so(self, mock_run,
                                                       make_config, capsys):
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        mock_run.side_effect = self._mock(only_workflows=True)

        assert inst.create_pull_request(self._results(), "main") is None
        out = capsys.readouterr().out
        assert "No changes to commit" in out
        assert "left out" in out and WF_FILES[1] in out

    @patch("vendored_install.subprocess.run")
    def test_retry_push_failure_exits(self, mock_run, make_config, monkeypatch,
                                      capsys):
        monkeypatch.setenv("CICD_WRITE_TOKEN", PAT)
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        refused = MagicMock(returncode=1, stdout="", stderr="workflow scope")
        broken = MagicMock(returncode=1, stdout="", stderr="network down")
        mock_run.side_effect = self._mock(push_results=[refused, broken])

        with pytest.raises(SystemExit) as exc:
            inst.create_pull_request(self._results(), "main")
        assert exc.value.code == 1
        assert "network down" in capsys.readouterr().out

    @patch("vendored_install.subprocess.run")
    def test_other_push_failure_exits_and_scrubs_token(self, mock_run,
                                                       make_config,
                                                       monkeypatch, capsys):
        monkeypatch.setenv("CICD_WRITE_TOKEN", PAT)
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        header = inst._auth_header(PAT, "").split()[-1]
        denied = MagicMock(returncode=128, stdout=f"x {header}",
                           stderr=f"remote: Permission denied for {PAT}")
        mock_run.side_effect = self._mock(push_results=[denied])

        with pytest.raises(SystemExit) as exc:
            inst.create_pull_request(self._results(), "main")
        assert exc.value.code == 1
        calls = self._calls(mock_run)
        assert len([c for c in calls if "push" in c]) == 1
        assert not [c for c in calls if c[:3] == ["gh", "pr", "create"]]
        out = capsys.readouterr()
        assert PAT not in out.out + out.err
        assert header not in out.out + out.err
        assert "Permission denied for ***" in out.out

    @patch("vendored_install.subprocess.run")
    def test_write_token_without_workflow_changes_pushes_as_before(
            self, mock_run, make_config, monkeypatch):
        """The write token is only used for the push when workflow files
        changed."""
        monkeypatch.setenv("CICD_WRITE_TOKEN", PAT)
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        mock_run.side_effect = self._mock(workflow_files=[])

        inst.create_pull_request(self._results(), "main")
        push = [c for c in self._calls(mock_run) if "push" in c]
        assert push == [["git", "push", "--force-with-lease", "-u", "origin",
                         "chore/install-git-cicd-v0.0.4"]]
        assert "Workflow files" not in self._body(mock_run)


# ── Tests: forgiving vendor argument (gv-05c2.4) ─────────────────────────

CICD_RESULT = {"vendor": "git-cicd", "old_version": "0.0.2",
               "new_version": "0.0.4", "changed": True}


class TestVendorArgument:
    @pytest.fixture(autouse=True)
    def _env(self, monkeypatch):
        for var in ("VENDORED_VENDOR", "VENDORED_VERSION", "VENDORED_PRIVATE"):
            monkeypatch.delenv(var, raising=False)

    def _run(self, argv):
        with patch("sys.argv", ["install", *argv]), \
             patch("vendored_install.install_existing_vendor",
                   return_value=dict(CICD_RESULT)) as update, \
             patch("vendored_install.install_new_vendor",
                   return_value=dict(CICD_RESULT)) as add, \
             patch("vendored_install.get_auth_token", return_value="t"), \
             patch("vendored_install.output_result"), \
             patch("vendored_install.subprocess.run") as run:
            inst.main()
        return update, add, run

    def test_padded_owner_repo_of_registered_vendor_updates(self, make_config,
                                                            capsys):
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        update, add, _ = self._run([" owner/git-cicd "])
        add.assert_not_called()
        update.assert_called_once()
        args, kwargs = update.call_args
        assert args[0] == "git-cicd"
        assert args[2] == "latest"
        assert "registered as vendor 'git-cicd'; updating it" in \
            capsys.readouterr().out

    def test_owner_repo_of_registered_vendor_updates(self, make_config):
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        update, add, _ = self._run(["owner/git-cicd", "--version", "0.0.4",
                                    "--force"])
        add.assert_not_called()
        args, kwargs = update.call_args
        assert args == ("git-cicd", NEW_CICD_VENDOR, "0.0.4", True)
        assert kwargs == {"allow_labelled": False}

    def test_owner_repo_registered_under_other_name_updates(self, make_config):
        make_config({"vendors": {"cicd": NEW_CICD_VENDOR}})
        update, add, _ = self._run(["owner/git-cicd"])
        assert update.call_args[0][0] == "cicd"
        add.assert_not_called()

    def test_unregistered_owner_repo_adds(self, make_config):
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        update, add, _ = self._run([" owner/new-tool", "--name", " nt "])
        update.assert_not_called()
        args, kwargs = add.call_args
        assert args[0] == "owner/new-tool"
        assert args[3] == "nt"

    def test_basename_registered_for_other_repo_fails(self, make_config, capsys):
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        with pytest.raises(SystemExit) as exc:
            self._run(["someone/git-cicd"])
        assert exc.value.code == 1
        out = printed(capsys)
        assert "owner/git-cicd" in out and "someone/git-cicd" in out

    def test_name_registered_for_other_repo_fails(self, make_config, capsys):
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        with pytest.raises(SystemExit):
            self._run(["owner/other", "--name", "tool"])
        out = printed(capsys)
        assert "owner/tool" in out and "owner/other" in out

    def test_env_form(self, make_config, monkeypatch):
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        monkeypatch.setenv("VENDORED_VENDOR", "git-cicd ")
        monkeypatch.setenv("VENDORED_VERSION", " 1.2.3")
        monkeypatch.setenv("VENDORED_PRIVATE", "true")
        update, add, _ = self._run([])
        args, _ = update.call_args
        assert args[0] == "git-cicd"
        assert args[2] == "1.2.3"

    def test_env_private_adds_with_private(self, make_config, monkeypatch):
        make_config({"vendors": {}})
        monkeypatch.setenv("VENDORED_VENDOR", "owner/tool")
        monkeypatch.setenv("VENDORED_PRIVATE", "Yes")
        _, add, _ = self._run([])
        assert add.call_args[1]["private"] is True

    @pytest.mark.parametrize("value", ["false", "0", "no", ""])
    def test_env_private_false_values(self, make_config, monkeypatch, value):
        make_config({"vendors": {}})
        monkeypatch.setenv("VENDORED_VENDOR", "owner/tool")
        monkeypatch.setenv("VENDORED_PRIVATE", value)
        _, add, _ = self._run([])
        assert add.call_args[1]["private"] is False

    def test_env_private_invalid_fails(self, make_config, monkeypatch, capsys):
        make_config({"vendors": {}})
        monkeypatch.setenv("VENDORED_VENDOR", "owner/tool")
        monkeypatch.setenv("VENDORED_PRIVATE", "maybe")
        with pytest.raises(SystemExit) as exc:
            self._run([])
        assert exc.value.code == 1
        assert "VENDORED_PRIVATE 'maybe'" in printed(capsys)

    def test_args_override_env(self, make_config, monkeypatch):
        make_config({"vendors": {
            "git-cicd": NEW_CICD_VENDOR, "tool": SAMPLE_VENDOR}})
        monkeypatch.setenv("VENDORED_VENDOR", "git-cicd")
        monkeypatch.setenv("VENDORED_VERSION", "1.2.3")
        update, _, _ = self._run(["tool", "--version=2.0.0"])
        args, _ = update.call_args
        assert args[0] == "tool"
        assert args[2] == "2.0.0"

    def test_empty_env_version_means_latest(self, make_config, monkeypatch):
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        monkeypatch.setenv("VENDORED_VERSION", "")
        update, _, _ = self._run(["git-cicd", "--version", "  "])
        assert update.call_args[0][2] == "latest"

    def test_no_target_anywhere_errors(self, make_config, capsys):
        make_config({"vendors": {}})
        with pytest.raises(SystemExit) as exc:
            self._run([])
        assert exc.value.code == 2
        assert "VENDORED_VENDOR" in capsys.readouterr().err

    @pytest.mark.parametrize("target, problem", [
        ("   ", "it is empty"),
        ("mangimangi/ git-cicd", "it contains whitespace"),
        ("git cicd", "it contains whitespace"),
        ("a/b/c", "exactly one '/'"),
        ("/repo", "owner part"),
        ("owner/", "repo part"),
    ])
    def test_malformed_targets_fail_before_network(self, make_config, capsys,
                                                   target, problem):
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        with pytest.raises(SystemExit) as exc:
            update, add, run = self._run([target])
        assert exc.value.code == 1
        out = printed(capsys)
        assert f"Invalid vendor argument {target!r}" in out
        assert problem in out
        assert "<vendor>" in out and "owner/repo" in out and "all" in out
        assert "GH_TOKEN" not in out

    def test_malformed_target_makes_no_gh_call(self, make_config):
        make_config({"vendors": {}})
        with patch("sys.argv", ["install", "owner/"]), \
             patch("vendored_install.subprocess.run") as run:
            with pytest.raises(SystemExit):
                inst.main()
        run.assert_not_called()

    def test_env_target_validated(self, make_config, monkeypatch, capsys):
        make_config({"vendors": {}})
        monkeypatch.setenv("VENDORED_VENDOR", "")
        with pytest.raises(SystemExit):
            self._run([])
        assert "Invalid vendor argument ''" in printed(capsys)

    def test_list_unaffected_by_env(self, make_config, monkeypatch, capsys):
        make_config({"vendors": {}})
        monkeypatch.setenv("VENDORED_VENDOR", "bad target")
        with patch("sys.argv", ["install", "--list"]):
            inst.main()
        assert "Invalid" not in capsys.readouterr().out

    def test_unknown_vendor_lists_registered(self, make_config, capsys):
        make_config({"vendors": {"git-cicd": NEW_CICD_VENDOR}})
        with pytest.raises(SystemExit):
            self._run([" nope "])
        out = printed(capsys)
        assert "Unknown vendor: nope" in out
        assert "Registered vendors: git-cicd" in out


# ── Tests: write and read tokens (gv-274f) ────────────────────────────────

class TestTokenNames:
    """CICD_WRITE_TOKEN proposes changes, CICD_READ_TOKEN reads private
    vendors; the retired VENDOR_PAT is never read (gcd-56ee.3)."""

    @pytest.mark.parametrize("env, expected", [
        ({"CICD_READ_TOKEN": "r", "CICD_WRITE_TOKEN": "w"}, "r"),
        ({"CICD_WRITE_TOKEN": "w"}, "w"),
        ({"CICD_READ_TOKEN": "", "CICD_WRITE_TOKEN": "w"}, "w"),
        ({"CICD_READ_TOKEN": "r"}, "r"),
    ], ids=["read-first", "write-second", "empty-read", "read-alone"])
    def test_private_vendor_read_order(self, monkeypatch, env, expected):
        monkeypatch.setenv("GITHUB_TOKEN", "workflow-token")
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        assert inst.read_token() == expected
        assert inst.get_auth_token(PRIVATE_VENDOR) == expected
        assert inst.get_auth_token(private=True) == expected

    def test_read_token_is_not_a_write_token(self, monkeypatch):
        monkeypatch.setenv("CICD_READ_TOKEN", "r")
        assert inst.write_token() == ""

    @pytest.mark.parametrize("env, expected", [
        ({"CICD_WRITE_TOKEN": "w"}, "w"),
        ({"CICD_WRITE_TOKEN": ""}, ""),
        ({}, ""),
    ], ids=["new-name", "empty", "none"])
    def test_write_token(self, monkeypatch, env, expected):
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        assert inst.write_token() == expected

    def test_missing_private_token_names_new_secrets(self, capsys):
        with pytest.raises(SystemExit) as exc:
            inst.get_auth_token(PRIVATE_VENDOR)
        assert exc.value.code == 1
        out = printed(capsys)
        assert "CICD_READ_TOKEN" in out and "CICD_WRITE_TOKEN" in out
        assert "VENDOR_PAT" not in out


class TestPullRequestWriteToken:
    """The push (with workflow files), the PR and auto-merge use
    CICD_WRITE_TOKEN."""

    WRITE = "fake-cicd-write-token-123"

    @pytest.fixture(autouse=True)
    def _env(self, monkeypatch, make_config):
        monkeypatch.setenv("GITHUB_TOKEN", "workflow-token")
        monkeypatch.setenv("GH_TOKEN", "caller-token")
        make_config({"vendors": {
            "git-cicd": dict(NEW_CICD_VENDOR, automerge=True)}})

    @staticmethod
    def _mock(cmd, **kwargs):
        if "get-url" in cmd:
            return MagicMock(returncode=0,
                             stdout="https://github.com/o/r.git\n")
        if cmd[:2] == ["git", "diff"] and "--name-only" in cmd:
            return MagicMock(returncode=0, stdout="\n".join(WF_FILES) + "\n")
        if cmd[:2] == ["git", "diff"]:
            return MagicMock(returncode=1)
        if cmd[:3] == ["gh", "pr", "create"]:
            return MagicMock(returncode=0,
                             stdout="https://github.com/o/r/pull/5\n",
                             stderr="")
        return MagicMock(returncode=0, stdout="", stderr="")

    def _run(self, mock_run, capsys):
        mock_run.side_effect = self._mock
        results = [{"vendor": "git-cicd", "old_version": "0.0.2",
                    "new_version": "0.0.4", "changed": True}]
        assert inst.create_pull_request(results, "main") == \
            "https://github.com/o/r/pull/5"
        calls = mock_run.call_args_list
        push = [c for c in calls if "push" in c[0][0]
                and "get-url" not in c[0][0]]
        create = [c for c in calls if c[0][0][:3] == ["gh", "pr", "create"]]
        merge = [c for c in calls if c[0][0][:3] == ["gh", "pr", "merge"]]
        assert len(push) == 1 and len(create) == 1 and len(merge) == 1
        out = capsys.readouterr()
        return push[0], create[0], merge[0], out.out + out.err

    @patch("vendored_install.subprocess.run")
    def test_push_pr_and_automerge_use_write_token(
            self, mock_run, monkeypatch, capsys):
        monkeypatch.setenv("CICD_WRITE_TOKEN", self.WRITE)
        expected = self.WRITE
        push, create, merge, out = self._run(mock_run, capsys)
        header = inst._auth_header(expected, "")
        assert push[0][0] == ["git", "push", "--force-with-lease", "-u",
                              "origin", "chore/install-git-cicd-v0.0.4"]
        env = push[1]["env"]
        last = int(env["GIT_CONFIG_COUNT"]) - 1
        assert env[f"GIT_CONFIG_VALUE_{last}"] == header
        assert env[f"GIT_CONFIG_VALUE_{last - 1}"] == ""
        assert create[1]["env"]["GH_TOKEN"] == expected
        assert merge[1]["env"]["GH_TOKEN"] == expected
        cmd = create[0][0]
        assert "no checks will run" not in cmd[cmd.index("--body") + 1]
        assert self.WRITE not in out

    @patch("vendored_install.subprocess.run")
    def test_read_token_does_not_open_the_pr(self, mock_run, monkeypatch,
                                             capsys):
        monkeypatch.setenv("CICD_READ_TOKEN", "fake-read-token")
        push, create, merge, out = self._run(mock_run, capsys)
        assert push[0][0][:2] == ["git", "push"]
        assert push[1]["env"] is None
        assert create[1]["env"]["GH_TOKEN"] == "workflow-token"
        assert merge[1]["env"]["GH_TOKEN"] == "workflow-token"
        assert "fake-read-token" not in out

    def test_workflow_files_note_names_write_token(self):
        note = inst.workflow_files_note(
            [{"vendor": "git-cicd", "changed": True}], WF_FILES)
        assert "`CICD_WRITE_TOKEN`" in note
        assert "VENDOR_PAT" not in note


class TestRequireWriteTokenInCI:
    """--pr under CI without a write token fails before anything changes."""

    def test_ci_without_write_token_fails_with_message(self, monkeypatch,
                                                      capsys):
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
        monkeypatch.setenv("GITHUB_TOKEN", "fake-gt-value-789")
        monkeypatch.setenv("CICD_READ_TOKEN", "fake-read-token")
        # The retired old name is no write token either (gcd-56ee.3).
        monkeypatch.setenv("VENDOR_PAT", "fake-old-pat")
        with pytest.raises(SystemExit) as exc:
            inst.require_write_token_in_ci()
        assert exc.value.code == 1
        out = capsys.readouterr().out
        assert "CICD_WRITE_TOKEN" in out
        assert "declare it in the git-cicd job" in out
        assert "--allow-workflow-token" in out
        assert "VENDOR_PAT" not in out
        assert "fake-gt-value-789" not in out and "fake-read-token" not in out
        assert "fake-old-pat" not in out

    def test_ci_with_write_token_passes(self, monkeypatch):
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
        monkeypatch.setenv("CICD_WRITE_TOKEN", "fake-token")
        inst.require_write_token_in_ci()

    def test_ci_with_flag_passes(self, monkeypatch):
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
        inst.require_write_token_in_ci(allow_workflow_token=True)

    def test_outside_ci_passes(self, monkeypatch):
        inst.require_write_token_in_ci()
        monkeypatch.setenv("GITHUB_ACTIONS", "")
        inst.require_write_token_in_ci()

    @patch("vendored_install.subprocess.run")
    @patch("vendored_install.install_existing_vendor")
    def test_main_pr_in_ci_fails_before_changing_anything(
            self, mock_install, mock_run, tmp_repo, monkeypatch, capsys):
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
        monkeypatch.setenv("GITHUB_TOKEN", "workflow-token")
        register(tmp_repo, "tool", SAMPLE_VENDOR)
        before = sorted(p.relative_to(tmp_repo).as_posix()
                        for p in tmp_repo.rglob("*"))

        with patch("sys.argv", ["install", "tool", "--pr"]):
            with pytest.raises(SystemExit) as exc:
                inst.main()
        assert exc.value.code == 1
        mock_install.assert_not_called()
        mock_run.assert_not_called()
        after = sorted(p.relative_to(tmp_repo).as_posix()
                       for p in tmp_repo.rglob("*"))
        assert after == before
        out = printed(capsys)
        assert out.startswith("::error::--pr needs a CICD_WRITE_TOKEN secret "
                              "in CI: without it the pull request would be "
                              "opened with the workflow's own token")
        assert "pass --allow-workflow-token. Nothing was changed." in out

    @pytest.mark.parametrize("argv, env", [
        (["install", "tool", "--pr", "--allow-workflow-token"],
         {"GITHUB_ACTIONS": "true"}),
        (["install", "tool", "--pr"], {}),
        (["install", "tool", "--pr"],
         {"GITHUB_ACTIONS": "true", "CICD_WRITE_TOKEN": "fake-write"}),
    ], ids=["ci-with-flag", "outside-ci", "ci-with-write-token"])
    @patch("vendored_install.create_pull_request")
    @patch("vendored_install.output_result")
    @patch("vendored_install.install_existing_vendor")
    def test_main_pr_proceeds_as_before(self, mock_install, mock_output,
                                        mock_pr, make_config, monkeypatch,
                                        argv, env):
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        result = {"vendor": "tool", "old_version": "1.0.0",
                  "new_version": "2.0.0", "changed": True}
        mock_install.return_value = result
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})

        with patch("sys.argv", argv), \
             patch("vendored_install.starting_branch", return_value="main"):
            inst.main()
        mock_install.assert_called_once()
        mock_pr.assert_called_once_with([result], "main", regen_failure=None)

    @patch("vendored_install.install_existing_vendor")
    @patch("vendored_install.output_result")
    def test_main_without_pr_in_ci_is_unchanged(self, mock_output,
                                                mock_install, make_config,
                                                monkeypatch):
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
        mock_install.return_value = {"vendor": "tool", "old_version": "1.0.0",
                                     "new_version": "2.0.0", "changed": True}
        make_config({"vendors": {"tool": SAMPLE_VENDOR}})
        with patch("sys.argv", ["install", "tool"]):
            inst.main()
        mock_install.assert_called_once()


# ── Tests: a config that is not a vendor's (gv-2668) ──────────────────────

JOB_CONFIG_TEXT = ('{\n  "jobs": {"test": {"steps": ["ci/test.sh"]}},\n'
                   '  "inputs": {"vendor": "all"}\n}\n')


def _repo_with_own_config(tmp_repo):
    """configs/ with one registered vendor (tool) and the repo's own config."""
    configs = tmp_repo / ".vendored" / "configs"
    configs.mkdir(parents=True, exist_ok=True)
    (configs / "tool.json").write_text('{"prefix": "t"}\n')
    (configs / "git-cicd.json").write_text(JOB_CONFIG_TEXT)
    manifests = tmp_repo / ".vendored" / "manifests"
    manifests.mkdir(parents=True, exist_ok=True)
    (manifests / "tool.registry").write_text(json.dumps(SAMPLE_VENDOR) + "\n")
    (manifests / "tool.version").write_text("1.0.0\n")
    return configs / "git-cicd.json"


class TestUnregisteredConfig:
    def test_load_config_skips_own_config(self, tmp_repo):
        _repo_with_own_config(tmp_repo)
        assert list(inst.load_config()["vendors"]) == ["tool"]

    def test_all_updates_vendor_and_leaves_own_config(self, tmp_repo, capsys,
                                                      fake_fetch):
        own = _repo_with_own_config(tmp_repo)
        before = own.read_bytes()

        with patch("vendored_install.resolve_version", return_value=res("2.0.0")), \
             patch("vendored_install.get_auth_token", return_value=None), \
             patch("sys.argv", ["install", "all"]):
            inst.main()  # no SystemExit: exits 0

        assert [call[0] for call in fake_fetch] == ["owner/tool"]
        manifests = tmp_repo / ".vendored" / "manifests"
        assert (manifests / "tool.version").read_text().strip() == "2.0.0"
        assert own.read_bytes() == before
        assert not (manifests / "git-cicd.registry").exists()
        out = capsys.readouterr().out
        assert "vendor=tool" in out and "new_version=2.0.0" in out
        assert "git-cicd" not in out

    def test_naming_own_config_is_not_a_vendor(self, tmp_repo, capsys):
        own = _repo_with_own_config(tmp_repo)
        before = own.read_bytes()
        with patch("sys.argv", ["install", "git-cicd"]):
            with pytest.raises(SystemExit) as exc_info:
                inst.main()
        assert exc_info.value.code == 1
        out = printed(capsys)
        assert out.splitlines() == [
            "error: 'git-cicd' is not a registered vendor: "
            ".vendored/configs/git-cicd.json has no registry"]
        assert own.read_bytes() == before

    def test_registry_without_repo_is_an_error(self, tmp_repo, capsys):
        with pytest.raises(SystemExit) as exc_info:
            inst.install_existing_vendor("tool", {"protected": []}, "latest")
        assert exc_info.value.code == 1
        assert ("error: Vendor 'tool' has no repo in its registry"
                in printed(capsys))
