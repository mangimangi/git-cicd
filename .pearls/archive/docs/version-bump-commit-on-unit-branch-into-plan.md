# A version bump commit appears on a unit branch that delivers into a plan branch

> Captured: 2026-11-29

## What was happening

Solo session for gcd-2a70 (unit 2b of plan `git-dev-4ed0`, delivering into
`plan/git-dev-4ed0`). After committing the implementation, `git diff
origin/plan/git-dev-4ed0 -- VERSION` showed `VERSION` at 0.4.3. `git log`
showed `fa54aeb chore: bump version (root 0.4.2 -> 0.4.3)`, authored by
`medici` at 13:07, between the estimate commit (`2306bbd`) and the
implementation commit. No local git hook exists (`.git/hooks` holds only
samples, and `core.hooksPath` is unset). The bump also wrote a `[0.4.3]`
CHANGELOG section listing commit subjects above `[Unreleased]`.

## Headache

A 'chore: bump version (root 0.4.2 -> 0.4.3)' commit authored by medici appeared on gcd-2a70/impl during the solo session (between the estimate and the implementation commit), although the issue says the unit must not bump VERSION (the integration PR into main bumps once). It had to be reverted by hand (commit 99ab85d). Whatever bumps on a unit branch delivering into plan/* should skip branches whose PR target is not main.
