# Source check verify red after a template header change

> Captured: 2026-12-22

## What was happening

Evaluating epic gcd-4f9f (eval mode). Ran `git-cicd/git-cicd check --setup` from the repository root, as AGENTS.md says. Every needed job passed: test (1505 + 538 pytest, 100% coverage, bats ok), check-vendored, check-install, check-upgrade and check-version. The run still ended with `workflows do not match config: run git-cicd/git-cicd generate` / `FAILED - 5 of 9 jobs needed, 5 passed; the workflows do not match the config`.

The source verify differs from the committed workflows in two ways: the tool path (`git-cicd/git-cicd` vs `.vendored/pkg/git-cicd/git-cicd`), and the new template header comments from gcd-4f9f.1 (the Open row reads `(generated when a job has open in on)`, and the list of varying parts changed). Under rule 7 those headers can reach `.github/workflows/` only through `update-vendored`. `.vendored/pkg/git-cicd/git-cicd verify` reports `workflows match config`.

There was a second problem: `check --setup` runs the whole suite, not just setup. Running it and then `check --job test`, as AGENTS.md suggests, runs the 30-minute suite twice.

## Headache

Source check verify red after a template header change: every eval has to diff by hand to see that the red verdict is expected (tool path plus template headers that are still waiting on update-vendored). And `check --setup` followed by `check --job test` runs the full suite twice.
