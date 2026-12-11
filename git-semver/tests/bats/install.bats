#!/usr/bin/env bats
# Tests of install.sh: what it downloads, from where, what it keeps, and the
# manifest it writes.

load helpers

# curl -fsSL URL -o DEST writes "curl:URL"; a URL matching $CURL_FAIL fails.
# gh api repos/R/contents/P?ref=REF --jq .content prints "gh:P?ref=REF", base64.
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

RAW=https://raw.githubusercontent.com/mangimangi/git-cicd
# The package's files at its tag: <repo>/refs/tags/git-semver/vX.Y.Z/git-semver/<path>
AT=refs/tags/git-semver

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
    [[ "$output" == *"Installing git-semver v1.2.3 from mangimangi/git-cicd"* ]]
    [ "$(cat .vendored/pkg/git-semver/git-semver)" = "curl:$RAW/$AT/v1.2.3/git-semver/git-semver" ]
    [ "$(cat .vendored/pkg/git-semver/release)" = "curl:$RAW/$AT/v1.2.3/git-semver/release" ]
    [ -x .vendored/pkg/git-semver/git-semver ] && [ -x .vendored/pkg/git-semver/release ]
    [[ "$output" == *"Done! git-semver v1.2.3 installed."* ]]
}

@test "VENDOR_REF wins over the argument and loses its v prefix" {
    export VENDOR_REF=v2.0.0
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/pkg/git-semver/release)" = "curl:$RAW/$AT/v2.0.0/git-semver/release" ]
}

@test "a v prefix on the argument is stripped" {
    run bash "$ROOT/install.sh" v1.2.3
    [[ "$output" == *"Installing git-semver v1.2.3 from"* ]]
}

@test "the package's tag is taken as given" {
    run bash "$ROOT/install.sh" git-semver/v1.2.3
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installing git-semver v1.2.3 from mangimangi/git-cicd"* ]]
    [ "$(cat .vendored/pkg/git-semver/release)" = "curl:$RAW/$AT/v1.2.3/git-semver/release" ]
}

@test "git-vendored's package handover (VENDOR_PACKAGE, VENDOR_REF the tag) installs the tag" {
    export VENDOR_PACKAGE=git-semver VENDOR_REF=git-semver/v1.2.3
    run bash "$ROOT/install.sh" git-semver/v1.2.3
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/pkg/git-semver/release)" = "curl:$RAW/$AT/v1.2.3/git-semver/release" ]
}

@test "git-vendored before 0.4.0 (VENDOR_REF v<tag>, the tag in \$1) installs the tag" {
    export VENDOR_REF=vgit-semver/v1.2.3
    run bash "$ROOT/install.sh" git-semver/v1.2.3
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installing git-semver v1.2.3 from"* ]]
}

@test "a commit id is installed at that commit" {
    sha=0123456789abcdef0123456789abcdef01234567
    run bash "$ROOT/install.sh" "$sha"
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/pkg/git-semver/release)" = "curl:$RAW/$sha/git-semver/release" ]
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

@test "VENDOR_REPO picks the source repository" {
    export VENDOR_REPO=someone/fork
    run bash "$ROOT/install.sh" 1.2.3
    [ "$(cat .vendored/pkg/git-semver/git-semver)" = "curl:https://raw.githubusercontent.com/someone/fork/$AT/v1.2.3/git-semver/git-semver" ]
}

@test "downloads with gh api when GH_TOKEN is set and gh exists" {
    gh_stub
    export GH_TOKEN=t
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    logged "gh api repos/mangimangi/git-cicd/contents/git-semver/git-semver?ref=git-semver/v1.2.3 --jq .content"
    [ "$(cat .vendored/pkg/git-semver/git-semver)" = "gh:git-semver/git-semver?ref=git-semver/v1.2.3" ]
    not_logged "curl "
}

@test "falls back to curl when GH_TOKEN is set but gh is missing" {
    export GH_TOKEN=t
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/pkg/git-semver/git-semver)" = "curl:$RAW/$AT/v1.2.3/git-semver/git-semver" ]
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
    [ "$(cat .vendored/configs/git-semver.json)" = "curl:$RAW/$AT/v1.2.3/git-semver/templates/config.json" ]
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
    [ "$(cat .vendored/manifests/git-semver.schema)" = "curl:$RAW/$AT/v1.2.3/git-semver/templates/config.schema" ]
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

@test "with VENDOR_CHECKOUT, files are copied from the checkout: no curl, no gh" {
    gh_stub
    export GH_TOKEN=t
    export VENDOR_CHECKOUT="$(dirname "$ROOT")"  # the repository holding git-semver/
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/manifest"
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/pkg/git-semver/git-semver)" = "$(cat "$ROOT/git-semver")" ]
    [ "$(cat .vendored/pkg/git-semver/git-host.requires.json)" = "$(cat "$ROOT/git-host.requires.json")" ]
    [ "$(cat .vendored/manifests/git-semver.schema)" = "$(cat "$ROOT/templates/config.schema")" ]
    grep -qxF .vendored/pkg/git-semver/git-host.requires.json "$VENDOR_MANIFEST"
    [ "$(cat .vendored/pkg/git-semver/jobs.json)" = "$(cat "$ROOT/templates/jobs.json")" ]
    grep -qxF .vendored/pkg/git-semver/jobs.json "$VENDOR_MANIFEST"
    not_logged "curl "
    not_logged "gh "
}

@test "installs git-host.requires.json next to the tool" {
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/pkg/git-semver/git-host.requires.json)" = "curl:$RAW/$AT/v1.2.3/git-semver/git-host.requires.json" ]
}

@test "installs jobs.json, the git-cicd jobs git-semver ships, next to the tool" {
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/pkg/git-semver/jobs.json)" = "curl:$RAW/$AT/v1.2.3/git-semver/templates/jobs.json" ]
}

@test "a file missing from VENDOR_CHECKOUT fails the install, naming it" {
    mkdir -p "$BATS_TEST_TMPDIR/checkout/git-semver"
    cp "$ROOT/git-semver" "$BATS_TEST_TMPDIR/checkout/git-semver/"
    export VENDOR_CHECKOUT="$BATS_TEST_TMPDIR/checkout"
    run bash "$ROOT/install.sh" 1.2.3
    [ "$status" -ne 0 ]
    [[ "$output" == *"Error: git-semver/release not found in the vendor checkout"* ]]
    not_logged "curl "
}
