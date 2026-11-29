#!/bin/bash
# ci/remove-vendored.sh - the step of git-cicd's own `remove-vendored` job:
# propose the removal of one vendored tool as a pull request.
#
# Only CI runs this script (a manual run of the job, by the owner from the
# Actions tab or with `git-cicd start remove-vendored`); a session never runs
# it or .vendored/remove itself. The vendor is the job's one declared input,
# required. `.vendored/remove --pr` pushes chore/remove-<vendor> and opens the
# pull request with CICD_WRITE_TOKEN (the job's one secret), which it reads
# itself; GH_TOKEN is set from it too, as ci/update-vendored.sh does for
# .vendored/install. The removal never requests auto-merge: the owner merges
# it. No token is printed.
set -euo pipefail

VENDOR="${CICD_INPUT_VENDOR:-}"
if [ -z "$VENDOR" ]; then
    echo "::error::remove-vendored: the vendor input is required (the vendor to remove, for example git-deps)" >&2
    exit 2
fi
case "$VENDOR" in
    -*)
        # .vendored/remove would read it as an option, not a vendor
        echo "::error::remove-vendored: the vendor input cannot start with '-'" >&2
        exit 2 ;;
esac

export GH_TOKEN="${CICD_WRITE_TOKEN:-${GITHUB_TOKEN:-}}"
ARGS=("$VENDOR" --pr)
exec python3 .vendored/remove "${ARGS[@]}"
