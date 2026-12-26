#!/bin/bash
# ci/test.sh - git-vendored's suite, which the job
# `test-git-vendored` runs (`ci/test.sh git-vendored` from the root): pytest under
# coverage, print the per-file line coverage of the shipped Python scripts,
# and fail when the total or any one file is below 99% (fail_under in
# pyproject.toml; the per-file check is below, coverage has no setting for it).
# Then runs the bats tests for the shell scripts (tests/bats/); the step fails
# when either suite fails.
#
# Uses the virtualenv ci/setup.sh creates for the Python floor. When setup was
# skipped (a local `git-cicd check` without --setup), falls back to a python3
# that already has pytest, pyyaml, jsonschema and coverage.
#
# Which files are measured is set in [tool.coverage.run] in pyproject.toml.
# COVERAGE_PROCESS_START makes the .pth hook ci/setup.sh installs start
# coverage in every Python subprocess a test runs, so those runs count too,
# and in every pytest-xdist worker: pytest runs in parallel when pytest-xdist
# is installed (ci/setup.sh installs it) and serially, with one line saying
# so, when it is not.
set -euo pipefail

# bats_jobs: the arguments that run the bats tests in parallel, one per core
# (bats --jobs, which needs GNU parallel on PATH; setup does not install it,
# it is a system package), the files at once and the tests of a file too:
# every test of tests/bats/ has its own directories (BATS_TEST_TMPDIR: its
# repository, stubs, HOME and XDG_CACHE_HOME) and only reads the checkout,
# and three parallel runs were green (gcd-d294.2). Without GNU parallel, or
# with one core, none: the tests run one after another, with one line saying
# so, never a failure.
bats_jobs() {
    local cores
    cores="$(nproc 2>/dev/null || echo 1)"
    if ! { parallel --version 2>/dev/null || true; } | grep -q "^GNU parallel"; then
        echo "ci/test.sh: GNU parallel is not installed; bats runs its tests one after another" >&2
    elif [ "$cores" -lt 2 ]; then
        echo "ci/test.sh: one core; bats runs its tests one after another" >&2
    else
        echo "--jobs $cores"
    fi
}

FLOOR="$(sed -n 's/^requires-python *= *">= *\([0-9][0-9.]*\)".*/\1/p' pyproject.toml | head -n1)"
VENV="${XDG_CACHE_HOME:-$HOME/.cache}/git-vendored-ci/venv-$FLOOR"
SETUP_HINT="run: git-cicd/git-cicd check --setup (from the repository's root)"
BATS_VERSION="$(sed -n 's/^BATS_VERSION="\(.*\)"$/\1/p' ci/setup.sh | head -n1)"
BATS_CACHED="${XDG_CACHE_HOME:-$HOME/.cache}/git-vendored-ci/bats-$BATS_VERSION/bin/bats"

if [ -x "$VENV/bin/python" ]; then
    PYTHON="$VENV/bin/python"
elif python3 -c "import pytest, yaml, jsonschema, coverage" 2>/dev/null; then
    PYTHON=python3
else
    echo "ci/test.sh: pytest, pyyaml, jsonschema or coverage is not installed; $SETUP_HINT" >&2
    exit 1
fi

if command -v bats >/dev/null 2>&1; then
    BATS="$(command -v bats)"
elif [ -x "$BATS_CACHED" ]; then
    BATS="$BATS_CACHED"
else
    echo "ci/test.sh: bats is not installed; $SETUP_HINT" >&2
    exit 1
fi

"$PYTHON" --version
if ! "$PYTHON" -c "import coverage" 2>/dev/null; then
    echo "ci/test.sh: coverage is not installed in $PYTHON; $SETUP_HINT" >&2
    exit 1
fi
HOOK=yes
if ! "$PYTHON" -c 'import sys, sysconfig, os; sys.exit(not os.path.exists(os.path.join(sysconfig.get_paths()["purelib"], "git-vendored-coverage.pth")))'; then
    HOOK=no
    echo "ci/test.sh: warning: the coverage subprocess hook is not installed for $PYTHON," >&2
    echo "ci/test.sh: so subprocess runs are not counted and the figures will differ from CI; $SETUP_HINT" >&2
fi

# In parallel (pytest-xdist, `-n auto`: one worker per core) when it is
# installed and the subprocess hook is there to measure the workers (each
# worker is a Python subprocess; its data file joins the combine below).
# Otherwise serially, with one line saying so: never a failure.
XDIST=()
if ! "$PYTHON" -c "import xdist" 2>/dev/null; then
    echo "ci/test.sh: pytest-xdist is not installed; pytest runs serially ($SETUP_HINT)"
elif [ "$HOOK" = no ]; then
    echo "ci/test.sh: the coverage subprocess hook is not installed, so pytest runs serially (xdist workers would not be measured; $SETUP_HINT)"
else
    XDIST=(-n auto)
fi

export COVERAGE_PROCESS_START="$PWD/pyproject.toml"
export GIT_VENDORED_ROOT="$PWD"
"$PYTHON" -m coverage erase
status=0
"$PYTHON" -m coverage run -m pytest tests/ -v "${XDIST[@]}" || status=$?
"$PYTHON" -m coverage combine --quiet
# The full report is always printed; its exit code is non-zero when the total
# is below fail_under.
"$PYTHON" -m coverage report || status=$?

# Per file: each measured script must be at the threshold too, so one file
# below it fails the job even when the total is above.
JSON="$(mktemp)"
trap 'rm -f "$JSON"' EXIT
"$PYTHON" -m coverage json --quiet --fail-under=0 -o "$JSON"
THRESHOLD="$(sed -n 's/^fail_under *= *\([0-9][0-9.]*\).*/\1/p' pyproject.toml | head -n1)"
"$PYTHON" - "$JSON" "${THRESHOLD:-99}" <<'PY' || status=$?
import json, sys
data = json.load(open(sys.argv[1]))
threshold = float(sys.argv[2])
low = []
for name, info in sorted(data["files"].items()):
    pct = info["summary"]["percent_covered"]
    if pct < threshold:
        low.append((name, pct, info["missing_lines"]))
def ranges(lines):
    out, start, prev = [], None, None
    for n in lines + [None]:
        if start is not None and n != prev + 1:
            out.append(str(start) if start == prev else f"{start}-{prev}")
            start = None
        if start is None:
            start = n
        prev = n
    return ", ".join(out)
for name, pct, missing in low:
    print(f"ci/test.sh: {name} is at {pct:.2f}% line coverage, below {threshold:g}%; "
          f"missing lines: {ranges(missing)}", file=sys.stderr)
if low:
    print("ci/test.sh: add tests for those lines in this pull request "
          "(the gate is described in AGENTS.md, git-vendored/tests/)", file=sys.stderr)
sys.exit(1 if low else 0)
PY

"$BATS" --version
# shellcheck disable=SC2046 # bats_jobs is words or nothing
"$BATS" $(bats_jobs) tests/bats/ || status=$?
exit "$status"
