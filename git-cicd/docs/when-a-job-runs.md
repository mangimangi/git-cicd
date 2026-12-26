# When a job runs

Every decision has a reason, and the report shows it. "Not needed" only happens on purpose: when git-cicd cannot tell
what changed, every job is needed.

## The triggers

A job names its [triggers](../templates/config.schema#/$defs/trigger) in `on`; it can also be started by hand.

| Trigger | Which jobs are needed |
|---|---|
| `open` | those whose `branches` match the pull request's target and which the change affects |
| `merge` | those whose `branches` match the branch and which the change affects |
| `cron` | those with the schedule that fired; what changed does not matter |
| by hand | the one started, if its `branches` match the branch and the person [may start it](start.md#who-may-start-one) |

- On `cron` a branch that does not exist fails the run, naming the branch.
- A manual run that is refused fails its verdict with the reason. It is never silent.
- A push that deletes a branch runs nothing. For one that creates a branch there is nothing to compare with, so every
  `merge` job of the branch is needed.

## What affects a job

The changed files are `git diff --name-only --no-renames BASE...HEAD`: what the branch changed since it left its base.
Both paths of a rename count. Rules are tried in this order, and the first that holds is the reason given:

1. **The config changed**: every job.
2. <a id="scripts-and-included-files"></a>**A script or included file changed**: the jobs that name the setup or step
   file, or that are [taken from the file](include.md).
3. **A changed file is in no job's `paths`** and not in `needs_nothing`: every job, because nothing says the file does
   not matter.
4. **A changed file matches the job's `paths`**, also when `needs_nothing` matches the file too, or the job has no
   `paths` and the file is not in `needs_nothing`.

A change that cannot be computed, or is empty, affects every job. The trigger and `branches` always bind.

A file in `needs_nothing` makes a job needed only by rule 1 or 2, or when the job's own `paths` match it. The config then
contradicts itself: one list says the job reads the file, the other that no job does. The job runs, no other job does for
that file, and the reason says so:

```text
  docs: needed (1 changed file matches paths and also needs_nothing: the job's paths win)
```

[`validate` refuses such a config](config.md#files-that-need-no-job); a run does not. For a job without `paths`,
`needs_nothing` is the only statement: git-cicd cannot know what a script opens.

## Example: a pull request that updates a tool

An update of a vendored tool changes files under `.vendored/`, among them its `jobs.json`, and perhaps the generated
workflows. With this config:

```json
{
  "include": [
    {"path": ".vendored/pkg/git-semver/jobs.json",
     "jobs": {"check-version": {"secrets": ["CICD_WRITE_TOKEN"]}, "release": {}}}
  ],
  "jobs": {
    "check-vendored": {"on": ["open"], "branches": ["**"],
                       "paths": [".vendored/**", ".github/workflows/git-cicd-*.yml"],
                       "steps": [".vendored/check"]},
    "test": {"on": ["open"], "branches": ["**"], "paths": ["src/**", "tests/**"],
             "steps": ["ci/test.sh"]}
  },
  "needs_nothing": ["*.md", "docs/**"]
}
```

a pull request into `main` that updates git-semver decides:

| Job | Needed | Why |
|---|---|---|
| `check-vendored` | yes | its `paths` match the files under `.vendored/` |
| `check-version` | yes | its script changed |
| `release` | no | it is a `merge` job |
| `test` | no | no changed file matches its `paths` |

It stays this quiet because some job's `paths` cover `.vendored/**` and the generated workflows, and every other job
has `paths`. Without the first, rule 3 runs every job.
