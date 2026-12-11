#!/bin/bash
# Stand-in git-semver install.sh.
set -euo pipefail
VERSION="${VENDOR_REF:-$1}"; VERSION="${VERSION#v}"
DIR="${VENDOR_INSTALL_DIR:?VENDOR_INSTALL_DIR is required}"
SRC="${VENDOR_CHECKOUT:?VENDOR_CHECKOUT is required}${VENDOR_PACKAGE:+/$VENDOR_PACKAGE}"
# The knob fails_on_tag: this version cannot be installed from a tag (it can
# from a commit, as an override installs it).
if grep -q '"fails_on_tag": true' "$SRC/standin.json" && [[ "${VENDOR_REF:-}" == *v[0-9]* ]]; then
    echo "install.sh: cannot install from the tag $VENDOR_REF (stand-in knob fails_on_tag)" >&2
    exit 1
fi
mkdir -p "$DIR" .vendored/configs
cp "$SRC/git-semver" "$SRC/git-host.requires.json" "$DIR/"
chmod +x "$DIR/git-semver"
[ -f .vendored/configs/git-semver.json ] || echo '{"version_file": "VERSION"}' > .vendored/configs/git-semver.json
# The knob ships_package: this release ships a registry naming that package
# of its source, which the vendor follows from its next update.
PACKAGE="$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1])).get("ships_package", ""))' "$SRC/standin.json")"
if [ -n "$PACKAGE" ]; then
    mkdir -p .vendored/manifests
    printf '{"repo": "%s", "package": "%s", "install_branch": "chore/install-git-semver"}\n' \
        "$VENDOR_REPO" "$PACKAGE" > .vendored/manifests/git-semver.registry
fi
FILES=("$DIR/git-semver" "$DIR/git-host.requires.json")
# The knob ships_jobs: this release ships jobs.json (check-version, release).
if grep -q '"ships_jobs": true' "$SRC/standin.json"; then
    cp "$SRC/jobs.json" "$DIR/"
    FILES+=("$DIR/jobs.json")
fi
printf '%s\n' "${FILES[@]}" > "${VENDOR_MANIFEST:-/dev/null}"
echo "Done! git-semver v$VERSION installed."
