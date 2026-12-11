#!/bin/bash
# Stand-in git-vendored install.sh: installs .vendored/install and
# .vendored/check from VENDOR_CHECKOUT (the documented bootstrap).
set -euo pipefail
VERSION="${VENDOR_REF:-${1:?Usage: install.sh <version>}}"
VERSION="${VERSION##*/}"; VERSION="${VERSION#v}"
SRC="${VENDOR_CHECKOUT:?the stand-in git-vendored installs only from VENDOR_CHECKOUT}${VENDOR_PACKAGE:+/$VENDOR_PACKAGE}"
echo "Installing git-vendored v$VERSION from $SRC"
if grep -q '"bootstrap_fails": true' "$SRC/standin.json"; then
    echo "install.sh: cannot install (stand-in knob bootstrap_fails)" >&2
    exit 1
fi
mkdir -p .vendored/manifests .vendored/configs .vendored/pkg
for f in install check; do
    cp "$SRC/templates/$f" ".vendored/$f"
    chmod +x ".vendored/$f"
done
cp "$SRC/standin.json" .vendored/standin-git-vendored.json
FILES=(.vendored/install .vendored/check .vendored/standin-git-vendored.json)
# The knob jobs_description: ship .vendored/pkg/git-vendored/jobs.json, the
# jobs update-vendored and remove-vendored, with that text as the
# description of update-vendored's input `vendor`.
if python3 - "$SRC/standin.json" <<'PY'
import json, sys
from pathlib import Path
description = json.loads(Path(sys.argv[1]).read_text()).get("jobs_description")
if not description:
    sys.exit(1)
job = {"on": [], "branches": ["main"], "steps": [".vendored/install"]}
jobs = {"jobs": {
    "update-vendored": dict(job, name="Update Vendored", secrets=[
        "CICD_WRITE_TOKEN", "CICD_READ_TOKEN"], inputs={
        "vendor": {"description": description, "default": "all"}}),
    "remove-vendored": dict(job, name="Remove Vendored",
                            secrets=["CICD_WRITE_TOKEN"], inputs={
        "vendor": {"description": "Vendor to remove", "required": True}}),
}}
path = Path(".vendored/pkg/git-vendored/jobs.json")
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(jobs, indent=2) + "\n")
PY
then
    FILES+=(.vendored/pkg/git-vendored/jobs.json)
fi
if [ -n "${VENDOR_MANIFEST:-}" ]; then
    printf '%s\n' "${FILES[@]}" > "$VENDOR_MANIFEST"
else
    printf '%s\n' "${FILES[@]}" > .vendored/manifests/git-vendored.files
    echo "$VERSION" > .vendored/manifests/git-vendored.version
fi
echo "Done! git-vendored v$VERSION installed."
