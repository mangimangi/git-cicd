# An implement session cannot produce the "after" runs its measurement issue needs

> Captured: 2026-11-29

## What was happening

I was implementing epic gcd-c316 on branch `gcd-c316/impl`. gcd-c316.5 asks
me to measure runs of the new workflows on the epic's pull request. The
branch has no upstream: every `/mark-issue-implemented` push failed with
`fatal: The current branch gcd-c316/impl has no upstream branch`. The host
read API showed no pull request and no workflow run for the branch.

## Headache

An implement session cannot produce the 'after' runs its own measurement issue needs: gcd-c316.5 asks for runs of the epic's pull request, but the branch has no upstream (every mark-issue-implemented push fails) and no PR exists, so docs/what-a-run-costs.md 'After' holds projected numbers until someone opens the PR and re-measures.
