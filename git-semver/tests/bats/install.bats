#!/usr/bin/env bats
# Tests of install.sh, run from this checkout: what it copies, what it keeps,
# and the manifest it writes. The sandbox's PATH holds neither gh nor curl
# (nor git, nor python3).

load helpers

setup() {
    sandbox
    export VENDOR_INSTALL_DIR=.vendored/pkg/git-semver
    export VENDOR_CHECKOUT="$(dirname "$ROOT")"  # the repository holding git-semver/
}

@test "fails with usage when no version is given" {
    run bash "$ROOT/install.sh"
    [ "$status" -ne 0 ]
    [[ "$output" == *"Usage: install.sh <version>"* ]]
}

@test "fails when VENDOR_INSTALL_DIR is not set" {
    unset VENDOR_INSTALL_DIR
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -ne 0 ]
    [[ "$output" == *"VENDOR_INSTALL_DIR is required"* ]]
}

@test "copies every file from VENDOR_CHECKOUT, the two tools executable, with neither gh nor curl on PATH" {
    [ -z "$(command -v gh curl)" ]
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [ "${lines[0]}" = "Installing git-semver v1.2.3" ]
    [[ "$output" == *"Done! git-semver v1.2.3 installed." ]]
    dir=.vendored/pkg/git-semver
    same() { [ "$(cat "$ROOT/$1")" = "$(cat "$2")" ]; }
    same git-semver "$dir/git-semver"
    same release "$dir/release"
    [ -x "$dir/git-semver" ] && [ -x "$dir/release" ]
    same git-host.requires.json "$dir/git-host.requires.json"
    same templates/jobs.json "$dir/jobs.json"
    [ ! -x "$dir/jobs.json" ]
    same templates/config.schema .vendored/manifests/git-semver.schema
}

@test "without VENDOR_CHECKOUT, or with one that is no directory: refused in one line, nothing written" {
    export GH_TOKEN=t
    for checkout in unset "" "$BATS_TEST_TMPDIR/nowhere"; do
        export VENDOR_CHECKOUT="$checkout"
        [ "$checkout" != unset ] || { unset VENDOR_CHECKOUT; checkout=""; }
        run bash "$ROOT/install.sh" 1.2.3
        [ "$status" -eq 1 ]
        [ "$output" = "Error: VENDOR_CHECKOUT is '$checkout', not a directory: install.sh copies from a checkout of its repository. Run it with: .vendored/install mangimangi/git-cicd:git-semver" ]
        [ ! -e .vendored ]
    done
}

@test "VENDOR_REF wins over the argument and loses its v prefix" {
    export VENDOR_REF=v2.0.0
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [[ "$output" == *"Done! git-semver v2.0.0 installed." ]]
}

@test "a v prefix on the argument is stripped" {
    run bash "$ROOT/install.sh" v1.2.3
    [[ "$output" == *"Installing git-semver v1.2.3"* ]]
}

@test "the package's tag is taken as given" {
    run bash "$ROOT/install.sh" git-semver/v1.2.3
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installing git-semver v1.2.3"* ]]
    [[ "$output" == *"Done! git-semver v1.2.3 installed." ]]
}

@test "git-vendored's package handover (VENDOR_PACKAGE, VENDOR_REF the tag) installs" {
    export VENDOR_PACKAGE=git-semver VENDOR_REF=git-semver/v1.2.3
    run bash "$ROOT/install.sh" git-semver/v1.2.3
    [ "$status" -eq 0 ]
    [[ "$output" == *"Done! git-semver v1.2.3 installed." ]]
}

@test "a commit id (an override) is taken as given" {
    sha=0123456789abcdef0123456789abcdef01234567
    run bash "$ROOT/install.sh" "$sha"
    [ "$status" -eq 0 ]
    [[ "$output" == *"Done! git-semver v$sha installed." ]]
}

@test "another package's tag is refused, naming it" {
    run bash "$ROOT/install.sh" git-cicd/v1.2.3
    [ "$status" -ne 0 ]
    [[ "$output" == *"Error: install.sh was given 'git-cicd/v1.2.3', a tag of the package git-cicd, not of git-semver"* ]]
    [ ! -e .vendored ]
}

@test "anything else is refused, naming what was given" {
    for given in latest 1.2 v1.2.3-rc1 "vgit-semver/v1.2.3" "1.2.3; rm -rf ."; do
        run bash "$ROOT/install.sh" "$given"
        [ "$status" -ne 0 ]
        [[ "$output" == *"Error: install.sh was given '$given', which is neither a version (X.Y.Z or vX.Y.Z) nor a tag of git-semver (git-semver/vX.Y.Z) nor a commit id"* ]]
    done
    [ ! -e .vendored ]
}

@test "a VENDOR_PACKAGE other than git-semver is refused" {
    export VENDOR_PACKAGE=git-cicd
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -ne 0 ]
    [[ "$output" == *"Error: install.sh is git-semver's installer, but VENDOR_PACKAGE is 'git-cicd'"* ]]
}

@test "creates the config from the template when it is missing" {
    run bash "$ROOT/install.sh" 1.2.3
    [ "$(cat .vendored/configs/git-semver.json)" = "$(cat "$ROOT/templates/config.json")" ]
    [[ "$output" == *"Created .vendored/configs/git-semver.json"* ]]
}

@test "keeps an existing config" {
    mkdir -p .vendored/configs
    echo '{"mine": true}' > .vendored/configs/git-semver.json
    run bash "$ROOT/install.sh" 1.2.3
    [ "$(cat .vendored/configs/git-semver.json)" = '{"mine": true}' ]
    [[ "$output" != *"Created .vendored/configs"* ]]
}

@test "writes the manifest of installed files when VENDOR_MANIFEST is set" {
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/manifest"
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [ "$(cat "$VENDOR_MANIFEST")" = ".vendored/pkg/git-semver/git-semver
.vendored/pkg/git-semver/release
.vendored/pkg/git-semver/git-host.requires.json
.vendored/pkg/git-semver/jobs.json
.vendored/manifests/git-semver.schema" ]
}

@test "installs nothing under .github/" {
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [ ! -e .github ]
}

@test "writes no manifest when VENDOR_MANIFEST is not set" {
    run bash "$ROOT/install.sh" 1.2.3
    [ ! -e manifest ] && [ -z "$(ls "$BATS_TEST_TMPDIR" | grep -x manifest)" ]
}

@test "a file missing from VENDOR_CHECKOUT fails the install, naming it" {
    mkdir -p "$BATS_TEST_TMPDIR/checkout/git-semver"
    cp "$ROOT/git-semver" "$BATS_TEST_TMPDIR/checkout/git-semver/"
    export VENDOR_CHECKOUT="$BATS_TEST_TMPDIR/checkout"
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -ne 0 ]
    [[ "$output" == *"Error: git-semver/release not found in the vendor checkout"* ]]
}
