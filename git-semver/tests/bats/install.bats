#!/usr/bin/env bats
# Tests of install.sh: what it downloads, from where, what it keeps, and the
# manifest it writes.

load helpers

# curl -fsSL URL -o DEST writes "curl:URL"; a URL matching $CURL_FAIL fails.
# gh api repos/R/contents/P?ref=REF --jq .content prints "gh:P@REF", base64.
setup() {
    sandbox
    stub curl '
url="$2"; dest="$4"
if [ -n "${CURL_FAIL:-}" ] && [[ "$url" == *$CURL_FAIL* ]]; then exit 22; fi
printf "curl:%s\n" "$url" > "$dest"'
    export VENDOR_INSTALL_DIR=.vendored/pkg/git-semver
}

gh_stub() {
    stub gh '
path="${2#repos/*/contents/}"
printf "gh:%s\n" "$path" | base64'
}

RAW=https://raw.githubusercontent.com/mangimangi/git-semver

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

@test "installs git-semver and release, executable, from the version's tag" {
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installing git-semver v1.2.3 from mangimangi/git-semver"* ]]
    [ "$(cat .vendored/pkg/git-semver/git-semver)" = "curl:$RAW/v1.2.3/git-semver" ]
    [ "$(cat .vendored/pkg/git-semver/release)" = "curl:$RAW/v1.2.3/release" ]
    [ -x .vendored/pkg/git-semver/git-semver ] && [ -x .vendored/pkg/git-semver/release ]
    [[ "$output" == *"Done! git-semver v1.2.3 installed."* ]]
}

@test "VENDOR_REF wins over the argument and loses its v prefix" {
    export VENDOR_REF=v2.0.0
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/pkg/git-semver/release)" = "curl:$RAW/v2.0.0/release" ]
}

@test "a v prefix on the argument is stripped" {
    run bash "$ROOT/install.sh" v1.2.3
    [[ "$output" == *"Installing git-semver v1.2.3 from"* ]]
}

@test "VENDOR_REPO picks the source repository" {
    export VENDOR_REPO=someone/fork
    run bash "$ROOT/install.sh" 1.2.3
    [ "$(cat .vendored/pkg/git-semver/git-semver)" = "curl:https://raw.githubusercontent.com/someone/fork/v1.2.3/git-semver" ]
}

@test "downloads with gh api when GH_TOKEN is set and gh exists" {
    gh_stub
    export GH_TOKEN=t
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    logged "gh api repos/mangimangi/git-semver/contents/git-semver?ref=v1.2.3 --jq .content"
    [ "$(cat .vendored/pkg/git-semver/git-semver)" = "gh:git-semver?ref=v1.2.3" ]
    not_logged "curl "
}

@test "falls back to curl when GH_TOKEN is set but gh is missing" {
    export GH_TOKEN=t
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/pkg/git-semver/git-semver)" = "curl:$RAW/v1.2.3/git-semver" ]
}

@test "uses curl when gh exists but GH_TOKEN is not set" {
    gh_stub
    run bash "$ROOT/install.sh" 1.2.3
    not_logged "gh "
}

@test "removes scripts left by older versions" {
    mkdir -p .vendored/pkg/git-semver
    touch .vendored/pkg/git-semver/bump-and-release .vendored/pkg/git-semver/semver
    run bash "$ROOT/install.sh" 1.2.3
    [ ! -e .vendored/pkg/git-semver/bump-and-release ]
    [ ! -e .vendored/pkg/git-semver/semver ]
}

@test "creates the config from the template when it is missing" {
    run bash "$ROOT/install.sh" 1.2.3
    [ "$(cat .vendored/configs/git-semver.json)" = "curl:$RAW/v1.2.3/templates/config.json" ]
    [[ "$output" == *"Created .vendored/configs/git-semver.json"* ]]
}

@test "keeps an existing config" {
    mkdir -p .vendored/configs
    echo '{"mine": true}' > .vendored/configs/git-semver.json
    run bash "$ROOT/install.sh" 1.2.3
    [ "$(cat .vendored/configs/git-semver.json)" = '{"mine": true}' ]
    [[ "$output" != *"Created .vendored/configs"* ]]
}

@test "installs the config schema into the manifests" {
    run bash "$ROOT/install.sh" 1.2.3
    [ "$(cat .vendored/manifests/git-semver.schema)" = "curl:$RAW/v1.2.3/templates/config.schema" ]
}

@test "a core script that cannot be downloaded fails the install" {
    export CURL_FAIL=/release
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -ne 0 ]
    [[ "$output" != *"Done!"* ]]
}

@test "writes the manifest of installed files when VENDOR_MANIFEST is set" {
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/manifest"
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [ "$(cat "$VENDOR_MANIFEST")" = ".vendored/pkg/git-semver/git-semver
.vendored/pkg/git-semver/release
.vendored/pkg/git-semver/git-host.requires.json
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

@test "with VENDOR_CHECKOUT, files are copied from the checkout: no curl, no gh" {
    gh_stub
    export GH_TOKEN=t
    export VENDOR_CHECKOUT="$ROOT"
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/manifest"
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/pkg/git-semver/git-semver)" = "$(cat "$ROOT/git-semver")" ]
    [ "$(cat .vendored/pkg/git-semver/git-host.requires.json)" = "$(cat "$ROOT/git-host.requires.json")" ]
    [ "$(cat .vendored/manifests/git-semver.schema)" = "$(cat "$ROOT/templates/config.schema")" ]
    grep -qxF .vendored/pkg/git-semver/git-host.requires.json "$VENDOR_MANIFEST"
    not_logged "curl "
    not_logged "gh "
}

@test "installs git-host.requires.json next to the tool" {
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/pkg/git-semver/git-host.requires.json)" = "curl:$RAW/v1.2.3/git-host.requires.json" ]
}

@test "a file missing from VENDOR_CHECKOUT fails the install, naming it" {
    mkdir -p "$BATS_TEST_TMPDIR/checkout"
    cp "$ROOT/git-semver" "$BATS_TEST_TMPDIR/checkout/"
    export VENDOR_CHECKOUT="$BATS_TEST_TMPDIR/checkout"
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -ne 0 ]
    [[ "$output" == *"Error: release not found in the vendor checkout"* ]]
    not_logged "curl "
}
