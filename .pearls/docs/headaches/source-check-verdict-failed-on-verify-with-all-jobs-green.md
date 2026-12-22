# git-cicd check from source ends FAILED on verify even when every job passes

> Captured: 2026-12-22

## What was happening

In the gcd-03f3 eval, `git-cicd/git-cicd check --setup` ran for 23 minutes. Every needed job
passed: test (coverage 100%), check-vendored, check-install, check-upgrade and check-version.
The verdict still came out
`FAILED - 5 of 9 jobs needed, 5 passed; the workflows do not match the config`, because
`verify` run from source reported `workflows do not match config`. The committed
`.github/workflows/` name `.vendored/pkg/git-cicd/git-cicd` and carry older template text. The
same failure happens on the epic's base commit (1fda9b1^), and the installed
`.vendored/pkg/git-cicd/git-cicd verify` passes. So an evaluator has to diff `verify` by hand
on every pass to tell this expected red from a real one.

## Headache

git-cicd check from source ends FAILED on verify even when every job passes. Wish: `check` from
source could run the installed `verify`, or report the source/installed tool-path mismatch as
expected rather than FAILED.
