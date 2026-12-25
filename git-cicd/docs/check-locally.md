# Checking locally

The jobs CI runs on a pull request run on your machine with one command, without network or a GitHub environment:

```bash
.vendored/pkg/git-cicd/git-cicd check --setup     # the first time
.vendored/pkg/git-cicd/git-cicd check             # afterwards
```

`check` decides which jobs of the `open` trigger the change needs, runs them one after another, and prints the
[report](report.md) and verdict CI would give. Commit first: the change is what the branch's commits hold.

## What it compares

| Option | Default |
|---|---|
| `--target` | `CICD_TARGET_BRANCH` when set, else the upstream's branch (unless it is the branch's own copy), else the remote's default branch, else `main` |
| `--source` | the current branch |
| `--base` | `origin/<target>`, else `<target>` |
| `--head` | `HEAD` |

The first line it prints is the target and where it came from. **Name the target when the pull request does not go
into the default branch** (`--target plan/x`), or jobs meant for the default branch run.

## Checking only what changed since a commit that passed

By default every check compares with the target, so once a branch changed one job's files, each later check runs that job
again. After a commit that passed, name it as the base:

```bash
.vendored/pkg/git-cicd/git-cicd check --base <commit that passed>
```

Each job is then decided from the diff from that commit to the head, by the same rules as ever
([What affects a job](when-a-job-runs.md#what-affects-a-job)): its `paths`, and `needs_nothing`. For example, `test-api`
has the `paths` `api/**`, `test-web` has `web/**`, `docs/**` is in `needs_nothing`, and the branch has changed both
`api/` and `web/`, and passed.

The next commit changes only a file under `docs/`. With the commit before it as the base, no job runs:

```text
  1 changed file
  --base: this verdict covers only the changes from 9bd27aa, so it is not the runner's for target main
  test-api: not needed (only needs_nothing files changed)
  test-web: not needed (only needs_nothing files changed)
...
  --base: this verdict covers only the changes from 9bd27aa, so it is not the runner's for target main
workflows match config
PASSED - nothing was run: only needs_nothing files changed (run with --force to run them anyway)
```

The one after it changes only a file under `web/`. With the commit before it as the base, one job runs:

```text
  1 changed file
  --base: this verdict covers only the changes from 01e4af2, so it is not the runner's for target main
  test-api: not needed (no changed file matches paths)
  test-web: needed (1 changed file matches paths)
...
  --base: this verdict covers only the changes from 01e4af2, so it is not the runner's for target main
workflows match config
PASSED - 1 of 2 jobs needed, 1 passed
```

**The base must be an ancestor of the head**: otherwise, as after a rebase, the comparison starts at their common
ancestor, so more may run than you meant and a change only the base had is not seen, and with a base that is not a commit
here every job for the target is needed. The note says which:

```text
  2 changed files
  --base: fe791af is not an ancestor of the head, so this verdict covers the changes from their common ancestor 59c238b and is not the runner's for target main
```

```text
  changed files not known: base '9bd27aa' is not a commit in this repository
  --base: base '9bd27aa' is not a commit in this repository, so every job for target main was needed and this verdict is not the runner's
```

**The base must be a commit whose own check ran and passed for the same target**; a failure from before it is not seen.
Which commits passed is the caller's to record.

git-cicd keeps no record of results. Which jobs it finds needed depends only on the tree, the base and the target, never
on what ran on this machine before. That is what makes it, with the pull request's own base, the answer the runner gives.

These jobs still run one after another here. To run a pull request's jobs side by side in CI, see
[When a pull request is slow](what-a-run-costs.md#when-a-pull-request-is-slow).

## Options

| Option | What it does |
|---|---|
| `--setup` | runs each job's setup first; off by default, because setup installs things for real |
| `--job NAME` | considers only this job; may repeat. It still runs only when the change needs it |
| `--any-target` | does not apply the jobs' `branches`; everything else is decided as usual |
| `--force` | runs the `open` jobs (or those named with `--job`) whatever their `branches` and `paths` say |

`--any-target`, `--force`, and a `--base` or `--head` other than the default say in the
[report](report.md#the-report) that the verdict is not the runner's. When no job runs, the last line says
why and which option would run them.

**A pull request into a branch no job names** gets no verdict from the runner. This checks it as if it went into a branch
the jobs name:

```bash
.vendored/pkg/git-cicd/git-cicd check --target plan/x --any-target --setup
```

## A secret that is not set

A needed job that declares a secret which is not set here is **not run**, whatever the options. Its row and a line of
the report name the secret, and the verdict does not fail for it, so a `PASSED` with such a line says nothing about
that job: the runner runs it. Set the secret in the environment to run it here.

A job named with `--job` that is not run for this reason does fail the verdict: it was asked for, and nothing was
checked.

A job that can do its work here without the secret says so in its config:

```json
"contract": {
  "on": ["open"], "branches": ["main"], "steps": ["ci/contract.sh"],
  "secrets": ["CICD_READ_TOKEN"],
  "secrets_optional_locally": ["CICD_READ_TOKEN"]
}
```

`check` then runs it without the variable and says so. It must not lack any other secret it declares. The runner
ignores the field.

## Exit status

| Code | Meaning |
|---|---|
| 0 | the verdict is `PASSED` |
| 1 | the verdict is `FAILED` |
| 2 | the config or the command line is wrong, or [the runner's adapter cannot be used](platforms.md#how-one-is-found) |
