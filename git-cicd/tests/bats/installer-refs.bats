#!/usr/bin/env bats
# The installer git-cicd/install.sh given each form of version an installer
# hands it: a bare version, the package's tag, a commit, another package's
# tag, and strings that are none of these. With and without VENDOR_CHECKOUT,
# with and without a token. Stub gh and curl on PATH log
# the ref and path asked for and serve files from a local copy of this
# checkout at the tags the test declares (TAGS); any other ref is a 404.
# Nothing reads a real token or the network.

bats_require_minimum_version 1.5.0
load helper

INSTALL_DIR=.vendored/pkg/git-cicd
# the tags of the repository in this world, and a commit of it (an override)
COMMIT=cb2e1390f1b6ee9794099ac81360744f73114f81
TAGS="git-cicd/v0.6.0 git-cicd/v0.6.1 git-vendored/v0.5.0 git-semver/v0.6.0 $COMMIT"

setup() {
    common_setup
    export TAGS
    # MIRROR: a local copy of this checkout (the package)
    MIRROR="$BATS_TEST_TMPDIR/mirror"
    mkdir -p "$MIRROR/git-cicd/templates"
    cp "$ROOT/install.sh" "$ROOT/VERSION" "$ROOT/git-cicd" \
        "$ROOT/git-host.requires.json" "$MIRROR/git-cicd/"
    cp -r "$ROOT/templates/." "$MIRROR/git-cicd/templates/"
    export MIRROR
    VERSION="$(cat "$ROOT/VERSION")"
    # ALONE: the installer downloaded by itself (no checkout beside it)
    ALONE="$BATS_TEST_TMPDIR/alone"
    mkdir -p "$ALONE"
    cp "$ROOT/install.sh" "$ALONE/install.sh"

    # gh api repos/<repo>/contents/<path>?ref=<ref> --jq .content
    cat > "$STUBS/gh" <<'SH'
#!/bin/bash
spec="${2#repos/mangimangi/git-cicd/contents/}"
path="${spec%%\?ref=*}"
ref="${spec#*\?ref=}"
echo "ref $ref" >> "$LOG"
echo "path $path" >> "$LOG"
for tag in $TAGS; do
    if [ "$tag" = "$ref" ]; then
        base64 -w0 "$MIRROR/$path"
        exit 0
    fi
done
echo "gh: No commit found for the ref $ref (HTTP 404)" >&2
exit 1
SH
    # curl -fsSL https://raw.githubusercontent.com/<repo>/refs/tags/<tag>/<path> -o <dest>
    # (a commit: .../<repo>/<commit>/<path>)
    cat > "$STUBS/curl" <<'SH'
#!/bin/bash
rest="${2#https://raw.githubusercontent.com/mangimangi/git-cicd/}"
case "$rest" in
    refs/tags/*) rest="${rest#refs/tags/}" ;;
    *) TAGS="$(echo "$TAGS" | tr ' ' '\n' | grep -E '^[0-9a-f]{40}$')" ;;
esac
for tag in $TAGS; do
    case "$rest" in
        "$tag"/*)
            echo "ref $tag" >> "$LOG"
            echo "path ${rest#"$tag"/}" >> "$LOG"
            cp "$MIRROR/${rest#"$tag"/}" "$4"
            exit 0 ;;
    esac
done
echo "ref ? $2" >> "$LOG"
exit 22
SH
    chmod +x "$STUBS/gh" "$STUBS/curl"
    export VENDOR_INSTALL_DIR="$INSTALL_DIR"
}

# run_installer <checkout|alone> <token|none> [VAR=value...] -- [args...]
run_installer() {
    local where="$1" token="$2" script
    shift 2
    local envs=()
    while [ "$#" -gt 0 ] && [ "$1" != "--" ]; do envs+=("$1"); shift; done
    shift
    rm -rf .vendored .github "$LOG"
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/manifest"
    rm -f "$VENDOR_MANIFEST"
    if [ "$where" = checkout ]; then
        envs+=("VENDOR_CHECKOUT=$MIRROR")
        script="$MIRROR/git-cicd/install.sh"
    else
        script="$ALONE/install.sh"
    fi
    [ "$token" = token ] && envs+=("GH_TOKEN=test-token")
    run --separate-stderr env "${envs[@]}" bash "$script" "$@"
}

# refs: the refs asked of gh or curl (one per line)
refs() {
    sed -n 's/^ref //p' "$LOG" 2>/dev/null | sort -u
}

# assert_installed <expected ref|->
assert_installed() {
    local ref="$1"
    if [ "$status" -ne 0 ]; then
        echo "status $status; stdout: $output; stderr: $stderr" >&2
        return 1
    fi
    # each ref asked for is a tag of this world, and the one expected
    local asked
    for asked in $(refs); do
        [[ " $TAGS " == *" $asked "* ]] || { echo "ref $asked is not a tag" >&2; return 1; }
    done
    [ "$(refs)" = "$( [ "$ref" = - ] || echo "$ref")" ] || { echo "refs: $(refs)" >&2; return 1; }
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
    # the version said is git-cicd's at that commit, not the string given
    [[ "$output" == "Installing git-cicd v$VERSION from mangimangi/git-cicd"* ]]
    [[ "$output" == *"Done! git-cicd v$VERSION installed." ]]
    [ -z "$stderr" ] || { echo "unexpected stderr: $stderr" >&2; return 1; }
}

# each <expected ref without a checkout> -- <env/args as run_installer>
# runs the installer with and without a checkout and a token
each() {
    local ref="$1" where token
    shift 2
    for where in checkout alone; do
        for token in token none; do
            echo "# $where $token: $*" >&2
            run_installer "$where" "$token" "$@"
            assert_installed "$([ "$where" = checkout ] && echo - || echo "$ref")"
        done
    done
}

# each_refused <version> <message>: refused in every way, asking for no ref
each_refused() {
    local where token
    for where in checkout alone; do
        for token in token none; do
            # an empty VENDOR_REF falls back to the argument
            run_installer "$where" "$token" "VENDOR_REF=$1" -- "$1"
            [ "$status" -ne 0 ] || { echo "$where $token accepted '$1'" >&2; return 1; }
            [[ "$stderr" == *"$2"* ]]
            [ -z "$(refs)" ]
            [ ! -e "$INSTALL_DIR/git-cicd" ]
        done
    done
}

@test "a bare version (v0.6.1, 0.6.1) installs from the package's tag" {
    each git-cicd/v0.6.1 -- VENDOR_REF=v0.6.1 -- 0.6.1
    each git-cicd/v0.6.1 -- -- 0.6.1
    each git-cicd/v0.6.0 -- -- v0.6.0
}

@test "the package's tag (git-cicd/v0.6.1), as git-vendored gives it, installs from it" {
    each git-cicd/v0.6.1 -- VENDOR_REF=git-cicd/v0.6.1 -- git-cicd/v0.6.1
}

@test "a full commit id (git-vendored's override) installs from that commit" {
    each "$COMMIT" -- VENDOR_REF="$COMMIT" -- "$COMMIT"
}

@test "another package's tag is refused, naming it" {
    each_refused git-vendored/v0.5.0 "Error: install.sh was given 'git-vendored/v0.5.0', a tag of the package git-vendored, not of git-cicd"
    each_refused git-semver/v0.6.0 "Error: install.sh was given 'git-semver/v0.6.0', a tag of the package git-semver, not of git-cicd"
}

@test "a string that is neither a version nor a tag fails, naming it, and asks for no ref" {
    local given
    for given in latest 1.2 vgit-cicd/v0.6.0 'git-cicd/v0.6.0/../x' \
        'v0.6.1;x' 'Git-Cicd/v0.6.1' '../v0.6.1' 'git-cicd/0.6.1' cb2e139 \
        "v$COMMIT" "${COMMIT^^}"; do
        each_refused "$given" "Error: install.sh was given '$given', which is neither a version (X.Y.Z or vX.Y.Z) nor a tag of git-cicd (git-cicd/vX.Y.Z) nor a commit id"
    done
    each_refused '' "Usage: install.sh <version>"
}

@test "token order: GITHUB_TOKEN, then GH_TOKEN, is the token gh is handed (git-vendored's order)" {
    sed -i '2i echo "$GH_TOKEN" >> "$LOG.token"' "$STUBS/gh"
    run_installer alone token GITHUB_TOKEN=gt -- 0.6.1
    [ "$status" -eq 0 ]
    [ "$(sort -u "$LOG.token")" = gt ]
    rm "$LOG.token"
    run_installer alone token -- 0.6.1
    [ "$status" -eq 0 ]
    [ "$(sort -u "$LOG.token")" = test-token ]
}

@test "a VERSION at the commit that is not a version fails the install" {
    echo "not-a-version" > "$MIRROR/git-cicd/VERSION"
    run_installer checkout none -- 0.6.1
    [ "$status" -eq 1 ]
    [[ "$stderr" == *"Error: git-cicd/VERSION at git-cicd/v0.6.1 is not a version: 'not-a-version'"* ]]
    [ ! -e "$INSTALL_DIR/git-cicd" ]
}
