# What a script is given

A setup or step script runs in the repository at the commit under test, with the repository's root as its working
directory. Exit 0 passes; anything else fails the job and stops its remaining steps.

Setup runs first, on the same machine: the job's own, then the one an [include line](include.md#the-limit) adds. What it installs on disk is all that reaches the steps; nothing else is passed
on. A failing setup is reported as *could not run*, apart from a failed step.

## The environment

The inherited environment, and:

| Variable | On `open` | On `merge` | On `cron` | By hand |
|---|---|---|---|---|
| `CICD_TRIGGER` | `open` | `merge` | `cron` | `manual` |
| `CICD_TARGET_BRANCH` | the pull request's target | the branch landed on | the branch the job runs on | the branch started on |
| `CICD_SOURCE_BRANCH` | the pull request's branch | as the target | as the target | as the target |
| `CICD_BASE` | the target's commit | the commit before the push, all zeros for a new branch | the branch's head | the run's commit |
| `CICD_HEAD` | the pull request's head | the landed commit | the branch's head | the run's commit |

| Variable | Value |
|---|---|
| `CICD_JOB` | the job's name in the config |
| `CICD_CHANGED_FILES` | the path of a file listing the changed files, one per line; empty on `cron`, by hand, and when they cannot be computed |
| `CICD_INPUT_<NAME>` | one per [declared input](inputs.md) |
| `CICD_READ_TOKEN`, `CICD_WRITE_TOKEN` | only when the job [declares it](secrets-and-permissions.md) and it is set |
| `GITHUB_TOKEN` | the workflow's own token, passed through |

A local `check` gives a script the same environment.

## No accidental injection

- A step is a file and fixed arguments, run directly. Nothing is assembled into a command line.
- Branch names, commits, changed files and input values reach a script only as environment variables or a file.
- The generated workflows follow the same rule: such a value is an `env:` entry, never `${{ }}` inside `run:`.
- What a form shows from the config (names, descriptions, choices) is written as JSON strings under
  `workflow_dispatch`, and `${{` in it is refused.
