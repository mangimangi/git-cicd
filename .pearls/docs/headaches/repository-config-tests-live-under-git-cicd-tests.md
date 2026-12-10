# Repository-config tests live under git-cicd/tests/, outside the "nothing under git-cicd/" rule

> Captured: 2026-12-10

## What was happening

Implementing gcd-ab12.2: adding git-vendored's `real-install` and `validate` jobs to `.vendored/configs/git-cicd.json`, a `git-vendored` component to `.vendored/configs/git-semver.json`, and regenerating the workflows. `ci/test.sh` then failed 26 tests in `git-cicd/tests/test_own_jobs.py`, `test_workflow.py` and `test_package_versions.py` (exact job list, `run-version-check` runner job renamed to `run-version-check-real-install` because both declare `CICD_WRITE_TOKEN`, an extra `git-vendored/v0.5.0` release tag).

## Headache

gcd-ab12.2 said nothing under git-cicd/ changes except bats tests of ci/, but git-cicd/tests/test_own_jobs.py, test_workflow.py and test_package_versions.py assert this repository's exact job list, generated workflows (version-check now shares a runner job with real-install, same secret) and release tags; adding git-vendored's jobs and semver component forced edits there. Refinement should list the repository-config tests under git-cicd/tests/ as touched by any change to .vendored/configs/.
