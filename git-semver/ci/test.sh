#!/bin/bash
# ci/test.sh - git-semver's suite, which the job `test-git-semver` runs
# (`ci/test.sh git-semver` from the repository's root): pytest under coverage,
# the coverage gate, and the bats tests of the shell scripts.
#
# Coverage measures the two shipped Python scripts, git-semver and release
# (pyproject.toml, [tool.coverage.*]), including runs a test starts as a
# subprocess (and every pytest-xdist worker: pytest runs in parallel when
# pytest-xdist is installed, serially with one line saying so when it is not);
# this script combines the per-process data, prints the per-file
# report with missing lines, and fails when the total or either file is below
# 99%. Then it runs the bats tests under tests/bats/.
#
# Uses the virtualenv (and the bats linked into it) that ci/setup.sh creates
# for the Python floor. When setup was skipped (a local `git-cicd check`
# without --setup), falls back to a python3 that already has pytest, pyyaml and
# coverage 7.10+, and a bats on PATH. Every part runs even when an earlier one
# fails; the exit status is non-zero when any failed.
set -euo pipefail

# bats_jobs: the arguments that run the bats files in parallel, one per core
# (bats --jobs, which needs GNU parallel on PATH; setup does not install it,
# it is a system package), each file's tests one after another
# (--no-parallelize-within-files: splitting these short files measured
# slower, 12-14s against 3s, gcd-d294.2). Without GNU parallel, or with one
# core, none: the files run one after another, with one line saying so,
# never a failure.
bats_jobs() {
    local cores
    cores="$(nproc 2>/dev/null || echo 1)"
    if ! { parallel --version 2>/dev/null || true; } | grep -q "^GNU parallel"; then
        echo "ci/test.sh: GNU parallel is not installed; bats runs its files one after another" >&2
    elif [ "$cores" -lt 2 ]; then
        echo "ci/test.sh: one core; bats runs its files one after another" >&2
    else
        echo "--jobs $cores --no-parallelize-within-files"
    fi
}

FLOOR="$(sed -n 's/^requires-python *= *">= *\([0-9][0-9.]*\)".*/\1/p' pyproject.toml | head -n1)"
VENV="${XDG_CACHE_HOME:-$HOME/.cache}/git-semver-ci/venv-$FLOOR"
MIN_COVERAGE=99
COVERED=(git-semver release)
SETUP_HINT="run: git-cicd/git-cicd check --setup (from the repository's root)"

if [ -n "$FLOOR" ] && [ -x "$VENV/bin/python" ]; then
    PYTHON="$VENV/bin/python"
elif python3 -c "import pytest, yaml, coverage, sys; sys.exit(coverage.version_info < (7, 10))" 2>/dev/null; then
    PYTHON=python3
else
    echo "ci/test.sh: pytest, pyyaml or coverage 7.10+ is not installed; $SETUP_HINT" >&2
    exit 1
fi

if [ -n "$FLOOR" ] && [ -x "$VENV/bin/bats" ]; then
    BATS="$VENV/bin/bats"
elif BATS="$(command -v bats 2>/dev/null)"; then
    :
else
    echo "ci/test.sh: bats is not installed; $SETUP_HINT" >&2
    exit 1
fi

"$PYTHON" --version
status=0

"$PYTHON" -m coverage erase
# In parallel (pytest-xdist, `-n auto`: one worker per core) when it is
# installed: coverage's subprocess patch measures each worker like any other
# Python subprocess, and the combine below joins their data. Otherwise
# serially, with one line saying so: never a failure.
XDIST=()
if "$PYTHON" -c "import xdist" 2>/dev/null; then
    XDIST=(-n auto)
else
    echo "ci/test.sh: pytest-xdist is not installed; pytest runs serially ($SETUP_HINT)"
fi
"$PYTHON" -m coverage run -m pytest tests/ -v "${XDIST[@]}" || status=1
"$PYTHON" -m coverage combine --quiet || status=1
"$PYTHON" -m coverage report --fail-under="$MIN_COVERAGE" || {
    echo "ci/test.sh: total line coverage is below $MIN_COVERAGE%" >&2
    status=1
}
for file in "${COVERED[@]}"; do
    total=""
    if ! total="$("$PYTHON" -m coverage report --include="$file" --format=total \
            --fail-under="$MIN_COVERAGE")"; then
        # The figure is the first line; coverage adds its own failure line.
        figure="${total%%$'\n'*}"
        echo "ci/test.sh: $file is at ${figure:-no}% line coverage, below $MIN_COVERAGE%" >&2
        status=1
    fi
done

# shellcheck disable=SC2046 # bats_jobs is words or nothing
"$BATS" $(bats_jobs) tests/bats || status=1
exit "$status"
