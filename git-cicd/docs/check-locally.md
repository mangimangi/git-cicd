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
| `--result PATH` | also writes the result to `PATH` as JSON ([below](#the-result-for-a-program)) |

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

A job that can do its work here without the secret says so in its config. This one clones a private repository: the
runner needs the token for that, and your machine has its own access to git:

```json
"contract": {
  "on": ["open"], "branches": ["main"], "steps": ["ci/contract.sh"],
  "secrets": ["CICD_READ_TOKEN"],
  "secrets_optional_locally": ["CICD_READ_TOKEN"]
}
```

`check` then runs it without the variable and says so. It must not lack any other secret it declares. The runner
ignores the field.

## A job that is the runner's

Some jobs ask about the pull request itself, not about the files: was the version raised against the branch that
releases? A local check has no pull request, so such a job says that it is the runner's:

```json
"check-version": {
  "on": ["open"], "branches": ["main"],
  "steps": [[".vendored/pkg/git-semver/git-semver", "check-bump"]],
  "secrets": ["CICD_WRITE_TOKEN"],
  "local": false
}
```

`check` **never runs it**, whatever the options and the secrets that are set. When the change needs it, its row and a
line of the report say so, and the verdict does not fail for it:

```text
git-cicd report: scratch at d434875 (the change under test; a version below is its owner's last release)
  Test / scratch:test                       passed  0.0s
    Test / scratch@0.1.0:test:test.sh  passed  0.0s
  Check Version / git-semver:check-version  not run locally (the job is the runner's)
  Release / git-semver:release              not needed (not an open job)
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
  not run locally, the job is the runner's: check-version
workflows match config
PASSED - 2 of 3 jobs needed, 1 passed, 1 not run locally
```

Named with `--job` it does fail the verdict, like a job whose secret is not set. The runner ignores the field.

| Field | For a job that |
|---|---|
| `secrets_optional_locally` | can do its work here without a secret |
| `"local": false` | has no work to do here, with or without its secrets |

## The result for a program

`--result PATH` writes what the check found as JSON, whenever it reaches a verdict: passed, failed or nothing run. What
it prints and its exit status stay the same. A `PASSED` that is less than a full pass can be told from the file. This one
is from `check --base <commit> --result result.json`, where one job lacked its secret:

```json
{
  "verdict": "passed",
  "line": "PASSED - 2 of 4 jobs needed, 1 passed, 1 not run locally",
  "target": "main",
  "base": "b851f2b37a28c688600e9fef72884499d24d504e",
  "head": "75511b559d81b0d32a9b305b87eb9f7e06253505",
  "notes": [
    "--base: this verdict covers only the changes from b851f2b, so it is not the runner's for target main",
    "not run locally, a declared secret is not set: contract (CICD_READ_TOKEN)"
  ],
  "jobs": [
    {
      "name": "check-docs",
      "needed": false,
      "reason": "no changed file matches paths",
      "outcome": "not needed",
      "blocking": true,
      "seconds": null
    },
    {
      "name": "test-api",
      "needed": true,
      "reason": "1 changed file matches paths",
      "outcome": "passed",
      "blocking": true,
      "seconds": 0.001
    },
    {
      "name": "contract",
      "needed": true,
      "reason": "1 changed file matches paths",
      "outcome": "not run locally",
      "blocking": true,
      "seconds": null,
      "not_run_reason": "declared secret CICD_READ_TOKEN is not set"
    },
    {
      "name": "test-web",
      "needed": false,
      "reason": "no changed file matches paths",
      "outcome": "not needed",
      "blocking": false,
      "seconds": null
    }
  ]
}
```

| Field | What it holds |
|---|---|
| `verdict` | `passed` or `failed` |
| `line` | the verdict's line, the last one the check prints |
| `target` | the target branch |
| `base`, `head` | the commits compared, in full; `null` when what was given is not a commit |
| `notes` | the notes of the report, as printed: a `--base` or `--head` other than the default, `--any-target`, `--force`, a job not run locally, a job run without a secret. Empty for a check like the runner's |
| `jobs` | every declared job, in the config's order |

| Field of a job | What it holds |
|---|---|
| `name` | its name in the config |
| `needed`, `reason` | the decision, and why |
| `outcome` | `passed`, `failed` (also a job that could not run, as when its setup failed), `not needed` or `not run locally` |
| `not_run_reason` | why it was not run; only with `not run locally` |
| `blocking` | `false`: its failure does not fail the verdict |
| `seconds` | how long it took; `null` when it did not run |

**A caller may rely on every field above** and on the words of `verdict` and `outcome`. Fields may be added; none is
renamed or removed without a major version. The texts (`line`, `notes`, `reason`, `not_run_reason`) are for people, and
their wording may change.

An exit status of 2 means there is no verdict: nothing is written, and a file from an earlier check is left as it was.
`PATH`'s directory must exist.

## Exit status

| Code | Meaning |
|---|---|
| 0 | the verdict is `PASSED` |
| 1 | the verdict is `FAILED` |
| 2 | the config or the command line is wrong, the `--result` file cannot be written, or [the runner's adapter cannot be used](platforms.md#how-one-is-found) |
