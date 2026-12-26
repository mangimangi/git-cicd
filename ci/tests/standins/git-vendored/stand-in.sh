#!/bin/bash
# What the stand-in git-vendored runs to install the stand-in git-vendored: installs .vendored/install and
# .vendored/check from VENDOR_CHECKOUT (the documented bootstrap), ships its
# jobs, and registers git-vendored when nothing does yet.
set -euo pipefail
VERSION="${VENDOR_REF:-${1:?Usage: stand-in.sh <version>}}"
VERSION="${VERSION##*/v}"
SRC="${VENDOR_CHECKOUT:?the stand-in git-vendored installs only from VENDOR_CHECKOUT}/${VENDOR_PACKAGE:?VENDOR_PACKAGE is required}"
echo "Installing git-vendored v$VERSION from $SRC"
if grep -q '"bootstrap_fails": true' "$SRC/standin.json"; then
    echo "stand-in.sh: cannot install (stand-in knob bootstrap_fails)" >&2
    exit 1
fi
mkdir -p .vendored/manifests .vendored/configs .vendored/pkg
for f in install check; do
    cp "$SRC/templates/$f" ".vendored/$f"
    chmod +x ".vendored/$f"
done
cp "$SRC/standin.json" .vendored/standin-git-vendored.json
FILES=(.vendored/install .vendored/check .vendored/standin-git-vendored.json
       .vendored/pkg/git-vendored/jobs.json)
# The jobs it ships, with the knob jobs_description as the description of
# update-vendored's input `vendor`; and its registry, when there is none.
python3 - "$SRC/standin.json" <<'PY'
import json, sys
from pathlib import Path
knobs = json.loads(Path(sys.argv[1]).read_text())
job = {"on": [], "branches": ["main"], "steps": [".vendored/install"]}
jobs = {"jobs": {
    "update-vendored": dict(job, name="Update Vendored", secrets=[
        "CICD_WRITE_TOKEN", "CICD_READ_TOKEN"], inputs={
        "vendor": {"description": knobs["jobs_description"],
                   "default": "all"}}),
    "remove-vendored": dict(job, name="Remove Vendored",
                            secrets=["CICD_WRITE_TOKEN"], inputs={
        "vendor": {"description": "Vendor to remove", "required": True}}),
    "update-vendored-workspace": dict(
        job, name="Update Vendored Workspace",
        secrets=["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"]),
}}
path = Path(".vendored/pkg/git-vendored/jobs.json")
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(jobs, indent=2) + "\n")
registry = Path(".vendored/manifests/git-vendored.registry")
if not registry.is_file():
    registry.write_text(json.dumps({
        "repo": knobs["source"], "package": knobs["package"],
        "install_branch": "chore/install-git-vendored"}) + "\n")
PY
if [ -n "${VENDOR_MANIFEST:-}" ]; then
    printf '%s\n' "${FILES[@]}" > "$VENDOR_MANIFEST"
else
    printf '%s\n' "${FILES[@]}" > .vendored/manifests/git-vendored.files
    echo "$VERSION" > .vendored/manifests/git-vendored.version
    git -C "$VENDOR_CHECKOUT" rev-parse HEAD > .vendored/manifests/git-vendored.commit
fi
echo "Done! git-vendored v$VERSION installed."
