#!/bin/bash
# git-cicd/install.sh - Install or update git-cicd in a project
#
# Usage:
#   install.sh <version>
#
# Run by git-vendored: python3 .vendored/install mangimangi/git-cicd
#
# Environment:
#   VENDOR_REF         - Version to install (falls back to positional $1)
#   VENDOR_REPO        - Source repo (falls back to mangimangi/git-cicd)
#   VENDOR_INSTALL_DIR - Where to install code files (required;
#                        .vendored/pkg/git-cicd under git-vendored)
#   VENDOR_MANIFEST    - Path to write installed file manifest (optional)
#   VENDOR_CHECKOUT    - A checkout of the vendor at the version (optional;
#                        set by git-vendored): files are copied from it, and
#                        nothing is downloaded
#   GH_TOKEN           - Used for gh api downloads (required for private repos).
#                        Falls back to curl for public repos when not set.
#
# Behavior:
#   - Always updates: git-cicd (the tool), git-host.requires.json (what
#     git-cicd requires of its host, read by `git-host check`) and the
#     workflow templates (templates/workflows/<trigger>.yml) under
#     VENDOR_INSTALL_DIR, and the config schema
#   - Preserves .vendored/configs/git-cicd.json (only creates if missing; a
#     new config lists .github/workflows/git-cicd-*.yml as allowed, so the
#     vendor check lets a pull request regenerate every per-trigger workflow,
#     the ones still to come included)
#   - Always (re)generates the workflows from the config: one per trigger
#     (.github/workflows/git-cicd-<trigger>.yml) and one per job that allows
#     manual runs (.github/workflows/git-cicd-manual-<job>.yml), and removes
#     every git-cicd workflow the config does not generate, among them the
#     single git-cicd-manual.yml of 0.4 and earlier and the single
#     git-cicd.yml before the per-trigger files, so the install pull request
#     carries the new set. The generated workflows match
#     .github/workflows/git-cicd-*.yml and are the repository's to commit
#     (allowed, never protected), so they are not in the manifest: it lists
#     only what git-cicd owns, the tool, its templates and the schema
#
set -euo pipefail

VERSION="${VENDOR_REF:-${1:?Usage: install.sh <version>}}"
VERSION="${VERSION#v}"  # strip v prefix if present (VENDOR_REF includes it)
REPO="${VENDOR_REPO:-mangimangi/git-cicd}"
INSTALL_DIR="${VENDOR_INSTALL_DIR:?VENDOR_INSTALL_DIR is required}"

CONFIG=".vendored/configs/git-cicd.json"
# The templates, one per trigger (see WORKFLOWS in git-cicd); manual.yml is
# rendered once per job that allows manual runs.
TRIGGERS=(open merge cron manual)

# File helper - copies from VENDOR_CHECKOUT when git-vendored gave one, else
# downloads: gh api when GH_TOKEN is set, curl otherwise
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
        gh api "repos/$REPO/contents/$repo_path?ref=$ref" --jq '.content' | base64 -d > "$dest"
    else
        local base="https://raw.githubusercontent.com/$REPO"
        curl -fsSL "$base/$ref/$repo_path" -o "$dest"
    fi
}

echo "Installing git-cicd v$VERSION from $REPO"

INSTALLED_FILES=()

mkdir -p "$INSTALL_DIR/templates/workflows" .vendored/configs .vendored/manifests .github/workflows

# Code - always updated
echo "Downloading git-cicd..."
fetch_file "git-cicd" "$INSTALL_DIR/git-cicd"
chmod +x "$INSTALL_DIR/git-cicd"
INSTALLED_FILES+=("$INSTALL_DIR/git-cicd")

# What git-cicd requires of its host, next to the tool (git-host check reads
# it; git-cicd itself never does)
fetch_file "git-host.requires.json" "$INSTALL_DIR/git-host.requires.json"
INSTALLED_FILES+=("$INSTALL_DIR/git-host.requires.json")

# Templates of earlier versions, replaced by templates/workflows/
rm -f "$INSTALL_DIR/templates/workflow.yml"
for trigger in "${TRIGGERS[@]}"; do
    fetch_file "templates/workflows/$trigger.yml" \
        "$INSTALL_DIR/templates/workflows/$trigger.yml"
    INSTALLED_FILES+=("$INSTALL_DIR/templates/workflows/$trigger.yml")
done

# Config - only created if missing (user-owned; not listed in the manifest)
if [ ! -f "$CONFIG" ]; then
    fetch_file "templates/config.json" "$CONFIG"
    echo "Created $CONFIG (declare your jobs, then run $INSTALL_DIR/git-cicd generate)"
fi

# Config schema for vendor audit validation
fetch_file "templates/config.schema" ".vendored/manifests/git-cicd.schema"
INSTALLED_FILES+=(".vendored/manifests/git-cicd.schema")

# Workflows - regenerated on every install from the config (generate also
# removes every git-cicd workflow it no longer generates: the single
# git-cicd-manual.yml and git-cicd.yml of earlier versions, and the manual
# workflow of a job that no longer allows manual runs). They are the
# repository's to commit, not git-cicd's, so they stay out of the manifest.
python3 "$INSTALL_DIR/git-cicd" generate

# Write manifest when requested by the framework
if [ -n "${VENDOR_MANIFEST:-}" ]; then
    printf '%s\n' "${INSTALLED_FILES[@]}" > "$VENDOR_MANIFEST"
fi

echo ""
echo "Done! git-cicd v$VERSION installed."
