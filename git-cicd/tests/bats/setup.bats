#!/usr/bin/env bats
# ci/setup.sh: the Python floor, the test virtualenv and bats.

load helper

setup() {
    common_setup
    # A floor no host has.
    floor_of 3.99 git-cicd git-vendored git-semver git-docs
    fake_python "$STUBS/python3"
    stub uv 1         # uv cannot install the floor
    stub curl 1       # no network
    cat > "$STUBS/bats" <<'SH'
#!/bin/bash
echo "Bats 9.9.9"
SH
    chmod +x "$STUBS/bats"
    VENV="$XDG_CACHE_HOME/git-cicd/venv-3.99"
}

# What every virtualenv gets.
PACKAGES="pytest pytest-cov coverage>=7.10 pytest-xdist jsonschema pyyaml markdown"

# installs: the package lists installed into the virtualenvs, one per line.
installs() {
    sed -n 's/^call python -m pip install --quiet \(pytest .*\)/\1/p' "$LOG"
}

# fake_uv <path>: a uv whose floor is the interpreter $FAKE_FOUND.
fake_uv() {
    export FAKE_FOUND="$BATS_TEST_TMPDIR/uv-python"
    fake_python "$FAKE_FOUND"
    cat > "$1" <<'SH'
#!/bin/bash
echo "call uv $*" >> "$LOG"
[ "$2" != find ] || echo "$FAKE_FOUND"
SH
    chmod +x "$1"
}

@test "the floor comes from requires-python and is used when present" {
    fake_python "$STUBS/python3.99"
    run bash ci/setup.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/setup.sh: using Python 3.99 at $STUBS/python3.99"* ]]
    [ -x "$VENV/bin/python" ]
    grep -qx "call python -m venv --clear $VENV" "$LOG"
    [ "$(installs)" = "$PACKAGES" ]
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
    [ "$(installs)" = "$PACKAGES" ]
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
    only_tools bash sed head sort mkdir mktemp rm cat dirname sha256sum tar mv cp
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
    only_tools bash sed head sort mkdir mktemp rm cat dirname sha256sum tar mv cp
    PATH="$ONLY_PATH" run bash ci/setup.sh
    [ "$status" -eq 1 ]
    [[ "$output" == *"ci/setup.sh: bats 1.11.1 does not match its pinned sha256"* ]]
    [ ! -e "$XDG_CACHE_HOME/git-cicd/bats" ]
}

@test "a bats download that matches the pin is kept in the cache, and used by the next setup" {
    rm "$STUBS/bats"
    mkdir -p "$BATS_TEST_TMPDIR/pkg/package/bin"
    printf '#!/bin/bash\necho fake bats\n' > "$BATS_TEST_TMPDIR/pkg/package/bin/bats"
    chmod +x "$BATS_TEST_TMPDIR/pkg/package/bin/bats"
    tar -czf "$BATS_TEST_TMPDIR/bats.tgz" -C "$BATS_TEST_TMPDIR/pkg" package
    sed -i "s/^BATS_SHA256=.*/BATS_SHA256=$(sha256sum "$BATS_TEST_TMPDIR/bats.tgz" | cut -c1-64)/" ci/setup.sh
    cat > "$STUBS/curl" <<SH
#!/bin/bash
echo "call curl" >> "\$LOG"
while [ "\$1" != "-o" ]; do shift; done
cp "$BATS_TEST_TMPDIR/bats.tgz" "\$2"
SH
    chmod +x "$STUBS/curl"
    only_tools bash sed head sort mkdir mktemp rm cat dirname sha256sum tar gzip mv cp
    PATH="$ONLY_PATH" run bash ci/setup.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/setup.sh: installed bats 1.11.1 at $XDG_CACHE_HOME/git-cicd/bats/bin/bats"* ]]
    [ "$("$XDG_CACHE_HOME/git-cicd/bats/bin/bats")" = "fake bats" ]
    PATH="$ONLY_PATH" run bash ci/setup.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/setup.sh: using bats 1.11.1 at $XDG_CACHE_HOME/git-cicd/bats/bin/bats"* ]]
    [ "$(grep -cx "call curl" "$LOG")" -eq 1 ]
}

@test "the runner's tool cache has the floor when PATH does not, and another version there is not used" {
    fake_python "$RUNNER_TOOL_CACHE/Python/3.98.1/x64/bin/python3"
    CI=true run bash ci/setup.sh
    [ "$status" -eq 1 ]
    fake_python "$RUNNER_TOOL_CACHE/Python/3.99.7/x64/bin/python3"
    CI=true run bash ci/setup.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"ci/setup.sh: using Python 3.99 at $RUNNER_TOOL_CACHE/Python/3.99.7/x64/bin/python3"* ]]
}

@test "uv on PATH installs a missing floor" {
    fake_uv "$STUBS/uv"
    run bash ci/setup.sh
    [ "$status" -eq 0 ]
    grep -qx "call uv python install 3.99" "$LOG"
    [[ "$output" == *"ci/setup.sh: using Python 3.99 at $FAKE_FOUND"* ]]
}

@test "without uv, it is installed into a virtualenv of its own and used" {
    export FAKE_UV="$BATS_TEST_TMPDIR/uv"
    fake_uv "$FAKE_UV"
    rm "$STUBS/uv"
    only_tools bash sed head sort mkdir mktemp rm cat dirname cp
    PATH="$ONLY_PATH" run bash ci/setup.sh
    [ "$status" -eq 0 ]
    [ -x "$XDG_CACHE_HOME/git-cicd/tools/bin/uv" ]
    [[ "$output" == *"ci/setup.sh: using Python 3.99 at $FAKE_FOUND"* ]]
}

@test "locally, a python3 older than the floor is not used" {
    FAKE_TOO_OLD=1 run bash ci/setup.sh
    [ "$status" -eq 1 ]
    [[ "$output" == *"ci/setup.sh: Python 3.99 not found"* ]]
    [ ! -e "$VENV" ]
}

@test "a failing pip install fails setup" {
    FAKE_PIP_EXIT=1 run bash ci/setup.sh
    [ "$status" -eq 1 ]
}

@test "the virtualenv goes under HOME/.cache when XDG_CACHE_HOME is unset" {
    HOME="$BATS_TEST_TMPDIR/home" run env -u XDG_CACHE_HOME bash ci/setup.sh
    [ "$status" -eq 0 ]
    [ -x "$BATS_TEST_TMPDIR/home/.cache/git-cicd/venv-3.99/bin/python" ]
}

# ── One suite: ci/setup.sh <suite>, and the jobs' ci/setup-<suite>.sh ───────

@test "without a suite, setup makes one virtualenv, which every suite uses" {
    run bash ci/setup.sh
    [ "$status" -eq 0 ]
    [ "$(installs)" = "$PACKAGES" ]
    [ "$(ls "$XDG_CACHE_HOME/git-cicd")" = venv-3.99 ]
}

@test "a package with a floor of its own gets a virtualenv for it" {
    floor_of 3.98 git-docs
    run bash ci/setup.sh
    [ "$status" -eq 0 ]
    [ "$(ls "$XDG_CACHE_HOME/git-cicd")" = "venv-3.98
venv-3.99" ]
    rm -r "$XDG_CACHE_HOME/git-cicd"
    run ci/setup-git-docs.sh
    [ "$status" -eq 0 ]
    [ "$(ls "$XDG_CACHE_HOME/git-cicd")" = venv-3.98 ]
}

@test "the setup of every suite makes that virtualenv, with bats where the suite has bats tests" {
    local suite
    for suite in git-cicd git-vendored git-semver git-docs ci; do
        rm -rf "$LOG" "$XDG_CACHE_HOME/git-cicd"
        run "ci/setup-$suite.sh"
        [ "$status" -eq 0 ]
        [ "$(installs)" = "$PACKAGES" ]
        [ -x "$VENV/bin/python" ]
        if [ -d "$suite/tests/bats" ]; then
            [[ "$output" == *"ci/setup.sh: using Bats 9.9.9"* ]]
        else
            [[ "$output" != *"Bats"* ]]
        fi
    done
}

@test "a failing setup of one suite fails its job's setup" {
    FAKE_PIP_EXIT=4 run ci/setup-git-semver.sh
    [ "$status" -eq 4 ]
}

@test "an unknown suite, or two, installs nothing and exits 2" {
    run bash ci/setup.sh git-cicdd
    [ "$status" -eq 2 ]
    [ "$output" = "ci/setup.sh: expected no argument or one suite (git-cicd git-vendored git-semver git-docs ci), got: git-cicdd" ]
    run bash ci/setup.sh git-cicd ci
    [ "$status" -eq 2 ]
    [ -z "$(logged)" ]
}
