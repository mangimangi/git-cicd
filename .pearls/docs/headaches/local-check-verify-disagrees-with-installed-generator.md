# Local `git-cicd/git-cicd check` says the workflows do not match while CI's installed git-cicd says they do

> Captured: 2026-12-13

## What was happening

Solo session for gcd-d356, on `gcd-d356/impl`, which carries all of gcd-e73d (git-cicd 0.9.0). Running the test job the way AGENTS.md describes, `git-cicd/git-cicd check --job test`, the test job passed but the run ended with `FAILED ... the workflows do not match the config` ("run git-cicd/git-cicd generate"). Running `.vendored/pkg/git-cicd/git-cicd verify`, which is the installed 0.8.2 that CI runs, printed `workflows match config`. The parent commit `4a22689` gives the same mismatch, so this change did not cause it.

## Headache

Locally `git-cicd/git-cicd check` (the source, as AGENTS.md says to run it) fails "workflows do not match config" on a branch that changes git-cicd's generator (gcd-e73d, 0.9.0). The installed .vendored/pkg/git-cicd/git-cicd verify (what CI runs) says they match. The documented local command disagrees with CI until the release reaches .vendored/ (seen in gcd-d356).
