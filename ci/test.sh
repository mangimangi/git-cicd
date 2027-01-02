#!/bin/bash
# ci/test.sh [suite]... - run this repository's test suites, from its root.
#
#   ci/test.sh               every suite, in the order below
#   ci/test.sh git-cicd      one suite: git-cicd, git-vendored, git-semver,
#                            git-docs or ci (several names run those, in the order below)
#
# Every suite runs the same way: the pytest tests in its directory's tests/,
# under coverage as its pyproject.toml says, then its bats tests (tests/bats/)
# if it has any. The suite `ci` has two directories, ci/ and shared/. All that
# is asked for runs; any failure fails the step. An unknown name runs nothing
# and exits 2.
#
# The gate is `fail_under` of the pyproject.toml, for the total, and for each
# measured file too where `per_file = true` stands under [tool.ci-test].
#
# ci/setup.sh installs what this uses. Without it a python3 that has pytest
# runs the suites, and a line says what was not measured or not run; in CI (CI
# set) a missing pytest-cov or bats fails the step instead.
#
# Each suite is the step of a job of its own, `test-<suite>` in
# .vendored/configs/git-cicd.json, whose `paths` name what the suite reads: a
# test that starts to read a file outside those paths adds it there. Outside
# its own directory each reads (found by running each under
# `strace -f -y -e trace=openat,execve` and by reading the tests for what a
# trace does not show: `git show`/`git archive`, exists/access checks):
#
#   all five      shared/common.py, hosts/ and runners/, which the programs
#                 load, and shared/tests/stand_ins/; LICENSE, which each
#                 package installs;
#                 .vendored/configs/ and the installed jobs.json files of
#                 git-vendored and git-semver with the scripts they name (the
#                 config is loaded and validated); ci/*.sh and ci/pytest-plugins/
#   git-cicd      of the other packages: README.md, CHANGELOG.md, docs/, VERSION,
#                 and what the documents link to (test_documents,
#                 test_package_versions); git-vendored/templates/jobs.json
#                 (test_include_on); ci/check-upgrade
#                 (is executable); the root's README.md and AGENTS.md
#                 (test_documents); all of .vendored/ (test_own_jobs archives
#                 it, test_install installs with it); .github/workflows/ (the
#                 committed workflows are what generate writes)
#   git-vendored  git-cicd/git-cicd with its config.schema, runners/ and facts/
#                 (test_shipped_jobs runs the shipped jobs through them);
#                 .vendored/install (test_owner_tools_automerge);
#                 ci/check-vendored.sh (its bats)
#   git-semver    the same of git-cicd/ (test_shipped_jobs); git-vendored/templates/
#                 (test_package_install installs through its installer);
#                 .vendored/pkg/git-cicd/ and .github/workflows/
#                 (test_cicd_jobs runs the installed verify)
#   git-docs      of the other packages: what .vendored/configs/git-docs.json
#                 names (README.md, docs/, templates/, git-host.requires.json,
#                 VERSION, the programs that write their reference: test_build); git-cicd/git-cicd, its
#                 adapters and git-vendored's installer (test_install); node
#                 (test_records runs the viewer)
#   ci            all four packages (test_install_together,
#                 test_install_and_update, test_shipped_jobs, test_own_site,
#                 test_package_states and shared/tests/) and all of shared/;
#                 node, .pearls/ and .madreperla/, and what is installed under
#                 .vendored/ (test_own_state builds the site of their data)
#
# Two of git-cicd's tests (test_install, test_package_versions) also copy the
# whole working tree into a scratch repository, but decide nothing by the
# content of a file outside those paths, which are therefore left out.
#
# No test reads a real token, nor the run it is part of: every conftest.py loads
# ci/pytest-plugins/clean_environment.py and every bats helper
# ci/clean-environment.sh. This script sets each token to a sentinel value
# first, so a test that would read one does not find a real one.
set -euo pipefail

SUITES=(git-cicd git-vendored git-semver git-docs ci)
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
SETUP_HINT="run: git-cicd/git-cicd check --setup"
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
# every test has its own directories and only reads the checkout. Without GNU
# parallel, or with one core, none, with one line saying so.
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

# suite_python SUITE: set PYTHON to the virtualenv ci/setup.sh makes for the
# suite's Python floor, or to a python3 that has pytest; with neither, end the
# step. `ci` is no package: it has the floor of git-cicd.
suite_python() {
    local package="$1" floor
    [ "$package" != ci ] || package=git-cicd
    floor="$(sed -n 's/^requires-python *= *">= *\([0-9][0-9.]*\)".*/\1/p' "$package/pyproject.toml" | head -n1)"
    PYTHON="$CACHE/venv-$floor/bin/python"
    if [ ! -x "$PYTHON" ]; then
        if ! python3 -c "import pytest" 2>/dev/null; then
            echo "ci/test.sh: pytest is not installed; $SETUP_HINT" >&2
            exit 1
        fi
        PYTHON=python3
    fi
    "$PYTHON" --version
}

# pytest_suite: the pytest tests of the current directory, one worker per core
# with pytest-xdist, and the coverage gate with pytest-cov. Every process a
# test starts is measured too (`patch` in each pyproject.toml) and writes into
# a directory of this run's own; pytest-cov combines what is there.
pytest_suite() {
    local data cov=() xdist=()
    if "$PYTHON" -c "import pytest_cov" 2>/dev/null; then
        data="$(mktemp -d)"
        DATA_DIRS+=("$data")
        export COVERAGE_FILE="$data/.coverage"
        cov=(--cov --cov-report=term-missing --cov-config=pyproject.toml)
    elif [ -n "${CI:-}" ]; then
        echo "ci/test.sh: pytest-cov is not installed, so the coverage gate cannot run; $SETUP_HINT" >&2
        exit 1
    else
        echo "ci/test.sh: pytest-cov is not installed; coverage was not measured or checked ($SETUP_HINT)"
    fi
    if "$PYTHON" -c "import xdist" 2>/dev/null; then
        xdist=(-n auto)
    else
        echo "ci/test.sh: pytest-xdist is not installed; pytest runs serially ($SETUP_HINT)"
    fi
    "$PYTHON" -m pytest tests/ -v "${xdist[@]}" "${cov[@]}" || STATUS=$?
    if [ "${#cov[@]}" -gt 0 ] && grep -q '^per_file *= *true' pyproject.toml; then
        per_file_gate "$data/files.json" || STATUS=$?
    fi
}

# per_file_gate JSON: fail when a measured file is below fail_under, which
# coverage checks for the total only. The report above names the missing lines.
per_file_gate() {
    "$PYTHON" -m coverage json --quiet --fail-under=0 -o "$1" || return
    "$PYTHON" - "$1" <<'PY'
import json, sys, tomllib
with open("pyproject.toml", "rb") as f:
    floor = tomllib.load(f)["tool"]["coverage"]["report"]["fail_under"]
with open(sys.argv[1]) as f:
    files = json.load(f)["files"]
low = {name: info["summary"]["percent_covered"] for name, info in files.items()
       if info["summary"]["percent_covered"] < floor}
for name, percent in low.items():
    print(f"ci/test.sh: {name} is at {percent:.2f}% line coverage, below "
          f"{floor}%", file=sys.stderr)
sys.exit(bool(low))
PY
}

# bats_suite DIRECTORY: its bats tests.
bats_suite() {
    if [ -n "$BATS" ]; then
        # shellcheck disable=SC2046 # bats_jobs is words or nothing
        "$BATS" $(bats_jobs) "$1/tests/bats/" || STATUS=$?
    elif [ -n "${CI:-}" ]; then
        echo "ci/test.sh: bats is not installed, so the shell tests cannot run; $SETUP_HINT" >&2
        STATUS=1
    else
        echo "ci/test.sh: bats is not installed; the shell tests ($1/tests/bats/) did not run ($SETUP_HINT)"
    fi
}

for SUITE in "${SUITES[@]}"; do
    listed "$SUITE" "${ASKED[@]}" || continue
    suite_python "$SUITE"
    DIRECTORIES=("$SUITE")
    [ "$SUITE" != ci ] || DIRECTORIES+=(shared)
    for DIRECTORY in "${DIRECTORIES[@]}"; do
        echo "ci/test.sh: $DIRECTORY/tests/"
        pushd "$DIRECTORY" >/dev/null
        pytest_suite
        popd >/dev/null
        [ ! -d "$DIRECTORY/tests/bats" ] || bats_suite "$DIRECTORY"
    done
done
exit "$STATUS"
