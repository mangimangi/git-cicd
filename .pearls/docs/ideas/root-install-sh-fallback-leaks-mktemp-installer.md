# Root install.sh no-checkout fallback leaks its mktemp installer

> Captured: 2026-12-10

## Context

Eval of epic gcd-3617 (git-cicd moved into the package `git-cicd/`), reviewing gcd-3617.2's new root
`install.sh` (commit ef4870a). With no VENDOR_CHECKOUT and no `git-cicd/install.sh` beside it, it downloads
the package installer into `mktemp` and then `exec bash "$INSTALLER"`, so the temporary file is never removed.
Related: `ci/test.sh` messages still tell the reader to run `./git-cicd check --setup`, a command that moved
to `git-cicd/git-cicd` (headache ci-test-messages-name-a-removed-command).

## Idea

Root install.sh no-checkout fallback leaks its mktemp installer: run the downloaded installer without `exec`
(and remove it with a trap), or download into a temp directory that is cleaned up afterwards. Fix the stale
`./git-cicd check --setup` messages in `ci/test.sh` in the same go.
