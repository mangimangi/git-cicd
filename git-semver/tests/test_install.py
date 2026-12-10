"""Tests for install.sh."""

import os
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parent.parent
INSTALL_SH = ROOT / "install.sh"

# Template content that install.sh would fetch from the repo
TEMPLATE_VERSION_BUMP = (ROOT / "templates" / "github" / "workflows" / "version-bump.yml").read_text()
TEMPLATE_CONFIG = (ROOT / "templates" / "semver" / "config.json").read_text()
TEMPLATE_SCHEMA = (ROOT / "templates" / "config.schema").read_text()
CORE_SCRIPT = (ROOT / "git-semver").read_text()
RELEASE_SCRIPT = (ROOT / "release").read_text()
HOST_REQUIRES = (ROOT / "git-host.requires.json").read_text()


def _stub_install_sh(tmp_path: Path) -> Path:
    """Create a modified install.sh that fetches from local files instead of GitHub.

    Replaces the fetch_file function with one that copies from a local
    'repo' directory, avoiding any network calls.
    """
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()

    # Populate the local repo mirror with template files
    (repo_dir / "git-semver").write_text(CORE_SCRIPT)
    (repo_dir / "release").write_text(RELEASE_SCRIPT)
    (repo_dir / "git-host.requires.json").write_text(HOST_REQUIRES)
    templates = repo_dir / "templates"
    (templates / "github" / "workflows").mkdir(parents=True)
    (templates / "github" / "workflows" / "version-bump.yml").write_text(TEMPLATE_VERSION_BUMP)
    (templates / "semver").mkdir(parents=True)
    (templates / "semver" / "config.json").write_text(TEMPLATE_CONFIG)
    (templates / "config.schema").write_text(TEMPLATE_SCHEMA)

    # Read original install.sh and replace fetch_file with local copy
    original = INSTALL_SH.read_text()
    stub_fetch = f'''fetch_file() {{
    local repo_path="$1"
    local dest="$2"
    cp "{repo_dir}/$repo_path" "$dest"
}}'''
    # Replace the fetch_file function (from 'fetch_file()' to the closing '}')
    import re
    modified = re.sub(
        r'^fetch_file\(\) \{.*?^\}',
        stub_fetch,
        original,
        flags=re.MULTILINE | re.DOTALL,
    )
    stub_script = tmp_path / "install.sh"
    stub_script.write_text(modified)
    stub_script.chmod(0o755)
    return stub_script


def _run_install(tmp_path: Path, install_script: Path, version: str = "1.2.3",
                 env: dict | None = None) -> subprocess.CompletedProcess:
    """Run the install script in a temporary project directory."""
    project = tmp_path / "project"
    project.mkdir(exist_ok=True)
    run_env = os.environ.copy()
    # VENDOR_INSTALL_DIR is required by install.sh; default to .semver for tests
    run_env.setdefault("VENDOR_INSTALL_DIR", ".semver")
    if env:
        run_env.update(env)
    return subprocess.run(
        ["bash", str(install_script), version],
        cwd=project,
        capture_output=True,
        text=True,
        env=run_env,
    )


class TestInstallFreshProject:
    """Tests for installing into a project with no prior git-semver."""

    def test_creates_semver_directory_and_files(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        result = _run_install(tmp_path, script)
        project = tmp_path / "project"

        assert result.returncode == 0, f"stderr: {result.stderr}"
        assert (project / ".semver" / "git-semver").exists()
        assert (project / ".semver" / "release").exists()
        assert (project / ".vendored" / "configs" / "git-semver.json").exists()
        # .version file should NOT be created (v2 contract)
        assert not (project / ".semver" / ".version").exists()

    def test_core_script_is_executable(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        _run_install(tmp_path, script)
        project = tmp_path / "project"

        mode = (project / ".semver" / "git-semver").stat().st_mode
        assert mode & 0o111, "git-semver should be executable"

        mode = (project / ".semver" / "release").stat().st_mode
        assert mode & 0o111, "release should be executable"

    def test_installs_workflow_templates(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        result = _run_install(tmp_path, script)
        project = tmp_path / "project"

        assert result.returncode == 0, f"stderr: {result.stderr}"
        assert (project / ".github" / "workflows" / "version-bump.yml").exists()

    def test_installs_config_schema(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        result = _run_install(tmp_path, script)
        project = tmp_path / "project"

        assert result.returncode == 0, f"stderr: {result.stderr}"
        schema_path = project / ".vendored" / "manifests" / "git-semver.schema"
        assert schema_path.exists()
        import json
        schema = json.loads(schema_path.read_text())
        assert "fields" in schema
        assert "version_file" in schema["fields"]
        assert "changelog" in schema["fields"]

    def test_output_reports_success(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        result = _run_install(tmp_path, script, version="1.0.0")

        assert "Installing git-semver v1.0.0" in result.stdout
        assert "Installed git-semver v1.0.0" in result.stdout
        assert "Done! git-semver v1.0.0 installed." in result.stdout


class TestInstallExistingProject:
    """Tests for re-installing / upgrading when files already exist."""

    def test_skips_existing_workflows(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        project = tmp_path / "project"
        project.mkdir()

        # Pre-create workflow files with custom content
        wf_dir = project / ".github" / "workflows"
        wf_dir.mkdir(parents=True)
        (wf_dir / "version-bump.yml").write_text("custom: true\n")

        result = subprocess.run(
            ["bash", str(script), "1.2.3"],
            cwd=project,
            capture_output=True,
            text=True,
            env={**os.environ, "VENDOR_INSTALL_DIR": ".semver"},
        )

        assert result.returncode == 0, f"stderr: {result.stderr}"
        # Existing files should be preserved
        assert (wf_dir / "version-bump.yml").read_text() == "custom: true\n"
        assert "already exists, skipping" in result.stdout

    def test_preserves_existing_config(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        project = tmp_path / "project"
        project.mkdir()

        # Pre-create config at new v2 location
        configs_dir = project / ".vendored" / "configs"
        configs_dir.mkdir(parents=True)
        (configs_dir / "git-semver.json").write_text('{"files": ["src/**"]}\n')

        result = subprocess.run(
            ["bash", str(script), "1.2.3"],
            cwd=project,
            capture_output=True,
            text=True,
            env={**os.environ, "VENDOR_INSTALL_DIR": ".semver"},
        )

        assert result.returncode == 0, f"stderr: {result.stderr}"
        assert (configs_dir / "git-semver.json").read_text() == '{"files": ["src/**"]}\n'

    def test_always_updates_core_script(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        project = tmp_path / "project"
        project.mkdir()

        # Pre-create with old content
        semver_dir = project / ".semver"
        semver_dir.mkdir()
        (semver_dir / "git-semver").write_text("old script")

        result = subprocess.run(
            ["bash", str(script), "2.0.0"],
            cwd=project,
            capture_output=True,
            text=True,
            env={**os.environ, "VENDOR_INSTALL_DIR": ".semver"},
        )

        assert result.returncode == 0, f"stderr: {result.stderr}"
        # Core script should be updated
        assert (semver_dir / "git-semver").read_text() != "old script"


class TestInstallUsage:
    """Tests for argument handling."""

    def test_fails_without_version_arg(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        project = tmp_path / "project"
        project.mkdir()

        result = subprocess.run(
            ["bash", str(script)],
            cwd=project,
            capture_output=True,
            text=True,
            env={**os.environ, "VENDOR_INSTALL_DIR": ".semver"},
        )

        assert result.returncode != 0
        assert "Usage:" in result.stderr


class TestV2EnvVars:
    """Tests for v2 contract environment variable support."""

    def test_vendor_ref_used_for_version(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        result = _run_install(tmp_path, script, version="ignored",
                              env={"VENDOR_REF": "3.0.0"})

        assert result.returncode == 0, f"stderr: {result.stderr}"
        assert "Installing git-semver v3.0.0" in result.stdout

    def test_vendor_ref_fallback_to_positional(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        result = _run_install(tmp_path, script, version="1.5.0")

        assert result.returncode == 0, f"stderr: {result.stderr}"
        assert "Installing git-semver v1.5.0" in result.stdout

    def test_vendor_repo_used_for_repo(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        result = _run_install(tmp_path, script,
                              env={"VENDOR_REPO": "myorg/my-semver"})

        assert result.returncode == 0, f"stderr: {result.stderr}"
        assert "from myorg/my-semver" in result.stdout

    def test_vendor_repo_fallback_to_default(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        result = _run_install(tmp_path, script)

        assert result.returncode == 0, f"stderr: {result.stderr}"
        assert "from mangimangi/git-semver" in result.stdout

    def test_vendor_install_dir_for_code_files(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        project = tmp_path / "project"
        project.mkdir(exist_ok=True)

        custom_dir = ".vendored/pkg/git-semver"
        result = subprocess.run(
            ["bash", str(script), "1.2.3"],
            cwd=project,
            capture_output=True,
            text=True,
            env={**os.environ, "VENDOR_INSTALL_DIR": custom_dir},
        )

        assert result.returncode == 0, f"stderr: {result.stderr}"
        # Code files go to custom dir
        assert (project / custom_dir / "git-semver").exists()
        assert (project / custom_dir / "release").exists()
        # Config goes to .vendored/configs/
        assert (project / ".vendored" / "configs" / "git-semver.json").exists()

    def test_vendor_install_dir_required(self, tmp_path):
        """VENDOR_INSTALL_DIR is required by v2 contract."""
        script = _stub_install_sh(tmp_path)
        project = tmp_path / "project"
        project.mkdir(exist_ok=True)

        # Remove VENDOR_INSTALL_DIR from env to test the requirement
        env = os.environ.copy()
        env.pop("VENDOR_INSTALL_DIR", None)

        result = subprocess.run(
            ["bash", str(script), "1.2.3"],
            cwd=project,
            capture_output=True,
            text=True,
            env=env,
        )

        assert result.returncode != 0
        assert "VENDOR_INSTALL_DIR" in result.stderr


class TestWorkflowInstallDirInterpolation:
    """Tests that install.sh substitutes __INSTALL_DIR__ in the workflow template."""

    def test_workflow_uses_custom_install_dir(self, tmp_path):
        """Installed workflow must reference VENDOR_INSTALL_DIR, not hardcoded path."""
        script = _stub_install_sh(tmp_path)
        project = tmp_path / "project"
        project.mkdir(exist_ok=True)

        custom_dir = "vendor/git-semver"
        result = subprocess.run(
            ["bash", str(script), "1.2.3"],
            cwd=project,
            capture_output=True,
            text=True,
            env={**os.environ, "VENDOR_INSTALL_DIR": custom_dir},
        )

        assert result.returncode == 0, f"stderr: {result.stderr}"
        wf = (project / ".github" / "workflows" / "version-bump.yml").read_text()
        assert f"python3 {custom_dir}/release bump" in wf
        assert f"python3 {custom_dir}/release publish" in wf
        assert "__INSTALL_DIR__" not in wf

    def test_workflow_uses_default_install_dir(self, tmp_path):
        """Default .semver install dir substitutes into workflow run commands."""
        script = _stub_install_sh(tmp_path)
        _run_install(tmp_path, script)
        project = tmp_path / "project"

        wf = (project / ".github" / "workflows" / "version-bump.yml").read_text()
        assert "python3 .semver/release bump" in wf
        assert "python3 .semver/release publish" in wf
        assert "__INSTALL_DIR__" not in wf

    def test_template_has_placeholder(self):
        """Template ships with __INSTALL_DIR__ placeholder, not a hardcoded path."""
        assert "__INSTALL_DIR__/release" in TEMPLATE_VERSION_BUMP
        assert ".vendored/pkg/git-semver/release" not in TEMPLATE_VERSION_BUMP


class TestV2Manifest:
    """Tests for VENDOR_MANIFEST emission."""

    def test_manifest_written_when_env_var_set(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        project = tmp_path / "project"
        project.mkdir(exist_ok=True)
        manifest_path = tmp_path / "manifest.txt"

        result = subprocess.run(
            ["bash", str(script), "1.2.3"],
            cwd=project,
            capture_output=True,
            text=True,
            env={**os.environ, "VENDOR_INSTALL_DIR": ".semver",
                 "VENDOR_MANIFEST": str(manifest_path)},
        )

        assert result.returncode == 0, f"stderr: {result.stderr}"
        assert manifest_path.exists()
        lines = manifest_path.read_text().strip().split("\n")
        # Should include code files and workflow (fresh install)
        assert ".semver/git-semver" in lines
        assert ".semver/release" in lines
        assert ".github/workflows/version-bump.yml" in lines

    def test_manifest_not_written_when_env_var_unset(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        result = _run_install(tmp_path, script)

        assert result.returncode == 0, f"stderr: {result.stderr}"
        # No manifest file should exist anywhere
        project = tmp_path / "project"
        assert not list(project.glob("*manifest*"))

    def test_manifest_excludes_config(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        project = tmp_path / "project"
        project.mkdir(exist_ok=True)
        manifest_path = tmp_path / "manifest.txt"

        result = subprocess.run(
            ["bash", str(script), "1.2.3"],
            cwd=project,
            capture_output=True,
            text=True,
            env={**os.environ, "VENDOR_INSTALL_DIR": ".semver",
                 "VENDOR_MANIFEST": str(manifest_path)},
        )

        assert result.returncode == 0, f"stderr: {result.stderr}"
        content = manifest_path.read_text()
        assert "config.json" not in content

    def test_manifest_with_custom_install_dir(self, tmp_path):
        script = _stub_install_sh(tmp_path)
        project = tmp_path / "project"
        project.mkdir(exist_ok=True)
        manifest_path = tmp_path / "manifest.txt"

        custom_dir = ".vendored/pkg/git-semver"
        result = subprocess.run(
            ["bash", str(script), "1.2.3"],
            cwd=project,
            capture_output=True,
            text=True,
            env={**os.environ,
                 "VENDOR_INSTALL_DIR": custom_dir,
                 "VENDOR_MANIFEST": str(manifest_path)},
        )

        assert result.returncode == 0, f"stderr: {result.stderr}"
        lines = manifest_path.read_text().strip().split("\n")
        assert f"{custom_dir}/git-semver" in lines
        assert f"{custom_dir}/release" in lines

    def test_manifest_excludes_existing_workflow(self, tmp_path):
        """Workflow not in manifest when it already existed (wasn't installed)."""
        script = _stub_install_sh(tmp_path)
        project = tmp_path / "project"
        project.mkdir(exist_ok=True)
        manifest_path = tmp_path / "manifest.txt"

        # Pre-create workflow
        wf_dir = project / ".github" / "workflows"
        wf_dir.mkdir(parents=True)
        (wf_dir / "version-bump.yml").write_text("custom: true\n")

        result = subprocess.run(
            ["bash", str(script), "1.2.3"],
            cwd=project,
            capture_output=True,
            text=True,
            env={**os.environ, "VENDOR_INSTALL_DIR": ".semver",
                 "VENDOR_MANIFEST": str(manifest_path)},
        )

        assert result.returncode == 0, f"stderr: {result.stderr}"
        content = manifest_path.read_text()
        assert "version-bump.yml" not in content


class TestV2NoSelfRegistration:
    """Tests that self-registration block has been removed."""

    def test_no_vendored_config_modification(self, tmp_path):
        """install.sh should not modify .vendored/config.json (vendor registry)."""
        script = _stub_install_sh(tmp_path)
        project = tmp_path / "project"
        project.mkdir(exist_ok=True)

        # Pre-create .vendored/config.json (vendor registry — not the same as configs/)
        vendored_dir = project / ".vendored"
        vendored_dir.mkdir()
        original_content = '{"vendors": {}}\n'
        (vendored_dir / "config.json").write_text(original_content)

        result = subprocess.run(
            ["bash", str(script), "1.2.3"],
            cwd=project,
            capture_output=True,
            text=True,
            env={**os.environ, "VENDOR_INSTALL_DIR": ".semver"},
        )

        assert result.returncode == 0, f"stderr: {result.stderr}"
        # .vendored/config.json (vendor registry) should be unchanged
        assert (vendored_dir / "config.json").read_text() == original_content
        assert "Registered git-semver" not in result.stdout

    def test_no_self_registration_code_in_script(self, tmp_path):
        """The install.sh source should not contain self-registration code."""
        content = INSTALL_SH.read_text()
        # Should not modify the vendor registry (.vendored/config.json)
        # Note: .vendored/configs/ (with 's') is the config *storage* dir, which is fine
        assert "Registered git-semver" not in content


class TestWorkflowTemplateConditions:
    """Tests for the version-bump.yml two-job if conditions."""

    @pytest.fixture(autouse=True)
    def load_workflow(self):
        self.wf = yaml.safe_load(TEMPLATE_VERSION_BUMP)

    def test_has_bump_and_publish_jobs(self):
        assert "bump" in self.wf["jobs"]
        assert "publish" in self.wf["jobs"]

    def test_bump_condition_allows_workflow_dispatch(self):
        cond = self.wf["jobs"]["bump"]["if"]
        assert "workflow_dispatch" in cond

    def test_bump_condition_allows_non_bump_push(self):
        cond = self.wf["jobs"]["bump"]["if"]
        assert "github.event_name == 'push'" in cond
        assert "chore: bump version" in cond
        assert "!startsWith" in cond

    def test_bump_condition_skips_install_commits(self):
        cond = self.wf["jobs"]["bump"]["if"]
        assert "chore: install" in cond

    def test_publish_condition_requires_push(self):
        cond = self.wf["jobs"]["publish"]["if"]
        assert "github.event_name == 'push'" in cond

    def test_publish_condition_requires_bump_commit(self):
        cond = self.wf["jobs"]["publish"]["if"]
        assert "startsWith(github.event.head_commit.message, 'chore: bump version')" in cond

    def test_publish_excludes_dispatch(self):
        """Publish should never run on dispatch."""
        cond = self.wf["jobs"]["publish"]["if"]
        assert "workflow_dispatch" not in cond

    def test_bump_and_publish_are_mutually_exclusive(self):
        """When publish triggers (bump commit push), bump must not trigger, and vice versa."""
        bump_cond = self.wf["jobs"]["bump"]["if"]
        publish_cond = self.wf["jobs"]["publish"]["if"]
        # Bump excludes bump-version commits, publish requires them
        assert "!startsWith(github.event.head_commit.message, 'chore: bump version')" in bump_cond
        assert "startsWith(github.event.head_commit.message, 'chore: bump version')" in publish_cond

    def test_bump_calls_release_bump(self):
        steps = self.wf["jobs"]["bump"]["steps"]
        run_steps = [s for s in steps if "run" in s]
        assert any("release bump" in s["run"] for s in run_steps)

    def test_publish_calls_release_publish(self):
        steps = self.wf["jobs"]["publish"]["steps"]
        run_steps = [s for s in steps if "run" in s]
        assert any("release publish" in s["run"] for s in run_steps)


class TestInstallHostRequirements:
    """install.sh ships git-host.requires.json next to the tool."""

    def test_installs_requirements_from_the_vendor_checkout(self, tmp_path):
        repo = tmp_path / "scratch"
        repo.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        env = {k: v for k, v in os.environ.items() if k != "GH_TOKEN"}
        env.update({
            "VENDOR_CHECKOUT": str(ROOT),
            "VENDOR_INSTALL_DIR": ".vendored/pkg/git-semver",
            "VENDOR_MANIFEST": ".vendored/manifests/git-semver.files",
            # No network: a fetch outside the checkout would fail.
            "PATH": os.environ["PATH"],
        })
        result = subprocess.run(
            ["bash", str(INSTALL_SH), "1.2.3"],
            cwd=repo, capture_output=True, text=True, env=env,
        )
        assert result.returncode == 0, result.stderr
        installed = repo / ".vendored" / "pkg" / "git-semver" / "git-host.requires.json"
        assert installed.read_text() == HOST_REQUIRES
        assert (repo / ".vendored" / "pkg" / "git-semver" / "git-semver").read_text() == CORE_SCRIPT
        manifest = (repo / ".vendored" / "manifests" / "git-semver.files").read_text().splitlines()
        assert ".vendored/pkg/git-semver/git-host.requires.json" in manifest
