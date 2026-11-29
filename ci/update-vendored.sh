#!/bin/bash
# ci/update-vendored.sh - the step of git-cicd's own `update-vendored` job:
# install or update the vendored tools and open the install pull requests,
# like-for-like with install-vendored.yml.
#
# Only CI runs this script, in a run of the job that is started, never
# scheduled: by the workspace's roll-out (git-dev, which looks daily for newer
# releases and starts the job in the repositories that need it), by
# `git-cicd start update-vendored`, or by hand from the Actions tab. A session
# never runs it or .vendored/install itself. The vendor, version and private
# flag are the job's declared inputs (defaults all, latest, false; a run
# started with no fields gets the defaults). An update whose changed vendors
# all have `"automerge": true` in their registry requests auto-merge, so it
# merges on a green verdict. GH_TOKEN
# is the first that is set of CICD_WRITE_TOKEN and VENDOR_PAT (the job
# declares both secrets; VENDOR_PAT is the deprecated name, kept until the
# repository's secret is renamed), else GITHUB_TOKEN.
set -euo pipefail

export GH_TOKEN="${CICD_WRITE_TOKEN:-${VENDOR_PAT:-${GITHUB_TOKEN:-}}}"
ARGS=("${CICD_INPUT_VENDOR:-all}" --version "${CICD_INPUT_VERSION:-latest}"
      --pr --deps=install)
if [ "${CICD_INPUT_PRIVATE:-false}" = "true" ]; then
    ARGS+=(--private)
fi
exec python3 .vendored/install "${ARGS[@]}"
