#!/bin/bash
# What the stand-in git-vendored runs to install the stand-in git-semver.
set -euo pipefail
VERSION="${VENDOR_REF:-$1}"; VERSION="${VERSION#v}"
DIR="${VENDOR_INSTALL_DIR:?VENDOR_INSTALL_DIR is required}"
SRC="${VENDOR_CHECKOUT:?VENDOR_CHECKOUT is required}${VENDOR_PACKAGE:+/$VENDOR_PACKAGE}"
# The knob fails_on_tag: this version cannot be installed from a tag (it can
# from a commit, as an override installs it).
if grep -q '"fails_on_tag": true' "$SRC/standin.json" && [[ "${VENDOR_REF:-}" == *v[0-9]* ]]; then
    echo "stand-in.sh: cannot install from the tag $VENDOR_REF (stand-in knob fails_on_tag)" >&2
    exit 1
fi
mkdir -p "$DIR" .vendored/configs
cp "$SRC/git-semver" "$SRC/git-host.requires.json" "$SRC/jobs.json" "$DIR/"
chmod +x "$DIR/git-semver"
[ -f .vendored/configs/git-semver.json ] || echo '{"version_file": "VERSION"}' > .vendored/configs/git-semver.json
printf '%s\n' "$DIR/git-semver" "$DIR/git-host.requires.json" "$DIR/jobs.json" > "${VENDOR_MANIFEST:-/dev/null}"
echo "Done! git-semver v$VERSION installed."
