"""Tests for git-vendored/install.sh, run as the bootstrap runs it."""

import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
INSTALL_SH = str(ROOT / "install.sh")


@pytest.fixture
def tmp_repo(tmp_path, monkeypatch):
    """Create a temporary directory simulating a repo and chdir into it."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


def run_installer(version="0.1.0", env=None):
    """Run install.sh from this checkout of the repository."""
    env = {k: v for k, v in (env or os.environ).items()
           if k not in ("VENDOR_REPO", "VENDOR_PACKAGE")}
    return subprocess.run(
        ["bash", INSTALL_SH, version], capture_output=True, text=True,
        env=dict(env, VENDOR_CHECKOUT=str(ROOT.parent)))


class TestInstaller:
    def test_creates_vendored_directory(self, tmp_repo):
        run_installer()
        assert (tmp_repo / ".vendored").is_dir()

    def test_installs_scripts(self, tmp_repo):
        run_installer()
        assert (tmp_repo / ".vendored" / "install").is_file()
        assert (tmp_repo / ".vendored" / "check").is_file()
        assert (tmp_repo / ".vendored" / "remove").is_file()

    def test_scripts_are_executable(self, tmp_repo):
        run_installer()
        assert os.access(tmp_repo / ".vendored" / "install", os.X_OK)
        assert os.access(tmp_repo / ".vendored" / "check", os.X_OK)
        assert os.access(tmp_repo / ".vendored" / "remove", os.X_OK)

    def test_creates_configs_directory(self, tmp_repo):
        """install.sh creates .vendored/configs/ directory."""
        run_installer()
        assert (tmp_repo / ".vendored" / "configs").is_dir()

    def test_creates_pkg_directory(self, tmp_repo):
        """install.sh creates .vendored/pkg/ directory."""
        run_installer()
        assert (tmp_repo / ".vendored" / "pkg").is_dir()

    def test_does_not_write_deprecated_version(self, tmp_repo):
        """v2 contract: install.sh should NOT write .vendored/.version (uses manifests)."""
        run_installer("0.1.0")
        assert not (tmp_repo / ".vendored" / ".version").exists()
        assert not (tmp_repo / ".vendored" / "config.json").exists()
        # Version should be in manifests instead
        version_path = tmp_repo / ".vendored" / "manifests" / "git-vendored.version"
        assert version_path.read_text().strip() == "0.1.0"

    def test_idempotent_reruns(self, tmp_repo):
        """Running twice should not fail or corrupt state."""
        result1 = run_installer("0.1.0")
        assert result1.returncode == 0
        result2 = run_installer("0.2.0")
        assert result2.returncode == 0
        version = (tmp_repo / ".vendored" / "manifests" / "git-vendored.version").read_text().strip()
        assert version == "0.2.0"

    def test_exit_code_zero(self, tmp_repo):
        result = run_installer()
        assert result.returncode == 0

    def test_reads_vendor_ref_env_var(self, tmp_repo):
        """VENDOR_REF env var should be used as version when set."""
        env = os.environ.copy()
        env["VENDOR_REF"] = "0.5.0"
        result = run_installer("0.1.0", env=env)
        assert result.returncode == 0
        # VENDOR_REF takes priority over positional arg
        version_path = tmp_repo / ".vendored" / "manifests" / "git-vendored.version"
        assert version_path.read_text().strip() == "0.5.0"


class TestManifest:
    """Verify v2 manifest contract in install.sh."""

    def test_writes_manifest_files(self, tmp_repo):
        """install.sh should write .vendored/manifests/git-vendored.files."""
        run_installer("0.1.0")
        manifest_path = tmp_repo / ".vendored" / "manifests" / "git-vendored.files"
        assert manifest_path.is_file()
        content = manifest_path.read_text()
        assert ".vendored/install" in content
        assert ".vendored/check" in content
        assert ".vendored/remove" in content
        assert ".vendored/lib/vendor-helpers.sh" in content
        # .vendored/.version should NOT be in manifest (deprecated)
        assert ".vendored/.version" not in content

    def test_writes_manifest_version(self, tmp_repo):
        """install.sh should write .vendored/manifests/git-vendored.version."""
        run_installer("0.1.0")
        version_path = tmp_repo / ".vendored" / "manifests" / "git-vendored.version"
        assert version_path.is_file()
        assert version_path.read_text().strip() == "0.1.0"

    def test_manifest_version_updated_on_rerun(self, tmp_repo):
        run_installer("0.1.0")
        run_installer("0.2.0")
        version_path = tmp_repo / ".vendored" / "manifests" / "git-vendored.version"
        assert version_path.read_text().strip() == "0.2.0"

    def test_manifest_includes_workflow_files(self, tmp_repo):
        run_installer("0.1.0")
        manifest_path = tmp_repo / ".vendored" / "manifests" / "git-vendored.files"
        content = manifest_path.read_text()
        assert ".github/workflows/install-vendored.yml" in content
        assert ".github/workflows/check-vendor.yml" in content

    def test_writes_to_vendor_manifest_env(self, tmp_repo):
        """When VENDOR_MANIFEST is set, install.sh writes to that path too."""
        manifest_file = tmp_repo / "vendor_manifest.txt"
        env = os.environ.copy()
        env["VENDOR_MANIFEST"] = str(manifest_file)
        run_installer("0.1.0", env=env)
        assert manifest_file.is_file()
        content = manifest_file.read_text()
        assert ".vendored/install" in content

    def test_manifest_files_sorted(self, tmp_repo):
        """Manifest file entries should be sorted."""
        run_installer("0.1.0")
        manifest_path = tmp_repo / ".vendored" / "manifests" / "git-vendored.files"
        lines = [l.strip() for l in manifest_path.read_text().strip().split("\n") if l.strip()]
        assert lines == sorted(lines)


class TestWorkflowTemplate:
    """Verify workflow template properties for token handling, automerge, and PR creation."""

    @pytest.fixture(autouse=True)
    def load_template(self):
        import yaml

        template_path = ROOT / "templates" / "github" / "workflows" / "install-vendored.yml"
        self.raw = template_path.read_text()
        self.workflow = yaml.safe_load(self.raw)
        self.steps = self.workflow["jobs"]["install"]["steps"]

    def _step(self, name_prefix):
        """Find a step by name prefix."""
        for step in self.steps:
            if step.get("name", "").startswith(name_prefix):
                return step
        raise KeyError(f"No step starting with {name_prefix!r}")

    def test_install_step_ignores_old_name_vendor_pat(self):
        """VENDOR_PAT is retired (gcd-56ee.3): the template neither hands it
        to the install step nor reads its secret."""
        install_step = self._step("Run vendored install")
        assert "VENDOR_PAT" not in install_step["env"]
        assert "VENDOR_PAT" not in self.raw

    def test_install_step_provides_new_token_names(self):
        """CICD_WRITE_TOKEN opens the PR; CICD_READ_TOKEN reads private repos."""
        env = self._step("Run vendored install")["env"]
        assert "secrets.CICD_WRITE_TOKEN" in env["CICD_WRITE_TOKEN"]
        assert "secrets.CICD_READ_TOKEN" in env["CICD_READ_TOKEN"]
        assert env["GH_TOKEN"] == ("${{ secrets.token || "
                                   "secrets.CICD_WRITE_TOKEN || github.token }}")

    def test_install_step_provides_github_token(self):
        """Install step should expose GITHUB_TOKEN for PR creation."""
        install_step = self._step("Run vendored install")
        assert install_step["env"]["GITHUB_TOKEN"] == "${{ github.token }}"

    def test_install_step_uses_pr_flag(self):
        """Install step must pass --pr flag for CI PR creation."""
        install_step = self._step("Run vendored install")
        assert "--pr" in install_step["run"]

    def test_install_step_references_vendored_install(self):
        """Install step must call .vendored/install, not .vendored/update."""
        install_step = self._step("Run vendored install")
        run_script = install_step["run"]
        assert "python3 .vendored/install" in run_script
        assert "python3 .vendored/update" not in run_script

    def test_no_pr_creation_step(self):
        """PR creation logic is in the script, not a separate workflow step."""
        step_names = [s.get("name", "") for s in self.steps]
        assert not any("Create Pull Request" in n for n in step_names)


class TestPackageInstaller:
    """The real install.sh as the package's installer (gcd-ab12.3): run from
    a checkout of the repository holding git-vendored/, it reads the files
    there, and with no registry installed registers git-vendored as the
    package of the repository it was installed from."""

    @pytest.fixture
    def checkout(self, tmp_path):
        repo = tmp_path / "suite"
        package = repo / "git-vendored"
        package.mkdir(parents=True)
        for name in ("install.sh", "git-host.requires.json"):
            (package / name).write_bytes((ROOT / name).read_bytes())
        import shutil
        shutil.copytree(ROOT / "templates", package / "templates",
                        ignore=shutil.ignore_patterns("__pycache__"))
        return repo

    def _run(self, checkout, *args):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith("VENDOR_")}
        env["VENDOR_CHECKOUT"] = str(checkout)
        return subprocess.run(
            ["bash", str(checkout / "git-vendored" / "install.sh"), *args],
            capture_output=True, text=True, env=env)

    def test_bootstrap_registers_the_package(self, checkout, tmp_repo):
        result = self._run(checkout, "git-vendored/v0.5.0")
        assert result.returncode == 0, result.stderr
        assert (tmp_repo / ".vendored/install").read_bytes() == \
            (ROOT / "templates/install").read_bytes()
        registry = json.loads((tmp_repo / ".vendored/manifests/"
                               "git-vendored.registry").read_text())
        assert registry["repo"] == "mangimangi/git-cicd"
        assert registry["package"] == "git-vendored"
        assert (tmp_repo / ".vendored/manifests/git-vendored.version"
                ).read_text() == "0.5.0\n"

    def test_rerun_keeps_the_registry(self, checkout, tmp_repo):
        assert self._run(checkout, "0.5.0", "o/r").returncode == 0
        path = tmp_repo / ".vendored/manifests/git-vendored.registry"
        before = path.read_text()
        assert json.loads(before)["repo"] == "o/r"
        result = self._run(checkout, "0.5.0")
        assert result.returncode == 0, result.stderr
        assert path.read_text() == before
        assert "Registered" not in result.stdout

    def test_refuses_another_packages_tag(self, checkout, tmp_repo):
        result = self._run(checkout, "git-cicd/v0.6.1")
        assert result.returncode != 0
        assert "a tag of the package git-cicd" in result.stderr
        assert not (tmp_repo / ".vendored").exists()
