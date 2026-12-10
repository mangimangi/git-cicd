#!/bin/bash
# git-semver/install.sh - Install or update git-semver in a project
#
# Usage:
#   install.sh <version>
#
# Environment:
#   VENDOR_REF        - Version to install (falls back to positional $1)
#   VENDOR_REPO       - Source repo (falls back to mangimangi/git-semver)
#   VENDOR_INSTALL_DIR - Where to install code files
#   VENDOR_MANIFEST   - Path to write installed file manifest (optional)
#   VENDOR_CHECKOUT   - Vendor checkout at the version (optional): when it is a
#                        directory, files are copied from it (no gh, no curl)
#   GH_TOKEN          - Used for gh api downloads (required for private repos).
#                        Falls back to curl for public repos when not set.
#
# Behavior:
#   - Always updates: git-semver (core script), release, git-host.requires.json
#     and the config schema (.vendored/manifests/git-semver.schema)
#   - Preserves .vendored/configs/git-semver.json (only creates if missing,
#     from templates/config.json)
#
set -euo pipefail

VERSION="${VENDOR_REF:-${1:?Usage: install.sh <version>}}"
VERSION="${VERSION#v}"  # strip v prefix if present (VENDOR_REF includes it)
SEMVER_REPO="${VENDOR_REPO:-mangimangi/git-semver}"
INSTALL_DIR="${VENDOR_INSTALL_DIR:?VENDOR_INSTALL_DIR is required}"

# File download helper - copies from VENDOR_CHECKOUT when it is a directory,
# else uses gh api when GH_TOKEN is set, curl otherwise
fetch_file() {
    local repo_path="$1"
    local dest="$2"
    local ref="${3:-v$VERSION}"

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
        curl -fsSL "$base/$ref/$repo_path" -o "$dest"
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
