# Shared setup for the ci/*.sh bats tests.
#
# Each test runs the real ci script from a temporary "checkout" with HOME and
# XDG_CACHE_HOME in the temp dir and PATH limited to a bin dir holding only
# the coreutils the scripts need plus stubs. Stubs log every call to
# $STUB_LOG; nothing touches the network or the real cache.

ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
source "$ROOT/../ci/clean-environment.sh"

ci_setup() {
    clean_environment
    WORK="$BATS_TEST_TMPDIR/work"
    BIN="$BATS_TEST_TMPDIR/bin"
    STUB_LOG="$BATS_TEST_TMPDIR/stub.log"
    REAL_PYTHON3="$(command -v python3)"
    mkdir -p "$WORK/ci" "$BIN" "$BATS_TEST_TMPDIR/home" "$BATS_TEST_TMPDIR/cache"
    : > "$STUB_LOG"
    export HOME="$BATS_TEST_TMPDIR/home"
    export XDG_CACHE_HOME="$BATS_TEST_TMPDIR/cache"
    export STUB_LOG REAL_PYTHON3
    local tool dir
    for tool in bash sh sed head mktemp rm mkdir cp chmod cat sha256sum tar gzip \
                dirname basename env grep ln ls touch sort tr cmp tail sleep; do
        for dir in /usr/bin /bin /usr/local/bin; do
            if [ -x "$dir/$tool" ]; then
                ln -s "$dir/$tool" "$BIN/$tool"
                break
            fi
        done
    done
    cd "$WORK"
}

# stub <path> [exit status] [stdout]: a command that logs its name and args.
stub() {
    local dest="$1" status="${2:-0}" out="${3:-}"
    mkdir -p "$(dirname "$dest")"
    cat > "$dest" <<STUB
#!/bin/bash
echo "\$(basename "\$0") \$*" >> "\$STUB_LOG"
${out:+echo "$out"}
exit $status
STUB
    chmod +x "$dest"
}

logged() { grep -qF -- "$1" "$STUB_LOG"; }
