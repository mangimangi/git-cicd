#!/bin/bash
# ci/test.sh [suite]... - run this repository's test suites, from its root.
#
#   ci/test.sh               every suite, in the order below
#   ci/test.sh git-cicd      one suite: git-cicd, git-vendored, git-semver or
#                            ci (several names run those, in the order below)
#
# Each suite is the step of a job of its own, `test-<suite>` in
# .vendored/configs/git-cicd.json, whose `paths` name what the suite reads: a
# test that starts to read a file outside those paths adds it there. An
# unknown name runs nothing and exits 2.
#
# What each suite reads outside its own directory, and so what its job's
# `paths` name (found by running each under `strace -f -y -e trace=openat,execve`
# and listing the files opened in the checkout, and by reading the tests for
# what a trace does not show: `git show`/`git archive`, exists/access checks):
#
#   all four      .vendored/configs/ and the installed jobs.json files of
#                 git-vendored and git-semver with the scripts they name (the
#                 config is loaded and validated), and ci/setup.sh, ci/test.sh
#   git-cicd      of git-vendored/ and git-semver/: contract.json and what it
#                 names (README.md, docs/, templates/, git-host.requires.json),
#                 VERSION and the programs whose --help the site shows
#                 (test_contracts, test_docs_build, test_include_on,
#                 test_package_versions); ci/*.sh (its bats) and ci/check-upgrade
#                 (is executable); the root's README.md and AGENTS.md
#                 (test_documents); all of .vendored/ (test_own_jobs archives
#                 it, test_install installs with it); .github/workflows/ (the
#                 committed workflows are what generate writes)
#   git-vendored  git-cicd/git-cicd and git-cicd/templates/workflows/
#                 (test_shipped_jobs runs the shipped jobs through them);
#                 .vendored/install (test_owner_tools_automerge);
#                 ci/check-vendored.sh (its bats)
#   git-semver    the same of git-cicd/ (test_shipped_jobs); git-vendored/'s
#                 install.sh, VERSION, git-host.requires.json and templates/
#                 (test_package_install installs through them, test_cicd_jobs);
#                 .vendored/pkg/git-cicd/ and .github/workflows/
#                 (test_cicd_jobs runs the installed verify)
#   ci            all three packages (test_install_together,
#                 test_install_shape; the site)
#
# Every suite's conftest.py also loads ci/pytest-plugins/installed_tools.py:
# the marker `installed_tools` of the tests that read what a release installs
# under .vendored/, and the guard that fails one that is not marked. The job
# `check-upgrade` runs the marked tests with the commit under test installed
# (ci/check-installed-tools.sh).
#
# Two of git-cicd's tests (test_install, test_package_versions) also copy the
# whole working tree into a scratch repository, but decide nothing by the
# content of a file outside those paths, which are therefore left out.
#
# The suites: for each package of the repository (PACKAGES below; a package is
# added by adding its name, its job and its ci/setup-<package>.sh), its pytest
# suite with coverage from the package's directory, then its bats tests
# (<package>/tests/bats/, when it has them); then `ci`, the tests of
# ci/check-upgrade and the documentation site. Every suite asked for runs;
# any failure fails the step.
#
# A package that has its own <package>/ci/test.sh (git-vendored: its gate is
# a coverage run with a subprocess hook, pyyaml, GIT_VENDORED_ROOT and a
# per-file 99% check besides the total; git-semver: coverage with subprocess
# measurement, pyyaml, and a 99% check of git-semver and release in total and
# per file) is handed to it instead: that script
# runs from the package's directory, with the token sentinels below, and runs
# the package's pytest and bats suites at the package's own gate; its exit
# code counts like any other suite's. A package without one (git-cicd) takes
# the generic path described next.
#
# Uses the virtualenv ci/setup.sh creates for the Python floor, read from the
# package's pyproject.toml. When setup was skipped (a local `git-cicd check`
# without --setup), falls back to a python3 that already has pytest.
#
# pytest runs in parallel (pytest-xdist, `-n auto`: one worker per core) when
# pytest-xdist is installed (ci/setup.sh installs it), and serially, with one
# line saying so, when it is not; a missing pytest-xdist never fails the step.
#
# Coverage measures the package's lines in the pytest process (each xdist
# worker) and in every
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
# The suite `ci` runs after the packages: first the tests of this repository's
# own check under ci/,
# ci/check-upgrade: ci/tests/, run the same way from ci/ (ci/pyproject.toml:
# coverage of ci/check-upgrade, measured in the pytest process and in every
# run of the check a test starts, failing below 99%), with the Python of
# git-cicd/pyproject.toml's floor (the virtualenv `ci/setup.sh ci` creates,
# else git-cicd's). Last, the site of the config's docs section is built with the source tool
# (`git-cicd/git-cicd docs build`) and that same Python into a fresh temporary
# directory, removed afterwards: a contract.json or a page that does not build
# fails the step. In CI a missing markdown package (ci/setup.sh installs it)
# fails the step; locally one line says the site was not built.
#
# The suite never reads a real token: git-cicd/tests/conftest.py (an autouse
# fixture) and git-cicd/tests/bats/helper.bash remove CICD_WRITE_TOKEN,
# CICD_READ_TOKEN, GH_TOKEN and GITHUB_TOKEN before every test, as
# ci/tests/conftest.py does for the check's suite.
# This script sets each of them to a sentinel value first, and a test in each
# suite fails while one is set, so removing the guard fails the step.
set -euo pipefail

# The packages whose tests run, each a directory of the repository holding
# pyproject.toml and tests/.
PACKAGES=(git-cicd git-vendored git-semver)

# The suites asked for: every one without an argument.
SUITES=("${PACKAGES[@]}" ci)
ASKED=("$@")
[ "$#" -gt 0 ] || ASKED=("${SUITES[@]}")

# listed NAME LIST...: NAME is one of LIST.
listed() {
    local name="$1" item
    shift
    for item in "$@"; do
        [ "$item" != "$name" ] || return 0
    done
    return 1
}

for NAME in "${ASKED[@]}"; do
    if ! listed "$NAME" "${SUITES[@]}"; then
        echo "ci/test.sh: no suite named '$NAME' (the suites: ${SUITES[*]})" >&2
        exit 2
    fi
done

for TOKEN in CICD_WRITE_TOKEN CICD_READ_TOKEN GH_TOKEN GITHUB_TOKEN; do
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

# suite_python VENV: set PYTHON to the Python of the setup virtualenv
# $CACHE/VENV, or to a python3 that has pytest; with neither, end the step.
suite_python() {
    local VENV="$CACHE/$1"

    if [ -x "$VENV/bin/python" ]; then
        PYTHON="$VENV/bin/python"
    elif python3 -c "import pytest" 2>/dev/null; then
        PYTHON=python3
    else
        echo "ci/test.sh: pytest is not installed; run: ./git-cicd check --setup" >&2
        exit 1
    fi
}

# pytest_suite VENV: run tests/ of the current directory under pytest, in
# parallel when pytest-xdist is installed, with
# coverage by its pyproject.toml when pytest-cov is installed, with the
# virtualenv VENV (or a python3 that has pytest).
pytest_suite() {
    local PYTHON DATA COV XDIST
    suite_python "$1"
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
    # In parallel (pytest-xdist, one worker per core) when it is installed;
    # pytest-cov combines the workers' data. Without it the suite runs
    # serially: one line, never a failure.
    XDIST=()
    if "$PYTHON" -c "import xdist" 2>/dev/null; then
        XDIST=(-n auto)
    else
        echo "ci/test.sh: pytest-xdist is not installed; pytest runs serially (run: git-cicd/git-cicd check --setup)"
    fi
    "$PYTHON" -m pytest tests/ -v "${XDIST[@]}" "${COV[@]}" || STATUS=$?
}

# docs_site VENV: build the site of the config's docs section with the source
# tool into a temporary directory (removed on exit), with the Python the
# suites use; a failing build fails the step.
docs_site() {
    local PYTHON SITE
    suite_python "$1"
    if "$PYTHON" -c "import markdown" 2>/dev/null; then
        SITE="$(mktemp -d)"
        DATA_DIRS+=("$SITE")
        "$PYTHON" git-cicd/git-cicd docs build --out "$SITE" || STATUS=$?
    elif [ -n "${CI:-}" ]; then
        echo "ci/test.sh: markdown is not installed, so the documentation site cannot be built; run: git-cicd/git-cicd check --setup" >&2
        STATUS=1
    else
        echo "ci/test.sh: markdown is not installed; the documentation site was not built (run: git-cicd/git-cicd check --setup)"
    fi
}

# floor PACKAGE: the Python floor of the package's pyproject.toml.
floor() {
    sed -n 's/^requires-python *= *">= *\([0-9][0-9.]*\)".*/\1/p' "$TOP/$1/pyproject.toml" | head -n1
}

for PACKAGE in "${PACKAGES[@]}"; do
    listed "$PACKAGE" "${ASKED[@]}" || continue
    cd "$TOP/$PACKAGE"
    if [ -f ci/test.sh ]; then
        echo "ci/test.sh: $PACKAGE has its own ci/test.sh; running $PACKAGE/ci/test.sh"
        bash ci/test.sh || STATUS=$?
        cd "$TOP"
        continue
    fi
    pytest_suite "venv-$(floor "$PACKAGE")"

    cd "$TOP"
    if [ ! -d "$PACKAGE/tests/bats" ]; then
        continue
    fi
    if [ -n "$BATS" ]; then
        # shellcheck disable=SC2046 # bats_jobs is words or nothing
        "$BATS" $(bats_jobs) "$PACKAGE/tests/bats/" || STATUS=$?
    elif [ -n "${CI:-}" ]; then
        echo "ci/test.sh: bats is not installed, so the shell tests cannot run; run: ./git-cicd check --setup" >&2
        STATUS=1
    else
        echo "ci/test.sh: bats is not installed; the shell tests (tests/bats/) did not run (install it with: ./git-cicd check --setup)"
    fi
done

if listed ci "${ASKED[@]}"; then
    # The virtualenv `ci/setup.sh ci` makes, else git-cicd's, which holds
    # everything this suite uses (ci/setup.sh without a suite makes that one).
    VENV_CI="ci-venv-$(floor git-cicd)"
    [ -x "$CACHE/$VENV_CI/bin/python" ] || VENV_CI="venv-$(floor git-cicd)"

    # This repository's own check, ci/check-upgrade: ci/tests/ from ci/ (when
    # there is such a suite).
    if [ -d "$TOP/ci/tests" ]; then
        echo "ci/test.sh: the tests of ci/check-upgrade (ci/tests/)"
        cd "$TOP/ci"
        pytest_suite "$VENV_CI"
        cd "$TOP"
    fi

    echo "ci/test.sh: the documentation site (git-cicd/git-cicd docs build)"
    docs_site "$VENV_CI"
fi
exit "$STATUS"
