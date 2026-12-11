"""The check's command line: --help, no version of its own, and where it
reads from."""

import os

from tests.conftest import CHECK, CI, check_upgrade, run_check


def test_help_prints_usage_and_the_steps():
    result = run_check("--help")
    assert result.returncode == 0
    assert result.stdout.startswith("usage: check-upgrade")
    assert "check-upgrade.baselines.json" in result.stdout
    assert "$CHECK_UPGRADE_BASELINES" in result.stdout
    assert "VENDORED_OVERRIDES" in result.stdout
    # The local mode: an unpushed commit, read from the caller's checkout.
    assert "[--local]" in result.stdout
    assert "$CHECK_UPGRADE_LOCAL=1" in result.stdout
    assert "an unpushed\ncommit can be proved" in result.stdout


def test_the_check_has_no_version_of_its_own():
    assert not hasattr(check_upgrade, "VERSION")
    result = run_check("--version")
    assert result.returncode == 2
    assert "unrecognized arguments: --version" in result.stderr


def test_the_check_is_executable():
    assert os.access(CHECK, os.X_OK)


def test_nothing_under_ci_reads_the_git_dev_vendor():
    vendor = ".vendored/pkg/" + "git-dev"
    found = [str(path.relative_to(CI)) for path in sorted(CI.rglob("*"))
             if path.is_file() and "__pycache__" not in path.parts
             and vendor in path.read_text(errors="replace")]
    assert found == []
