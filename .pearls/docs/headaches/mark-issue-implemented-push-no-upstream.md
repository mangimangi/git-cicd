# mark-issue-implemented push fails on a fresh implement branch (no upstream)

> Captured: 2026-11-28

## What was happening

Implement mode for epic ght-16d1 on branch `ght-16d1/impl`, which has no upstream on `origin`. After each child (ght-16d1.1 to .5), `/mark-issue-implemented <id> <sha>` ran `prl impl` and committed `.pearls/issues.jsonl`. Both worked, but its final `git push` failed every time with:

    fatal: The current branch ght-16d1/impl has no upstream branch.

The skill allows only plain `git push`, so it could not run `git push --set-upstream origin ght-16d1/impl`. It reported the failed push on every child even though the mark had landed locally.

## Headache

mark-issue-implemented's git push fails on a fresh implement branch (no upstream: fatal: The current branch ght-16d1/impl has no upstream branch) for every child; the mark and commit land locally but the skill reports a failed push each time
