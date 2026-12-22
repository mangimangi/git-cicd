# The documented `git-cicd/git-cicd check` always fails verify on the tool path

> Captured: 2026-12-22

## What was happening

Evaluating epic gcd-42c1 (eval mode). Ran the full suite with `git-cicd/git-cicd check --setup` from the repository root, as AGENTS.md says. Every job passed (test, check-vendored, check-install, check-upgrade, check-version; coverage 100%). The run still ended with `workflows do not match config: run git-cicd/git-cicd generate` / `FAILED - 5 of 9 jobs needed, 5 passed; the workflows do not match the config` (exit 1). `git-cicd/git-cicd verify` diffs only the tool path in every workflow (`.vendored/pkg/git-cicd/git-cicd` committed vs `git-cicd/git-cicd` generated). `.vendored/pkg/git-cicd/git-cicd verify` reports `workflows match config`. The source tool's verify fails the same way on a worktree of origin/main.

## Headache

Running the documented check command 'git-cicd/git-cicd check' from the repository root always ends FAILED with 'the workflows do not match the config', even on origin/main: verify run by the source tool regenerates the workflows with the tool path git-cicd/git-cicd, while the committed workflows name .vendored/pkg/git-cicd/git-cicd. Every job passes, but the verdict line is red, so an eval or implement session has to diff by hand to find out that only the tool path differs. AGENTS.md tells sessions to run exactly this command. Either AGENTS.md should say to run .vendored/pkg/git-cicd/git-cicd check, or the source tool's verify should generate with the configured/installed tool path.
