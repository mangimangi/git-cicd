# Taking jobs from a file

A check several repositories run is written once, as jobs in a file, and taken by each with an *include line* in its
own config. This page is for who takes a job; [Shipping a job](shipping-a-job.md) is for who writes one.

```json
"include": [{
  "path": ".vendored/pkg/git-semver/jobs.json",
  "jobs": {"check-version": {"secrets": ["CICD_WRITE_TOKEN"]}, "release": {"secrets": ["CICD_WRITE_TOKEN"]}}
}]
```

The fields of [a line](../templates/config.schema#/$defs/include_line) and of
[a limit](../templates/config.schema#/$defs/limit) are in the schema. git-cicd reads the file from the working tree; how
it got there (vendored, committed by hand, a submodule) does not matter. A taken job is then a job like any other: every
check of [a job](../templates/config.schema#/$defs/job) applies to it.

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

Each job a line takes has a [limit](../templates/config.schema#/$defs/limit). `{}` grants no secret, and leaves the job's triggers, schedule, branches and paths as the file has them.

- **An update cannot widen anything.** A job that asks for more than its limit makes the config invalid, with the
  secret named; widening the limit is an edit to the repository's own config.
- **A secret the job calls optional may be left out.** The job is then taken without it, as if it did not declare it. A
  file says so with [`secrets_optional`](../templates/config.schema#/$defs/job/properties/secrets_optional):

  ```json
  "publish": {
    "on": ["merge"], "branches": ["main"], "steps": ["shared/publish.sh"],
    "secrets": ["CICD_WRITE_TOKEN", "STORE_KEY"],
    "secrets_optional": ["STORE_KEY"]
  }
  ```

  `"publish": {"secrets": ["CICD_WRITE_TOKEN"]}` takes this job without `STORE_KEY`. A line without `CICD_WRITE_TOKEN`
  is refused.
- **A limit cannot change** a job's `steps`, `setup`, `inputs`, `name` or `local`. A repository that needs other steps
  declares its own job, with the shipped script as a step.
- **`setup` in a limit adds a script of your repository**, run after the job's own setup and before its steps, in the same
  environment. It is for what the job needs only here, such as a tool its step calls. It widens nothing the limit
  guards: the script is yours, not the file's, and the job's secrets stay as limited. No workflow
  changes with it, so there is nothing to regenerate.
- `"on": []` is refused on a job with `"manual": false`, which could then never run.

Three limits, as examples. A job that ships without a schedule, run weekly and still by hand:

```json
"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"], "on": ["cron"], "cron": "17 6 * * 1"}
```

A job that should run only when a schema changes, which the shipped file cannot know:

```json
"check-schemas": {"paths": ["schemas/**", "tools/*.schema"]}
```

A job that needs one more tool here ([what this one is for](../../git-docs/docs/site.md#adding-another-tools-renderer)):

```json
"publish-docs": {"secrets": ["CICD_WRITE_TOKEN"], "setup": "ci/setup-docs-tools.sh"}
```

## When the file changes

A change to an included file makes the jobs taken from it needed, and no other
([When a job runs](when-a-job-runs.md)). An update can change what the workflows carry, such as a
job's triggers or inputs; then [regenerate](config.md#regenerate) in the same pull request. git-vendored does it for
the vendors it updates.

## Errors

Each error is one line naming the config, the included file and the job, with exit status 2. A line is refused when:

- the file is missing, is not JSON, or is not `{"source": ..., "jobs": {...}}`;
- a named job is not in it, or has the name of another job of the config;
- the job asks for more than its limit, other than an optional secret;
- the job, with the limit's fields in place, fails a check any job must pass.

## The job git-cicd ships

`.vendored/pkg/git-cicd/jobs.json` holds one job, `check-host`, which runs [`git-cicd workspace check`](workspace.md) on
a schedule. A repository that does not take it never sees it. A workspace takes it with:

```json
"include": [{"path": ".vendored/pkg/git-cicd/jobs.json",
             "jobs": {"check-host": {"secrets": ["CICD_READ_TOKEN"]}}}]
```

`{"secrets": ["CICD_READ_TOKEN"], "on": []}` keeps it without its schedule, for a workspace that pays for runner
minutes.

git-vendored, git-semver and git-docs ship jobs too: [updates and removals](../../git-vendored/docs/jobs.md),
[versions and releases](../../git-semver/docs/jobs.md), [the documentation site](../../git-docs/docs/publishing.md#in-ci).

## Reading a jobs file

`git-cicd jobs-doc <jobs file> <directory>` writes a document of the jobs in a file: each with its triggers, branches, paths,
secrets, inputs and steps. The [documentation site](https://github.com/mangimangi/git-tools#documentation) has one for each of the four
packages.
