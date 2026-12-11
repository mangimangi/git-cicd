# AGENTS.md's generate command runs the source git-cicd, not the installed one

> Captured: 2026-12-11

## What was happening

Implementing gcd-56ee.1 (renaming this repository's jobs). After changing `.vendored/configs/git-cicd.json`, AGENTS.md says to run `git-cicd/git-cicd generate` and commit what it writes. Running it rewrote all seven files under `.github/workflows/`, replacing `python3 .vendored/pkg/git-cicd/git-cicd ...` with `python3 git-cicd/git-cicd ...` in every step and header comment. I reverted that and ran `.vendored/pkg/git-cicd/git-cicd generate`, which changed only `git-cicd-open.yml`, and `verify` passed.

## Headache

AGENTS.md says to run `git-cicd/git-cicd generate` after changing `.vendored/configs/git-cicd.json`. The source tool writes its own path (`python3 git-cicd/git-cicd ...`) into every workflow, but the committed workflows carry `.vendored/pkg/git-cicd/git-cicd`, so following the instruction rewrites all seven workflow files. The right command is `.vendored/pkg/git-cicd/git-cicd generate` (rule 7). The same text is in `git-vendored/README.md`, section "Developing git-vendored".
