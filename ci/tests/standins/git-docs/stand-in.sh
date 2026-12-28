#!/bin/bash
# What the stand-in git-vendored runs to install the stand-in git-docs.
set -euo pipefail
DIR="${VENDOR_INSTALL_DIR:?VENDOR_INSTALL_DIR is required}"
SRC="${VENDOR_CHECKOUT:?VENDOR_CHECKOUT is required}/${VENDOR_PACKAGE:?VENDOR_PACKAGE is required}"
mkdir -p "$DIR" .vendored/configs
cp "$SRC/git-docs" "$SRC/jobs.json" "$DIR/"
chmod +x "$DIR/git-docs"
[ -f .vendored/configs/git-docs.json ] || echo '{}' > .vendored/configs/git-docs.json
printf '%s\n' "$DIR/git-docs" "$DIR/jobs.json" > "${VENDOR_MANIFEST:-/dev/null}"
echo "Done! git-docs installed."
