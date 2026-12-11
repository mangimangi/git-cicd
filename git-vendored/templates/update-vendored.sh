#!/bin/bash
# .vendored/pkg/git-vendored/update-vendored.sh - shipped by git-vendored:
# the step of the `update-vendored` job in .vendored/pkg/git-vendored/jobs.json
# (a git-cicd job a repository takes with an include line; see git-vendored's
# README, "The jobs git-vendored ships"). It installs or updates vendors with
# the repository's .vendored/install and opens a pull request. Run it from
# the repository's root. .vendored/install hands over to the target
# git-vendored first (it runs that version's installer with the same
# arguments), so the job works even when the installed version is defective.
#
# Inputs, as git-cicd hands a job's declared inputs to its step:
# CICD_INPUT_VENDOR (default all), CICD_INPUT_VERSION (default latest) and
# CICD_INPUT_PRIVATE ("true" adds --private). An input left empty gets its
# default. Each input is one element of an argv array, never part of a shell
# string, so a value is passed verbatim and never executed.
#
# There is no allow-labelled input and --allow-labelled is never passed: the
# update must never bring in a version a label (defect, eol) rules out.
# .vendored/install reads each vendor's labels itself, so `latest` passes
# over such versions and a run naming one (version=X.Y.Z) is refused.
#
# .vendored/install reads a public vendor with GITHUB_TOKEN, then GH_TOKEN,
# a private one with CICD_READ_TOKEN, then CICD_WRITE_TOKEN, and opens the
# pull request with CICD_WRITE_TOKEN (README, "Tokens"). The job declares
# both secrets, so CICD_READ_TOKEN, when set, reaches .vendored/install
# unchanged through the environment and reads private vendors and a private
# vendor's dependencies (no export is needed). A non-empty CICD_WRITE_TOKEN
# becomes GH_TOKEN (the pull request); otherwise GH_TOKEN and GITHUB_TOKEN
# are left as they are. No token is printed.
set -euo pipefail

ARGS=(.vendored/install "${CICD_INPUT_VENDOR:-all}"
      --version "${CICD_INPUT_VERSION:-latest}" --pr --deps=install)
if [ "${CICD_INPUT_PRIVATE:-}" = "true" ]; then
    ARGS+=(--private)
fi
if [ -n "${CICD_WRITE_TOKEN:-}" ]; then
    export GH_TOKEN="$CICD_WRITE_TOKEN"
fi
exec python3 "${ARGS[@]}"
