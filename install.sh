#!/bin/bash
# install.sh - the root installer of mangimangi/git-cicd, kept for the
# installs made before git-cicd became the package git-cicd/ (a root vendor
# of mangimangi/git-cicd). It runs the package's installer,
# git-cicd/install.sh, of the same checkout with the same environment and
# arguments; the registry that installer ships names the package, so the
# next update of the install follows the package's tags git-cicd/vX.Y.Z.
set -euo pipefail

CHECKOUT="${VENDOR_CHECKOUT:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
INSTALLER="$CHECKOUT/git-cicd/install.sh"
if [ -z "${VENDOR_CHECKOUT:-}" ] && [ ! -f "$INSTALLER" ]; then
    # No checkout (a git-vendored that downloads install.sh alone): fetch the
    # package's installer at this release's tag; it downloads the rest.
    VERSION="${VENDOR_REF:-${1:?Usage: install.sh <version>}}"
    REF="v${VERSION#v}"  # the root tag; git-cicd/vX.Y.Z is the same commit
    REPO="${VENDOR_REPO:-mangimangi/git-cicd}"
    INSTALLER="$(mktemp)"
    if [ -n "${GH_TOKEN:-}" ] && command -v gh &>/dev/null; then
        gh api "repos/$REPO/contents/git-cicd/install.sh?ref=$REF" --jq '.content' | base64 -d > "$INSTALLER"
    else
        curl -fsSL "https://raw.githubusercontent.com/$REPO/$REF/git-cicd/install.sh" -o "$INSTALLER"
    fi
elif [ ! -f "$INSTALLER" ]; then
    echo "Error: git-cicd/install.sh not found in the vendor checkout" >&2
    exit 1
fi
echo "git-cicd: this install now follows the git-cicd package (mangimangi/git-cicd:git-cicd)" >&2
exec bash "$INSTALLER" "$@"
