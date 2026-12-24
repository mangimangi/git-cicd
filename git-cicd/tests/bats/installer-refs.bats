#!/usr/bin/env bats
# The installer git-cicd/install.sh given each form of version an installer
# hands it: a bare version, the package's tag, a commit, another package's
# tag, and strings that are none of these; and run without a checkout. Its
# PATH holds only the tools it needs: neither gh nor curl.

bats_require_minimum_version 1.5.0
load helper

INSTALL_DIR=.vendored/pkg/git-cicd
COMMIT=cb2e1390f1b6ee9794099ac81360744f73114f81  # an override's

setup() {
    common_setup
    # MIRROR: a local copy of this checkout (the package)
    MIRROR="$BATS_TEST_TMPDIR/mirror"
    mkdir -p "$MIRROR/git-cicd/templates"
    cp "$ROOT/install.sh" "$ROOT/git-cicd" \
        "$ROOT/git-host.requires.json" "$MIRROR/git-cicd/"
    cp -r "$ROOT/templates/." "$MIRROR/git-cicd/templates/"
    only_tools bash cat chmod dirname env git mkdir python3
    [ -z "$(PATH="$ONLY_PATH" command -v gh curl)" ]
    export VENDOR_INSTALL_DIR="$INSTALL_DIR"
}

# run_installer [VAR=value...] -- [args...]: from the mirror
run_installer() {
    local envs=("VENDOR_CHECKOUT=$MIRROR")
    while [ "$#" -gt 0 ] && [ "$1" != "--" ]; do envs+=("$1"); shift; done
    shift
    rm -rf .vendored .github
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/manifest"
    rm -f "$VENDOR_MANIFEST"
    run --separate-stderr env PATH="$ONLY_PATH" "${envs[@]}" \
        bash "$MIRROR/git-cicd/install.sh" "$@"
}

# assert_installed <version said>
assert_installed() {
    if [ "$status" -ne 0 ]; then
        echo "status $status; stdout: $output; stderr: $stderr" >&2
        return 1
    fi
    # the files installed, and the manifest
    cmp "$MIRROR/git-cicd/git-cicd" "$INSTALL_DIR/git-cicd"
    cmp "$MIRROR/git-cicd/git-host.requires.json" "$INSTALL_DIR/git-host.requires.json"
    cmp "$MIRROR/git-cicd/templates/jobs.json" "$INSTALL_DIR/jobs.json"
    cmp "$MIRROR/git-cicd/templates/setup-docs.sh" "$INSTALL_DIR/setup-docs.sh"
    local trigger
    for trigger in open merge cron manual; do
        cmp "$MIRROR/git-cicd/templates/workflows/$trigger.yml" \
            "$INSTALL_DIR/templates/workflows/$trigger.yml"
    done
    diff -r "$MIRROR/git-cicd/templates/fonts" "$INSTALL_DIR/templates/fonts"
    cmp "$MIRROR/git-cicd/templates/config.json" .vendored/configs/git-cicd.json
    cmp "$MIRROR/git-cicd/templates/config.schema" .vendored/manifests/git-cicd.schema
    [ ! -e .github/workflows/git-cicd-open.yml ]  # the new config: no job on open
    [ "$(cat "$VENDOR_MANIFEST")" = "$(printf '%s\n' \
        "$INSTALL_DIR/git-cicd" \
        "$INSTALL_DIR/git-host.requires.json" \
        "$INSTALL_DIR/jobs.json" \
        "$INSTALL_DIR/setup-docs.sh" \
        "$INSTALL_DIR/templates/workflows/open.yml" \
        "$INSTALL_DIR/templates/workflows/merge.yml" \
        "$INSTALL_DIR/templates/workflows/cron.yml" \
        "$INSTALL_DIR/templates/workflows/manual.yml" \
        "$INSTALL_DIR/templates/fonts/bricolage-grotesque-latin-opsz-normal.woff2" \
        "$INSTALL_DIR/templates/fonts/ibm-plex-sans-latin-400-normal.woff2" \
        "$INSTALL_DIR/templates/fonts/ibm-plex-sans-latin-600-normal.woff2" \
        "$INSTALL_DIR/templates/fonts/ibm-plex-mono-latin-400-normal.woff2" \
        "$INSTALL_DIR/templates/fonts/ibm-plex-mono-latin-500-normal.woff2" \
        "$INSTALL_DIR/templates/fonts/ibm-plex-mono-latin-600-normal.woff2" \
        "$INSTALL_DIR/templates/fonts/OFL-bricolage-grotesque.txt" \
        "$INSTALL_DIR/templates/fonts/OFL-ibm-plex-sans.txt" \
        "$INSTALL_DIR/templates/fonts/OFL-ibm-plex-mono.txt" \
        "$INSTALL_DIR/templates/fonts/SOURCES.md" \
        .vendored/manifests/git-cicd.schema)" ]
    [[ "$output" == "Installing git-cicd v$1"$'\n'* ]]
    [[ "$output" == *"Done! git-cicd v$1 installed." ]]
    [ -z "$stderr" ] || { echo "unexpected stderr: $stderr" >&2; return 1; }
}

# refused <version> <message>
refused() {
    # an empty VENDOR_REF falls back to the argument
    run_installer "VENDOR_REF=$1" -- "$1"
    [ "$status" -ne 0 ] || { echo "accepted '$1'" >&2; return 1; }
    [[ "$stderr" == *"$2"* ]]
    [ ! -e .vendored ]
}

@test "a bare version (v0.6.1, 0.6.1) installs" {
    run_installer VENDOR_REF=v0.6.1 -- 0.6.1
    assert_installed 0.6.1
    run_installer -- 0.6.1
    assert_installed 0.6.1
    run_installer -- v0.6.0
    assert_installed 0.6.0
}

@test "the package's tag (git-cicd/v0.6.1), as git-vendored gives it, installs" {
    run_installer VENDOR_REF=git-cicd/v0.6.1 VENDOR_PACKAGE=git-cicd -- 0.6.1
    assert_installed 0.6.1
}

@test "a full commit id (git-vendored's override) installs" {
    run_installer VENDOR_REF="$COMMIT" -- "$COMMIT"
    assert_installed "$COMMIT"
}

@test "without VENDOR_CHECKOUT, or with one that is no directory: refused in one line, nothing written" {
    local checkout
    for checkout in "" "$BATS_TEST_TMPDIR/nowhere"; do
        run_installer VENDOR_CHECKOUT="$checkout" GH_TOKEN=t -- 0.6.1
        [ "$status" -eq 1 ]
        [ "$stderr" = "Error: VENDOR_CHECKOUT is '$checkout', not a directory: install.sh copies from a checkout of its repository. Run it with: .vendored/install mangimangi/git-cicd:git-cicd" ]
        [ -z "$output" ]
        [ ! -e .vendored ] && [ ! -e .github ]
    done
    run --separate-stderr env -u VENDOR_CHECKOUT PATH="$ONLY_PATH" \
        bash "$MIRROR/git-cicd/install.sh" 0.6.1
    [ "$status" -eq 1 ]
    [[ "$stderr" == "Error: VENDOR_CHECKOUT is ''"* ]]
}

@test "a VENDOR_PACKAGE other than git-cicd is refused" {
    run_installer VENDOR_PACKAGE=git-semver -- 0.6.1
    [ "$status" -eq 1 ]
    [ "$stderr" = "Error: install.sh is git-cicd's installer, but VENDOR_PACKAGE is 'git-semver'" ]
    [ ! -e .vendored ]
}

@test "another package's tag is refused, naming it" {
    refused git-vendored/v0.5.0 "Error: install.sh was given 'git-vendored/v0.5.0', a tag of the package git-vendored, not of git-cicd"
    refused git-semver/v0.6.0 "Error: install.sh was given 'git-semver/v0.6.0', a tag of the package git-semver, not of git-cicd"
}

@test "a string that is neither a version nor a tag fails, naming it" {
    local given
    for given in latest 1.2 vgit-cicd/v0.6.0 'git-cicd/v0.6.0/../x' \
        'v0.6.1;x' 'Git-Cicd/v0.6.1' '../v0.6.1' 'git-cicd/0.6.1' cb2e139 \
        "v$COMMIT" "${COMMIT^^}"; do
        refused "$given" "Error: install.sh was given '$given', which is neither a version (X.Y.Z or vX.Y.Z) nor a tag of git-cicd (git-cicd/vX.Y.Z) nor a commit id"
    done
    refused '' "Usage: install.sh <version>"
}
