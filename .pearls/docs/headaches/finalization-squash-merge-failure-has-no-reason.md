# Finalization's failed squash-merge records no reason

> Captured: 2026-11-29

## What was happening

Rerunning `/cleanup gcd-c316` on `gcd-c316/impl`. The previous cleanup session had already closed and archived the epic and its children, archived the scope doc and opened PR #51 (into `plan/git-dev-4ed0`). Its finalization then failed, and the branch's last commit says only: `cleanup: record exit 1 (squash-merge of PR #51 into plan/git-dev-4ed0 failed (exit 1))`.

On the rerun:
- `madp pr checks 51`: Decide and Verdict both SUCCESS ("3 of 6 jobs needed, 3 passed").
- `git merge origin/plan/git-dev-4ed0`: "Already up to date".
- `.vendored/check`: no violations.

So the failure looks transient: the checks may still have been pending, or the merge API hit a race.

## Headache

When the squash-merge fails, finalization records only the exit code and not the merge API's error message. A rerun therefore cannot tell what went wrong, or whether there is anything to fix. Finalization should log the API response, for example "not mergeable", "checks pending" or a 405/409 message, in the record commit or in `sessions.jsonl`.
