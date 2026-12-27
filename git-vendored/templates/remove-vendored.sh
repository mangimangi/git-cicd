#!/bin/bash
# .vendored/pkg/git-vendored/remove-vendored.sh - shipped by git-vendored:
# the step of the `remove-vendored` job in .vendored/pkg/git-vendored/jobs.json
# (a git-cicd job a repository takes with an include line; see git-vendored's
# docs/jobs.md). It removes one vendor with the
# repository's .vendored/remove and opens the removal pull request. Run it
# from the repository's root. .vendored/remove commits the removal on
# chore/remove-<vendor>, pushes it and opens the pull request into the
# current branch; it never requests auto-merge.
#
# Input, as git-cicd hands a job's declared input to its step:
# CICD_INPUT_VENDOR (required). It is one element of an argv array, never
# part of a shell string, so a value is passed verbatim and never executed.
# An empty value is refused before anything runs.
#
# .vendored/remove pushes and opens the pull request with CICD_WRITE_TOKEN,
# which the job declares. No token is printed.
set -euo pipefail

VENDOR="${CICD_INPUT_VENDOR:-}"
if [ -z "$VENDOR" ]; then
    echo "remove-vendored.sh: the vendor input is required (the vendor to remove)" >&2
    exit 2
fi
ARGS=(.vendored/remove "$VENDOR" --pr)
exec python3 "${ARGS[@]}"
