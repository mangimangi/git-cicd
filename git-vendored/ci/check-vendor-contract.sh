#!/bin/bash
# ci/check-vendor-contract.sh - the step of git-vendored's own
# `check-vendor-contract` job: check
# whether a repository implements the vendor contract, with the package's
# own `check-vendor-contract` (git-vendored/check-vendor-contract, beside this script's ci/; nothing is
# installed). git-cicd runs the step from the repository's root as
# git-vendored/ci/check-vendor-contract.sh.
#
# git-cicd hands the job's declared inputs to the step as CICD_INPUT_
# variables: CICD_INPUT_REPO (a git URL, or owner/repo for github.com,
# either with :package for a package of the repository;
# required) and CICD_INPUT_VERSION
# (default latest). Each is one argv element, never part of a shell string.
set -euo pipefail

if [ -z "${CICD_INPUT_REPO:-}" ]; then
    echo "ci/check-vendor-contract.sh: no repository to check; start the" \
         "check-vendor-contract job with" \
         'inputs like {"repo": "owner/repo"}' >&2
    exit 2
fi
PACKAGE_DIR="$(dirname "$(dirname "$0")")"
exec python3 "$PACKAGE_DIR/check-vendor-contract" "$CICD_INPUT_REPO" --version "${CICD_INPUT_VERSION:-latest}"
