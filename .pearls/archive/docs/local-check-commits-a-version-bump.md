# Local ./git-cicd check commits a version bump on the branch

> Captured: 2026-11-29

## What was happening

Evaluating epic gcd-c316 on branch `gcd-c316/impl`. `./git-cicd check --setup`
compared the branch against `main` (the default target; the epic's pull
request would target `plan/git-dev-4ed0`, but none exists). `version-check`
failed, since the epic leaves the bump to the integration pull request, and
`git-semver check-bump` then made commit 99c259d (`chore: bump version (root
0.4.2 -> 0.4.3)`) on the local branch. A check run during eval should not
leave a commit; it had to be undone with `git reset --keep 654ac89`.

## Headache

Local ./git-cicd check commits a version bump on the branch
