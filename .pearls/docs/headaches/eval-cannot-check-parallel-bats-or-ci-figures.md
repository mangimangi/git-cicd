# Eval cannot check the parallel bats path or the CI figures

> Captured: 2026-12-22

## What was happening

Evaluating epic gcd-d294 (children .1, .2 and .3) with `git-cicd/git-cicd check --setup` on branch `gcd-d294/impl`. This container has no GNU parallel, so `ci/test.sh`, `git-vendored/ci/test.sh` and `git-semver/ci/test.sh` printed "GNU parallel is not installed; bats runs ... one after another". So the `bats --jobs` path was proved only by bats stubs and by the implementer's report of three green runs. No issue had a `pr_number`, so the before/after CI figures and check-install's token-run seconds, which gcd-d294.1 and .2 require, could not be checked. The planning doc `.pearls/docs/epics/gcd-d294.md` still shows them as "CI" placeholders.

## Headache

Eval cannot check the parallel bats path or the CI figures. Possible fixes: have the PR step take the figures, or have setup install GNU parallel wherever the CI runners have it.
