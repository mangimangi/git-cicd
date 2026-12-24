# tests/bats/stubs.bash - shared setup for install.bats and vendor-helpers.bats.
#
# Every test runs in its own temp dir with HOME and XDG_CACHE_HOME pointed
# inside it. Nothing a test runs may reach the network: `curl`, `gh` and
# `git ls-remote` are stubs in $STUB_BIN that log the call to $STUB_LOG and
# fail; every other git command runs the machine's git. A test that passes
# with an empty $STUB_LOG asked for nothing.
#
# Commands run with PATH=$RUN_PATH (default: stubs first, then the normal
# PATH). use_system_tools builds RUN_PATH from a restricted bin dir of
# symlinks, so no gh, curl, git or python3 (stub or real) is on it.

REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"

# released_commit <X.Y.Z>: the commit of the repository holding the package
# that is git-vendored's release X.Y.Z from before 0.5.0 (tagged vX.Y.Z in
# mangimangi/git-vendored, whose history is under git-vendored/ here, where
# the root vX.Y.Z tags are git-cicd's): the first commit whose
# git-vendored/VERSION reads X.Y.Z, as tests/conftest.py's released_commit.
# Prints nothing when the history is not in the checkout.
released_commit() {
    local commit
    for commit in $(git -C "$REPO_ROOT" log --reverse --format=%H HEAD -- VERSION 2>/dev/null); do
        if [ "$(git -C "$REPO_ROOT" show "$commit:git-vendored/VERSION" 2>/dev/null)" = "$1" ]; then
            echo "$commit"
            return 0
        fi
    done
}

stubs_setup() {
    export LC_ALL=C
    export HOME="$BATS_TEST_TMPDIR/home"
    export XDG_CACHE_HOME="$BATS_TEST_TMPDIR/cache"
    mkdir -p "$HOME" "$XDG_CACHE_HOME"
    # No git config of the machine (system or global) reaches a test.
    export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
    # No test reads a token from the ambient environment (CI holds real
    # secrets); a test that needs one passes a fake value.
    unset GH_TOKEN VENDOR_PAT CICD_WRITE_TOKEN CICD_READ_TOKEN VENDOR_REF VENDOR_REPO VENDOR_MANIFEST VENDOR_CHECKOUT \
        VENDOR_INSTALL_DIR VENDOR_PACKAGE GITHUB_TOKEN

    STUB_BIN="$BATS_TEST_TMPDIR/stubs"
    export STUB_LOG="$BATS_TEST_TMPDIR/stub.log"
    mkdir -p "$STUB_BIN"
    : > "$STUB_LOG"

    local tool
    for tool in curl gh; do
        printf '#!/bin/bash\necho "%s $*" >> "$STUB_LOG"\nexit 99\n' "$tool" > "$STUB_BIN/$tool"
    done
    local real_git
    real_git="$(command -v git || true)"
    cat > "$STUB_BIN/git" <<STUB
#!/bin/bash
for a in "\$@"; do
    if [ "\$a" = ls-remote ]; then
        echo "git \$*" >> "\$STUB_LOG"
        echo "fatal: unable to access the remote (stubbed: no network)" >&2
        exit 128
    fi
done
exec "$real_git" "\$@"
STUB
    chmod +x "$STUB_BIN/curl" "$STUB_BIN/gh" "$STUB_BIN/git"
    RUN_PATH="$STUB_BIN:$PATH"
}

# Replace the PATH with a bin dir holding only the basic tools the scripts
# need: no gh, no curl, no git, no python3, stub or real.
use_system_tools() {
    local sysbin="$BATS_TEST_TMPDIR/sysbin" tool src
    mkdir -p "$sysbin"
    for tool in bash cat chmod mkdir rm sort dirname env; do
        # Prefer the system copy: PATH may hold wrappers that need other tools.
        src="$(PATH=/usr/bin:/bin:/usr/local/bin:$PATH command -v "$tool")"
        ln -sf "$src" "$sysbin/$tool"
    done
    RUN_PATH="$sysbin"
    for tool in gh curl git python3; do
        [ -z "$(PATH="$RUN_PATH" command -v "$tool")" ]
    done
}

# Put the machine's python3 in the stub dir, ahead of the rest of PATH, so a
# test that needs one says so and fails clearly when there is none.
use_real_python3() {
    local py
    py="$(command -v python3)" || { echo "this test needs a python3" >&2; return 1; }
    ln -sf "$py" "$STUB_BIN/python3"
}

# Nothing was asked of curl, gh or a remote.
assert_no_network() {
    [ ! -s "$STUB_LOG" ] || { cat "$STUB_LOG" >&2; return 1; }
}

is_executable() { [ -x "$1" ]; }
