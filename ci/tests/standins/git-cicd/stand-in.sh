#!/bin/bash
# What the stand-in git-vendored runs to install the stand-in git-cicd: the script, a config when missing, and (unless
# the knob no_regenerate is set) the workflows regenerated from the config,
# its jobs.json and its git-host.requires.json (of format 2 with the knob bad_requires).
set -euo pipefail
VERSION="${VENDOR_REF:-$1}"; VERSION="${VERSION#v}"
DIR="${VENDOR_INSTALL_DIR:?VENDOR_INSTALL_DIR is required}"
SRC="${VENDOR_CHECKOUT:?VENDOR_CHECKOUT is required}${VENDOR_PACKAGE:+/$VENDOR_PACKAGE}"
mkdir -p "$DIR" .vendored/configs
cp "$SRC/git-cicd" "$SRC/standin.json" "$SRC/git-host.requires.json" "$SRC/jobs.json" "$DIR/"
chmod +x "$DIR/git-cicd"
if grep -q '"bad_requires": true' "$SRC/standin.json"; then
    sed -i 's/"format": 1/"format": 2/' "$DIR/git-host.requires.json"
fi
[ -f .vendored/configs/git-cicd.json ] || echo '{"jobs": {}}' > .vendored/configs/git-cicd.json
if ! grep -q '"no_regenerate": true' "$SRC/standin.json"; then
    python3 "$DIR/git-cicd" generate
fi
printf '%s\n' "$DIR/git-cicd" "$DIR/standin.json" "$DIR/git-host.requires.json" "$DIR/jobs.json" > "${VENDOR_MANIFEST:-/dev/null}"
echo "Done! git-cicd v$VERSION installed."
