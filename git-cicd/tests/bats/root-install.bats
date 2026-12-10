#!/usr/bin/env bats
# The repository's root install.sh (the installer of a root vendor of
# mangimangi/git-cicd, from before git-cicd was a package): it runs
# git-cicd/install.sh of the same checkout with the same arguments and
# environment, and says on stderr that the install now follows the package.

bats_require_minimum_version 1.5.0
load helper

HANDOVER="git-cicd: this install now follows the git-cicd package (mangimangi/git-cicd:git-cicd)"

setup() {
    common_setup
    CHECKOUT="$BATS_TEST_TMPDIR/checkout"
    mkdir -p "$CHECKOUT/git-cicd"
    cp "$REPO_ROOT/install.sh" "$CHECKOUT/install.sh"
    # the package's installer: logs its argv and VENDOR_* environment
    fake_installer "$CHECKOUT/git-cicd/install.sh"
}

# fake_installer <path>: a bash script that logs `call <path>`, its argv and
# its VENDOR_*/GH_TOKEN environment, and exits $FAKE_EXIT (0).
fake_installer() {
    cat > "$1" <<'SH'
echo "call $0" >> "$LOG"
for arg in "$@"; do echo "arg $arg" >> "$LOG"; done
for key in $(compgen -e | sort); do
    case "$key" in VENDOR_*|GH_TOKEN) echo "env $key=${!key}" >> "$LOG" ;; esac
done
exit "${FAKE_EXIT:-0}"
SH
}

@test "it runs the package installer of VENDOR_CHECKOUT with the same args and env" {
    export VENDOR_CHECKOUT="$CHECKOUT" VENDOR_REF=v0.6.0 \
        VENDOR_REPO=mangimangi/git-cicd VENDOR_INSTALL_DIR=.vendored/pkg/git-cicd \
        VENDOR_MANIFEST="$BATS_TEST_TMPDIR/manifest" GH_TOKEN=t
    run --separate-stderr bash "$CHECKOUT/install.sh" 0.6.0 extra
    [ "$status" -eq 0 ]
    [ "$stderr" = "$HANDOVER" ]
    grep -qx "call $CHECKOUT/git-cicd/install.sh" "$LOG"
    [ "$(args)" = "$(printf '%s\n' 0.6.0 extra)" ]
    [ "$(env_of VENDOR_CHECKOUT)" = "$CHECKOUT" ]
    [ "$(env_of VENDOR_REF)" = v0.6.0 ]
    [ "$(env_of VENDOR_REPO)" = mangimangi/git-cicd ]
    [ "$(env_of VENDOR_INSTALL_DIR)" = .vendored/pkg/git-cicd ]
    [ "$(env_of VENDOR_MANIFEST)" = "$BATS_TEST_TMPDIR/manifest" ]
    [ "$(env_of GH_TOKEN)" = t ]
}

@test "VENDOR_CHECKOUT wins over the script's own directory" {
    other="$BATS_TEST_TMPDIR/other"
    mkdir -p "$other/git-cicd"
    fake_installer "$other/git-cicd/install.sh"
    VENDOR_CHECKOUT="$other" run bash "$CHECKOUT/install.sh" 0.6.0
    [ "$status" -eq 0 ]
    grep -qx "call $other/git-cicd/install.sh" "$LOG"
    ! grep -q "call $CHECKOUT/" "$LOG"
}

@test "without VENDOR_CHECKOUT the installer beside the script runs" {
    run --separate-stderr bash "$CHECKOUT/install.sh" v0.6.0
    [ "$status" -eq 0 ]
    [ "$stderr" = "$HANDOVER" ]
    grep -qx "call $CHECKOUT/git-cicd/install.sh" "$LOG"
    [ "$(args)" = v0.6.0 ]
    ! has_env VENDOR_CHECKOUT
}

@test "the package installer's failure is the install's" {
    FAKE_EXIT=3 VENDOR_CHECKOUT="$CHECKOUT" run bash "$CHECKOUT/install.sh" 0.6.0
    [ "$status" -eq 3 ]
}

@test "a checkout without the package installer fails loudly" {
    rm "$CHECKOUT/git-cicd/install.sh"
    VENDOR_CHECKOUT="$CHECKOUT" run --separate-stderr bash "$CHECKOUT/install.sh" 0.6.0
    [ "$status" -eq 1 ]
    [ "$stderr" = "Error: git-cicd/install.sh not found in the vendor checkout" ]
    [ -z "$(logged)" ]
}

@test "with no checkout it downloads the package installer at the release's tag with gh" {
    alone="$BATS_TEST_TMPDIR/alone"
    mkdir -p "$alone"
    cp "$REPO_ROOT/install.sh" "$alone/install.sh"
    # gh api repos/<repo>/contents/<path>?ref=<ref> --jq .content
    cat > "$STUBS/gh" <<SH
#!/bin/bash
echo "gh \$2" >> "\$LOG"
base64 -w0 "$CHECKOUT/git-cicd/install.sh"
SH
    chmod +x "$STUBS/gh"
    stub curl 22
    GH_TOKEN=t VENDOR_REF=v0.6.0 run --separate-stderr bash "$alone/install.sh" 0.6.0
    [ "$status" -eq 0 ]
    [ "$stderr" = "$HANDOVER" ]
    grep -qx "gh repos/mangimangi/git-cicd/contents/git-cicd/install.sh?ref=v0.6.0" "$LOG"
    # the package's installer is given the checked tag
    [ "$(args)" = v0.6.0 ]
    [ "$(env_of VENDOR_REF)" = v0.6.0 ]
    ! grep -q "call curl" "$LOG"
}

@test "with no checkout and no token it downloads the package installer with curl" {
    alone="$BATS_TEST_TMPDIR/alone"
    mkdir -p "$alone"
    cp "$REPO_ROOT/install.sh" "$alone/install.sh"
    # curl -fsSL <url> -o <dest>
    cat > "$STUBS/curl" <<SH
#!/bin/bash
echo "curl \$2" >> "\$LOG"
cp "$CHECKOUT/git-cicd/install.sh" "\$4"
SH
    chmod +x "$STUBS/curl"
    VENDOR_REPO=owner/fork run --separate-stderr bash "$alone/install.sh" 0.6.0
    [ "$status" -eq 0 ]
    grep -qx "curl https://raw.githubusercontent.com/owner/fork/refs/tags/v0.6.0/git-cicd/install.sh" "$LOG"
    [ "$(env_of VENDOR_REPO)" = owner/fork ]
}
