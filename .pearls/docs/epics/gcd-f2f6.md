# A failed non-blocking job no longer turns its runner job red

Plan `git-dev-f30c`, follow-up from the medici planner (2026-12-13). Repository: `mangimangi/git-cicd`, package `git-cicd` (0.8.1). Base: `plan/git-dev-f30c`. Build only what is below.

## How to work

- Build the issues yourself, in this session, one after another. Do not start background agents and do not use worktrees.
- Before the session ends, `git status` shows nothing under `.claude/`; never commit anything under `.claude/`.
- Refine to one issue, two at most.
- Do not merge the pull request into the plan branch yourself; the planning session merges it after reading the verdict.

## What was seen

A job that declares a secret (or a permission beyond the default) runs in a runner job of its own or of its group (`run-<job>` or `run-<job>-<job>`). That runner's step is `git-cicd run-job <job> ...`, and `cmd_run_job` ends `return 0 if result["state"] == "passed" else 1`, blocking or not. So when a non-blocking job fails, its runner job's check run is red while `Verdict / git-cicd:verdict` is "PASSED". In medici-dev the non-blocking `test-latest` shares a group with `test`; a pull request with a green verdict shows a red check run and reads as failed.

The jobs that hold nothing do not have this: `run-jobs` exits 0 whatever the results, and the report gives the verdict.

## What to build

1. **`git-cicd run-job` exits 0 when a non-blocking job fails.** The result file, the result line, the log and the report are unchanged: the report still says the job failed, marked "(non-blocking)", and the verdict still does not count it. A blocking job's failure exits 1 as now. In a group's runner job the steps of the jobs after it still run as now. Check each caller of `run-job` in the workflow templates (open, merge, manual, cron) and the local `git-cicd check`, and say in the pull request what each does with the exit code; a manually started single job (`manual`) that is non-blocking and fails must still be visibly failed somewhere a person looks (its report and summary); if today only the red runner job shows that, say so and keep the manual trigger's exit as it is.
2. README: the `blocking` row and the section on runner jobs say that a failed non-blocking job leaves its runner job green and is shown in the report.

## Proof

- A test: a non-blocking failing job through `run-job` exits 0 with a failed result; a blocking one exits 1.
- A test at the workflow level, in the way the repository's tests already render or run the generated workflows, that a group with a passing blocking job and a failing non-blocking job ends with every runner step successful and the verdict PASSED naming the non-blocking failure.
- While working run only the tests for what you change; the full `ci/test.sh` once before pushing.

## Release

git-cicd 0.8.2; the changelog entry names what a consumer sees. No template change that makes a consumer's generated workflows differ, unless the fix needs it; if it does, say so in the pull request and the changelog ("run `git-cicd generate` after the update" is done by `update-vendored`).

No change to any other repository or package.
