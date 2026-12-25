# Taking jobs from a file

A check several repositories run is written once, as jobs in a file, and taken by each with an *include line* in its
own config. This page is for who takes a job; [Shipping a job](shipping-a-job.md) is for who writes one.

```json
"include": [{
  "path": ".vendored/pkg/git-semver/jobs.json",
  "jobs": {"check-version": {"secrets": ["CICD_WRITE_TOKEN"]}, "release": {}}
}]
```

- `path` is a file of the repository, without `..`. git-cicd reads it from the working tree; how it got there
  (vendored, committed by hand, a submodule) does not matter.
- `jobs` names the jobs to take, each with its **limit**: the most the job may ask for, and optionally when it runs.
  `{}` allows no secret and no added permission.

A job the line does not name does not exist for the repository. A taken job is then a job like any other: every check
of [a job](config.md#a-job) applies to it. Taken jobs follow the config's own, in the order of the lines.

## The file

```json
{
  "source": "git-semver",
  "jobs": {
    "check-version": {
      "name": "Check Version",
      "on": ["open"], "branches": ["main"],
      "steps": [[".vendored/pkg/git-semver/git-semver", "check-bump"]],
      "secrets": ["CICD_WRITE_TOKEN"],
      "manual": false,
      "local": false
    }
  }
}
```

Each job is written exactly as in a config. `source` is optional and says where the jobs come from: their rows then
read `<name> / <source>:<job>` in every repository, as `Check Version / git-semver:check-version`. Without it they show
the repository's name. `--job`, artifacts and results use the job's name either way.

## The limit

| Field | Default | Meaning |
|---|---|---|
| `secrets` | none | the secrets the job may declare |
| `permissions` | none | the permissions it may declare, each at most at this level |
| `on` | the file's | the job's triggers, in place of the file's; `[]` leaves it by hand only |
| `cron` | the file's | its schedule; only when the resulting `on` has `cron` |
| `branches` | the file's | its branches, for all its triggers |
| `paths` | the file's | the files that affect it |

- **An update cannot widen anything.** A job that asks for more than its limit makes the config invalid, with the
  secret or permission named; widening the limit is an edit to the repository's own config.
- **A limit cannot change** a job's `steps`, `setup`, `inputs`, `name` or `local`. A repository that needs other steps declares
  its own job, with the shipped script as a step.
- `"on": []` is refused on a job with `"manual": false`, which could then never run.
- Leaving `cron` out of `on` drops the file's schedule with it.

Two limits, as examples. A job that ships without a schedule, run weekly and still by hand:

```json
"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"], "on": ["cron"], "cron": "17 6 * * 1"}
```

A job that should run only when a schema changes, which the shipped file cannot know:

```json
"check-schemas": {"paths": ["schemas/**", "tools/*.schema"]}
```

## When the file changes

A change to an included file makes the jobs taken from it needed, and no other
([When a job runs](when-a-job-runs.md#scripts-and-included-files)). An update can change what the workflows carry, such as a
job's triggers or inputs; then [regenerate](config.md#regenerate) in the same pull request. git-vendored does it for
the vendors it updates.

## Errors

Each error is one line naming the config, the included file and the job, with exit status 2. A line is refused when:

- the file is missing, is not JSON, or is not `{"source": ..., "jobs": {...}}`;
- a named job is not in it, or has the name of another job of the config;
- the job asks for more than its limit;
- the job, with the limit's fields in place, fails a check any job must pass.

## The job git-cicd ships

`.vendored/pkg/git-cicd/jobs.json` holds one job. A repository that does not take it never sees it.

| Job | When | Secret | What it runs |
|---|---|---|---|
| `check-host` | weekly, Mondays 06:00 UTC, on `main`; by hand | `CICD_READ_TOKEN` | [`git-cicd workspace check`](workspace.md) |

A workspace takes it with:

```json
"include": [{"path": ".vendored/pkg/git-cicd/jobs.json",
             "jobs": {"check-host": {"secrets": ["CICD_READ_TOKEN"]}}}]
```

`{"secrets": ["CICD_READ_TOKEN"], "on": []}` keeps it without its schedule, for a workspace that pays for runner
minutes.

git-vendored, git-semver and git-docs ship jobs too: [updates and removals](../../git-vendored/docs/jobs.md),
[versions and releases](../../git-semver/docs/jobs.md), [the documentation site](../../git-docs/docs/publishing.md#in-ci).
