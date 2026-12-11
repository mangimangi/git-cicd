#!/bin/bash
# ci/check-vendored.sh - the step of this repository's own `check-vendored` job:
# the vendor file protection check (.vendored/check) against the change's
# base (CICD_BASE, passed as --base; with no base, .vendored/check runs with
# no arguments).
#
# .vendored/check lets a vendor's install branch (chore/install-<vendor>)
# through by its name, read from GITHUB_HEAD_REF in a pull request. When that
# is unset or empty (a local `git-cicd check`), it is the change's source
# branch (CICD_SOURCE_BRANCH, when set and not empty), so a local run and
# Actions decide the same way.
#
# Tested by git-cicd/tests/bats/check-vendored.bats and, as the script that
# took over the script of git-vendored's own job of the same check,
# git-vendored/tests/bats/ci-check-vendored.bats.
set -euo pipefail

if [ -n "${CICD_SOURCE_BRANCH:-}" ] && [ -z "${GITHUB_HEAD_REF:-}" ]; then
    export GITHUB_HEAD_REF="$CICD_SOURCE_BRANCH"
fi
ARGS=()
if [ -n "${CICD_BASE:-}" ]; then
    ARGS=(--base "$CICD_BASE")
fi
exec python3 .vendored/check "${ARGS[@]}"
