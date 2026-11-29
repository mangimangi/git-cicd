# Local git-cicd check bumps a plan unit branch

> Captured: 2026-11-29

## What was happening

Solo session for gsv-3405 (a words-only unit delivering into `plan/git-dev-4ed0`, which must not bump the version). Running `.vendored/pkg/git-cicd/git-cicd check` (and `check --setup`) locally ran `version-check` (`git-semver check-bump`) against `main` and committed `chore: bump version (root 0.5.0 -> 0.5.1)` in the checkout each time; I had to `git reset --hard` it away twice.

## Headache

Running git-cicd check locally on a unit branch that must not bump (it delivers into plan/**) still runs version-check against main and auto-commits a patch bump. A unit branch targeting plan/** should skip version-check locally, or the local check should default to --no-fix.

## Update

- 2026-11-29: fixed in gsv-4fd1. `git-semver check-bump` now decides whether the bump can be pushed before writing anything; by default (no `--fix`), when it cannot (no `CICD_WRITE_TOKEN` locally, among other reasons), it makes no commit and changes no file, and fails with the reason and the `git-semver bump` command. A local `git-cicd check` no longer leaves a bump commit; pass `--fix` to ask for one.
