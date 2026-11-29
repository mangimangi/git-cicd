#!/bin/bash
# ci/remove-vendored.sh - the step of git-semver's own `remove-vendored` job
# (.vendored/configs/git-cicd.json): propose the removal of one vendored tool
# as a pull request, with `.vendored/remove <vendor> --pr`.
#
# Only CI runs this script (a manual run of the job, which is never
# scheduled); a session never runs it or .vendored/remove itself. The vendor
# is the job's required input, read from CICD_INPUT_VENDOR and passed to
# .vendored/remove as one argument, never through a shell; an empty value is
# refused. .vendored/remove pushes chore/remove-<vendor> and opens the pull
# request with CICD_WRITE_TOKEN (the job declares
# "secrets": ["CICD_WRITE_TOKEN"]); GH_TOKEN is that token when it is set,
# else the deprecated VENDOR_PAT, else the workflow's GITHUB_TOKEN, as in
# ci/update-vendored.sh. It never requests auto-merge: the owner merges a
# removal. No token is ever printed.
set -euo pipefail

VENDOR="${CICD_INPUT_VENDOR:-}"
if [ -z "$VENDOR" ]; then
    echo "remove-vendored: no vendor given (the job's vendor input is empty)" >&2
    exit 2
fi

export GH_TOKEN="${CICD_WRITE_TOKEN:-${VENDOR_PAT:-${GITHUB_TOKEN:-}}}"
ARGS=("$VENDOR" --pr)
exec python3 .vendored/remove "${ARGS[@]}"
