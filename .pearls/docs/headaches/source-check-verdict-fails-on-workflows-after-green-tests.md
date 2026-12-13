# The source git-cicd check fails its verdict on workflows after every test passed

> Captured: 2026-12-13

## What was happening

Implementing gcd-e73d (/implement), last child gcd-e73d.4. Ran the full test job as AGENTS.md says, `env -u PYTHONUNBUFFERED git-cicd/git-cicd check --target plan/git-dev-f30c --force --job test`. Every suite passed (git-cicd, git-vendored, git-semver, ci/check-upgrade; 100% coverage; no bats failure), but the report ended `workflows do not match config: run git-cicd/git-cicd generate` and `FAILED - 1 of 9 jobs needed, 1 passed; the workflows do not match the config` (exit 1). `python3 .vendored/pkg/git-cicd/git-cicd verify` printed `workflows match config`.

## Headache

Implementing gcd-e73d: git-cicd/git-cicd check --job test (the AGENTS.md command) runs the source git-cicd, whose verify fails 'workflows do not match the config' whenever the package's tool path or templates differ from the installed release, so the local verdict is FAILED even though every test passed and the installed .vendored/pkg/git-cicd/git-cicd verify passes. AGENTS.md should say to run check with the installed tool, or the source check should verify with the installed copy.
