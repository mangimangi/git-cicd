#!/bin/bash
# install.sh - the root installer of mangimangi/git-cicd, kept for the
# installs made before git-cicd became the package git-cicd/ (a root vendor
# of mangimangi/git-cicd). It runs the package's installer,
# git-cicd/install.sh, of the same checkout with the same environment and
# arguments; the registry that installer ships names the package, so the
# next update of the install follows the package's tags git-cicd/vX.Y.Z.
# With no checkout it downloads that installer at the tag it was given (a
# version X.Y.Z or vX.Y.Z is the tag vX.Y.Z; any tag <name>/vX.Y.Z is taken
# as given, so is a full commit id, and git-vendored before 0.4.0's v<tag> in
# VENDOR_REF is read as the tag in $1) and fails on anything else, never
# gluing a ref together.
set -euo pipefail

CHECKOUT="${VENDOR_CHECKOUT:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
INSTALLER="$CHECKOUT/git-cicd/install.sh"
if [ -z "${VENDOR_CHECKOUT:-}" ] && [ ! -f "$INSTALLER" ]; then
    # No checkout (a git-vendored that downloads install.sh alone): fetch the
    # package's installer at the tag given, then run it with that tag; it
    # downloads the rest (and warns when the tag is another package's).
    SEMVER='[0-9]+\.[0-9]+\.[0-9]+'
    NAME='[a-uw-z0-9][a-z0-9._-]*'  # not v...: a v glued onto a tag (vgit-cicd/v0.6.0) is no tag
    GIVEN="${VENDOR_REF:-${1:?Usage: install.sh <version>}}"
    # git-vendored before 0.4.0 passes a tag <name>/vX.Y.Z as $1 and v<tag>
    # as VENDOR_REF (vgit-cicd/v0.6.0, not a ref): the tag is $1
    if [ "${VENDOR_REF:-}" = "v${1:-}" ] && [[ "${1:-}" =~ ^$NAME/v$SEMVER$ ]]; then
        GIVEN="$1"
    fi
    # REF: a tag of this repository, checked, never glued onto a string
    URL_REF="refs/tags/"
    if [[ "$GIVEN" =~ ^v?($SEMVER)$ ]]; then
        REF="v${BASH_REMATCH[1]}"
    elif [[ "$GIVEN" =~ ^$NAME/v$SEMVER$ ]]; then
        REF="$GIVEN"
    elif [[ "$GIVEN" =~ ^[0-9a-f]{40}$ ]]; then
        REF="$GIVEN"  # a commit (git-vendored's override installs one)
        URL_REF=""
    else
        echo "Error: install.sh was given '$GIVEN', which is neither a version (X.Y.Z or vX.Y.Z) nor a tag of a package of this repository (<package>/vX.Y.Z) nor a commit id" >&2
        exit 1
    fi
    REPO="${VENDOR_REPO:-mangimangi/git-cicd}"
    INSTALLER="$(mktemp)"
    if [ -n "${GH_TOKEN:-}" ] && command -v gh &>/dev/null; then
        gh api "repos/$REPO/contents/git-cicd/install.sh?ref=$REF" --jq '.content' | base64 -d > "$INSTALLER"
    else
        curl -fsSL "https://raw.githubusercontent.com/$REPO/$URL_REF$REF/git-cicd/install.sh" -o "$INSTALLER"
    fi
    export VENDOR_REF="$REF"
    set -- "$REF" "${@:2}"
elif [ ! -f "$INSTALLER" ]; then
    echo "Error: git-cicd/install.sh not found in the vendor checkout" >&2
    exit 1
fi
echo "git-cicd: this install now follows the git-cicd package (mangimangi/git-cicd:git-cicd)" >&2
exec bash "$INSTALLER" "$@"
