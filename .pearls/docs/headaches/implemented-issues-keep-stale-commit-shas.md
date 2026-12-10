# Implemented issues keep commit SHAs that no longer exist after the branch history changes

> Captured: 2026-12-10

## What was happening

Re-running `/implement gcd-478d` on `gcd-478d/impl` after the previous implement session (95c6f952) exited 1. All three children (gcd-478d.1, .2, .3) have status `implemented`, but the commits recorded on them (`f931e386035859a549ac008295f59548ef67e8cb`, `07be66d78be43c7ca183a0bba174ddaa6a50a24e`, `fc75dbd2c8a228dcfc5c5f7f2475bc520f54774b`) exist neither locally nor on `origin/gcd-478d/impl` (`git cat-file -t` fails for each). The real commits on the branch are `874d43e448a636580fd752c29334d8d8e54e9861` (follow-up of `1436133`) for .1, `5bc4e65be2f93c20349625072f524bc3839e8342` for .2 and `c58376fa2574267c545592a3da6f2aae8672343c` for .3. `/mark-issue-implemented gcd-478d.1 874d43e…` fails twice with `Error: Issue 'gcd-478d.1' is not in_progress (status: implemented)`. There is no command to correct the recorded commit, so a re-run implement session cannot repair it.

## Headache

Implemented issues keep commit SHAs that no longer exist after the branch history changes
