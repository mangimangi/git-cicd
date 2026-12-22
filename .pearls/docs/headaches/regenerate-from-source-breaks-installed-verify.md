# Regenerating this repository's workflows from source breaks the installed verify

> Captured: 2026-12-22

## What was happening

Implementing gcd-4f9f.2 (/implement gcd-4f9f): the issue's Release step says to run `git-cicd/git-cicd generate` from source and commit what it writes, expecting `.github/workflows/git-cicd-open.yml` unchanged. It rewrote all 7 workflows: the tool path became `git-cicd/git-cicd` and the template header comments changed in gcd-4f9f.1 were written in. `python3 .vendored/pkg/git-cicd/git-cicd generate` (installed 0.10.0) wrote nothing, and `verify` says `workflows match config`.

## Headache

gcd-4f9f.2 asks to regenerate this repository's workflows from source with git-cicd/git-cicd generate and commit the output, expecting git-cicd-open.yml unchanged. From source the tool path becomes git-cicd/git-cicd and every template header change is written into all 7 workflows; CI verifies with the installed 0.10.0 (rule 7), so committing them would fail verify. Reverted; the installed generate writes nothing, and the source output's on: block of Open is unchanged (no branches key). The header comments reach .github/workflows/ only through update-vendored. Briefs that touch templates should say: regenerate with the installed tool, not the source.
