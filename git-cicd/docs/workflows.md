# The generated workflows

`git-cicd generate` writes one GitHub Actions workflow per trigger the config uses, and one per job that can be started
by hand. They are the repository's files: commit them, never edit them.

| Trigger | Workflow | File under `.github/workflows/` | Written when |
|---|---|---|---|
| `open` | `Open` | `git-cicd-open.yml` | a job has `open` in `on` |
| `merge` | `Merge` | `git-cicd-merge.yml` | a job has `merge` in `on` |
| `cron` | `Cron` | `git-cicd-cron.yml` | a job has `cron` in `on` |
| by hand | the job's row, as `Release / web:release` | `git-cicd-manual-<job>.yml` | one for each job without `"manual": false` |

`generate` removes a `git-cicd-*.yml` file above that the config does not call for, and names every file it writes or
removes. `git-cicd verify` compares each whole file with what the config gives and fails, naming the command to run,
when one is missing, differs or is left over. Every run does this, so a stale workflow fails the verdict.

## What varies with the config

Which jobs a change needs is decided when a workflow runs, so most of the config never reaches the files. What does:

- the schedules, and the branches the Open and Merge workflows start for;
- the runner jobs: which jobs have one, their rows, secrets and permissions;
- the name and form of each manual workflow;
- `runner`, `runner_jobs` and `max_parallel`, and the path git-cicd is installed at.

## Runner jobs

A *runner job* is one job of a workflow run: one machine. `Checks / git-cicd:run` is always the first. It sets the
status to pending as soon as it has checked out git-cicd, and decides which jobs are needed. How the needed jobs are
then spread is the config's `runner_jobs`.

A job *declares something* when it has `secrets`, or `permissions` above its trigger's default.

| | `single` (default) | `per-job` |
|---|---|---|
| Jobs that declare nothing | run one after another in `Checks / git-cicd:run` | one runner job each |
| Jobs that declare something | one runner job for all that declare exactly the same | one runner job each |
| What jobs share | the machine and checkout of their runner job, in the config's order | nothing |
| Time | the sum of the jobs that share a machine | the longest job |
| Cost | few runner jobs ([What a run costs](what-a-run-costs.md)) | one per needed job, and two more |

In both, a job that fails does not stop the others, a job that is not needed is skipped, and `Report / git-cicd:report`
collects the results when jobs ran outside the first runner job. In a run without such jobs, the first one reports.

**No job shares a machine with one that declares less.** Jobs share a runner job only when their secrets, as a set, and
their resulting permissions are identical. Its row names them all: `Check Version + Check Install /
web:check-version+check-install`.

**With `per-job`, a job finds nothing an earlier one left behind.** Give it a `setup` that makes what it needs. In
`single` a job may see what an earlier one built or installed, but do not rely on it: locally, or after a change of
`paths`, that job may not have run.

A local `git-cicd check` runs the needed jobs one after another, whatever `runner_jobs` says.

## Branch filters

The Open and Merge workflows start only for the branches their jobs name: the union of the `branches` of every job with
that trigger. A pull request into another branch starts nothing at all ([no run and no
status](report.md#the-status-to-wait-on)).

GitHub reads some patterns differently. One that holds `?`, `+`, `[`, `]`, `!`, `\`, `***` or a `**/` segment cannot
be passed on, so the workflow then starts for every branch, and `generate` says which pattern is the cause. git-cicd
still decides each job against the branch, so such a run may find nothing to do; it never misses a job.

## What each workflow does

| | `Open` | `Merge` | by hand | `Cron` |
|---|---|---|---|---|
| Event | `pull_request` | `push`, no tags | `workflow_dispatch` | `schedule` |
| Token of the scripts | read-only | may write contents and pull requests | as `Merge` | as `Merge` |
| Checkout | the commit | full history and tags | full history and tags | full history and tags |
| Overlap | a newer push cancels the older run | one at a time per branch, never cancelled | in `Merge`'s queue | no queue |

A job's `permissions` come on top of its trigger's default. The runner jobs that post the status may also write
statuses.

**The queue.** A Merge or manual run waits, in its first runner job, until no earlier Merge or manual run on the same
branch is queued or running. A GitHub concurrency group would cancel a waiting run when a newer one joins, and a
release must not be skipped. It checks out twice: first the tool, to mark the commit and wait, then the full history,
which so holds what the runs before it pushed.

**A replaced Open run.** A newer push cancels the older run's jobs. A run that finds the pull request's head has moved
on fails before it starts a job, since that job would cancel the newer run's.

**When a step cannot reach the host.** A status that cannot be set, or a queue that cannot be read, fails the step and
the run. When the checkout itself fails there is no tool to post a verdict: the run is red, and the status stays absent
or pending, which is never a pass.

**Schedules.**

- GitHub runs them only from the default branch's copy of the file, so a new schedule does nothing until it is merged.
- GitHub switches a schedule off after a long time without activity. Switch it on again in the Actions tab;
  [`workspace check`](workspace.md) reports it.
- Each job runs on the head of each of its `branches`, with that commit's config. `max_parallel` is how many branches
  of one runner job run at once.

The workflows use GitHub's own checkout and artifact actions only. They install no language: a job's setup does.

## The runner

`runner` is the machine label written as `runs-on` of every runner job. A list means a machine that has all of them:

```json
"runner": ["self-hosted", "linux", "x64"]
```

A label is letters, digits, `.`, `_` and `-`. There is one setting for all jobs.
