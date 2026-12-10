# git-vendored's released_commit misses the pre-move releases; git-cicd's tests hard-code the package list

> Captured: 2026-12-10

## What was happening

Implementing gcd-86ca.1 (git-semver comes in as the package git-semver/). Running `bash ci/test.sh` from the root on a full (non-shallow) checkout of `gcd-86ca/impl`, based on `plan/git-dev-f30c`.

## Headache

1. `git-vendored/tests/conftest.py` `released_commit()` runs `git log --reverse HEAD -- git-vendored/VERSION`. History simplification follows only the TREESAME first parent through `5b719d6` (the merge that attaches git-vendored's history with no file changes), so it lists only `e7f3cf7`. `test_package_self_update.py::test_bootstrap_installs_what_0_4_1_installs_and_registers_the_package` and the `0.1.0` cases of `test_release_upgrade.py` then fail with "git-vendored's release ... is not in this repository's history (a shallow checkout? ...)". This also happens at the base commit, so it was there before this change. Adding `--full-history` to that `git log` would probably find the releases.

2. `git-cicd/tests/bats/test.bats` (its fake checkout gets a `ci/test.sh` only for git-vendored) and `git-cicd/tests/test_package_versions.py` (the exact set of tags a release makes) hard-code the package list. Adding a package (git-semver) therefore means changing tests under `git-cicd/`, even though the epic says nothing under `git-cicd/` changes.
