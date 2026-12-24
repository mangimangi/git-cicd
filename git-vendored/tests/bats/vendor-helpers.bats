#!/usr/bin/env bats
# Tests for templates/lib/vendor-helpers.sh, which copies from a checkout.

load stubs

LIB="$REPO_ROOT/templates/lib/vendor-helpers.sh"

setup() {
    stubs_setup
    PROJ="$BATS_TEST_TMPDIR/proj"
    mkdir -p "$PROJ"
    cd "$PROJ"
}

# Source the library (which turns on set -euo pipefail, as in a real vendor
# install.sh) and run the given shell snippet.
run_lib() {
    run env PATH="$RUN_PATH" bash -c 'source "$0"; eval "$1"' "$LIB" "$1"
}

# ── no checkout ─────────────────────────────────────────────────────────

@test "no checkout: fetch_file and fetch_dir fail in one line, ask for nothing, write nothing" {
    export GH_TOKEN=tok VENDOR_MANIFEST="$BATS_TEST_TMPDIR/m.files"
    for checkout in unset "" "$BATS_TEST_TMPDIR/nowhere"; do
        export VENDOR_CHECKOUT="$checkout"
        [ "$checkout" != unset ] || { unset VENDOR_CHECKOUT; checkout=""; }
        for call in 'fetch_file a out/a' 'fetch_dir d out/d'; do
            run_lib "$call; echo after"
            [ "$status" -eq 1 ]
            [ "$output" = "Error: VENDOR_CHECKOUT is '$checkout', not a directory: a vendor's install.sh copies from a checkout of its repository. Run it with: .vendored/install <vendor>" ]
            run_lib "$call || echo rc=\$?"
            [[ "$output" == *"rc=1" ]]
        done
    done
    [ -z "$(ls -A)" ]
    [ ! -e "$VENDOR_MANIFEST" ]
    assert_no_network
}

# ── manifest ────────────────────────────────────────────────────────────

@test "manifest: appended to, keeping existing lines; unset or empty writes none" {
    make_checkout
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/m.files"
    echo first > "$VENDOR_MANIFEST"
    run_lib 'fetch_file prl.py out/a; fetch_file prl.py out/b'
    [ "$status" -eq 0 ]
    [ "$(cat "$VENDOR_MANIFEST")" = "first
out/a
out/b" ]
    export VENDOR_MANIFEST=""
    run_lib 'fetch_file prl.py out/c'
    [ "$status" -eq 0 ]
    unset VENDOR_MANIFEST
    run_lib 'fetch_file prl.py out/d; echo done'
    [ "$output" = done ]
    [ "$(ls -A)" = out ]
}

# ── what is copied ──────────────────────────────────────────────────────

# make_checkout: a vendor checkout at $CO with a nested tree, an executable
# source file, a binary file, a symlink, a .git dir and a submodule stand-in.
make_checkout() {
    CO="$BATS_TEST_TMPDIR/checkout"
    mkdir -p "$CO/tpl/hooks/sub/deeper" "$CO/.git" "$CO/tpl/hooks/.git" \
        "$CO/tpl/hooks/module" "$CO/tpl/hooks/inited/.git"
    printf 'line one\nline two\n' > "$CO/tpl/hooks/a.sh"
    chmod +x "$CO/tpl/hooks/a.sh"
    printf '\x00\x01\xff\xfe binary\n\x00' > "$CO/tpl/hooks/sub/blob.bin"
    echo c > "$CO/tpl/hooks/sub/deeper/c.sh"
    echo z > "$CO/tpl/hooks/z.sh"
    echo hidden > "$CO/tpl/hooks/.hidden"
    echo in-submodule > "$CO/tpl/hooks/inited/x"
    echo git > "$CO/tpl/hooks/.git/HEAD"
    ln -s a.sh "$CO/tpl/hooks/link"
    echo top > "$CO/prl.py"
    chmod +x "$CO/prl.py"
    export VENDOR_CHECKOUT="$CO"
}

@test "checkout: fetch_file copies bytes exactly, no gh or curl even with a token" {
    make_checkout
    export GH_TOKEN=tok CICD_READ_TOKEN=read VENDOR_MANIFEST="$BATS_TEST_TMPDIR/m.files"
    run_lib 'fetch_file tpl/hooks/sub/blob.bin out/blob.bin; fetch_file tpl/hooks/a.sh out/a.sh'
    [ "$status" -eq 0 ]
    cmp "$CO/tpl/hooks/sub/blob.bin" out/blob.bin
    cmp "$CO/tpl/hooks/a.sh" out/a.sh
    assert_no_network
    [ "$(cat "$VENDOR_MANIFEST")" = "out/blob.bin
out/a.sh" ]
}

@test "checkout: without +x the umask mode is kept even if the source is executable" {
    make_checkout
    run_lib 'umask 022; fetch_file prl.py out/prl.py; fetch_file prl.py out/prl-x +x'
    [ "$status" -eq 0 ]
    [ ! -x out/prl.py ]
    [ "$(stat -c %a out/prl.py)" = "644" ]
    [ -x out/prl-x ]
}

@test "checkout: a missing source returns nonzero, names the path, writes nothing" {
    make_checkout
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/m.files"
    run_lib 'fetch_file nope.txt out/nope.txt || echo "rc=$?"'
    [[ "$output" == *"Error: nope.txt not found in the vendor checkout"* ]]
    [[ "$output" == *"rc=1"* ]]
    [ ! -e out/nope.txt ]
    [ ! -e "$VENDOR_MANIFEST" ]
    run_lib 'fetch_file tpl/hooks/link link || echo "rc=$?"'
    [[ "$output" == *"rc=1"* ]]
    assert_no_network
}

@test "checkout: fetch_dir copies the tree, skipping .git, symlinks and submodules" {
    make_checkout
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/m.files"
    run_lib 'fetch_dir tpl/hooks out'
    [ "$status" -eq 0 ]
    cmp "$CO/tpl/hooks/a.sh" out/a.sh
    cmp "$CO/tpl/hooks/sub/blob.bin" out/sub/blob.bin
    [ "$(cat out/sub/deeper/c.sh)" = "c" ]
    [ "$(cat out/.hidden)" = "hidden" ]
    [ ! -e out/.git ] && [ ! -e out/link ] && [ ! -e out/module ] && [ ! -e out/inited ]
    [ ! -x out/a.sh ]
    assert_no_network
    [ "$(cat "$VENDOR_MANIFEST")" = "out/.hidden
out/a.sh
out/sub/blob.bin
out/sub/deeper/c.sh
out/z.sh" ]
}

@test "checkout: fetch_dir of a missing dir returns 1 with one line" {
    make_checkout
    run_lib 'fetch_dir nope out || echo "rc=$?"'
    [[ "$output" == *"Error: directory nope not found in the vendor checkout"* ]]
    [[ "$output" == *"rc=1"* ]]
    [ ! -e out ]
    run_lib 'fetch_dir prl.py out || echo "rc=$?"'
    [[ "$output" == *"rc=1"* ]]
    assert_no_network
}

@test "checkout: a failing file inside fetch_dir stops it with nonzero" {
    make_checkout
    chmod 000 "$CO/tpl/hooks/sub/deeper/c.sh"
    if cat "$CO/tpl/hooks/sub/deeper/c.sh" >/dev/null 2>&1; then
        skip "running as a user that reads mode-000 files"
    fi
    run_lib 'fetch_dir tpl/hooks out; echo after'
    [ "$status" -ne 0 ]
    [[ "$output" != *after* ]]
}

# ── a whole vendor ──────────────────────────────────────────────────────

# A vendor whose install.sh uses the helpers the way a vendor does: nested dirs, a +x file, a workflow outside
# VENDOR_INSTALL_DIR. It is a local git repo, checked out with git.
VENDOR_SH='source "$VENDOR_LIB"
fetch_file tool "$VENDOR_INSTALL_DIR/tool" +x
fetch_file README.md "$VENDOR_INSTALL_DIR/README.md"
fetch_dir templates "$VENDOR_INSTALL_DIR/templates"
fetch_file workflows/tool.yml .github/workflows/tool.yml'

make_git_vendor() {
    local src="$BATS_TEST_TMPDIR/vendor-src"
    mkdir -p "$src/templates/hooks/deep" "$src/workflows"
    printf '#!/bin/bash\necho tool\n' > "$src/tool"
    chmod +x "$src/tool"
    printf '# readme\n' > "$src/README.md"
    printf 'hook\n' > "$src/templates/hooks/pre.sh"
    chmod +x "$src/templates/hooks/pre.sh"   # exec bit in git, never carried over
    printf '\x00\x01binary\xff' > "$src/templates/hooks/deep/data.bin"
    printf 'a: 1\n' > "$src/templates/config.yml"
    printf 'on: push\n' > "$src/workflows/tool.yml"
    printf '%s\n' "$VENDOR_SH" > "$src/install.sh"
    local g=(git -c user.name=t -c user.email=t@t -c commit.gpgsign=false -C "$src")
    GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 "${g[@]}" init -q -b main
    GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 "${g[@]}" add -A
    GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 "${g[@]}" commit -q -m v1
    GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 "${g[@]}" tag v1.0.0
    CO="$BATS_TEST_TMPDIR/vendor-checkout"
    GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_ALLOW_PROTOCOL=file \
        git clone -q --depth 1 --branch v1.0.0 -c advice.detachedHead=false \
        "file://$src" "$CO"
}

install_into() {
    # install_into <dir> [VAR=value...]: run the vendor install.sh there
    local dir="$1"; shift
    mkdir -p "$dir"
    (cd "$dir" && env PATH="$RUN_PATH" VENDOR_LIB="$LIB" \
        VENDOR_INSTALL_DIR=.vendored/pkg/tool VENDOR_MANIFEST="$dir.files" "$@" \
        bash -c 'umask 022; source "$1"' _ "$CO/install.sh")
}

@test "a vendor using the helpers: its files, bytes, modes and manifest, with neither gh nor curl on PATH" {
    make_git_vendor
    use_system_tools
    local dir="$BATS_TEST_TMPDIR/adopter" pkg=.vendored/pkg/tool
    install_into "$dir" VENDOR_CHECKOUT="$CO"
    [ "$(cd "$dir" && find . -type f -printf '%m %P\n' | sort -k2)" = "644 .github/workflows/tool.yml
644 $pkg/README.md
644 $pkg/templates/config.yml
644 $pkg/templates/hooks/deep/data.bin
644 $pkg/templates/hooks/pre.sh
755 $pkg/tool" ]
    diff -r "$CO/templates" "$dir/$pkg/templates"
    cmp "$CO/tool" "$dir/$pkg/tool"
    [ "$(sort "$dir.files")" = "$(cd "$dir" && find . -type f -printf '%P\n' | sort)" ]
}

# ── package vendors (VENDOR_PACKAGE) ────────────────────────────────────

@test "package: checkout fetch_file reads under <name>/" {
    CO="$BATS_TEST_TMPDIR/checkout"
    mkdir -p "$CO/pkg/sub"
    echo root > "$CO/tool.sh"
    echo pkg > "$CO/pkg/tool.sh"
    export VENDOR_CHECKOUT="$CO" VENDOR_PACKAGE=pkg \
        VENDOR_MANIFEST="$BATS_TEST_TMPDIR/m.files"
    run_lib 'fetch_file tool.sh out/tool.sh'
    [ "$status" -eq 0 ]
    [ "$(cat out/tool.sh)" = "pkg" ]
    [ "$(cat "$VENDOR_MANIFEST")" = "out/tool.sh" ]
}

@test "package: checkout fetch_dir reads under <name>/, recursing once prefixed" {
    CO="$BATS_TEST_TMPDIR/checkout"
    mkdir -p "$CO/pkg/hooks/sub" "$CO/hooks"
    echo a > "$CO/pkg/hooks/a.sh"
    echo b > "$CO/pkg/hooks/sub/b.sh"
    echo root > "$CO/hooks/root.sh"
    export VENDOR_CHECKOUT="$CO" VENDOR_PACKAGE=pkg \
        VENDOR_MANIFEST="$BATS_TEST_TMPDIR/m.files"
    run_lib 'fetch_dir hooks out'
    [ "$status" -eq 0 ]
    [ "$(cat out/a.sh)" = "a" ]
    [ "$(cat out/sub/b.sh)" = "b" ]
    [ ! -e out/root.sh ]
    [ "$(cat "$VENDOR_MANIFEST")" = "out/a.sh
out/sub/b.sh" ]
}

@test "package: a missing file is named with its package path" {
    CO="$BATS_TEST_TMPDIR/checkout"
    mkdir -p "$CO"
    echo root > "$CO/tool.sh"
    export VENDOR_CHECKOUT="$CO" VENDOR_PACKAGE=pkg
    run_lib 'fetch_file tool.sh out/tool.sh'
    [ "$status" -ne 0 ]
    [[ "$output" == *"pkg/tool.sh not found in the vendor checkout"* ]]
}

@test "package: empty VENDOR_PACKAGE is the root" {
    CO="$BATS_TEST_TMPDIR/checkout"
    mkdir -p "$CO"
    echo root > "$CO/tool.sh"
    export VENDOR_CHECKOUT="$CO" VENDOR_PACKAGE=
    run_lib 'fetch_file tool.sh out/tool.sh'
    [ "$status" -eq 0 ]
    [ "$(cat out/tool.sh)" = "root" ]
}
