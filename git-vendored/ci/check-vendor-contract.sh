#!/bin/bash
# ci/check-vendor-contract.sh - the step of this repository's own manual job
# `check-vendor-contract`: `install check-vendor-contract` of the installer
# beside this script's ci/ (the package's source; nothing is installed), with
# the job's declared inputs, which git-cicd hands to a step as CICD_INPUT_
# variables: CICD_INPUT_REPO (the vendor's address; required) and
# CICD_INPUT_VERSION (default latest). Each is one argv element, never part of
# a shell string.
set -euo pipefail

if [ -z "${CICD_INPUT_REPO:-}" ]; then
    echo "ci/check-vendor-contract.sh: no repository to check; start the" \
         "check-vendor-contract job with" \
         'inputs like {"repo": "owner/repo"}' >&2
    exit 2
fi
PACKAGE_DIR="$(dirname "$(dirname "$0")")"
exec python3 "$PACKAGE_DIR/templates/install" check-vendor-contract \
    "$CICD_INPUT_REPO" --version "${CICD_INPUT_VERSION:-latest}"
