# The config

`.vendored/configs/git-cicd.json` belongs to the repository: the installer creates it once and never overwrites it.

```json
{
  "jobs": {
    "test": {
      "on": ["open"],
      "branches": ["**"],
      "paths": ["src/**", "tests/**"],
      "setup": "ci/setup.sh",
      "steps": ["ci/test.sh"]
    }
  },
  "needs_nothing": ["*.md", "docs/**"]
}
```

`git-cicd validate` prints every error on a line of its own, naming the job and the reason, and exits 2. Every other
command refuses an invalid config the same way, but for [one rule about files](#files-that-need-no-job).

<a id="regenerate"></a>**After changing the config, run `.vendored/pkg/git-cicd/git-cicd generate` and commit what it
writes and removes under `.github/workflows/`, in the same pull request.** Not every change alters a workflow
([what does](workflows.md#what-varies-with-the-config)), but running it is always right: the verdict fails while the
workflows do not match the config, and CI cannot write them itself.

## The fields

**The reference is the schema, [config.schema](../templates/config.schema)**: each field with its type, default,
allowed values and meaning, a [job's](../templates/config.schema#/$defs/job) among them. The
[documentation site](https://github.com/mangimangi/git-tools#documentation) shows it as tables, on git-cicd's page.

What a schema does not say is on these pages: [when a job runs](when-a-job-runs.md),
[taking jobs from a file](include.md), [inputs](inputs.md), [secrets](secrets.md),
[runner jobs](workflows.md#runner-jobs), [who may start a job](start.md#who-may-start-one).

**Limits of this runner.** What the runner in use cannot write, though the schema allows it, is `validate`'s to refuse and
the runner adapter's to say: `git-cicd docs` prints it as `git-cicd-runner-limits.md`, also a page of the documentation
site.

## Files that need no job

A pattern of `needs_nothing` must not match a file that a job's `paths` match. `git-cicd validate` refuses a config where
a tracked file (`git ls-files`) matches both, with one error for each such job that names the patterns and the files. A job
[taken from a file](include.md) counts with the `paths` it has here.

- **To fix it, narrow one of the two patterns**: `needs_nothing` when the job does read the file, the job's `paths` when
  it does not.
- **`paths: ["**"]` beside any `needs_nothing`** is the plain case. Drop `paths`: a job without it is affected by any
  change outside `needs_nothing`, which decides the same for that job. The other jobs may run more often: a file that only
  `**` covered is then [in no job's `paths`](when-a-job-runs.md).

Only `validate` lists files, once the rest of the config is valid. No other command refuses a config for this, so adding a
file never stops a run: the job whose `paths` match it [is needed](when-a-job-runs.md). It also says when a job's setup
or a step is a file git does not track, which a run would not have: `git add` what an install or you wrote, then validate.

## The order of jobs

Jobs have no order between them: if order matters, it is steps in one job.
