#!/usr/bin/env bats
# ci/setup.sh: the Python floor, the test virtualenv and bats.

load helper

setup() {
    common_setup
    # A floor no host has, so the runner's tool cache never answers.
    sed -i 's/^requires-python = .*/requires-python = ">=3.99"/' git-cicd/pyproject.toml
    fake_python "$STUBS/python3"
    stub uv 1         # uv cannot install the floor
    stub curl 1       # no network
    cat > "$STUBS/bats" <<'SH'
#!/bin/bash
echo "Bats 9.9.9"
SH
    chmod +x "$STUBS/bats"
    VENV="$XDG_CACHE_HOME/git-cicd/venv-3.99"
    DOCS_VENV="$XDG_CACHE_HOME/git-cicd/docs-venv-3.99"
}

@test "the floor comes from requires-python and is used when present" {
    fake_python "$STUBS/python3.99"
    run bash ci/setup.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/setup.sh: using Python 3.99 at $STUBS/python3.99"* ]]
    [ -x "$VENV/bin/python" ]
    grep -qx "call python -m venv --clear $VENV" "$LOG"
    grep -qx "call python -m pip install --quiet pytest pytest-cov coverage>=7.10 pytest-xdist jsonschema pyyaml" "$LOG"
}

@test "pytest-xdist is installed into the virtualenv as a test-only dependency" {
    fake_python "$STUBS/python3.99"
    run bash ci/setup.sh
    [ "$status" -eq 0 ]
    grep "^call python -m pip install --quiet pytest " "$LOG" | grep -qw pytest-xdist
}

@test "an unreadable requires-python is an error" {
    sed -i '/^requires-python/d' git-cicd/pyproject.toml
    run bash ci/setup.sh
    [ "$status" -eq 1 ]
    [ "$output" = 'ci/setup.sh: cannot read requires-python (">=X.Y") from git-cicd/pyproject.toml' ]
    [ -z "$(logged)" ]
}

@test "locally, a missing floor falls back to python3" {
    run bash ci/setup.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/setup.sh: Python 3.99 not found; using Python 3.99.9 locally (CI runs the floor)"* ]]
    [ -x "$VENV/bin/python" ]
    grep -qx "call python -m pip install --quiet pytest pytest-cov coverage>=7.10 pytest-xdist jsonschema pyyaml" "$LOG"
}

@test "in CI, a missing floor fails and installs nothing" {
    export CI=true
    run bash ci/setup.sh
    [ "$status" -eq 1 ]
    [[ "$output" == *"ci/setup.sh: Python 3.99 not found (looked for python3.99 and the runner tool cache; uv could not install it)"* ]]
    [ ! -e "$VENV" ]
    [ -z "$(grep -- "pytest" "$LOG")" ]
}

@test "bats on PATH is used, not downloaded" {
    run bash ci/setup.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/setup.sh: using Bats 9.9.9 at $STUBS/bats"* ]]
    [ -z "$(grep -x "call curl" "$LOG")" ]
}

@test "without bats, a failed download fails setup" {
    rm "$STUBS/bats"
    only_tools bash sed head mkdir mktemp rm cat dirname sha256sum tar mv cp
    PATH="$ONLY_PATH" run bash ci/setup.sh
    [ "$status" -eq 1 ]
    [[ "$output" == *"ci/setup.sh: cannot download bats 1.11.1"* ]]
    grep -qx "arg https://registry.npmjs.org/bats/-/bats-1.11.1.tgz" "$LOG"
    [ ! -e "$XDG_CACHE_HOME/git-cicd/bats" ]
}

@test "without bats, a download that does not match the pin is refused" {
    rm "$STUBS/bats"
    mkdir -p "$BATS_TEST_TMPDIR/pkg/package/bin"
    echo fake > "$BATS_TEST_TMPDIR/pkg/package/bin/bats"
    tar -czf "$BATS_TEST_TMPDIR/bats.tgz" -C "$BATS_TEST_TMPDIR/pkg" package
    cat > "$STUBS/curl" <<SH
#!/bin/bash
while [ "\$1" != "-o" ]; do shift; done
cp "$BATS_TEST_TMPDIR/bats.tgz" "\$2"
SH
    chmod +x "$STUBS/curl"
    only_tools bash sed head mkdir mktemp rm cat dirname sha256sum tar mv cp
    PATH="$ONLY_PATH" run bash ci/setup.sh
    [ "$status" -eq 1 ]
    [[ "$output" == *"ci/setup.sh: bats 1.11.1 does not match its pinned sha256"* ]]
    [ ! -e "$XDG_CACHE_HOME/git-cicd/bats" ]
}

# package_setup_sh <package> [exit code]: the package's own ci/setup.sh, which
# logs the directory it ran in.
package_setup_sh() {
    mkdir -p "$1/ci"
    cat > "$1/ci/setup.sh" <<SH
#!/bin/bash
echo "call package-setup.sh \$(basename "\$PWD")/ci/setup.sh" >> "\$LOG"
exit ${2:-0}
SH
}

@test "a package's own ci/setup.sh runs from its directory after the generic setup" {
    package_setup_sh git-vendored
    run bash ci/setup.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/setup.sh: git-vendored has its own ci/setup.sh; running git-vendored/ci/setup.sh"* ]]
    grep -qx "call package-setup.sh git-vendored/ci/setup.sh" "$LOG"
    # after the generic setup's virtualenv
    [ "$(grep -n -e "^call python -m venv" -e "^call package-setup.sh" "$LOG" | tail -n1 | cut -d: -f2-)" = "call package-setup.sh git-vendored/ci/setup.sh" ]
}

@test "a package without its own ci/setup.sh only gets the generic setup" {
    run bash ci/setup.sh
    [ "$status" -eq 0 ]
    [ -z "$(grep "package-setup" "$LOG")" ]
    [[ "$output" != *"has its own ci/setup.sh"* ]]
}

@test "a failing package ci/setup.sh fails setup" {
    package_setup_sh git-vendored 4
    run bash ci/setup.sh
    [ "$status" -eq 4 ]
    grep -qx "call package-setup.sh git-vendored/ci/setup.sh" "$LOG"
}

# ── One suite: ci/setup.sh <suite>, and the jobs' ci/setup-<suite>.sh ───────

GENERIC="pytest pytest-cov coverage>=7.10 pytest-xdist"

# installs: the package lists installed into the virtualenvs, one per line.
installs() {
    sed -n 's/^call python -m pip install --quiet \(pytest .*\)/\1/p' "$LOG"
}

@test "without a suite, setup makes git-cicd's virtualenv, which ci uses too, git-docs's, then the packages' own" {
    package_setup_sh git-vendored
    package_setup_sh git-semver
    run bash ci/setup.sh
    [ "$status" -eq 0 ]
    [ "$(installs)" = "$GENERIC jsonschema pyyaml
$GENERIC jsonschema markdown" ]
    [ -x "$VENV/bin/python" ]
    [ -x "$DOCS_VENV/bin/python" ]
    [ "$(grep -c "^call package-setup.sh" "$LOG")" -eq 2 ]
}

@test "the setup of git-cicd installs its virtualenv and bats, nothing of another suite" {
    package_setup_sh git-vendored
    package_setup_sh git-semver
    run ci/setup-git-cicd.sh
    [ "$status" -eq 0 ]
    [ "$(installs)" = "$GENERIC jsonschema pyyaml" ]
    [ ! -e "$DOCS_VENV" ]
    [ -x "$VENV/bin/python" ]
    [ ! -e "$XDG_CACHE_HOME/git-cicd/ci-venv-3.99" ]
    [[ "$output" == *"ci/setup.sh: using Bats 9.9.9"* ]]
    [ -z "$(grep "package-setup" "$LOG")" ]
}

@test "the setup of ci installs its own virtualenv, without jsonschema and bats" {
    package_setup_sh git-vendored
    package_setup_sh git-semver
    run ci/setup-ci.sh
    [ "$status" -eq 0 ]
    [ "$(installs)" = "$GENERIC" ]
    [ -x "$XDG_CACHE_HOME/git-cicd/ci-venv-3.99/bin/python" ]
    [ ! -e "$VENV" ]
    [[ "$output" != *"Bats"* ]]
    [ -z "$(grep "package-setup" "$LOG")" ]
}

@test "the setup of git-docs installs its own virtualenv, with markdown and without bats" {
    package_setup_sh git-vendored
    package_setup_sh git-semver
    run ci/setup-git-docs.sh
    [ "$status" -eq 0 ]
    [ "$(installs)" = "$GENERIC jsonschema markdown" ]
    [ -x "$DOCS_VENV/bin/python" ]
    [ ! -e "$VENV" ]
    [[ "$output" != *"Bats"* ]]
    [ -z "$(grep "package-setup" "$LOG")" ]
}

@test "the setup of git-vendored and of git-semver is the package's own alone" {
    package_setup_sh git-vendored
    package_setup_sh git-semver
    local package
    for package in git-vendored git-semver; do
        : > "$LOG"
        run "ci/setup-$package.sh"
        [ "$status" -eq 0 ]
        [ "$(logged)" = "call package-setup.sh $package/ci/setup.sh" ]
    done
    [ ! -e "$XDG_CACHE_HOME/git-cicd" ]
}

@test "a failing setup of one suite fails its job's setup" {
    package_setup_sh git-semver 4
    run ci/setup-git-semver.sh
    [ "$status" -eq 4 ]
}

@test "an unknown suite, or two, installs nothing and exits 2" {
    run bash ci/setup.sh git-cicdd
    [ "$status" -eq 2 ]
    [ "$output" = "ci/setup.sh: expected no argument or one suite (git-cicd, git-vendored, git-semver, git-docs, ci), got: git-cicdd" ]
    run bash ci/setup.sh git-cicd ci
    [ "$status" -eq 2 ]
    [ -z "$(logged)" ]
}
