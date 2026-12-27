#!/usr/bin/env bats
# ci/test.sh: pytest (with coverage) and the bats tests, either failing fails.

load helper

setup() {
    common_setup
    VENV="$XDG_CACHE_HOME/git-cicd/venv-3.11"
    stub bats
    # No GNU parallel unless a test makes one, whatever the host has.
    gnu_parallel no
    cores 4
}

# gnu_parallel yes|no: a `parallel` on PATH that is GNU parallel, or one that
# is not (it answers --version with nothing), standing in for the host's.
gnu_parallel() {
    if [ "$1" = yes ]; then
        printf '#!/bin/bash\necho "GNU parallel 20231122"\n' > "$STUBS/parallel"
    else
        printf '#!/bin/bash\nexit 127\n' > "$STUBS/parallel"
    fi
    chmod +x "$STUBS/parallel"
}

# cores <n>: nproc says n.
cores() {
    printf '#!/bin/bash\necho %s\n' "$1" > "$STUBS/nproc"
    chmod +x "$STUBS/nproc"
}

# bats_args: the arguments bats was called with, one line.
bats_args() {
    sed -n '/^call bats$/,/^call /{/^arg /{s/^arg //;p}}' "$LOG" | paste -sd' '
}

pytest_call() {
    grep "^call python -m pytest" "$LOG"
}

@test "the setup virtualenv's python runs pytest with coverage, then bats" {
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 0 ]
    [ "$(pytest_call)" = "call python -m pytest tests/ -v -n auto --cov --cov-report=term-missing --cov-config=pyproject.toml" ]
    grep -qx "call bats" "$LOG"
    grep -qx "arg git-cicd/tests/bats/" "$LOG"
}

@test "coverage data goes to a fresh directory that is removed afterwards" {
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 0 ]
    data="$(sed -n 's/^coverage-file //p' "$LOG")"
    [ -n "$data" ]
    [ "$(basename "$data")" = ".coverage" ]
    [ ! -e "$(dirname "$data")" ]
    [ -z "$(ls -A | grep '^\.coverage')" ]
}

@test "without the virtualenv, a python3 with pytest runs the suite" {
    fake_python "$STUBS/python3"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 0 ]
    [ -n "$(pytest_call)" ]
}

@test "without pytest, the step fails and names setup" {
    export FAKE_MISSING="pytest pytest_cov"
    fake_python "$STUBS/python3"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 1 ]
    [ "$output" = "ci/test.sh: pytest is not installed; run: git-cicd/git-cicd check --setup" ]
}

@test "locally without pytest-cov, the suite runs and says coverage was not checked" {
    export FAKE_MISSING=pytest_cov
    fake_python "$STUBS/python3"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/test.sh: pytest-cov is not installed; coverage was not measured or checked (run: git-cicd/git-cicd check --setup)"* ]]
    [ "$(pytest_call)" = "call python -m pytest tests/ -v -n auto" ]
}

@test "in CI without pytest-cov, the step fails before the suite" {
    export FAKE_MISSING=pytest_cov CI=true
    fake_python "$STUBS/python3"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 1 ]
    [[ "$output" == *"the coverage gate cannot run; run: git-cicd/git-cicd check --setup"* ]]
    [ -z "$(pytest_call)" ]
}

@test "a failing pytest fails the step, and bats still runs" {
    export FAKE_PYTEST_EXIT=1
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 1 ]
    grep -qx "call bats" "$LOG"
}

@test "with pytest-xdist, pytest runs in parallel, one worker per core" {
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 0 ]
    grep -qx 'call python -c import xdist' "$LOG"
    [[ "$(pytest_call)" == *" -n auto "* ]]
    [[ "$output" != *"pytest-xdist"* ]]
}

@test "in parallel, a pytest failing the coverage gate still fails the step" {
    # pytest-cov exits non-zero below fail_under, in parallel as serially
    export FAKE_PYTEST_EXIT=2
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 2 ]
    [ "$(pytest_call)" = "call python -m pytest tests/ -v -n auto --cov --cov-report=term-missing --cov-config=pyproject.toml" ]
}

@test "without pytest-xdist, pytest runs serially with one line saying so, also in CI" {
    export FAKE_MISSING=xdist CI=true
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 0 ]
    [ "$(pytest_call)" = "call python -m pytest tests/ -v --cov --cov-report=term-missing --cov-config=pyproject.toml" ]
    [ "$(grep -c "pytest-xdist" <<< "$output")" -eq 1 ]
    [[ "$output" == *"ci/test.sh: pytest-xdist is not installed; pytest runs serially (run: git-cicd/git-cicd check --setup)"* ]]
}

@test "with GNU parallel and more than one core, bats runs its tests in parallel, one per core" {
    gnu_parallel yes
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 0 ]
    [ "$(bats_args)" = "--jobs 4 git-cicd/tests/bats/" ]
    [[ "$output" != *"one after another"* ]]
}

@test "without GNU parallel, bats runs its tests one after another with one line saying so, also in CI" {
    export CI=true
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 0 ]
    [ "$(bats_args)" = "git-cicd/tests/bats/" ]
    [ "$(grep -c "one after another" <<< "$output")" -eq 1 ]
    [[ "$output" == *"ci/test.sh: GNU parallel is not installed; bats runs its tests one after another"* ]]
}

@test "with one core, bats runs its tests one after another with one line saying so" {
    gnu_parallel yes
    cores 1
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 0 ]
    [ "$(bats_args)" = "git-cicd/tests/bats/" ]
    [[ "$output" == *"ci/test.sh: one core; bats runs its tests one after another"* ]]
}

@test "in parallel, a failing bats test still fails the step" {
    gnu_parallel yes
    stub bats 1
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 1 ]
    [ "$(bats_args)" = "--jobs 4 git-cicd/tests/bats/" ]
}

@test "a failing bats test fails the step" {
    stub bats 1
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 1 ]
    [ -n "$(pytest_call)" ]
}

@test "bats from the setup cache is used when not on PATH" {
    fake_python "$VENV/bin/python"
    rm "$STUBS/bats"
    mkdir -p "$XDG_CACHE_HOME/git-cicd/bats/bin"
    cat > "$XDG_CACHE_HOME/git-cicd/bats/bin/bats" <<'SH'
#!/bin/bash
echo "call cached-bats $*" >> "$LOG"
SH
    chmod +x "$XDG_CACHE_HOME/git-cicd/bats/bin/bats"
    only_tools bash sed grep head mktemp rm mkdir cp dirname
    PATH="$ONLY_PATH" run bash ci/test.sh git-cicd
    [ "$status" -eq 0 ]
    grep -qx "call cached-bats git-cicd/tests/bats/" "$LOG"
}

@test "locally without bats, the step says how to install it" {
    fake_python "$VENV/bin/python"
    rm "$STUBS/bats"
    only_tools bash sed grep head mktemp rm mkdir cp dirname
    PATH="$ONLY_PATH" run bash ci/test.sh git-cicd
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/test.sh: bats is not installed; the shell tests (git-cicd/tests/bats/) did not run (run: git-cicd/git-cicd check --setup)"* ]]
}

@test "in CI without bats, the step fails" {
    export CI=true
    fake_python "$VENV/bin/python"
    rm "$STUBS/bats"
    only_tools bash sed grep head mktemp rm mkdir cp dirname
    PATH="$ONLY_PATH" run bash ci/test.sh git-cicd
    [ "$status" -eq 1 ]
    [[ "$output" == *"ci/test.sh: bats is not installed, so the shell tests cannot run; run: git-cicd/git-cicd check --setup"* ]]
    [ -n "$(pytest_call)" ]
}

@test "pytest and bats run with a sentinel for every token name" {
    fake_python "$VENV/bin/python"
    cat > "$STUBS/bats" <<'SH'
#!/bin/bash
for name in CICD_WRITE_TOKEN CICD_READ_TOKEN GH_TOKEN GITHUB_TOKEN; do
    echo "token $name=${!name-unset}" >> "$LOG"
done
SH
    chmod +x "$STUBS/bats"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 0 ]
    for name in CICD_WRITE_TOKEN CICD_READ_TOKEN GH_TOKEN GITHUB_TOKEN; do
        grep -qx "token $name=git-cicd-test-sentinel" "$LOG"
    done
}

@test "a missing suite's directory fails the step" {
    rm -rf git-vendored
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -ne 0 ]
    [[ "$output" == *"git-vendored"* ]]
}

# ── The gate for each file: per_file under [tool.ci-test] ───────────────────

# per_file <file=percent>...: git-semver asks for the gate, with 95 as its
# floor, and coverage measured these.
per_file() {
    fake_python "$VENV/bin/python"
    printf '[tool.coverage.report]\nfail_under = 95\n[tool.ci-test]\nper_file = true\n' >> git-semver/pyproject.toml
    local file files=""
    for file in "$@"; do
        files+="${files:+, }\"${file%=*}\": {\"summary\": {\"percent_covered\": ${file#*=}}}"
    done
    export FAKE_COVERAGE_JSON="{\"files\": {$files}}"
}

@test "a file below fail_under fails the step, named with its figure" {
    per_file a=94.99 b=95.0
    run bash ci/test.sh git-semver
    [ "$status" -eq 1 ]
    [[ "$output" == *"ci/test.sh: a is at 94.99% line coverage, below 95%"* ]]
    [[ "$output" != *"b is at"* ]]
}

@test "every file at fail_under passes" {
    per_file a=95.0 b=100
    run bash ci/test.sh git-semver
    [ "$status" -eq 0 ]
    grep -q "^call python -m coverage json --quiet --fail-under=0 -o " "$LOG"
}

@test "a suite that does not ask for the gate is not held to it" {
    per_file a=94
    run bash ci/test.sh git-cicd
    [ "$status" -eq 0 ]
    [ -z "$(grep "coverage json" "$LOG")" ]
}

@test "without pytest-cov the gate for each file does not run" {
    export FAKE_MISSING=pytest_cov
    per_file a=94
    run bash ci/test.sh git-semver
    [ "$status" -eq 0 ]
    [ -z "$(grep "coverage json" "$LOG")" ]
}

# ── One suite: ci/test.sh <suite> ───────────────────────────────────────────

# suites_run: what ran, in order: pytest by the directory it ran in, and bats
# by the tests it was given.
suites_run() {
    sed -n -e 's/^pytest-in //p' -e 's/^arg \(.*\/tests\/bats\/\)$/\1/p' "$LOG" | paste -sd' '
}

@test "without an argument every suite runs, in order, each pytest with coverage of its own" {
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    [ "$(suites_run)" = "git-cicd git-cicd/tests/bats/ git-vendored git-vendored/tests/bats/ git-semver git-docs ci shared" ]
    [ "$(pytest_call | sort -u)" = "call python -m pytest tests/ -v -n auto --cov --cov-report=term-missing --cov-config=pyproject.toml" ]
    [ "$(sed -n 's/^coverage-file //p' "$LOG" | sort -u | wc -l)" -eq 6 ]
}

@test "one suite runs alone: ci with shared/, bats where there are bats tests" {
    fake_python "$VENV/bin/python"
    local suite expected
    for suite in git-cicd git-vendored git-semver git-docs ci; do
        case "$suite" in
            git-cicd|git-vendored) expected="$suite $suite/tests/bats/" ;;
            ci) expected="ci shared" ;;
            *) expected="$suite" ;;
        esac
        : > "$LOG"
        run bash ci/test.sh "$suite"
        [ "$status" -eq 0 ]
        [ "$(suites_run)" = "$expected" ]
    done
}

@test "a suite runs with the virtualenv of its package's floor" {
    floor_of 3.98 git-docs
    fake_python "$XDG_CACHE_HOME/git-cicd/venv-3.98/bin/python"
    fake_python "$STUBS/python3"
    export FAKE_MISSING=pytest
    run bash ci/test.sh git-docs
    [ "$status" -eq 0 ]
    [ "$(suites_run)" = "git-docs" ]
    run bash ci/test.sh git-cicd
    [ "$status" -eq 1 ]
}

@test "a failing pytest fails each suite, and the suites after it still run" {
    export FAKE_PYTEST_EXIT=4
    fake_python "$VENV/bin/python"
    local suite
    for suite in git-cicd git-vendored git-semver git-docs ci; do
        run bash ci/test.sh "$suite"
        [ "$status" -eq 4 ]
    done
    : > "$LOG"
    run bash ci/test.sh
    [ "$status" -eq 4 ]
    [[ "$(suites_run)" == *" ci shared" ]]
}

@test "several names run those suites, in the usual order" {
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-semver git-cicd
    [ "$status" -eq 0 ]
    [ "$(suites_run)" = "git-cicd git-cicd/tests/bats/ git-semver" ]
}

@test "an unknown suite runs nothing and exits 2" {
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd nope
    [ "$status" -eq 2 ]
    [ "$output" = "ci/test.sh: no suite named 'nope' (the suites: git-cicd git-vendored git-semver git-docs ci)" ]
    [ -z "$(logged)" ]
}
