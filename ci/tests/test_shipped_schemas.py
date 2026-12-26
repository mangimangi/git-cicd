"""The config schema each package ships is one git-vendored's audit reads, with
this repository's own config of that package."""

import json
import subprocess
import sys

import pytest

from tests.conftest import CI

REPO_ROOT = CI.parent


@pytest.mark.parametrize("package", ["git-cicd", "git-docs", "git-semver"])
def test_audit_reads_the_schema_with_our_config(tmp_path, package):
    config = json.loads(
        (REPO_ROOT / ".vendored/configs" / f"{package}.json").read_text())
    for rel, text in (
            (f"manifests/{package}.schema",
             (REPO_ROOT / package / "templates/config.schema").read_text()),
            (f"configs/{package}.json", json.dumps(config))):
        path = tmp_path / ".vendored" / rel
        path.parent.mkdir(parents=True)
        path.write_text(text)
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "git-vendored/templates/audit")],
        cwd=tmp_path, capture_output=True, text=True)
    assert (result.returncode, result.stderr) == (0, ""), result.stdout
    assert result.stdout.count("[PASS]") == len(config)
    assert "Summary: all checks passed" in result.stdout
