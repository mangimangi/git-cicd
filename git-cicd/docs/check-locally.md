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

## Options

| Option | What it does |
|---|---|
| `--setup` | runs each job's setup first; off by default, because setup installs things for real |
| `--job NAME` | considers only this job; may repeat. It still runs only when the change needs it |
| `--any-target` | does not apply the jobs' `branches`; everything else is decided as usual |
| `--force` | runs the `open` jobs (or those named with `--job`) whatever their `branches` and `paths` say |

`--any-target` and `--force` say in the report that the verdict is not the host's. When no job runs, the last line says
why and which option would run them.

**A pull request into a branch no job names** gets no verdict from the host. This checks it as if it went into a branch
the jobs name:

```bash
.vendored/pkg/git-cicd/git-cicd check --target plan/x --any-target --setup
```

## A secret that is not set

A needed job that declares a secret which is not set here is **not run**, whatever the options. Its row and a line of
the report name the secret, and the verdict does not fail for it, so a `PASSED` with such a line says nothing about
that job: the host runs it. Set the secret in the environment to run it here.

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

`check` then runs it without the variable and says so. It must not lack any other secret it declares. The host ignores
the field.

## Exit status

| Code | Meaning |
|---|---|
| 0 | the verdict is `PASSED` |
| 1 | the verdict is `FAILED` |
| 2 | the config or the command line is wrong, or [the runner's adapter cannot be used](platforms.md#how-one-is-found) |
