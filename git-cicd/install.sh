#!/bin/bash
# git-cicd/install.sh - Install or update git-cicd in a project: the
# installer of the package git-cicd of mangimangi/git-cicd
#
# Usage:
#   install.sh <version>     (git-cicd/vX.Y.Z, vX.Y.Z or X.Y.Z; another
#                             package's tag <name>/vX.Y.Z is taken too)
#
# Run by git-vendored (0.4.0 or later) for the vendor address
# mangimangi/git-cicd:git-cicd, as `bash <checkout>/git-cicd/install.sh
# <version>`; the repository's root install.sh (an install made before
# git-cicd was a package) runs it too.
#
# Environment:
#   VENDOR_REF         - Version to install (falls back to positional $1):
#                        the package's tag git-cicd/vX.Y.Z, or vX.Y.Z, X.Y.Z.
#                        Another package's tag of the repository (an old
#                        git-vendored takes the repository's newest release,
#                        e.g. git-vendored/vX.Y.Z) installs git-cicd as it is
#                        at that commit, with a warning; git-vendored before
#                        0.4.0 sets VENDOR_REF to v<tag> and $1 to the tag,
#                        and the tag is taken. A full commit id (an override
#                        of git-vendored) is taken as given. Anything else
#                        fails: no ref is
#                        built from an unchecked string
#   VENDOR_REPO        - Source repo (falls back to mangimangi/git-cicd)
#   VENDOR_INSTALL_DIR - Where to install code files (required;
#                        .vendored/pkg/git-cicd under git-vendored)
#   VENDOR_MANIFEST    - Path to write installed file manifest (optional)
#   VENDOR_CHECKOUT    - A checkout of the repository at the version (the
#                        repository's root; optional, set by git-vendored):
#                        files are copied from its git-cicd/, and nothing is
#                        downloaded
#   GH_TOKEN           - Used for gh api downloads (required for private repos).
#                        Falls back to curl for public repos when not set.
#                        Without a checkout, files are read from git-cicd/
#                        at the tag given (vX.Y.Z for a bare version X.Y.Z).
#
# The version in messages is git-cicd's at the commit installed (its
# git-cicd/VERSION), never the string given.
#
# Behavior:
#   - Always updates: git-cicd (the tool), git-host.requires.json (what
#     git-cicd requires of its host, read by `git-cicd workspace check` in a
#     workspace that names the repository), jobs.json
#     (the jobs git-cicd ships for a repository to include: check-host and
#     publish-docs), setup-docs.sh (the setup of publish-docs),
#     the workflow templates (templates/workflows/<trigger>.yml) and the
#     fonts `git-cicd docs build` writes into a site, with their licences
#     and sources (templates/fonts/), under VENDOR_INSTALL_DIR, and the
#     config schema
#   - Preserves .vendored/configs/git-cicd.json (created from the template
#     only if missing; a new config lists .github/workflows/git-cicd-*.yml
#     as allowed, so the vendor check lets a pull request regenerate every
#     per-trigger workflow, the ones still to come included). On every
#     install its `_vendor` block (the registry git-cicd ships: repo,
#     package git-cicd, install_branch, protected, allowed) is set to the
#     template's, every other key left as it is, so git-vendored takes the
#     registry of the installed version; git-vendored restores the
#     repository's own file afterwards
#   - Always (re)generates the workflows from the config: one per trigger
#     a job uses (.github/workflows/git-cicd-<trigger>.yml; a new config,
#     with no job, gets none) and one per job that allows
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

PACKAGE=git-cicd
SEMVER='[0-9]+\.[0-9]+\.[0-9]+'
NAME='[a-uw-z0-9][a-z0-9._-]*'  # not v...: a v glued onto a tag (vgit-cicd/v0.6.0) is no tag
GIVEN="${VENDOR_REF:-${1:?Usage: install.sh <version>}}"
# git-vendored before 0.4.0 passes a tag <name>/vX.Y.Z as $1 and v<tag> as
# VENDOR_REF (vgit-cicd/v0.6.0, not a ref): the tag is $1
if [ "${VENDOR_REF:-}" = "v${1:-}" ] && [[ "${1:-}" =~ ^$NAME/v$SEMVER$ ]]; then
    GIVEN="$1"
fi
# TAG: the tag of the repository to install from, checked, never glued
if [[ "$GIVEN" =~ ^v?($SEMVER)$ ]]; then
    TAG="v${BASH_REMATCH[1]}"  # a root release
elif [[ "$GIVEN" =~ ^[0-9a-f]{40}$ ]]; then
    TAG="$GIVEN"  # a commit (git-vendored's override installs one)
elif [[ "$GIVEN" =~ ^($NAME)/v$SEMVER$ ]]; then
    TAG="$GIVEN"
    if [ "${BASH_REMATCH[1]}" != "$PACKAGE" ]; then
        echo "git-cicd: install.sh was given $GIVEN, a tag of the package ${BASH_REMATCH[1]}, not of git-cicd; installing git-cicd as it is at that commit (updating git-vendored to 0.4.0 or later stops this)" >&2
    fi
else
    echo "Error: install.sh was given '$GIVEN', which is neither a version (X.Y.Z or vX.Y.Z) nor a tag of a package of this repository (<package>/vX.Y.Z) nor a commit id" >&2
    exit 1
fi
REPO="${VENDOR_REPO:-mangimangi/git-cicd}"
INSTALL_DIR="${VENDOR_INSTALL_DIR:?VENDOR_INSTALL_DIR is required}"

CONFIG=".vendored/configs/git-cicd.json"
# The templates, one per trigger (see WORKFLOWS in git-cicd); manual.yml is
# rendered once per job that allows manual runs.
TRIGGERS=(open merge cron manual)
# The fonts of a documentation site, their licences and where they come from:
# every file of templates/fonts/
FONTS=(
    bricolage-grotesque-latin-opsz-normal.woff2
    ibm-plex-sans-latin-400-normal.woff2
    ibm-plex-sans-latin-600-normal.woff2
    ibm-plex-mono-latin-400-normal.woff2
    ibm-plex-mono-latin-500-normal.woff2
    ibm-plex-mono-latin-600-normal.woff2
    OFL-bricolage-grotesque.txt
    OFL-ibm-plex-sans.txt
    OFL-ibm-plex-mono.txt
    SOURCES.md
)

# File helper - a path of the package (relative to git-cicd/ of the
# repository): copied from VENDOR_CHECKOUT when git-vendored gave one, else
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
        gh api "repos/$REPO/contents/$repo_path?ref=$ref" --jq '.content' | base64 -d > "$dest"
    else
        local base="https://raw.githubusercontent.com/$REPO"
        if [[ "$ref" =~ ^[0-9a-f]{40}$ ]]; then
            curl -fsSL "$base/$ref/$repo_path" -o "$dest"
        else
            curl -fsSL "$base/refs/tags/$ref/$repo_path" -o "$dest"
        fi
    fi
}

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

# The version installed: git-cicd's at that commit, not the string given
fetch_file "VERSION" "$WORK/VERSION"
VERSION="$(tr -d '[:space:]' < "$WORK/VERSION")"
if ! [[ "$VERSION" =~ ^$SEMVER$ ]]; then
    echo "Error: git-cicd/VERSION at $TAG is not a version: '$VERSION'" >&2
    exit 1
fi

echo "Installing git-cicd v$VERSION from $REPO"

INSTALLED_FILES=()

mkdir -p "$INSTALL_DIR/templates/workflows" "$INSTALL_DIR/templates/fonts" .vendored/configs .vendored/manifests .github/workflows

# Code - always updated
echo "Downloading git-cicd..."
fetch_file "git-cicd" "$INSTALL_DIR/git-cicd"
chmod +x "$INSTALL_DIR/git-cicd"
INSTALLED_FILES+=("$INSTALL_DIR/git-cicd")

# What git-cicd requires of its host, next to the tool (`git-cicd workspace
# check` reads it from each repository a workspace names; the installed
# git-cicd never reads its own)
fetch_file "git-host.requires.json" "$INSTALL_DIR/git-host.requires.json"
INSTALLED_FILES+=("$INSTALL_DIR/git-host.requires.json")

# The jobs git-cicd ships (check-host, publish-docs), which a repository takes
# with an include line of its config; a repository that includes nothing never
# runs them. setup-docs.sh is the setup of publish-docs
fetch_file "templates/jobs.json" "$INSTALL_DIR/jobs.json"
INSTALLED_FILES+=("$INSTALL_DIR/jobs.json")
fetch_file "templates/setup-docs.sh" "$INSTALL_DIR/setup-docs.sh"
chmod +x "$INSTALL_DIR/setup-docs.sh"
INSTALLED_FILES+=("$INSTALL_DIR/setup-docs.sh")

# Templates of earlier versions, replaced by templates/workflows/
rm -f "$INSTALL_DIR/templates/workflow.yml"
for trigger in "${TRIGGERS[@]}"; do
    fetch_file "templates/workflows/$trigger.yml" \
        "$INSTALL_DIR/templates/workflows/$trigger.yml"
    INSTALLED_FILES+=("$INSTALL_DIR/templates/workflows/$trigger.yml")
done

# Fonts, read by `git-cicd docs build` beside the tool
for font in "${FONTS[@]}"; do
    fetch_file "templates/fonts/$font" "$INSTALL_DIR/templates/fonts/$font"
    INSTALLED_FILES+=("$INSTALL_DIR/templates/fonts/$font")
done

# Config - only created if missing (user-owned; not listed in the manifest).
# An existing one gets the template's _vendor block (the registry this
# version ships), its other keys untouched: git-vendored counts a registry
# as shipped only when the config changed during the install, and restores
# the repository's own file afterwards.
if [ ! -f "$CONFIG" ]; then
    fetch_file "templates/config.json" "$CONFIG"
    echo "Created $CONFIG (declare your jobs, then run $INSTALL_DIR/git-cicd generate)"
else
    TEMPLATE="$WORK/config.json"
    fetch_file "templates/config.json" "$TEMPLATE"
    python3 - "$CONFIG" "$TEMPLATE" <<'PY'
import json, sys
config_path, template_path = sys.argv[1:]
with open(config_path) as f:
    config = json.load(f)
with open(template_path) as f:
    shipped = json.load(f)["_vendor"]
if "_vendor" in config:
    config["_vendor"] = shipped
else:
    config = {"_vendor": shipped, **config}
with open(config_path, "w") as f:
    json.dump(config, f, indent=2)
    f.write("\n")
PY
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
