"""No test of any suite sees the run it is part of, nor a token
(ci/pytest-plugins/clean_environment.py, ci/clean-environment.sh)."""

import os
import subprocess
import sys

import clean_environment
import pytest

from tests.conftest import CI

ROOT = CI.parent
SUITES = ("git-cicd", "git-vendored", "git-semver", "git-docs", "ci", "shared")
# What a run could hold, each a made-up value; the first are the tokens.
RUN = dict.fromkeys((
    "CICD_WRITE_TOKEN", "CICD_READ_TOKEN", "GH_TOKEN", "GITHUB_TOKEN",
    "VENDOR_PAT", "GITHUB_ACTIONS", "GITHUB_HEAD_REF", "GITHUB_BASE_REF",
    "GITHUB_REF", "GITHUB_OUTPUT", "GITHUB_A_NEW_ONE", "GH_HOST", "CI",
    "CICD_SOURCE_BRANCH", "CICD_TARGET_BRANCH", "RUNNER_TOOL_CACHE",
    "ACTIONS_ID_TOKEN_REQUEST_TOKEN", "INPUT_X", "VENDORED_OVERRIDES",
    "VENDOR_REF", "CHECK_UPGRADE_LOCAL"), "made-up")

PROBE = """
import os
AT_IMPORT = dict(os.environ)

def test_one_leaves_something_behind():
    assert "made-up" not in {**AT_IMPORT, **os.environ}.values()
    os.environ["GITHUB_ACTIONS"] = "made-up"

def test_the_next_does_not_see_it():
    assert "made-up" not in os.environ.values()
"""


@pytest.mark.parametrize("suite", SUITES)
def test_a_suites_tests_see_nothing_of_the_run(suite, tmp_path):
    """A module of the test's own, run with the suite's conftest.py."""
    probe = tmp_path / "test_probe.py"
    probe.write_text(PROBE)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
         "-p", "no:randomly", "-p", "tests.conftest", "--rootdir",
         str(tmp_path), str(probe)], cwd=ROOT / suite,
        # tests/ is a package in some suites only
        env={**os.environ, **RUN, "PYTHONPATH": "tests"},
        capture_output=True, text=True)
    assert "2 passed" in result.stdout, result.stdout + result.stderr


def test_every_suite_is_asked():
    assert sorted(SUITES) == sorted(
        str(path.parent.parent.relative_to(ROOT))
        for path in ROOT.glob("*/tests/conftest.py"))


def test_what_the_adapters_read_is_found():
    assert clean_environment.adapters_read() == {"GITHUB_", "GH_"}


def test_the_bats_tests_lose_the_same():
    names = [prefix + "X" for prefix in clean_environment.PREFIXES] + ["CI"]
    left = subprocess.run(
        ["bash", "-c", "source ./clean-environment.sh && clean_environment "
         "&& env"], cwd=CI, capture_output=True, text=True, check=True,
        env={"PATH": os.environ["PATH"], "KEPT": "made-up",
             **dict.fromkeys([*RUN, *names], "made-up")}).stdout
    assert [line for line in left.splitlines() if "made-up" in line] == [
        "KEPT=made-up"]
    for helper in ("git-cicd/tests/bats/helper.bash",
                   "git-semver/tests/bats/helpers.bash",
                   "git-vendored/tests/bats/ci-helpers.bash"):
        assert "\n    clean_environment" in (ROOT / helper).read_text()
