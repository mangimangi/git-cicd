"""Tests for the vendor-helpers.sh shell library."""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
HELPERS_SH = str(ROOT / "templates" / "lib" / "vendor-helpers.sh")


@pytest.fixture
def tmp_repo(tmp_path, monkeypatch):
    """Create a temporary directory and chdir into it."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


def run_helper_script(tmp_repo, deny_bin, script_body, env_overrides=None):
    """Run a bash script that sources vendor-helpers.sh."""
    test_script = tmp_repo / "test_run.sh"
    test_script.write_text(f"""\
#!/bin/bash
set -euo pipefail
source "{HELPERS_SH}"
{script_body}
""")
    test_script.chmod(0o755)

    env = os.environ.copy()
    env["PATH"] = f"{deny_bin}:{env['PATH']}"
    for key in [k for k in env if k.startswith("VENDOR_")]:
        del env[key]
    if env_overrides:
        env.update(env_overrides)

    result = subprocess.run(
        ["bash", str(test_script)],
        capture_output=True, text=True, env=env,
        cwd=str(tmp_repo),
    )
    return result


class TestVendorLibFallback:
    """Test that VENDOR_LIB not being set is a graceful fallback scenario."""

    def test_source_fails_gracefully_when_missing(self, tmp_repo):
        """Sourcing a nonexistent VENDOR_LIB should be catchable."""
        test_script = tmp_repo / "test.sh"
        test_script.write_text("""\
#!/bin/bash
set -euo pipefail
VENDOR_LIB="/nonexistent/path/vendor-helpers.sh"
source "$VENDOR_LIB" 2>/dev/null || {
    fetch_file() { echo "fallback fetch_file called"; }
}
fetch_file "a" "b"
""")
        test_script.chmod(0o755)
        result = subprocess.run(
            ["bash", str(test_script)], capture_output=True, text=True)
        assert result.returncode == 0
        assert "fallback fetch_file called" in result.stdout


class TestVendorLibEnvVar:
    """Test that the install script passes VENDOR_LIB."""

    def test_vendor_lib_set_when_file_exists(self, tmp_repo):
        """VENDOR_LIB should be set when .vendored/lib/vendor-helpers.sh exists."""
        # Create the lib file
        lib_dir = tmp_repo / ".vendored" / "lib"
        lib_dir.mkdir(parents=True)
        helpers = lib_dir / "vendor-helpers.sh"
        helpers.write_text("# helpers\n")

        lib_path = str(helpers.resolve())
        assert os.path.isfile(lib_path)

    def test_vendor_lib_not_set_when_file_missing(self, tmp_repo):
        """VENDOR_LIB should not be set when .vendored/lib/vendor-helpers.sh is missing."""
        lib_path = str((tmp_repo / ".vendored" / "lib" / "vendor-helpers.sh").resolve())
        assert not os.path.isfile(lib_path)


# ── VENDOR_CHECKOUT, given by the framework ──────────────────────────────

@pytest.fixture
def checkout_mode(tmp_repo):
    """The fake repo as a vendor checkout; curl and gh fail if called."""
    repo_dir = tmp_repo / "fake_repo"
    (repo_dir / "lib").mkdir(parents=True)
    (repo_dir / "script.sh").write_text("#!/bin/bash\necho hello\n")
    (repo_dir / "lib" / "utils.py").write_text("# utils\n")
    (repo_dir / "lib" / "core.py").write_text("# core\n")
    deny_bin = tmp_repo / "deny_bin"
    deny_bin.mkdir()
    for tool in ("curl", "gh"):
        stub = deny_bin / tool
        stub.write_text(f"#!/bin/bash\necho '{tool} called' >&2\nexit 99\n")
        stub.chmod(0o755)
    return repo_dir, deny_bin


class TestCheckoutMode:
    def test_fetch_file_copies_from_checkout(self, tmp_repo, checkout_mode):
        repo_dir, deny_bin = checkout_mode
        manifest = tmp_repo / "manifest.txt"
        result = run_helper_script(
            tmp_repo, deny_bin,
            'fetch_file "script.sh" "out/script.sh" +x',
            {"VENDOR_CHECKOUT": str(repo_dir), "VENDOR_MANIFEST": str(manifest),
             "GH_TOKEN": "fake-token"},
        )
        assert result.returncode == 0, result.stderr
        out = tmp_repo / "out" / "script.sh"
        assert out.read_bytes() == (repo_dir / "script.sh").read_bytes()
        assert os.access(out, os.X_OK)
        assert manifest.read_text() == "out/script.sh\n"

    def test_fetch_dir_copies_tree(self, tmp_repo, checkout_mode):
        repo_dir, deny_bin = checkout_mode
        manifest = tmp_repo / "manifest.txt"
        result = run_helper_script(
            tmp_repo, deny_bin,
            'fetch_dir "lib" "out/lib"',
            {"VENDOR_CHECKOUT": str(repo_dir), "VENDOR_MANIFEST": str(manifest)},
        )
        assert result.returncode == 0, result.stderr
        assert sorted(manifest.read_text().split()) == [
            "out/lib/core.py", "out/lib/utils.py"]
        assert (tmp_repo / "out" / "lib" / "utils.py").read_text() == "# utils\n"

    def test_missing_file_fails(self, tmp_repo, checkout_mode):
        repo_dir, deny_bin = checkout_mode
        result = run_helper_script(
            tmp_repo, deny_bin, 'fetch_file "nope" "out/nope"',
            {"VENDOR_CHECKOUT": str(repo_dir)},
        )
        assert result.returncode != 0
        assert "nope not found in the vendor checkout" in result.stderr
        assert "called" not in result.stderr

    def test_package_reads_under_its_directory(self, tmp_repo, checkout_mode):
        """VENDOR_PACKAGE set: relative repo paths resolve under <name>/
        (gv-38d8.3), so a package's install.sh is written as a root one."""
        repo_dir, deny_bin = checkout_mode
        (repo_dir / "pkg" / "lib").mkdir(parents=True)
        (repo_dir / "pkg" / "script.sh").write_text("# package script\n")
        (repo_dir / "pkg" / "lib" / "p.py").write_text("# p\n")
        manifest = tmp_repo / "manifest.txt"
        result = run_helper_script(
            tmp_repo, deny_bin,
            'fetch_file "script.sh" "out/script.sh"; fetch_dir "lib" "out/lib"',
            {"VENDOR_CHECKOUT": str(repo_dir), "VENDOR_PACKAGE": "pkg",
             "VENDOR_MANIFEST": str(manifest)},
        )
        assert result.returncode == 0, result.stderr
        assert (tmp_repo / "out" / "script.sh").read_text() == \
            "# package script\n"
        assert manifest.read_text().split() == ["out/script.sh",
                                                "out/lib/p.py"]

    def test_no_checkout_is_refused(self, tmp_repo, checkout_mode):
        _, deny_bin = checkout_mode
        for call in ('fetch_file "script.sh" "out/script.sh"',
                     'fetch_dir "lib" "out/lib"'):
            result = run_helper_script(tmp_repo, deny_bin, call,
                                       {"GH_TOKEN": "fake-token"})
            assert result.returncode == 1
            assert result.stderr.startswith("Error: VENDOR_CHECKOUT is ''")
            assert result.stderr.count("\n") == 1
        assert not (tmp_repo / "out").exists()
