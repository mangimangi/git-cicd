# Local git-cicd check always fails on workflows, and check-install cannot run one case

> Captured: 2026-12-12

## What was happening

Evaluating epic gcd-dd2d (git-vendored 0.7.1) on branch `gcd-dd2d/impl` at c505dbb. `git-cicd/git-cicd check --setup` ended `FAILED - 5 of 9 jobs needed, 4 passed, 1 failed; the workflows do not match the config`. Running `git-cicd/git-cicd generate` rewrote seven `.github/workflows/git-cicd-*.yml` files, and the only change was the tool path (`.vendored/pkg/git-cicd/git-cicd` became `git-cicd/git-cicd`), not anything the branch changed. In the same run, check-install failed at its second case, `labelled`, and stopped there. I could only see whether `move-config-registry` (the case this epic added) passed by copying `git-vendored/ci/check-install.sh` to the scratchpad and removing `labelled` from `run_once`'s list.

## Headache

Running git-cicd/git-cicd check locally reports 'the workflows do not match the config' on every branch: the source tool regenerates .github/workflows with the tool path git-cicd/git-cicd instead of .vendored/pkg/git-cicd/git-cicd, so the local verdict is FAILED even when CI would pass; and check-install has no way to run one case, so a failing early case (labelled) hides whether later cases (move-config-registry) pass. To see them I had to copy the script and edit run_once's list.
