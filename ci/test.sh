#!/bin/bash
# ci/test.sh - the step of this repository's own `test` job: for each package
# of the repository (PACKAGES below; a package is added by adding its name),
# run its pytest suite with coverage from the package's directory, then its
# bats tests (<package>/tests/bats/, when it has them). Everything runs;
# any failure fails the step.
#
# Uses the virtualenv ci/setup.sh creates for the Python floor, read from the
# package's pyproject.toml. When setup was skipped (a local `git-cicd check`
# without --setup), falls back to a python3 that already has pytest.
#
# Coverage measures the package's lines in the pytest process and in every
# `python3 <script> ...` a test starts (the package's pyproject.toml
# [tool.coverage]): each process writes its own data file into a fresh
# temporary directory, pytest-cov combines them (mapping installed copies onto
# the package's script) and prints one row with the missing lines. The
# directory is removed afterwards, so no data carries over from one run to the
# next and nothing lands in the checkout. The step fails below 99% (the
# package's pyproject.toml fail_under), after the report.
# In CI (CI set) a missing pytest-cov fails the step, so the gate is never
# skipped; locally the suite still runs and says coverage was not checked.
#
# The suite never reads a real token: git-cicd/tests/conftest.py (an autouse
# fixture) and git-cicd/tests/bats/helper.bash remove CICD_WRITE_TOKEN,
# CICD_READ_TOKEN, VENDOR_PAT, GH_TOKEN and GITHUB_TOKEN before every test.
# This script sets each of them to a sentinel value first, and a test in each
# suite fails while one is set, so removing the guard fails the step.
set -euo pipefail

# The packages whose tests run, each a directory of the repository holding
# pyproject.toml and tests/.
PACKAGES=(git-cicd)

for TOKEN in CICD_WRITE_TOKEN CICD_READ_TOKEN VENDOR_PAT GH_TOKEN GITHUB_TOKEN; do
    export "$TOKEN=git-cicd-test-sentinel"
done

CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/git-cicd"
TOP="$(pwd)"
DATA_DIRS=()
trap 'rm -rf "${DATA_DIRS[@]}"' EXIT

# bats: on PATH, else the copy ci/setup.sh installs into the cache.
BATS="$(command -v bats 2>/dev/null || true)"
if [ -z "$BATS" ] && [ -x "$CACHE/bats/bin/bats" ]; then
    BATS="$CACHE/bats/bin/bats"
fi

STATUS=0
for PACKAGE in "${PACKAGES[@]}"; do
    cd "$TOP/$PACKAGE"
    FLOOR="$(sed -n 's/^requires-python *= *">= *\([0-9][0-9.]*\)".*/\1/p' pyproject.toml | head -n1)"
    VENV="$CACHE/venv-$FLOOR"

    if [ -x "$VENV/bin/python" ]; then
        PYTHON="$VENV/bin/python"
    elif python3 -c "import pytest" 2>/dev/null; then
        PYTHON=python3
    else
        echo "ci/test.sh: pytest is not installed; run: ./git-cicd check --setup" >&2
        exit 1
    fi

    "$PYTHON" --version
    COV=()
    if "$PYTHON" -c "import pytest_cov" 2>/dev/null; then
        DATA="$(mktemp -d)"
        DATA_DIRS+=("$DATA")
        export COVERAGE_FILE="$DATA/.coverage"
        COV=(--cov --cov-report=term-missing --cov-config=pyproject.toml)
    elif [ -n "${CI:-}" ]; then
        echo "ci/test.sh: pytest-cov is not installed, so the 99% coverage gate cannot run; run: ./git-cicd check --setup" >&2
        exit 1
    else
        echo "ci/test.sh: pytest-cov is not installed; coverage was not measured or checked (run: ./git-cicd check --setup)"
    fi
    "$PYTHON" -m pytest tests/ -v "${COV[@]}" || STATUS=$?

    cd "$TOP"
    if [ ! -d "$PACKAGE/tests/bats" ]; then
        continue
    fi
    if [ -n "$BATS" ]; then
        "$BATS" "$PACKAGE/tests/bats/" || STATUS=$?
    elif [ -n "${CI:-}" ]; then
        echo "ci/test.sh: bats is not installed, so the shell tests cannot run; run: ./git-cicd check --setup" >&2
        STATUS=1
    else
        echo "ci/test.sh: bats is not installed; the shell tests (tests/bats/) did not run (install it with: ./git-cicd check --setup)"
    fi
done
exit "$STATUS"
