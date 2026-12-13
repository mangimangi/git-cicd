# Local `git-cicd/git-cicd check` always reports the workflows out of date

> Captured: 2026-12-12

## What was happening

Evaluating epic gcd-2354 (`/eval`), running the tests the way AGENTS.md says: `git-cicd/git-cicd check --job test` from the repository's root. Every run ends with `workflows do not match config: run git-cicd/git-cicd generate` and `FAILED`, even on a clean copy of `origin/main`. Running `generate` from the source path writes `git-cicd/git-cicd` as the tool path in the workflows where the committed ones have `.vendored/pkg/git-cicd/git-cicd`, so the comparison never matches. An evaluator cannot tell a real drift from this one without regenerating on main.

## Headache

git-cicd/git-cicd check (as AGENTS.md says) always fails 'workflows do not match config'. Either a local check should compare using the installed tool path, or AGENTS.md should name `.vendored/pkg/git-cicd/git-cicd check` for local runs.
