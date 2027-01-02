"""No test of any suite reads the run it is part of, nor a token.

Every suite's conftest.py loads this plugin. It removes from the environment
what a runner or a host sets for a run, and the tokens: once when it is loaded,
for what a conftest.py or a test's module keeps of the environment, and before
each test. A test that needs such a variable sets it itself.

What the platform sets is found in the adapters, shared/runners/ and
shared/hosts/: the first word of each variable they read, and so every other
that begins with it. OURS is what no adapter reads. The bats tests have
ci/clean-environment.sh; ci/tests/test_clean_environment.py compares the two.

A conftest.py imports this module itself, before the package's program, and
names it in pytest_plugins (PYTEST_DONT_REWRITE: so pytest does not warn that
it is imported already).
"""

import os
import re
from pathlib import Path

import pytest

SHARED = Path(__file__).resolve().parents[2] / "shared"
# The variables of the packages, whose tokens are among them, and the words a
# runner puts before what no adapter reads.
OURS = ("CICD_", "VENDOR_", "VENDORED_", "CHECK_UPGRADE_",
        "DOCS_BUCKET_", "RUNNER_", "ACTIONS_", "INPUT_")
_READ = re.compile(r"""environ(?:\.get\(|\[)\s*["']([A-Z]+_)""")


def adapters_read():
    """The first words of the variables that the shared adapters read."""
    return {word for kind in ("hosts", "runners")
            for file in (SHARED / kind).glob("*.py")
            for word in _READ.findall(file.read_text())}


PREFIXES = tuple(sorted({*OURS, *adapters_read()}))


def of_a_run():
    """The names in the environment that no test may find there."""
    return [name for name in os.environ
            if name == "CI" or name.startswith(PREFIXES)]


for _name in of_a_run():
    del os.environ[_name]


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """The test starts without them, whatever an earlier one left."""
    for name in of_a_run():
        monkeypatch.delenv(name)
