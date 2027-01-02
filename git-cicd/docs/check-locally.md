# Checking locally

The jobs CI runs on a pull request run on your machine with one command, without network or a GitHub environment:

```bash
.vendored/pkg/git-cicd/git-cicd check --setup     # the first time
.vendored/pkg/git-cicd/git-cicd check             # afterwards
```

`check` decides which jobs of the `open` trigger the change needs, runs them one after another, and prints the
[report](report.md) and verdict CI would give. Commit first: the change is what the branch's commits hold. `--setup` is off
by default because setup installs things for real. `git-cicd check --help` has every option and exit status.

The first line it prints is the target and where it came from. **Name the target when the pull request does not go
into the default branch** (`--target plan/x`), or jobs meant for the default branch run.

## Checking only what changed since a commit that passed

By default every check compares with the target, so once a branch changed one job's files, each later check runs that job
again. After a commit that passed, name it as the base:

```bash
.vendored/pkg/git-cicd/git-cicd check --base <commit that passed>
```

Each job is then decided from the diff from that commit to the head, [by the same rules as ever](when-a-job-runs.md). The
report says that the verdict covers only those changes, so it is not the runner's.

- **The base must be an ancestor of the head.** Otherwise, as after a rebase, the comparison starts at their common
  ancestor, so more may run than you meant and a change only the base had is not seen. With a base that is not a commit
  here every job for the target is needed. A note says which.
- **The base must be a commit whose own check ran and passed for the same target**; a failure from before it is not seen.
  Which commits passed is the caller's to record.

git-cicd keeps no record of results. Which jobs it finds needed depends only on the tree, the base and the target, never
on what ran on this machine before. That is what makes it, with the pull request's own base, the answer the runner gives.

These jobs still run one after another here. To run a pull request's jobs side by side in CI, see
[When a pull request is slow](what-a-run-costs.md#when-a-pull-request-is-slow).

## A branch the runner does not act for

A job's `branches` say what it is for, here and on the runner.
[`runner_branches`](../templates/config.schema#/properties/runner_branches) says when the runner acts, and a local check
does not ask it. With this config the tests run here for a pull request into `plan/x`, where the runner never starts:

```json
{
  "runner_branches": ["main"],
  "jobs": {
    "test": {"on": ["open"], "branches": ["**"], "steps": ["ci/test.sh"]},
    "contract": {"on": ["open"], "branches": ["main"], "steps": ["ci/contract.sh"]}
  }
}
```

```bash
.vendored/pkg/git-cicd/git-cicd check --target plan/x --setup
```

`contract` is for `main` only, so it is not needed, and its reason names its branches: it still has to run when the work
goes to `main`. When no job runs, the last line says why, and how to run them anyway.

## A secret that is not set

A needed job that declares a secret which is not set here is **not run**, whatever the options. The report names the
secret, and the verdict does not fail for it, so a `PASSED` with such a line says nothing about that job: the runner runs
it. Set the secret in the environment to run it here. A job named with `--job` does fail the verdict then: it was asked
for, and nothing was checked.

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
releases? A local check has no pull request, so such a job says that it is the runner's, with `"local": false`.
git-semver's `check-version` is one.

`check` **never runs it**, whatever the options and the secrets that are set. When the change needs it the report says so,
and the verdict does not fail for it, unless `--job` named it. The runner ignores the field.

## The result for a program

`--result PATH` writes what the check found as JSON, whenever it reaches a verdict: passed, failed or nothing run. What
it prints and its exit status stay the same. A `PASSED` that is less than a full pass can be told from the file, by its
notes and each job's outcome. `git-cicd docs <directory>` writes what each field holds, and which a caller may rely on,
to `git-cicd-report.md`, a page of the [documentation site](https://github.com/mangimangi/git-tools#documentation).

An exit status of 2 means there is no verdict: nothing is written, and a file from an earlier check is left as it was.
`PATH`'s directory must exist.
