#!/usr/bin/env bats
# ci/test.sh: pytest under coverage, the per-file 99% check, then bats.

load ci-helpers

setup() {
    ci_setup
    VENV="$XDG_CACHE_HOME/git-vendored-ci/venv-3.11"
    export STUB_SITE="$BATS_TEST_TMPDIR/site"
    export STUB_COVERAGE_JSON="$BATS_TEST_TMPDIR/coverage.json"
    coverage_json "$STUB_COVERAGE_JSON" "templates/check=100:" "check-vendor-contract=99.5:12"
    fake_python "$VENV/bin/python"
    stub "$BIN/bats" 0 "Bats 0.0-stub"
}

run_test_sh() { run env PATH="$BIN" "$@" bash "$ROOT/ci/test.sh"; }

@test "with the setup venv: runs coverage, pytest, report, the per-file check and bats" {
    run_test_sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"Python 3.11.99"* ]]
    [[ "$output" == *"PYTEST-OUTPUT"* ]]
    [[ "$output" == *"REPORT-OUTPUT"* ]]
    [[ "$output" != *"below"* ]]
    run grep -o "^python -m coverage [a-z]*\|^bats .*" "$STUB_LOG"
    [ "${lines[0]}" = "python -m coverage erase" ]
    [ "${lines[1]}" = "python -m coverage run" ]
    [ "${lines[2]}" = "python -m coverage combine" ]
    [ "${lines[3]}" = "python -m coverage report" ]
    [ "${lines[4]}" = "python -m coverage json" ]
    [ "${lines[5]}" = "bats --version" ]
    [ "${lines[6]}" = "bats tests/bats/" ]
    logged "python -m coverage run -m pytest tests/ -v -n auto"
}

@test "exports COVERAGE_PROCESS_START and GIT_VENDORED_ROOT for subprocess runs" {
    run_test_sh
    [ "$status" -eq 0 ]
    logged "env COVERAGE_PROCESS_START=$WORK/pyproject.toml GIT_VENDORED_ROOT=$WORK"
}

@test "without the venv: falls back to a python3 that has pytest, pyyaml, jsonschema and coverage" {
    rm -rf "$VENV"
    fake_python "$BIN/python3"
    run_test_sh
    [ "$status" -eq 0 ]
    logged "python3 -m coverage run -m pytest tests/ -v -n auto"
}

@test "without the venv or the modules: error pointing to --setup, exit 1" {
    rm -rf "$VENV"
    fake_python "$BIN/python3"
    run_test_sh STUB_IMPORT_STATUS=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"ci/test.sh: pytest, pyyaml, jsonschema or coverage is not installed; run: git-cicd/git-cicd check --setup (from the repository's root)"* ]]
    ! logged "coverage run"
}

@test "a venv without coverage: error, exit 1" {
    run_test_sh STUB_COVERAGE_STATUS=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"ci/test.sh: coverage is not installed in $VENV/bin/python; run: git-cicd/git-cicd check --setup (from the repository's root)"* ]]
    ! logged "coverage run"
}

@test "no subprocess hook: warns that subprocess runs are not counted, then runs" {
    run_test_sh STUB_HOOK_STATUS=1
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/test.sh: warning: the coverage subprocess hook is not installed for $VENV/bin/python,"* ]]
    [[ "$output" == *"so subprocess runs are not counted and the figures will differ from CI"* ]]
    logged "coverage run"
}

@test "with pytest-xdist and the subprocess hook, pytest runs in parallel under coverage" {
    run_test_sh
    [ "$status" -eq 0 ]
    logged "python -c import xdist"
    grep -qx "python -m coverage run -m pytest tests/ -v -n auto" "$STUB_LOG"
    [[ "$output" != *"pytest-xdist"* ]]
    [[ "$output" != *"serially"* ]]
}

@test "without pytest-xdist, pytest runs serially with one line saying so, also in CI" {
    run_test_sh CI=true STUB_XDIST_STATUS=1
    [ "$status" -eq 0 ]
    grep -qx "python -m coverage run -m pytest tests/ -v" "$STUB_LOG"
    [ "$(grep -c "serially" <<< "$output")" -eq 1 ]
    [[ "$output" == *"ci/test.sh: pytest-xdist is not installed; pytest runs serially (run: git-cicd/git-cicd check --setup (from the repository's root))"* ]]
}

@test "no subprocess hook: pytest runs serially, since its workers would not be measured" {
    run_test_sh STUB_HOOK_STATUS=1
    [ "$status" -eq 0 ]
    grep -qx "python -m coverage run -m pytest tests/ -v" "$STUB_LOG"
    [ "$(grep -c "serially" <<< "$output")" -eq 1 ]
    [[ "$output" == *"ci/test.sh: the coverage subprocess hook is not installed, so pytest runs serially (xdist workers would not be measured;"* ]]
}

@test "in parallel, the total below fail_under still fails the step" {
    run_test_sh STUB_REPORT_STATUS=2
    [ "$status" -eq 2 ]
    grep -qx "python -m coverage run -m pytest tests/ -v -n auto" "$STUB_LOG"
}

@test "in parallel, one file below the threshold still fails the step" {
    coverage_json "$STUB_COVERAGE_JSON" "templates/check=98.5:7" "check-vendor-contract=100:"
    run_test_sh
    [ "$status" -eq 1 ]
    grep -qx "python -m coverage run -m pytest tests/ -v -n auto" "$STUB_LOG"
    [[ "$output" == *"ci/test.sh: templates/check is at 98.50% line coverage, below 99%; missing lines: 7"* ]]
}

@test "failing tests fail the step, after the report and bats still run" {
    run_test_sh STUB_PYTEST_STATUS=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"REPORT-OUTPUT"* ]]
    logged "bats tests/bats/"
}

@test "total below fail_under (report exits non-zero) fails the step" {
    run_test_sh STUB_REPORT_STATUS=2
    [ "$status" -eq 2 ]
    logged "bats tests/bats/"
}

@test "one file below the threshold fails, naming it, its figure and missing line ranges" {
    coverage_json "$STUB_COVERAGE_JSON" "templates/check=98.69:3,4,5,9,165" "check-vendor-contract=100:"
    run_test_sh
    [ "$status" -eq 1 ]
    [[ "$output" == *"ci/test.sh: templates/check is at 98.69% line coverage, below 99%; missing lines: 3-5, 9, 165"* ]]
    [[ "$output" != *"check-vendor-contract is at"* ]]
    [[ "$output" == *"ci/test.sh: add tests for those lines in this pull request (the gate is described in AGENTS.md, git-vendored/tests/)"* ]]
    [[ "$output" == *"REPORT-OUTPUT"* ]]
}

@test "the per-file threshold is fail_under from pyproject.toml" {
    write_pyproject ">=3.11" 95
    coverage_json "$STUB_COVERAGE_JSON" "templates/check=96:1" "check-vendor-contract=94:2"
    run_test_sh
    [ "$status" -eq 1 ]
    [[ "$output" == *"check-vendor-contract is at 94.00% line coverage, below 95%"* ]]
    [[ "$output" != *"templates/check is at"* ]]
}

@test "without fail_under the per-file threshold is 99" {
    write_pyproject ">=3.11"
    coverage_json "$STUB_COVERAGE_JSON" "check-vendor-contract=98.9:2"
    run_test_sh
    [ "$status" -eq 1 ]
    [[ "$output" == *"below 99%"* ]]
}

@test "the venv is found from requires-python" {
    write_pyproject ">=3.13" 99
    rm -rf "$VENV"
    fake_python "$XDG_CACHE_HOME/git-vendored-ci/venv-3.13/bin/python"
    run_test_sh
    [ "$status" -eq 0 ]
    logged "python -m coverage run"
}

# gnu_parallel: a `parallel` on the step's PATH that is GNU parallel, and an
# nproc saying <cores> (PATH is $BIN alone: without them there is neither).
gnu_parallel() {
    printf '#!/bin/bash\necho "GNU parallel 20231122"\n' > "$BIN/parallel"
    printf '#!/bin/bash\necho %s\n' "${1:-4}" > "$BIN/nproc"
    chmod +x "$BIN/parallel" "$BIN/nproc"
}

@test "with GNU parallel and more than one core, bats runs its tests in parallel, one per core" {
    gnu_parallel 4
    run_test_sh
    [ "$status" -eq 0 ]
    grep -qx "bats --jobs 4 tests/bats/" "$STUB_LOG"
    [[ "$output" != *"one after another"* ]]
}

@test "without GNU parallel, bats runs its tests one after another with one line saying so, also in CI" {
    printf '#!/bin/bash\nexit 127\n' > "$BIN/parallel"
    chmod +x "$BIN/parallel"
    run_test_sh CI=true
    [ "$status" -eq 0 ]
    grep -qx "bats tests/bats/" "$STUB_LOG"
    [ "$(grep -c "one after another" <<< "$output")" -eq 1 ]
    [[ "$output" == *"ci/test.sh: GNU parallel is not installed; bats runs its tests one after another"* ]]
}

@test "with one core, bats runs its tests one after another with one line saying so" {
    gnu_parallel 1
    run_test_sh
    [ "$status" -eq 0 ]
    grep -qx "bats tests/bats/" "$STUB_LOG"
    [[ "$output" == *"ci/test.sh: one core; bats runs its tests one after another"* ]]
}

@test "in parallel, failing bats tests still fail the step" {
    gnu_parallel 4
    cat > "$BIN/bats" <<'STUB'
#!/bin/bash
echo "bats $*" >> "$STUB_LOG"
[ "$1" = "--version" ] && exit 0
exit 1
STUB
    run_test_sh
    [ "$status" -eq 1 ]
    grep -qx "bats --jobs 4 tests/bats/" "$STUB_LOG"
}

@test "failing bats tests fail the step" {
    cat > "$BIN/bats" <<'STUB'
#!/bin/bash
echo "bats $*" >> "$STUB_LOG"
[ "$1" = "--version" ] && exit 0
exit 1
STUB
    run_test_sh
    [ "$status" -eq 1 ]
    logged "bats tests/bats/"
}

@test "bats from the setup cache when none is on PATH" {
    rm "$BIN/bats"
    stub "$XDG_CACHE_HOME/git-vendored-ci/bats-1.11.1/bin/bats"
    run_test_sh
    [ "$status" -eq 0 ]
    logged "bats tests/bats/"
}

@test "no bats at all: error pointing to --setup, exit 1" {
    rm "$BIN/bats"
    run_test_sh
    [ "$status" -eq 1 ]
    [[ "$output" == *"ci/test.sh: bats is not installed; run: git-cicd/git-cicd check --setup (from the repository's root)"* ]]
    ! logged "coverage run"
}
