#!/bin/bash
# git-semver/install.sh - Install or update git-semver in a project: the
# installer of the package git-semver of mangimangi/git-cicd
#
# Usage:
#   install.sh <version>
#
# git-vendored runs it, from the root of the project, for
# `.vendored/install mangimangi/git-cicd:git-semver`. It needs the checkout
# git-vendored hands it and nothing else: no network, no token.
#
# The version is git-semver/vX.Y.Z (the package's tag), vX.Y.Z, X.Y.Z or a
# 40-character commit id (an override installs one). Anything else, another
# package's tag among it, is refused naming what was given.
#
# Environment (git-vendored sets it):
#   VENDOR_CHECKOUT    - The repository checked out at the version (its root,
#                        required): every file is copied from its git-semver/
#   VENDOR_REF         - The version (falls back to $1)
#   VENDOR_PACKAGE     - The package, which must be git-semver when set
#   VENDOR_INSTALL_DIR - Where the code goes (required;
#                        .vendored/pkg/git-semver)
#   VENDOR_MANIFEST    - Where to write the list of installed files (optional)
#
# Behavior:
#   - Always updates: git-semver (core script), release, git-host.requires.json,
#     jobs.json (the git-cicd jobs git-semver ships, check-version and
#     release, which a repository takes with an include line) and the config
#     schema (.vendored/manifests/git-semver.schema)
#   - Preserves .vendored/configs/git-semver.json (only creates if missing,
#     from templates/config.json, which holds the default config and the
#     registry git-semver ships: repo mangimangi/git-cicd, package git-semver)
#
set -euo pipefail

PACKAGE=git-semver
USAGE="Usage: install.sh <version>"
RUN_WITH=".vendored/install mangimangi/git-cicd:$PACKAGE"

# ── The same in every install.sh of mangimangi/git-cicd ──────────────────

SEMVER='[0-9]+\.[0-9]+\.[0-9]+'
NAME='[a-uw-z0-9][a-z0-9._-]*'  # not v...: a v glued onto a tag (vname/v0.6.0) is no tag
GIVEN="${VENDOR_REF:-${1:?$USAGE}}"
# VERSION: X.Y.Z, or the commit id given
if [[ "$GIVEN" =~ ^(v|$PACKAGE/v)?($SEMVER)$ ]]; then
    VERSION="${BASH_REMATCH[2]}"
elif [[ "$GIVEN" =~ ^[0-9a-f]{40}$ ]]; then
    VERSION="$GIVEN"
elif [[ "$GIVEN" =~ ^($NAME)/v$SEMVER$ ]]; then
    echo "Error: install.sh was given '$GIVEN', a tag of the package ${BASH_REMATCH[1]}, not of $PACKAGE" >&2
    exit 1
else
    echo "Error: install.sh was given '$GIVEN', which is neither a version (X.Y.Z or vX.Y.Z) nor a tag of $PACKAGE ($PACKAGE/vX.Y.Z) nor a commit id" >&2
    exit 1
fi
if [ "${VENDOR_PACKAGE:-$PACKAGE}" != "$PACKAGE" ]; then
    echo "Error: install.sh is $PACKAGE's installer, but VENDOR_PACKAGE is '$VENDOR_PACKAGE'" >&2
    exit 1
fi
if [ ! -d "${VENDOR_CHECKOUT:-}" ]; then
    echo "Error: VENDOR_CHECKOUT is '${VENDOR_CHECKOUT:-}', not a directory: install.sh copies from a checkout of its repository. Run it with: $RUN_WITH" >&2
    exit 1
fi

INSTALLED_FILES=()  # the manifest

# copy_file <path in the package> <destination>: copy a file from the
# checkout. Its content only: the mode is the default one.
copy_file() {
    local src="$VENDOR_CHECKOUT/$PACKAGE/$1"
    if [ -L "$src" ] || [ ! -f "$src" ]; then
        echo "Error: $PACKAGE/$1 not found in the vendor checkout" >&2
        return 1
    fi
    mkdir -p "$(dirname "$2")"
    cat "$src" > "$2"
}

# fetch_file <path in the package> <destination> [+x]: copy a file, make it
# executable with +x, and list it in the manifest.
fetch_file() {
    copy_file "$1" "$2"
    if [ "${3:-}" = "+x" ]; then
        chmod +x "$2"
    fi
    INSTALLED_FILES+=("$2")
}

write_manifest() {
    if [ -n "${VENDOR_MANIFEST:-}" ]; then
        printf '%s\n' "${INSTALLED_FILES[@]}" > "$VENDOR_MANIFEST"
    fi
}

# ── What this one installs ───────────────────────────────────────────────

INSTALL_DIR="${VENDOR_INSTALL_DIR:?VENDOR_INSTALL_DIR is required}"
CONFIG=.vendored/configs/git-semver.json

echo "Installing $PACKAGE v$VERSION"

# Code - always updated
fetch_file "git-semver" "$INSTALL_DIR/git-semver" +x
fetch_file "release" "$INSTALL_DIR/release" +x

# What git-semver requires of its host, read by `git-cicd workspace check`
fetch_file "git-host.requires.json" "$INSTALL_DIR/git-host.requires.json"

# The git-cicd jobs git-semver ships (docs/jobs.md)
fetch_file "templates/jobs.json" "$INSTALL_DIR/jobs.json"

# Config - only created if missing (user-owned; not listed in the manifest)
if [ ! -f "$CONFIG" ]; then
    copy_file "templates/config.json" "$CONFIG"
    echo "Created $CONFIG (configure your file patterns!)"
fi

# Config schema for vendor audit validation
fetch_file "templates/config.schema" ".vendored/manifests/git-semver.schema"

write_manifest

echo ""
echo "Done! $PACKAGE v$VERSION installed."
