# git-cicd check reports "workflows do not match config" on origin/main too

> Captured: 2026-12-12

## What was happening

Eval of epic gcd-dd2d, in-session test run: `git-cicd/git-cicd check --setup --job test` from the repository root, as AGENTS.md documents. The test job passed (git-vendored 1489 pytest, bats green, 100% coverage; git-cicd and git-semver at the gate), but the run ended:

    workflows do not match config: run git-cicd/git-cicd generate
    FAILED - 1 of 9 jobs needed, 1 passed; the workflows do not match the config

A clean checkout of `origin/main` shows the same thing: `git-cicd/git-cicd generate` rewrites 7 files under `.github/workflows/` (45+/45-). The branch under eval changes no workflow, config or template.

## Headache

git-cicd/git-cicd check reports 'workflows do not match config' on origin/main too. The likely cause is that the source `git-cicd/git-cicd` (the code being changed) generates differently from the installed release that wrote the committed workflows (rule 7). If so, the documented local command can never pass between releases, and a green test job looks like a failed run.
