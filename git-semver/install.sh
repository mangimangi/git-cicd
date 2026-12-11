#!/bin/bash
# git-semver/install.sh - Install or update git-semver in a project: the
# installer of the package git-semver of mangimangi/git-cicd
#
# git-semver is the package git-semver/ of mangimangi/git-cicd, released as
# the tags git-semver/vX.Y.Z of that repository. git-vendored (0.4.0 or
# later) runs this installer for the vendor address
# mangimangi/git-cicd:git-semver, as `bash <checkout>/git-semver/install.sh
# <version>`, with VENDOR_CHECKOUT set to the checkout.
#
# Usage:
#   install.sh <version>
#
# The version is given as git-semver/vX.Y.Z (the package's tag), vX.Y.Z or
# X.Y.Z, or as a 40-character commit id (an override installs one); anything
# else, another package's tag among it, is refused naming what was given. It
# is checked, never glued onto: the tag a download reads is git-semver/vX.Y.Z
# (or the commit), and the version recorded X.Y.Z (or the commit).
#
# Environment:
#   VENDOR_REF         - Version to install (falls back to positional $1)
#   VENDOR_PACKAGE     - Set by git-vendored for a package vendor: the
#                        package, which must be git-semver
#   VENDOR_REPO        - owner/repo to download from when no VENDOR_CHECKOUT
#                        is given (falls back to mangimangi/git-cicd)
#   VENDOR_INSTALL_DIR - Where to install code files (required;
#                        .vendored/pkg/git-semver under git-vendored)
#   VENDOR_MANIFEST    - Path to write installed file manifest (optional)
#   VENDOR_CHECKOUT    - A checkout of the repository at the version (its
#                        root; optional, set by git-vendored): files are
#                        copied from its git-semver/ (no gh, no curl)
#   GH_TOKEN           - Without VENDOR_CHECKOUT: used for gh api downloads
#                        (required for private repos). Falls back to curl
#                        for public repos when not set.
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
SEMVER='[0-9]+\.[0-9]+\.[0-9]+'
NAME='[a-uw-z0-9][a-z0-9._-]*'  # not v...: a v glued onto a tag (vgit-semver/v0.6.0) is no tag
GIVEN="${VENDOR_REF:-${1:?Usage: install.sh <version>}}"
# git-vendored before 0.4.0 passes a package's tag <name>/vX.Y.Z as $1 and
# v<tag> as VENDOR_REF (vgit-semver/v0.6.0, not a ref): the tag is $1
if [ "${VENDOR_REF:-}" = "v${1:-}" ] && [[ "${1:-}" =~ ^$NAME/v$SEMVER$ ]]; then
    GIVEN="$1"
fi
# TAG: the tag (or commit) of the repository to install from; VERSION: what
# is recorded. Both checked, never glued onto the string given.
if [[ "$GIVEN" =~ ^v?($SEMVER)$ ]]; then
    VERSION="${BASH_REMATCH[1]}"
    TAG="$PACKAGE/v$VERSION"
elif [[ "$GIVEN" =~ ^[0-9a-f]{40}$ ]]; then
    VERSION="$GIVEN"
    TAG="$GIVEN"  # a commit (git-vendored's override installs one)
elif [[ "$GIVEN" =~ ^($NAME)/v($SEMVER)$ ]]; then
    if [ "${BASH_REMATCH[1]}" != "$PACKAGE" ]; then
        echo "Error: install.sh was given '$GIVEN', a tag of the package ${BASH_REMATCH[1]}, not of $PACKAGE" >&2
        exit 1
    fi
    VERSION="${BASH_REMATCH[2]}"
    TAG="$GIVEN"
else
    echo "Error: install.sh was given '$GIVEN', which is neither a version (X.Y.Z or vX.Y.Z) nor a tag of $PACKAGE ($PACKAGE/vX.Y.Z) nor a commit id" >&2
    exit 1
fi
if [ -n "${VENDOR_PACKAGE:-}" ] && [ "$VENDOR_PACKAGE" != "$PACKAGE" ]; then
    echo "Error: install.sh is $PACKAGE's installer, but VENDOR_PACKAGE is '$VENDOR_PACKAGE'" >&2
    exit 1
fi
SEMVER_REPO="${VENDOR_REPO:-mangimangi/git-cicd}"
INSTALL_DIR="${VENDOR_INSTALL_DIR:?VENDOR_INSTALL_DIR is required}"

# File helper - a path of the package (relative to git-semver/ of the
# repository): copied from VENDOR_CHECKOUT when it is a directory, else
# downloaded at $TAG: gh api when GH_TOKEN is set, curl otherwise
fetch_file() {
    local repo_path="$PACKAGE/$1"
    local dest="$2"
    local ref="$TAG"

    if [ -n "${VENDOR_CHECKOUT:-}" ] && [ -d "$VENDOR_CHECKOUT" ]; then
        if [ ! -f "$VENDOR_CHECKOUT/$repo_path" ]; then
            echo "Error: $repo_path not found in the vendor checkout" >&2
            return 1
        fi
        cat "$VENDOR_CHECKOUT/$repo_path" > "$dest"
    elif [ -n "${GH_TOKEN:-}" ] && command -v gh &>/dev/null; then
        gh api "repos/$SEMVER_REPO/contents/$repo_path?ref=$ref" --jq '.content' | base64 -d > "$dest"
    else
        local base="https://raw.githubusercontent.com/$SEMVER_REPO"
        if [[ "$ref" =~ ^[0-9a-f]{40}$ ]]; then
            curl -fsSL "$base/$ref/$repo_path" -o "$dest"
        else
            curl -fsSL "$base/refs/tags/$ref/$repo_path" -o "$dest"
        fi
    fi
}

echo "Installing git-semver v$VERSION from $SEMVER_REPO"

INSTALLED_FILES=()

# Create directories
mkdir -p "$INSTALL_DIR" .vendored/configs

# Download core scripts
echo "Downloading git-semver..."
fetch_file "git-semver" "$INSTALL_DIR/git-semver"
chmod +x "$INSTALL_DIR/git-semver"
INSTALLED_FILES+=("$INSTALL_DIR/git-semver")

fetch_file "release" "$INSTALL_DIR/release"
chmod +x "$INSTALL_DIR/release"
INSTALLED_FILES+=("$INSTALL_DIR/release")

# What git-semver requires of its host, read by `git-host check`
fetch_file "git-host.requires.json" "$INSTALL_DIR/git-host.requires.json"
INSTALLED_FILES+=("$INSTALL_DIR/git-host.requires.json")

# The git-cicd jobs git-semver ships (README, "The jobs git-semver ships")
fetch_file "templates/jobs.json" "$INSTALL_DIR/jobs.json"
INSTALLED_FILES+=("$INSTALL_DIR/jobs.json")

# Clean up old script names from prior versions
rm -f "$INSTALL_DIR/bump-and-release" "$INSTALL_DIR/semver"

echo "Installed git-semver v$VERSION"

# config - only create if missing (preserves user settings)
if [ ! -f .vendored/configs/git-semver.json ]; then
    fetch_file "templates/config.json" ".vendored/configs/git-semver.json"
    echo "Created .vendored/configs/git-semver.json (configure your file patterns!)"
fi

# Install config schema for vendor audit validation
mkdir -p .vendored/manifests
fetch_file "templates/config.schema" ".vendored/manifests/git-semver.schema"
INSTALLED_FILES+=(".vendored/manifests/git-semver.schema")

# Write manifest when requested by the framework
# (only files that are on disk: the manifest never lists an absent file).
if [ -n "${VENDOR_MANIFEST:-}" ]; then
    : > "$VENDOR_MANIFEST.tmp"
    for f in "${INSTALLED_FILES[@]}"; do
        if [ -e "$f" ]; then
            printf '%s\n' "$f" >> "$VENDOR_MANIFEST.tmp"
        fi
    done
    mv "$VENDOR_MANIFEST.tmp" "$VENDOR_MANIFEST"
fi

echo ""
echo "Done! git-semver v$VERSION installed."
