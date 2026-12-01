# Eval's local ./git-cicd check targets main, fails version-check and commits a bump again

> Captured: 2026-11-29

## What was happening

Evaluating epic gcd-c316 on branch `gcd-c316/impl` (its pull request #51 into
`plan/git-dev-4ed0` now exists). `./git-cicd check --setup` still compared the
branch against `main` (the branch's upstream is `origin/gcd-c316/impl`, so the
target fell back to `main`), needed `version-check`, and failed it. `git-semver
check-bump` then committed b2aa909 (`chore: bump version (root 0.4.2 ->
0.4.3)`) on the local branch; it had to be undone with `git reset --keep
3183bc6`. The check should take the pull request's base when one exists, or
check-bump should not commit when run locally.

## Headache

Eval's local ./git-cicd check targets main, fails version-check and commits a bump again
