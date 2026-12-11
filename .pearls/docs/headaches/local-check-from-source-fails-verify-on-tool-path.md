# Local check from the source tool fails verify on the tool path

> Captured: 2026-12-11

## What was happening

Evaluating epic gcd-36c3, running the checks the way AGENTS.md says:
`git-cicd/git-cicd check --setup` from the repository's root. Every job passed
(test, version-check, vendor-check, real-install, upgrade-check), yet the run
ended `FAILED - 5 of 9 jobs needed, 5 passed; the workflows do not match the
config`. The verify step regenerates the workflows with the tool path
`git-cicd/git-cicd` (the source tool that ran), while the committed workflows
name `.vendored/pkg/git-cicd/git-cicd`; the diff is only that path.
`.vendored/pkg/git-cicd/git-cicd verify` reports "workflows match config".

## Headache

Running the documented local check from the source tool always ends red on a
tool-path-only workflow mismatch, which looks like a real failure. Either the
source tool should verify with the installed tool path when one is installed,
or AGENTS.md should run the check with `.vendored/pkg/git-cicd/git-cicd` (or
say to ignore that line locally).
