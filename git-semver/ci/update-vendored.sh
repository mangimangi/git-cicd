#!/bin/bash
# ci/update-vendored.sh - the step of git-semver's own `update-vendored` job
# (.vendored/configs/git-cicd.json): install or update the vendored tools and
# open the install pull requests, like-for-like with install-vendored.yml.
#
# Only CI runs this script: the job is started, never scheduled here (by the
# workspace's roll-out, `git-cicd start update-vendored` from git-dev, or by
# hand from the Manual workflow); a session never runs it or
# .vendored/install itself. The vendor, version and private flag are the
# job's declared inputs, read from CICD_INPUT_VENDOR, CICD_INPUT_VERSION and
# CICD_INPUT_PRIVATE (an empty or absent one is its default: all, latest,
# false) and passed to .vendored/install as separate arguments, never
# through a shell. GH_TOKEN is CICD_WRITE_TOKEN when it is set, else the
# deprecated VENDOR_PAT, else the workflow's GITHUB_TOKEN (the job declares
# "secrets": ["CICD_WRITE_TOKEN", "VENDOR_PAT"]). No token is ever printed.
set -euo pipefail

export GH_TOKEN="${CICD_WRITE_TOKEN:-${VENDOR_PAT:-${GITHUB_TOKEN:-}}}"
ARGS=("${CICD_INPUT_VENDOR:-all}" --version "${CICD_INPUT_VERSION:-latest}"
      --pr --deps=install)
if [ "${CICD_INPUT_PRIVATE:-false}" = "true" ]; then
    ARGS+=(--private)
fi
exec python3 .vendored/install "${ARGS[@]}"
