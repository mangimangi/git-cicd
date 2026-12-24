# gcd-711a: a secret optional locally, and a named job that is not run

The record of gcd-711a. Released as git-cicd 0.16.0.

## The shape

A job field of its own, `secrets_optional_locally`: an array of names from the job's `secrets`.

```json
"secrets": ["CICD_READ_TOKEN"],
"secrets_optional_locally": ["CICD_READ_TOKEN"]
```

**Why a field, not an object form inside `secrets`.** Every reader of `secrets` (the workflow generator,
the grouping of runner jobs, the include line's limit, `script_env`, the site) keeps reading a list of
names. Only `check` reads the new field, so the host cannot be affected by it.

## The rules, as built

- **Declared.** `_validate_job` validates it, and an included job goes through the same function, so it is
  valid in a config and in a shipped jobs file and comes along through an include line. The line does not
  repeat it; its limit has no such field, and the limit's `secrets` bounds the job's `secrets` as before.
  A name not in the job's `secrets`, a duplicate, or anything but an array of strings is a config error
  naming the job (and the secret).
- **Runs without it.** When every unset secret of a needed job is in the field, `check` runs the job. Its row
  ends with `run without <NAME>, optional locally` and a summary line lists each such job with its secrets.
- **Another unset secret.** The job is not run locally. The report then names only the secrets that keep it
  from running, not the optional ones.
- **Named with `--job` and not run for a missing secret: the verdict fails**, exit 1, and the last line ends
  with `named with --job and not run, a declared secret is not set: <job> (<NAME>)`. This holds for a job
  with `"blocking": false` too: the brief makes no exception, and the caller asked for that job.
- **Not named:** reported as not run locally, not failing, as in 0.15.0.
- **On the host** nothing changes: the generated workflows are byte-identical, `run-job` does not read it.

A named job that is not *needed* (its paths match nothing) is still reported as not needed and does not
fail: only a missing secret does.

## Where each rule is tested

- `git-cicd/tests/test_config.py`: the field's validation and its errors.
- `git-cicd/tests/test_include_on.py`: the include line, its limit, the config error in a file, and the
  byte-identical workflows (own and included job, all triggers, both `runner_jobs`).
- `git-cicd/tests/test_check.py`: every `check` rule, with an own and an included job, and `check --help`.
- `git-cicd/tests/test_run.py`: `run-job` with and without the field.

## Version

0.16.0, a minor: a new field, and a verdict that changes for a caller who named such a job. The changelog's
"Upgrading" says what that caller does. No shipped job uses the field, and this repository's config is
unchanged.
