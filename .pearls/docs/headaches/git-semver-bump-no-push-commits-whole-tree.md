# git-semver bump --no-push commits the whole working tree

> Captured: 2026-12-12

## What was happening

Implementing epic gcd-2354 (/implement). AGENTS.md's Process says a package change runs `.vendored/pkg/git-semver/git-semver bump patch --subdir <package> --no-push`. Run with the issue's work still uncommitted (git-vendored for gcd-2354.1, git-semver for gcd-2354.4, git-cicd for gcd-2354.3), it committed every change in the working tree, not only `VERSION` and `CHANGELOG.md`, as `chore: bump version to <package>/vX.Y.Z`. It also wrote the CHANGELOG entry from every commit subject since the last tag, pearls/estimate/refine commits included. Each time the commit had to be amended into the issue's commit and the generated entry rewritten by hand.

## Headache

git-semver bump --no-push commits the whole working tree. It should commit only the files it writes. Otherwise AGENTS.md should say to bump on a clean tree and then rewrite the generated entry.
