#!/usr/bin/env bats
# ci/test.sh: pytest (with coverage) and the bats tests, either failing fails.

load helper

setup() {
    common_setup
    VENV="$XDG_CACHE_HOME/git-cicd/venv-3.11"
    stub bats
    package_test_sh git-vendored
    package_test_sh git-semver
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

# package_test_sh <package>: the package's own ci/test.sh, which logs where
# it ran and the token values it was given, and exits $FAKE_PACKAGE_TEST_EXIT.
package_test_sh() {
    mkdir -p "$1/ci"
    cat > "$1/ci/test.sh" <<'SH'
#!/bin/bash
echo "call package-test.sh $(basename "$PWD")/ci/test.sh" >> "$LOG"
for name in CICD_WRITE_TOKEN CICD_READ_TOKEN GH_TOKEN GITHUB_TOKEN; do
    echo "package-token $name=${!name-unset}" >> "$LOG"
done
exit "${FAKE_PACKAGE_TEST_EXIT:-0}"
SH
}

pytest_call() {
    grep "^call python -m pytest" "$LOG"
}

@test "the setup virtualenv's python runs pytest with coverage, then bats" {
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    [ "$(pytest_call)" = "call python -m pytest tests/ -v -n auto --cov --cov-report=term-missing --cov-config=pyproject.toml" ]
    grep -qx "call bats" "$LOG"
    grep -qx "arg git-cicd/tests/bats/" "$LOG"
}

@test "coverage data goes to a fresh directory that is removed afterwards" {
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    data="$(sed -n 's/^coverage-file //p' "$LOG")"
    [ -n "$data" ]
    [ "$(basename "$data")" = ".coverage" ]
    [ ! -e "$(dirname "$data")" ]
    [ -z "$(ls -A | grep '^\.coverage')" ]
}

@test "without the virtualenv, a python3 with pytest runs the suite" {
    fake_python "$STUBS/python3"
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    [ -n "$(pytest_call)" ]
}

@test "without pytest, the step fails and names setup" {
    export FAKE_MISSING="pytest pytest_cov"
    fake_python "$STUBS/python3"
    run bash ci/test.sh
    [ "$status" -eq 1 ]
    [ "$output" = "ci/test.sh: pytest is not installed; run: ./git-cicd check --setup" ]
}

@test "locally without pytest-cov, the suite runs and says coverage was not checked" {
    export FAKE_MISSING=pytest_cov
    fake_python "$STUBS/python3"
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/test.sh: pytest-cov is not installed; coverage was not measured or checked (run: ./git-cicd check --setup)"* ]]
    [ "$(pytest_call)" = "call python -m pytest tests/ -v -n auto" ]
}

@test "in CI without pytest-cov, the step fails before the suite" {
    export FAKE_MISSING=pytest_cov CI=true
    fake_python "$STUBS/python3"
    run bash ci/test.sh
    [ "$status" -eq 1 ]
    [[ "$output" == *"the 99% coverage gate cannot run; run: ./git-cicd check --setup"* ]]
    [ -z "$(pytest_call)" ]
}

@test "a failing pytest fails the step, and bats still runs" {
    export FAKE_PYTEST_EXIT=1
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 1 ]
    grep -qx "call bats" "$LOG"
}

@test "with pytest-xdist, pytest runs in parallel, one worker per core" {
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    grep -qx 'call python -c import xdist' "$LOG"
    [[ "$(pytest_call)" == *" -n auto "* ]]
    [[ "$output" != *"pytest-xdist"* ]]
}

@test "in parallel, a pytest failing the coverage gate still fails the step" {
    # pytest-cov exits non-zero below fail_under, in parallel as serially
    export FAKE_PYTEST_EXIT=2
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 2 ]
    [ "$(pytest_call)" = "call python -m pytest tests/ -v -n auto --cov --cov-report=term-missing --cov-config=pyproject.toml" ]
}

@test "without pytest-xdist, pytest runs serially with one line saying so, also in CI" {
    export FAKE_MISSING=xdist CI=true
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    [ "$(pytest_call)" = "call python -m pytest tests/ -v --cov --cov-report=term-missing --cov-config=pyproject.toml" ]
    [ "$(grep -c "pytest-xdist" <<< "$output")" -eq 1 ]
    [[ "$output" == *"ci/test.sh: pytest-xdist is not installed; pytest runs serially (run: git-cicd/git-cicd check --setup)"* ]]
}

@test "with GNU parallel and more than one core, bats runs its tests in parallel, one per core" {
    gnu_parallel yes
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    [ "$(bats_args)" = "--jobs 4 git-cicd/tests/bats/" ]
    [[ "$output" != *"one after another"* ]]
}

@test "without GNU parallel, bats runs its tests one after another with one line saying so, also in CI" {
    export CI=true
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    [ "$(bats_args)" = "git-cicd/tests/bats/" ]
    [ "$(grep -c "one after another" <<< "$output")" -eq 1 ]
    [[ "$output" == *"ci/test.sh: GNU parallel is not installed; bats runs its tests one after another"* ]]
}

@test "with one core, bats runs its tests one after another with one line saying so" {
    gnu_parallel yes
    cores 1
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    [ "$(bats_args)" = "git-cicd/tests/bats/" ]
    [[ "$output" == *"ci/test.sh: one core; bats runs its tests one after another"* ]]
}

@test "in parallel, a failing bats test still fails the step" {
    gnu_parallel yes
    stub bats 1
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 1 ]
    [ "$(bats_args)" = "--jobs 4 git-cicd/tests/bats/" ]
}

@test "a failing bats test fails the step" {
    stub bats 1
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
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
    only_tools bash sed head mktemp rm mkdir cp dirname
    PATH="$ONLY_PATH" run bash ci/test.sh
    [ "$status" -eq 0 ]
    grep -qx "call cached-bats git-cicd/tests/bats/" "$LOG"
}

@test "locally without bats, the step says how to install it" {
    fake_python "$VENV/bin/python"
    rm "$STUBS/bats"
    only_tools bash sed head mktemp rm mkdir cp dirname
    PATH="$ONLY_PATH" run bash ci/test.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/test.sh: bats is not installed; the shell tests (tests/bats/) did not run (install it with: ./git-cicd check --setup)"* ]]
}

@test "in CI without bats, the step fails" {
    export CI=true
    fake_python "$VENV/bin/python"
    rm "$STUBS/bats"
    only_tools bash sed head mktemp rm mkdir cp dirname
    PATH="$ONLY_PATH" run bash ci/test.sh
    [ "$status" -eq 1 ]
    [[ "$output" == *"ci/test.sh: bats is not installed, so the shell tests cannot run; run: ./git-cicd check --setup"* ]]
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
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    for name in CICD_WRITE_TOKEN CICD_READ_TOKEN GH_TOKEN GITHUB_TOKEN; do
        grep -qx "token $name=git-cicd-test-sentinel" "$LOG"
    done
}

@test "a package with its own ci/test.sh is handed to it, from its directory, with the sentinels" {
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/test.sh: git-vendored has its own ci/test.sh; running git-vendored/ci/test.sh"* ]]
    grep -qx "call package-test.sh git-vendored/ci/test.sh" "$LOG"
    [[ "$output" == *"ci/test.sh: git-semver has its own ci/test.sh; running git-semver/ci/test.sh"* ]]
    grep -qx "call package-test.sh git-semver/ci/test.sh" "$LOG"
    for name in CICD_WRITE_TOKEN CICD_READ_TOKEN GH_TOKEN GITHUB_TOKEN; do
        grep -qx "package-token $name=git-cicd-test-sentinel" "$LOG"
    done
    # git-cicd still takes the generic path, and the handed-over package's
    # bats tests are its own script's to run
    [ -n "$(pytest_call)" ]
    [ "$(grep -c "^call python -m pytest" "$LOG")" -eq 1 ]
    grep -qx "arg git-cicd/tests/bats/" "$LOG"
    [ -z "$(grep -x "arg git-vendored/tests/bats/" "$LOG")" ]
    [ -z "$(grep -x "arg git-semver/tests/bats/" "$LOG")" ]
}

@test "a failing package ci/test.sh fails the step, after the other packages ran" {
    export FAKE_PACKAGE_TEST_EXIT=3
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 3 ]
    [ -n "$(pytest_call)" ]
    grep -qx "call bats" "$LOG"
    grep -qx "call package-test.sh git-vendored/ci/test.sh" "$LOG"
}

@test "a listed package that is missing fails the step" {
    rm -rf git-vendored
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -ne 0 ]
    [[ "$output" == *"git-vendored"* ]]
}

@test "the suite of ci/check-upgrade runs from ci/ after the packages, with coverage" {
    mkdir -p ci/tests
    touch ci/pyproject.toml
    cat > "$STUBS/bats" <<'SH'
#!/bin/bash
echo "call bats" >> "$LOG"
SH
    chmod +x "$STUBS/bats"
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/test.sh: the tests of ci/check-upgrade (ci/tests/)"* ]]
    [ "$(grep -c "^call python -m pytest tests/ -v -n auto --cov --cov-report=term-missing --cov-config=pyproject.toml$" "$LOG")" -eq 2 ]
    # after the packages' bats, each suite with its own coverage directory
    [ "$(grep -n "^call bats" "$LOG" | cut -d: -f1)" -lt "$(grep -n "^call python -m pytest" "$LOG" | tail -n1 | cut -d: -f1)" ]
    [ "$(sed -n 's/^coverage-file //p' "$LOG" | sort -u | wc -l)" -eq 2 ]
}

# docs_python: the virtualenv's python, which runs `docs build` for real: the
# fake for everything else, the host's python3 for git-cicd/git-cicd, with a
# stand-in for the markdown package so no test needs it installed.
docs_python() {
    fake_python "$VENV/bin/fake"
    mkdir -p "$BATS_TEST_TMPDIR/modules/markdown"
    touch "$BATS_TEST_TMPDIR/modules/markdown/extensions.py" \
        "$BATS_TEST_TMPDIR/modules/markdown/treeprocessors.py"
    cat > "$BATS_TEST_TMPDIR/modules/markdown/__init__.py" <<'PY'
def markdown(text, **kwargs):
    return "<p>rendered</p>"
PY
    cat > "$VENV/bin/python" <<SH
#!/bin/bash
if [ "\$1" = git-cicd/git-cicd ]; then
    echo "call python \$*" >> "\$LOG"
    PYTHONPATH="$BATS_TEST_TMPDIR/modules" exec "$(command -v python3)" "\$@"
fi
exec "$VENV/bin/fake" "\$@"
SH
    chmod +x "$VENV/bin/python"
}

# docs_repo: the source tool with the fonts beside it, a package's contract
# and a config whose docs section names it.
docs_repo() {
    cp "$ROOT/git-cicd" git-cicd/git-cicd
    mkdir -p git-cicd/templates
    cp -r "$ROOT/templates/fonts" git-cicd/templates/fonts
    mkdir -p .vendored/configs
    cat > .vendored/configs/git-cicd.json <<'JSON'
{"jobs": {"test": {"on": ["open"], "branches": ["**"], "steps": ["ci/test.sh"]}},
 "docs": {"title": "tools", "contracts": ["git-cicd/contract.json"]}}
JSON
    echo '{"format": 1, "name": "git-cicd", "summary": "Runs jobs."}' > git-cicd/contract.json
}

# docs_out: the directory the site was built into.
docs_out() {
    sed -n 's/^call python git-cicd\/git-cicd docs build --out //p' "$LOG"
}

@test "the documentation site is built last, into a temporary directory that is removed" {
    docs_repo
    docs_python
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    [ -n "$(docs_out)" ]
    [[ "$output" == *"wrote the site to $(docs_out)"* ]]
    [ ! -e "$(docs_out)" ]
    [ ! -e _site ]
    [[ "$(grep "^call " "$LOG" | tail -n1)" == "call python git-cicd/git-cicd docs build --out "* ]]
}

@test "a broken contract fails the step, and the temporary directory is removed" {
    docs_repo
    docs_python
    echo '{"format": 1, "name": "git-cicd"}' > git-cicd/contract.json
    run bash ci/test.sh
    [ "$status" -eq 2 ]
    [[ "$output" == *"git-cicd/contract.json"*"summary"* ]]
    [ -n "$(docs_out)" ]
    [ ! -e "$(docs_out)" ]
}

@test "locally without markdown, the step says the site was not built" {
    export FAKE_MISSING=markdown
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    [ "$(grep -c "markdown is not installed" <<< "$output")" -eq 1 ]
    [[ "$output" == *"ci/test.sh: markdown is not installed; the documentation site was not built (run: git-cicd/git-cicd check --setup)"* ]]
    [ -z "$(docs_out)" ]
}

@test "in CI without markdown, the step fails, after the suites ran" {
    export FAKE_MISSING=markdown CI=true
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 1 ]
    [[ "$output" == *"ci/test.sh: markdown is not installed, so the documentation site cannot be built; run: git-cicd/git-cicd check --setup"* ]]
    [ -n "$(pytest_call)" ]
    grep -qx "call bats" "$LOG"
    [ -z "$(docs_out)" ]
}

@test "a failing suite of ci/check-upgrade fails the step" {
    mkdir -p ci/tests
    export FAKE_PYTEST_EXIT=4
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 4 ]
    [[ "$output" == *"ci/test.sh: the tests of ci/check-upgrade (ci/tests/)"* ]]
}

# ── One suite: ci/test.sh <suite> ───────────────────────────────────────────

# suites_run: what ran, one word each, in order: pytest and bats of the
# generic path, a package's own ci/test.sh by the package's name.
suites_run() {
    sed -n -e 's/^call python -m pytest .*/pytest/p' -e 's/^call bats$/bats/p' \
        -e 's/^call package-test.sh \(.*\)\/ci\/test.sh/\1/p' "$LOG" | paste -sd' '
}

@test "without an argument every suite runs, in order" {
    mkdir -p ci/tests
    fake_python "$VENV/bin/python"
    run bash ci/test.sh
    [ "$status" -eq 0 ]
    [ "$(suites_run)" = "pytest bats git-vendored git-semver pytest" ]
    [[ "$output" == *"ci/test.sh: the documentation site"* ]]
}

@test "the suite git-cicd runs its pytest and bats alone" {
    mkdir -p ci/tests
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 0 ]
    [ "$(suites_run)" = "pytest bats" ]
    [ "$(pytest_call)" = "call python -m pytest tests/ -v -n auto --cov --cov-report=term-missing --cov-config=pyproject.toml" ]
    [[ "$output" != *"documentation site"* ]]
}

@test "the suites git-vendored and git-semver are the package's own script alone, with its exit code" {
    export FAKE_PACKAGE_TEST_EXIT=3
    local package
    for package in git-vendored git-semver; do
        : > "$LOG"
        run bash ci/test.sh "$package"
        [ "$status" -eq 3 ]
        [ "$(suites_run)" = "$package" ]
        grep -qx "package-token GH_TOKEN=git-cicd-test-sentinel" "$LOG"
    done
}

@test "the suite ci runs the tests of ci/check-upgrade and builds the site, with its own virtualenv" {
    mkdir -p ci/tests
    fake_python "$XDG_CACHE_HOME/git-cicd/ci-venv-3.11/bin/python"
    run bash ci/test.sh ci
    [ "$status" -eq 0 ]
    [ "$(suites_run)" = "pytest" ]
    grep -q "^call python git-cicd/git-cicd docs build --out " "$LOG"
}

@test "a failing pytest fails the one suite run" {
    mkdir -p ci/tests
    export FAKE_PYTEST_EXIT=4
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd
    [ "$status" -eq 4 ]
    run bash ci/test.sh ci
    [ "$status" -eq 4 ]
}

@test "several names run those suites, in the usual order" {
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-semver git-cicd
    [ "$status" -eq 0 ]
    [ "$(suites_run)" = "pytest bats git-semver" ]
}

@test "an unknown suite runs nothing and exits 2" {
    fake_python "$VENV/bin/python"
    run bash ci/test.sh git-cicd nope
    [ "$status" -eq 2 ]
    [ "$output" = "ci/test.sh: no suite named 'nope' (the suites: git-cicd git-vendored git-semver ci)" ]
    [ -z "$(logged)" ]
}
