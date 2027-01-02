# What a run costs

GitHub bills each runner job of a private repository's run on its own, rounded up to a whole minute. A runner job is
one machine: see [Runner jobs](workflows.md#runner-jobs) for how `runner_jobs` spreads a config's jobs over them.

| Run | Runner jobs, `single` | Runner jobs, `per-job` |
|---|---|---|
| needs no job | 1 | 1 |
| needs N jobs that declare no secret | 1 | N + 2 |
| needs K groups of jobs that declare a secret | K + 2 | |
| a manual or scheduled run of one job that declares a secret | 3 | 3 |
| a manual run of one that declares none | 1 | 3 |

The two beside the jobs' own are the one that decides and the one that reports.

## When a pull request is slow

[`runner_jobs`](workflows.md#runner-jobs) trades time for machines:

- `single` runs the needed jobs one after another on one machine (jobs that declare a secret
  have [their own](workflows.md#runner-jobs)). The machine's start and the checkout are paid once, and the
  pull request waits for the sum of the jobs.
- `"runner_jobs": "per-job"` runs them side by side, each on a machine of its own. The pull request waits for its longest
  job, and each job pays its own start, checkout and setup.

## What was measured

On git-cicd's own runs, by adding up the billed minutes of every runner job:

- **`single` trades time for minutes.** A pull request with three jobs that declare nothing ran in one runner job: 6
  billed minutes and 318 seconds. The same jobs side by side would have billed about 10 minutes and taken about 200
  seconds.
- **Short jobs gain both ways.** A run whose jobs take seconds costs one minute instead of one per job, and ends sooner,
  since no further machine has to start.
- **The queue is cheap.** Merge and manual runs on one branch wait for each other, in a billed step. On a branch that
  takes one merge at a time the wait is one or two seconds.
- **A run that need not start is the cheapest.** The Open and Merge workflows start only for
  [the branches the config names](workflows.md#branch-filters). Give a job the branches it is for, and name the ones worth
  the minutes in `runner_branches`; the others are [checked locally](check-locally.md#a-branch-the-runner-does-not-act-for).

## Which to choose

- `single` where minutes are billed, or the jobs are short.
- `per-job` where they are not billed (a public repository) and the time to a verdict matters.
- Give each job `paths`: a job that is not needed costs nothing in either.
