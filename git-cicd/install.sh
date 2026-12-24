#!/bin/bash
# git-cicd/install.sh - Install or update git-cicd in a project: the
# installer of the package git-cicd of mangimangi/git-cicd
#
# Usage:
#   install.sh <version>
#
# git-vendored runs it, from the root of the project, for
# `.vendored/install mangimangi/git-cicd:git-cicd`. It needs the checkout
# git-vendored hands it and nothing else: no network, no token.
#
# The version is git-cicd/vX.Y.Z (the package's tag), vX.Y.Z, X.Y.Z or a
# 40-character commit id (an override installs one). Anything else, another
# package's tag among it, is refused naming what was given.
#
# Environment (git-vendored sets it):
#   VENDOR_CHECKOUT    - The repository checked out at the version (its root,
#                        required): every file is copied from its git-cicd/
#   VENDOR_REF         - The version (falls back to $1)
#   VENDOR_PACKAGE     - The package, which must be git-cicd when set
#   VENDOR_INSTALL_DIR - Where the code goes (required;
#                        .vendored/pkg/git-cicd)
#   VENDOR_MANIFEST    - Where to write the list of installed files (optional)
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
#     every git-cicd workflow the config does not generate, so the install
#     pull request carries the new set. The generated workflows match
#     .github/workflows/git-cicd-*.yml and are the repository's to commit
#     (allowed, never protected), so they are not in the manifest: it lists
#     only what git-cicd owns, the tool, its templates and the schema
#
set -euo pipefail

PACKAGE=git-cicd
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

echo "Installing $PACKAGE v$VERSION"

mkdir -p .vendored/configs .vendored/manifests .github/workflows

# Code - always updated
fetch_file "git-cicd" "$INSTALL_DIR/git-cicd" +x

# What git-cicd requires of its host, next to the tool (`git-cicd workspace
# check` reads it from each repository a workspace names; the installed
# git-cicd never reads its own)
fetch_file "git-host.requires.json" "$INSTALL_DIR/git-host.requires.json"

# The jobs git-cicd ships (check-host, publish-docs), which a repository takes
# with an include line of its config; a repository that includes nothing never
# runs them. setup-docs.sh is the setup of publish-docs
fetch_file "templates/jobs.json" "$INSTALL_DIR/jobs.json"
fetch_file "templates/setup-docs.sh" "$INSTALL_DIR/setup-docs.sh" +x

for trigger in "${TRIGGERS[@]}"; do
    fetch_file "templates/workflows/$trigger.yml" \
        "$INSTALL_DIR/templates/workflows/$trigger.yml"
done

# Fonts, read by `git-cicd docs build` beside the tool
for font in "${FONTS[@]}"; do
    fetch_file "templates/fonts/$font" "$INSTALL_DIR/templates/fonts/$font"
done

# Config - only created if missing (user-owned; not listed in the manifest).
# An existing one gets the template's _vendor block (the registry this
# version ships), its other keys untouched: git-vendored counts a registry
# as shipped only when the config changed during the install, and restores
# the repository's own file afterwards.
if [ ! -f "$CONFIG" ]; then
    copy_file "templates/config.json" "$CONFIG"
    echo "Created $CONFIG (declare your jobs, then run $INSTALL_DIR/git-cicd generate)"
else
    python3 - "$CONFIG" "$VENDOR_CHECKOUT/$PACKAGE/templates/config.json" <<'PY'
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

# Workflows - regenerated on every install from the config (generate also
# removes every git-cicd workflow the config does not generate, such as the
# manual workflow of a job that no longer allows manual runs). They are the
# repository's to commit, not git-cicd's, so they stay out of the manifest.
python3 "$INSTALL_DIR/git-cicd" generate

write_manifest

echo ""
echo "Done! $PACKAGE v$VERSION installed."
