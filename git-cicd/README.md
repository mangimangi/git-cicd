# git-cicd

git platform hooks for managing cicd.

git-cicd defines an **interface between a repository's checks and the
platform that runs them**. It ships no checks. A repository declares *jobs* in
a config file, each job a setup script and ordered steps, every one a plain
script the repository owns. git-cicd decides from a change which jobs are
needed, runs them, and reports every decision, so that "nothing ran" is never
read as "passed".

It is one Python 3 file with no dependency beyond the standard library and the
git CLI (`docs build` alone also needs the Python package markdown), vendored by [git-vendored](../git-vendored/README.md)
and versioned by [git-semver](../git-semver/README.md).

What is built today: the whole interface is validated, and every trigger
executes: `open` (pull requests), `merge` (a change lands on a branch),
`cron` (a schedule fires), manual runs of one named job, and local runs. See
[Not built yet](#not-built-yet) for what remains.

## Files

| Path | Owner | What |
|---|---|---|
| `.vendored/configs/git-cicd.json` | the repository | the config: jobs, `include` (jobs taken from files in the repository), `needs_nothing`, `max_parallel` |
| `.github/workflows/git-cicd-<trigger>.yml` | generated | the GitHub Actions workflows, one per trigger (`git-cicd-open.yml` when a job has `open` in `on`, `git-cicd-merge.yml` when a job has `merge` in `on`, and `git-cicd-cron.yml` when a job has `cron` in `on`) and one per job that allows manual runs (`git-cicd-manual-<job>.yml`, named `<name> / <repo>:<job>`); generated, committed |
| your scripts (e.g. `ci/`) | the repository | setup and step scripts, wherever the repository keeps them; git-cicd installs none |
| `.vendored/pkg/git-cicd/` | git-cicd | the tool and its workflow template, installed by `install.sh` |

## The config

```json
{
  "jobs": {
    "test": {
      "on": ["open"],
      "branches": ["**"],
      "paths": ["src/**", "tests/**"],
      "setup": "ci/setup.sh",
      "steps": ["ci/test.sh", ["ci/coverage.sh", "--min", "80"]]
    },
    "release": {"on": ["merge"], "branches": ["main"], "steps": ["ci/bump.sh", "ci/publish.sh"]}
  },
  "needs_nothing": [".pearls/**", "*.md", "docs/**"],
  "max_parallel": 3
}
```

Top level:

| Field | Type | Default | Meaning |
|---|---|---|---|
| `jobs` | object | required | job name → job. Names: letters, digits, `-`, `_` (they become runner and artifact names) |
| `needs_nothing` | array of patterns | `[]` | files that need no job: documents, tracker records |
| `max_parallel` | positive integer | `3` on cron, else no bound | on cron, with either `runner_jobs`, how many branches of one runner job (a job's own, or a group's) run at once; the default 3 applies to cron only. On `open` and `merge` with `runner_jobs` `per-job`, and only when set, how many jobs of a run go at once ([lanes](#a-runner-job-for-each-job)); changing it there means running `generate` and committing. With `single` it does nothing on `open` and `merge` |
| `runner_jobs` | `single` or `per-job` | `single` | how the generated workflows spread the jobs over runner jobs: `single` runs the jobs that hold nothing one after another in the runner job that decides, and the others in groups ([One runner job where it can be](#one-runner-job-where-it-can-be)); `per-job` gives every job a runner job of its own ([A runner job for each job](#a-runner-job-for-each-job)). Changing it means running `generate` and committing |
| `repository` | string (letters, digits, `.`, `-`, `_`) | none | the repository's name as rows show it (`<repo>` in `<name> / <repo>:<job>`); without it, the last path segment of the `origin` remote's URL, else the checkout's directory name (see [Rows](#rows)) |
| `manual_role` | `"admin"` or `"write"` | `"admin"` | who may start a manual run: only an admin of the repository, or anyone who can write to it; see [Who can start a manual run](#who-can-start-a-manual-run) |
| `runner` | a label, or a non-empty array of labels (letters, digits, `.`, `_`, `-`) | `"ubuntu-latest"` | **a setting of the runner adapter**: `runs-on` of every generated runner job; see [The runner](#the-runner) |
| `include` | array of include lines | none | jobs taken from files in the repository, each with the most it may ask for; see [Inheriting a job from a file (include)](#inheriting-a-job-from-a-file-include) |
| `docs` | object | none | what `git-cicd docs build` renders: the site's title, the front page's `intro` and `flow`, the packages' contracts, the output directory and the steps that add pages; see [A documentation site](#a-documentation-site) |
| `_vendor` | anything | | git-vendored's registry key; ignored by git-cicd |

Any other key is refused, including `_comment_*` keys: comments belong here,
in the README.

### A job declares

| Field | Type | Default | Meaning |
|---|---|---|---|
| `name` | non-empty single-line string | the job name in title case | a short human-readable display name (`"Unit Tests"`); it is data, shown in the job's row and the report, never part of a command |
| `on` | array of `open`, `merge`, `cron` | `[]` | the triggers the job runs at; several allowed, no duplicates; none means manual-only |
| `branches` | non-empty array of patterns | **required** | target branches the job runs for (`main`, `plan/**`, `**`). For a job with `cron` in `on`, literal branch names only (no `*`, `?`, `[`) |
| `paths` | array of patterns | none | the files that affect the job |
| `setup` | one repository path | none | the job's own setup script |
| `steps` | non-empty ordered array | **required** | each step is a file (`"ci/test.sh"`) or a file plus fixed arguments (`["ci/test.sh", "--fast"]`), run directly, never through a shell |
| `cron` | five-field cron expression | | required when `on` contains `cron`, refused otherwise |
| `manual` | boolean | `true` | the job can be run by hand: it has a generated workflow of its own, `.github/workflows/git-cicd-manual-<job>.yml`, named by its row, whose form is its inputs |
| `blocking` | boolean | `true` | `false` makes the job non-blocking: its failure is reported and does not fail the verdict; a failed non-blocking job leaves its runner job green (`run-job` exits 0) and the report shows it as failed (non-blocking) |
| `inputs` | object | `{}` | the inputs a manual run of the job takes, input name → declaration; see [Declared inputs](#declared-inputs) |
| `secrets` | array of `CICD_WRITE_TOKEN`, `CICD_READ_TOKEN` | `[]` | the secrets the job's scripts receive; nothing undeclared is passed; see [Declared secrets and permissions](#declared-secrets-and-permissions) |
| `secrets_optional_locally` | array of names from the job's `secrets` | `[]` | the declared secrets the job can do without in a local `check`, which then runs it without them; nothing on the host reads it; see [Running the checks locally](#running-the-checks-locally) |
| `permissions` | object, scope → `read` or `write` | `{}` | permissions of the workflow's own token beyond the trigger's default (`{"packages": "write"}`); see [Declared secrets and permissions](#declared-secrets-and-permissions) |

**Title case by convention and by default, never by rewriting.** A job
without `name` is shown under its job name with `-` and `_` as spaces and each
word capitalised: `unit-tests` shows as `Unit Tests`, `build_docs` as
`Build Docs`. A `name` you write is shown exactly as written; git-cicd never
changes its case (`"PyPI"`, `"mypy"`). Write names in title case
(`"Unit Tests"`, `"Release To PyPI"`) unless a word has its own spelling.

A `name` that is not a string, is empty (or only spaces), or holds a newline,
tab or other control character is refused naming the job and the reason.
Quotes, `$` and backticks are allowed and shown literally: the name reaches
the workflow only through the decide job's outputs, into a job's `name:`,
never a `run:` block.

A setup or step file must be a relative path to an **executable** regular file
in the repository, without `..` segments. A string step containing whitespace
is refused (it looks like a shell command line): use the array form.

There is no ordering between jobs. If order matters, it is steps in one job.
Steps share a machine, run in order and stop at the first failure.

`git-cicd validate` checks the config and prints every error, one per line,
naming the job and the reason (for example `job test: missing required field
branches`), and exits 2. Every other command refuses an invalid config the same
way.

### Declared secrets and permissions

**A job gets what it declares.** Which secrets a job's scripts see and which
permissions its workflow token has are the job's own declaration, not its
trigger's.

`secrets` lists, by name, the secrets the job's scripts receive as
environment variables, from a documented set:

| Secret | What it is for | Fine-grained personal access token |
|---|---|---|
| `CICD_READ_TOKEN` | reads private repositories (a pull request job that checks a private repository's contract, a setup that clones a private vendor), and reads the host for `git-cicd workspace check` (the shipped job `check-host`); it cannot write | Repository permissions **Contents: Read-only** (and **Metadata: Read-only**, which GitHub always includes) on the private repositories it reads; for `workspace check`, what [Token permissions](#token-permissions) lists per fact (**Administration: Read-only**, **Secrets: Read-only**, **Actions: Read-only**) on the repositories the workspace names |
| `CICD_WRITE_TOKEN` | proposes changes: pushes branches, opens pull requests, writes workflow files (an install or update job, a job that pushes a version bump) | **Contents: Read and write**, **Pull requests: Read and write**, **Workflows: Read and write** (to write files under `.github/workflows/`), plus **Metadata: Read-only**, on the repositories it changes |

(The permission names are those of GitHub's fine-grained token settings,
"Repository permissions".) Add each secret under the repository's *Settings →
Secrets and variables → Actions* with exactly that name.

- **Nothing is passed undeclared, on any trigger.** A script's environment
  holds a documented secret if and only if its job declares it and it is set
  non-empty, on `open`, `merge`, `cron`, manual runs and in a local `check`:
  a documented name the job does not declare is removed from the inherited
  environment before the script runs.
- **A declared secret that is not set** (not added in the repository, or
  empty) reaches the script **unset**, never as an empty string it could
  mistake for a value. `run-job` prints `declared secret <NAME> is not set`
  before the steps, and the report shows the same note under the job's row,
  by name only. The job goes on: a fork's pull request is given no secret,
  and a job may do its work without one (`check-install` reads anonymously,
  `check-version` pushes nothing). When its setup or a step then fails,
  `run-job` says so with the secret, `job <job>: step 1/1 <step> failed;
  declared secret <NAME> is not set (not set in the repository, or not
  passed to this run)`, and the job's report row ends its failure with
  `; declared secret <NAME> is not set`. A local `check` does not run such a
  job at all, unless every secret it lacks is in the job's
  `secrets_optional_locally`
  ([Running the checks locally](#running-the-checks-locally)).
- `GITHUB_TOKEN` (the workflow's own token) reaches every job, declared or
  not.
- No secret value is ever printed, in a log, the report or an error.
- `validate` refuses a name outside the set, a duplicate and anything but an
  array of strings, naming the job (`job release: unknown secret 'NPM_TOKEN'
  in secrets (allowed: CICD_WRITE_TOKEN, CICD_READ_TOKEN)`). The old name
  of the write token, retired in 0.8.0, is refused the same way: declare
  `CICD_WRITE_TOKEN` or `CICD_READ_TOKEN` instead.

`permissions` declares what the workflow's own token (`GITHUB_TOKEN`) needs
beyond the trigger's default, in GitHub's own syntax (scope → level):

| Scopes | Levels | Trigger defaults |
|---|---|---|
| `contents`, `pull-requests`, `issues`, `packages` | `read`, `write` | `open`: `contents: read`; `merge`, `cron`, manual: `contents: write`, `pull-requests: write` |

- The job runs with its trigger's default merged with its declaration, the
  higher level winning, so a job on several triggers declares one set; a
  declaration that adds nothing changes nothing. A job that declares none
  keeps its trigger's default.
- **No other job gains anything from it.** The rule: jobs that declare the
  same secrets and permissions share a runner job; nothing that holds less
  ever shares with something that holds more. A job that declares a secret
  or a permission beyond its trigger's default runs in a runner job with
  exactly its permissions and only its secrets: alone, or with the other
  jobs that declare exactly the same secrets (as a set) and end up with the
  same permissions (the default merged with the declaration), one after
  another, each with its own setup and result. It never shares a machine
  with the jobs that hold nothing, nor with a job that holds anything
  different (see [The generated workflows](#the-generated-workflows)).
  Changing a declaration means running `generate` and committing; `verify`
  fails until you do, since it may also change which jobs share a runner
  job.
- **No `write` on a job with `open` in `on`.** `open` runs a pull request's
  own code (and GitHub gives a fork's pull request a read-only token
  anyway). A pull request job that must write, such as one that pushes a
  version bump to the pull request's branch, declares the
  `CICD_WRITE_TOKEN` secret instead of a write permission.
- `validate` refuses a scope outside the set, a level other than `read` or
  `write`, a value that is not an object of strings and a `write` on an
  `open` job, naming the job and the reason.

The three needs, declared:

```json
"release": {
  "on": ["merge"], "branches": ["main"],
  "steps": [".vendored/pkg/git-semver/release", "ci/publish-image.sh"],
  "permissions": {"packages": "write"}
},
"contract": {
  "on": ["open"], "branches": ["**"],
  "steps": ["ci/check-contract.sh"],
  "secrets": ["CICD_READ_TOKEN"]
},
"update-deps": {
  "on": ["cron"], "cron": "0 9 * * 1", "branches": ["main"],
  "steps": ["ci/update-deps.sh"],
  "secrets": ["CICD_WRITE_TOKEN"]
}
```

`release` publishes a container image as a later step of the release (a tag
or release made with the workflow's own token starts no other workflow) with
`packages: write` on its own token, while a sibling `merge` job keeps the
default; `contract` reads a private repository on a pull request with
`CICD_READ_TOKEN` and gets nothing else; `update-deps` proposes changes
(pushes a branch, opens a pull request) with `CICD_WRITE_TOKEN`.

### Declared inputs

A job may declare the inputs a manual run of it takes:

```json
"release": {
  "on": ["merge"], "branches": ["main"], "steps": ["ci/release.sh"],
  "inputs": {
    "bump_type": {"description": "Version bump type", "choices": ["patch", "minor", "major"], "default": "patch"},
    "changelog_description": {"description": "Changelog entry"},
    "repo": {"required": true}
  }
}
```

An input name is lowercase letters, digits and `_`, starting with a letter
(`^[a-z][a-z0-9_]*$`). A declaration has:

| Field | Type | Default | Meaning |
|---|---|---|---|
| `description` | single-line string | `""` | what the input is for |
| `required` | boolean | `false` | a manual run must give a value |
| `default` | string | none | the value when none is given; not allowed with `"required": true` (a default would make `required` meaningless) |
| `choices` | non-empty array of distinct strings | none | the allowed values; a `default` must be one of them |

**Every value is a string**: values reach scripts as environment variables.
A boolean is a choice of `"true"` and `"false"`. An input that must be given
but has a usual value (like a bump type of `patch`) is declared not required
with that default.

**The naming rule.** Every declared input reaches every step and the setup as
`CICD_INPUT_<NAME upper-cased>` (`bump_type` becomes `CICD_INPUT_BUMP_TYPE`),
always set: to the manual run's value, else the default, else the empty
string. Inherited `CICD_INPUT_*` variables the job does not declare are
removed from the script's environment, so the declared inputs are the only
channel.

**Giving values.** Each job that allows manual runs has a generated
workflow of its own, `.github/workflows/git-cicd-manual-<job>.yml`, named by
the job's row name `<name> / <repo>:<job>` exactly as a pull request's checks
show it (see [The generated workflows](#the-generated-workflows)). Its form
carries only that job's declared inputs, in the order declared: each a named
field with its description, its default, `required` and, for an input with
`choices`, a dropdown of them. There is no `job` field: the job is the
workflow's. The owner picks the workflow named for the job and fills its
fields; from the command line, one `-f <name>=<value>` per input to the job's
own workflow file
(`gh workflow run git-cicd-manual-release.yml --ref main -f bump_type=minor`).
The form reaches the tool only as one `env:` entry, `CICD_MANUAL_FORM`
(`${{ toJSON(inputs) }}`, a JSON object of strings), which the tool reads on a
manual run and removes from the scripts' environment. A value typed into a
field reaches the script exactly, quotes, `$`, backticks and newlines
included.

**One form per job.** Each manual workflow's form is its job's own, so:

- two jobs may declare an input of the same name with different
  descriptions, defaults or choices: each form has its own field;
- a run passes the job **only the fields it declares**. A field it does not
  declare (a script may still send one) is ignored, not an error; when its
  value is not empty the report says so, for example
  `ignored input vendor (job release does not declare it)`. The `job` field
  of the old single Manual workflow is ignored without a note;
- the tool enforces `required` too, and an empty value counts as missing;
- no input name is reserved: a job may declare an input named `job`;
- GitHub allows at most 25 inputs in a manually started workflow
  ([changelog, 2025-12-04](https://github.blog/changelog/2025-12-04-actions-workflow-dispatch-workflows-now-support-25-inputs/)),
  so a job that allows manual runs declares at most 25 inputs (the jobs
  together may have more);
- GitHub evaluates `${{ ... }}` in every workflow string, and YAML has no
  escape for it, so a manual job's name, or a description, default or choice
  of its inputs, cannot contain `${{`. Every other character is written
  safely (as a JSON string).

These rules apply only to jobs that allow manual runs: a job with
`"manual": false` has no manual workflow, and its inputs are not checked
for one.

**Changing inputs means regenerating.** Adding, changing or removing a
manual job's input changes that job's manual workflow, and adding or
removing a job that allows manual runs, or changing a job's `manual`, adds or
removes one: run `generate` and commit what it writes and removes under
`.github/workflows/git-cicd-manual-*.yml` in the same pull request; `verify`
(and with it the verdict) fails until you do.

**On every other trigger** (`open`, `merge`, `cron`, and local `check`) each
declared input is its default, or the empty string (a required input too).

**Locally**, `decide --trigger manual` and `run-job --trigger manual` read
the same `CICD_MANUAL_FORM` variable; without it every input is its default
(and a required input is missing).

**Failures.** A manual run is refused, with the reason in the report and the
status description, when `CICD_MANUAL_FORM` is not a JSON object of strings,
a required input of the job is missing or empty, or a value is outside
the input's `choices`. `validate` refuses a malformed declaration naming the
job, the input and the reason (for example
`job release: input bump_type: default 'huge' is not one of the choices
(patch, minor, major)`): a bad name, an unknown field, a description or
default that is not a string, a default outside the choices, empty, duplicate
or non-string choices, a `required` that is not a boolean or comes with a
default, or `inputs` that is not an object. For the jobs that allow manual
runs it also refuses `${{` in a job's name or in a description, default or
choice, and a job with more than 25 inputs (`job big: its manual workflow's
form would have 26 fields (one per input); GitHub allows at most 25 inputs
...`, naming the job); each message says what to change, `"manual": false` on
the job among the options.

### Inheriting a job from a file (include)

A check that several repositories run can be written once, as jobs in a
file, and taken by each repository with an include line in its own config:

```json
"include": [{
  "path": ".vendored/pkg/git-semver/jobs.json",
  "jobs": {"check-version": {"secrets": ["CICD_WRITE_TOKEN"]}}
}]
```

An include line has exactly two fields:

- `path`: a file in the repository, relative to its root. An absolute path or
  a `..` segment is refused.
- `jobs`: a non-empty object. Its keys are the names of the jobs taken from the
  file, and each value is that job's **limit**, the most it may ask for and
  when it runs: `secrets` (an array of distinct declarable secrets, default
  none), `permissions` (scope → `read` or `write`, as a job's permissions,
  default none), and `on`, `cron`, `branches` and `paths` (the job's triggers,
  schedule, branches and paths in place of the file's, see below; default the
  file's).

The included file holds its jobs, each written exactly as a job in the
config is, and may name its **source**, where its jobs come from (the same
characters as `repository`: letters, digits, `.`, `-` and `_`):

```json
{
  "source": "git-semver",
  "jobs": {
    "check-version": {
      "name": "Check Version",
      "on": ["open"],
      "branches": ["main"],
      "steps": [[".vendored/pkg/git-semver/git-semver", "check-bump"]],
      "secrets": ["CICD_WRITE_TOKEN"],
      "manual": false
    }
  }
}
```

git-cicd reads the file from the repository's working tree with a plain read.
It opens no network connection, runs no other tool and does not fetch the file.
It does not care how the file got there: vendoring, a hand commit or a
submodule all work, and no vendoring tool is required.

**A taken job's row names its source.** The rows of the jobs taken from a
file that names its `source` are `<name> / <source>:<job>` in place of
`<name> / <repo>:<job>`: `Check Version / git-semver:check-version` in every
repository that takes it, like git-cicd's own `Verdict / git-cicd:verdict`.
That is the row everywhere one is written: the check run of its runner job,
the name of its manual workflow, the report, the job summary, `check`'s
output and the log group (a group of jobs shows a source only when all its
jobs share it; see [One runner job where it can be](#one-runner-job-where-it-can-be)).
A file without `source`, and the repository's own jobs, keep `<repo>`. Only
the shown row changes: the job key, `--job`, the runner job id
(`run-<job>`), artifact names and result paths are the job's name as
before, and a step's line still names the step's owner
(`<name> / <owner>@<version>:<job>:<step>`).

**The include line is the limit.** Only the jobs a line names exist for the
repository. Any other job in the file is not read, validated or run. A taken
job that declares a secret not in its limit, or a permission not in its limit
or wider than it (`write` where the limit says `read`), is refused. So an
update to the file cannot start a new job, or give a job a secret or a
permission, on its own. Taking another job or widening a limit is an edit to
the repository's own config. Each taken job is validated as a job of the
config's own: its step and setup files must be executable files in the
repository, no `write` permission on `open`, and every other check above. The
taken jobs follow the config's own jobs, in include-line order and, within a
line, in the order of its `jobs` keys. From then on nothing tells them apart
from the repository's own: `decide`, `run-job`, `check`, the report,
`generate` and `verify` treat them the same.

**A limit states when the job runs.** The include line is the repository's
own config, so it may state a taken job's triggers, schedule, branches and
paths; each replaces the file's, and each the limit leaves out stays as the file
declares it:

- `on`: an array of distinct triggers (`open`, `merge`, `cron`), possibly
  empty. It replaces the job's triggers: any of them, whether the file's job
  declares them or not. When it leaves out `cron`, the file's schedule goes
  with it, and with no job left with `cron` `generate` writes no cron
  workflow (and removes one it wrote before).
- `cron`: a five-field cron expression, the job's schedule in place of the
  file's. It is allowed only when the resulting `on` contains `cron`, and
  required then when the file's job has no schedule of its own.
- `branches`: a non-empty array of patterns, in place of the job's
  `branches`, for whatever triggers the job ends up with (a job has one list
  for all its triggers).
- `paths`: a non-empty array of patterns, in place of the job's `paths`,
  whether the file's job declares them or not. They act as any job's: they
  decide when the job is needed on `open` and `merge`, and a file they match
  is covered, so it does not make every job needed
  ([When a job runs](#when-a-job-runs)).

Every check of a repository's own job applies to the resulting job: no
`write` permission on `open`, literal branch names for `cron`, no `${{` or
control character in the branches of a `merge` job, no empty pattern, a
five-field `cron`. Each error is one line naming the config, the include
line and the job, for example `.vendored/configs/git-cicd.json: include
.vendored/pkg/git-vendored/jobs.json: job update-vendored: on contains cron
but no cron expression is given; give cron in the include line's limit`.

A repository that wants git-vendored's `update-vendored` (shipped started by
hand only) weekly, Mondays 06:17 UTC on `main`, and still by hand, takes it
with:

```json
"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"], "on": ["cron"], "cron": "17 6 * * 1"}
```

With `"on": []` the job exists only as a manual job: it keeps its manual
workflow and runs only when someone starts it. A private workspace that pays
for runner minutes takes git-vendored's daily `update-vendored-workspace` this
way, to start it by hand only:

```json
"include": [{
  "path": ".vendored/pkg/git-vendored/jobs.json",
  "jobs": {"update-vendored-workspace": {"secrets": ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"], "on": []}}
}]
```

A shipped job cannot know a repository's files, so one that should run only
when some of them change is given `paths` where it is taken. A job
`check-schemas` of an included file, needed only when a schema changes (or
the config, its own script or the included file, as for any job):

```json
"check-schemas": {"paths": ["schemas/**", "tools/*.schema"]}
```

`"on": []` on a job that allows no manual run (`"manual": false`, such as
git-semver's `check-version`) is refused, since the job could then never
run: `.vendored/configs/git-cicd.json: include
.vendored/pkg/git-semver/jobs.json: job check-version: the limit's on is
empty and the job allows no manual run (manual: false), so it could never
run; keep one of its triggers`. A limit still cannot change a job's `steps`,
`setup`, `inputs` or `name`, and the file still cannot give a job a
secret or a permission the include line does not state. `decide`,
`generate`, `verify`, `check`, `run-job`, the report and the `workspace`
commands all see the resulting job; a schedule a limit sets is in the cron
workflow like any other, and the row names, `--job` names and artifacts are
the job's as before.

**An update to the file.** A change to an included file makes needed the
`open` or `merge` jobs taken from it whose `branches` match, even when the
file is in `needs_nothing`; every other job is decided by the ordinary rules
(see [When a job runs](#when-a-job-runs)). When an update changes a taken job in a way the workflows
carry (its triggers, the Merge branches, its permissions, its manual inputs),
run `generate` and commit the workflows in the same pull request. A
repository's own update script can do that. When it was not done, `verify`
fails with its usual message (`the workflows do not match the config; run:
... generate and commit ...`).

**Failures.** Each of these is an invalid config (exit 2). Its error names the
config, the included file and the job, for example, for a line that takes
`check-version` with an empty limit (`"jobs": {"check-version": {}}`),
`.vendored/configs/git-cicd.json: include .vendored/pkg/git-semver/jobs.json:
job check-version: secret CICD_WRITE_TOKEN is not in the include line's limit
(allowed: none); widening it is an edit to the include line`:

- the file is missing or unreadable, or is not valid JSON;
- the file is not `{"source": ..., "jobs": {...}}`: its top level is not an
  object, `jobs` is missing or not an object, `source` is not a name
  (letters, digits, `.`, `-` and `_`), or it has another top-level key;
- a named job is absent from the file;
- a named job has the name of one of the config's own jobs or of a job another
  include line takes;
- a job declares a secret or a permission beyond its limit;
- a limit's `on` is `[]` on a job with `"manual": false`;
- a job, with its limit's `on`, `cron`, `branches` and `paths` in place of the
  file's, fails any check of a job, such as a step or setup file that is not in the
  repository, `write` on `open`, a pattern in a `cron` job's branches, a
  limit's `cron` while the resulting `on` has no `cron`, or a resulting `on`
  with `cron` and no schedule in the limit or the file;
- `path` leaves the repository (absolute, or a `..` segment).

A malformed `include` is refused the same way: one that is not an array; a line
that is not an object or has a field other than `path` and `jobs`; a missing or
empty `path`; `jobs` that is missing, not an object or empty; an invalid job
name; or a limit that is not an object, has a field other than `secrets`,
`permissions`, `on`, `cron`, `branches` and `paths`, holds secrets or permissions a job
could not declare, an `on` that is not an array of distinct triggers (`open`,
`merge`, `cron`), a `cron` that is not a five-field cron expression, or
`branches` or `paths` that are not a non-empty array of patterns.

#### The jobs git-cicd ships

git-cicd ships one job file, `templates/jobs.json` of the package, installed
as `.vendored/pkg/git-cicd/jobs.json` next to the tool. It names its source,
`"source": "git-cicd"`, so the rows of its jobs show as
`<name> / git-cicd:<job>` in every repository that takes them (`Check Host /
git-cicd:check-host`), like git-cicd's own rows. It holds two jobs:

| Job | Name | Runs | Holds | Step |
|---|---|---|---|---|
| `check-host` | Check Host | weekly on a schedule (`0 6 * * 1`, Mondays 06:00 UTC) on `main`, and by hand | `CICD_READ_TOKEN` | `.vendored/pkg/git-cicd/git-cicd workspace check` ([A workspace](#a-workspace)) |
| `publish-docs` | Publish Docs | when a change lands on `main` (`merge`), and by hand | `CICD_WRITE_TOKEN` | `.vendored/pkg/git-cicd/git-cicd docs publish`, after its setup `.vendored/pkg/git-cicd/setup-docs.sh` ([Publishing it](#publishing-it)) |

A repository with a documentation site takes `publish-docs`; the include line,
with the `paths` to give it, is under [Publishing it](#publishing-it).

A workspace takes `check-host` with this include line in its config, whose limit
allows the token it reads the host with:

```json
"include": [{"path": ".vendored/pkg/git-cicd/jobs.json", "jobs": {"check-host": {"secrets": ["CICD_READ_TOKEN"]}}}]
```

then runs `generate` and commits the cron workflow and
`git-cicd-manual-check-host.yml`. To start it by hand only, without its weekly
schedule, the limit states its triggers, none (see
[Inheriting a job from a file](#inheriting-a-job-from-a-file-include), "A
limit states when the job runs"; a limit's `cron` moves the schedule):
`"check-host": {"secrets": ["CICD_READ_TOKEN"], "on": []}`; `generate` then
writes only its manual workflow. A repository that includes nothing never
sees either job: installing git-cicd runs nothing new.

### Patterns

`branches`, `paths` and `needs_nothing` use one matcher: `**` matches any
sequence including `/` (`dir/**` is everything under `dir`; a `**/` segment
may also match no directory, so `**/*.md` matches `README.md`), `*` matches
any sequence without `/` (so `*.md` is Markdown at the repository root only),
`?` matches one character other than `/`. Everything else is literal.

## When a job runs

- **`open`**: a pull request is opened or updated, its base (target) branch
  matches `branches`, and the change affects the job: a changed file outside
  `needs_nothing` matches its `paths` (a job without `paths` is affected by any
  change outside `needs_nothing`).
- **`merge`**: a change lands on a branch (a push), the branch matches
  `branches`, and the change affects the job under the same `paths` and
  `needs_nothing` rules as `open`. The changed files are what the push
  brought (`BEFORE...LANDED`, the commit before the push to the landed
  commit). A push that creates a branch has no commit before it (an all-zero
  `before`), so, like any base that does not resolve, the diff cannot be
  computed and every `merge` job whose `branches` match is needed. A push
  that deletes a branch runs nothing.
- **`cron`**: a schedule fires, and the job's `cron` is the expression that
  fired. The job then runs once on each of its literal `branches`, at that
  branch's head commit; `paths` and `needs_nothing` do not apply (a schedule
  has no change). A branch that does not exist fails the run with
  `branch <b> does not exist`, never silently.
- **manual**: someone runs one named job by hand (the job's own manual
  workflow, `git-cicd-manual-<job>.yml`).
  Every job may be run by hand unless it says `"manual": false`; `branches`
  still binds, against the branch the run is started on; `paths` and
  `needs_nothing` are ignored (a manual run has no change). An unknown job, a
  job with `"manual": false`, a branch that does not match or a person below
  the config's `manual_role` is refused, and
  the run's verdict is FAILED with the reason in the report, never silently.
- A change affects **every** `open` or `merge` job whose `branches` match when it touches
  the git-cicd config; when a changed file is in no job's `paths` and not in
  `needs_nothing`; or when the diff cannot be computed or is empty. So "not
  needed" only happens on purpose.
- A change to a script (setup or step file) affects the jobs that name it, and
  a change to an included file (`include`) the jobs taken from that file,
  whatever their `paths` and `needs_nothing` say. Every other job is decided by
  the ordinary rules on all the changed files, that script or included file
  among them: a script in no job's `paths` and not in `needs_nothing` still
  affects every job.
- `branches` and the trigger always bind; forcing overrides `paths` and
  `needs_nothing` only. When several reasons hold for one job, it shows the
  first of: `the config changed`, `its script changed: <file>`,
  `taken from <included file>, which changed`, then the file in no job's
  `paths`.
- `branches` is what is run for a target, on the host and in a local
  `git-cicd check` alike: one field, one meaning. Only the local command can
  set it aside, and says so in the report: `check --any-target` leaves
  `branches` alone unapplied, `check --force` runs the jobs whatever their
  `branches` and `paths` say
  ([Running the checks locally](#running-the-checks-locally)).
- The changed files are `git diff --name-only --no-renames BASE...HEAD`: what
  the branch changed since it left the base (both paths of a rename count).
- A file in `needs_nothing` never makes a job needed, unless it is the config
  (every job), a script the job names or the included file the job is taken
  from (that job only).

Every decision carries a reason, and the report shows it.

### Example: installing or updating a tool

A pull request that installs or updates a vendored tool changes files under
`.vendored/`: the tool's scripts and its `jobs.json` (which `include` lines
take jobs from), its manifest and, when the workflows change with it, the
generated `.github/workflows/git-cicd-*.yml`. Take a config with these jobs:

```json
{
  "include": [
    {"path": ".vendored/pkg/git-semver/jobs.json",
     "jobs": {"check-version": {"secrets": ["CICD_WRITE_TOKEN"]}, "release": {}}}
  ],
  "jobs": {
    "check-vendored": {"on": ["open"], "branches": ["**"],
                       "paths": [".vendored/**", ".github/workflows/git-cicd-*.yml"],
                       "steps": ["ci/check-vendored.sh"]},
    "test": {"on": ["open"], "branches": ["**"], "paths": ["src/**", "tests/**"],
             "steps": ["ci/test.sh"]}
  },
  "needs_nothing": ["*.md", "docs/**"]
}
```

On a pull request that updates git-semver (its `jobs.json` and its scripts):

| Job | Runs | Why |
|---|---|---|
| `check-vendored` | yes | its `paths` match the files under `.vendored/` |
| `check-version` | yes | `its script changed` (else `taken from .vendored/pkg/git-semver/jobs.json, which changed`) |
| `release` | no | it is a `merge` job; it is needed when the pull request is merged |
| `test` | no | `no changed file matches paths` |

For an install pull request to stay this quiet:

- cover `.vendored/**` with a job's `paths` (a cheap check, as here) or with
  `needs_nothing`. Uncovered, its files are in no job's `paths` and every job
  runs;
- cover the regenerated `.github/workflows/git-cicd-*.yml` the same way: they
  change with the tool too;
- give `paths` to every job that should not run: a job without `paths` is
  needed by any change outside `needs_nothing`.

A change to the config itself, `.vendored/configs/git-cicd.json`, still runs
every job, also in such a pull request.

## What a script is given

- The repository at the commit, as the working directory.
- The inherited environment plus:

| Variable | Value |
|---|---|
| `CICD_TRIGGER` | the trigger (`open`, `merge`, `cron`, `manual`) |
| `CICD_JOB` | the job name |
| `CICD_TARGET_BRANCH` | the target branch: on `open` the pull request's base; on `merge` the branch the change landed on; on `cron` the branch the job runs on; on manual the branch the run was started on |
| `CICD_SOURCE_BRANCH` | the source branch: on `open` the pull request's head (what `.vendored/check` needs to let install branches through); on `merge`, `cron` and manual the same branch as the target (there is no separate source, and the variable is never empty) |
| `CICD_BASE` | the base commit: on `open` the pull request's base; on `merge` the commit before the push (all zeros when the push created the branch); on `cron` the branch's head commit; on manual the run's commit |
| `CICD_HEAD` | the head commit: on `open` the pull request's head; on `merge` the landed commit; on `cron` the branch's head commit (the same as the base); on manual the run's commit (`github.sha`) |
| `CICD_CHANGED_FILES` | absolute path of a file listing the changed files, one per line (empty when the diff cannot be computed, and always on `cron` and manual) |
| `CICD_INPUT_<NAME>` | one per [declared input](#declared-inputs): the manual run's value, else the default, else empty; no other `CICD_INPUT_` variable is set |

- Secrets: **a job gets what it declares** (its `secrets`; see
  [Declared secrets and permissions](#declared-secrets-and-permissions)).
  `GITHUB_TOKEN` is passed through unchanged to every job, with the
  permissions of its trigger's default plus the job's `permissions`. Every
  documented secret (`CICD_WRITE_TOKEN`, `CICD_READ_TOKEN`) the
  job does not declare is removed from the caller's environment on every
  trigger, including a local `check`, so a local check and CI give a script
  the same environment. A declared secret that is not set reaches the script
  unset and the report names it. git-cicd itself never prints a secret's
  value.
- Exit 0 passes. Anything else fails the job and stops its remaining steps.
- Setup runs first, on the same machine. What it installs on disk is its only
  channel to the steps; nothing else is passed between setup and steps or
  between steps. A failing setup is **could not run**, distinct from a failed
  step.

## No accidental injection

- A step is a file plus fixed arguments, run as a list argv, never a shell
  string; nothing is assembled into a command line.
- Facts about the change (branch names, commits, the changed files) and the
  values of declared inputs reach a script only as environment variables or
  a file; an input value never becomes part of a command line. The generated workflow
  follows the same rule: every fact is an `env:` entry, referenced in `run:`
  only as a quoted shell variable, never `${{ }}` inside `run:`. A manual
  workflow's form passes every value in one `env:` entry,
  `CICD_MANUAL_FORM`; what the form writes from the config (input names,
  which are validated identifiers, and descriptions, defaults and choices,
  written as JSON strings, `${{` refused) sits only under
  `workflow_dispatch`, never in a `run:` block. The job's name reaches a
  command only as its validated config key (`--job=<key>`), never from the
  form.
- A change to the config makes every job run, and a change to a job's script
  the jobs that name it; the report says so
  ([When a job runs](#when-a-job-runs)).

## The report and the `Verdict / git-cicd:verdict` status

### Rows

Every row and the status are named `<name> / <owner>:<job>`. On a pull
request they are (with `runner_jobs` `single`, the default; with
[`per-job`](#a-runner-job-for-each-job) every job runs alone):

| Row | What | Kind |
|---|---|---|
| `Checks / git-cicd:run` | posts the pending status, decides which jobs the change needs, runs every needed job that holds nothing (no secret, no permission beyond the default) and, when no job runs alone, reports and posts the final status | check run (a job) |
| `<name> / <repo>:<job>` | in the report of the job that reported: one row per needed job, for example `Unit Tests / medici:unit-tests` (`<name> / <source>:<job>` for a job taken from an included file that names its source, for example `Check Version / git-semver:check-version`); a check run of its own only for a job that declares a secret or a permission and is the only job declaring exactly that (it runs alone) | a row of the report; check run for a job that runs alone |
| `<name> + <name> / <repo>:<job>+<job>` | the runner job of jobs that declare the same secrets and permissions, for example `Check Version + Check Install / git-vendored:check-version+check-install`; each of its jobs is a row of the report, which names this runner job | check run (a job) |
| `Report / git-cicd:report` | only in a run with a job that runs alone or in a group: collects every result, writes the report, posts the final status | check run (a job) |
| `Verdict / git-cicd:verdict` | the verdict: **the one object a reader waits on** | commit status |

git-cicd owns its own three; a config job's row has the job's display name
(its job name in title case when it has none) and `<repo>`, the name of the
repository the workflow runs in, or, for a job taken from an included file
that names its `source`, that source (see
[Inheriting a job from a file](#inheriting-a-job-from-a-file-include)). GitHub shows a check run after its
workflow's name, which is the trigger's (`Open / Unit Tests / medici:unit-tests`,
`Open / Checks / git-cicd:run`, and on a push `Merge / Unit Tests /
medici:unit-tests`, `Merge / Checks / git-cicd:run`,
`Merge / Report / git-cicd:report`, `Cron / ...` for a schedule, and `<name> / <repo>:<job> / ...` for a manual run, whose workflow is named by the job's row); a status has no workflow and shows as
`Verdict / git-cicd:verdict`. No row or status name carries a version: it is
what branch protection and anything else that waits on a check refers to, and
it does not change when a tool is upgraded.

**A run that needs no job** (on any trigger: a pull request that changes only
`needs_nothing` files, a push to a branch no `merge` job names, a schedule
with nothing to run) is the one `Checks / git-cicd:run` job, green, and
the `Verdict / git-cicd:verdict` status as always (for example
`PASSED - 0 of 3 jobs needed: only needs_nothing files changed`). So is a run
whose needed jobs all hold nothing: one runner job, one check run. A job
that runs alone is skipped when it is not needed, and shows its row name
(`<name> / <repo>:<job>`, written literally into the workflow, so a skipped
job never shows a raw `${{ ... }}` name); the `Report / git-cicd:report` job
is skipped too when no job runs alone.

**A pull request into a branch no `open` job names** gets nothing at all:
no workflow run, no `Checks / git-cicd:run` check and no
`Verdict / git-cicd:verdict` status (see [the Open workflow's
event](#branch-filters)), so a tool waiting on the verdict must first know
whether the target is one a job names.

### Where a job's row is (for someone who watched per-job check rows)

Up to git-cicd 0.4.2 every needed job was a check run of its own, next to
`Decide` and `Report` (the first job is `Checks / git-cicd:run` since
0.5.x; see "Upgrading from 0.5.x"). Now the jobs that hold nothing run one after another
in the `Checks / git-cicd:run` runner job, so **their rows are in the
report, not in the list of checks**:

- **The job summary** of the job that reported (`Checks / git-cicd:run`,
  or `Report / git-cicd:report` when a job ran alone; open the run, then the
  job, then *Summary*) has one row per job: `<name> / <repo>:<job>` (or
  `<name> / <source>:<job>` for a job taken from a file naming its source), its
  result, how long it took, which runner job it ran in (`Checks /
  git-cicd:run`, its own runner job, or the row of the runner job it
  shared with the jobs declaring the same, such as `Check Version + Check
  Install / git-vendored:check-version+check-install`) and the reason; then, for every
  job that failed or could not run, a section with the lines of its failed
  step's output that carry the failure and its last lines: the last 20
  lines, and before them up to 10 earlier lines that carry a failure (a
  line starting with `FAILED `, `ERROR `, `E   ` or `not ok `, or containing
  `Traceback (most recent call last)` or `AssertionError`: pytest's and
  bats' failure lines), in the order they were printed, then `...` when
  lines between them were skipped; output with no such line shows only its
  last 20 lines. The values of the documented secrets and of `GITHUB_TOKEN`
  are replaced by `***` in all of them.
- **The status description** of `Verdict / git-cicd:verdict` names the
  failed jobs first, by job name (`FAILED - failed: test, lint; 3 of 4 jobs
  needed, 1 passed, 2 failed`), within GitHub's 140 characters (as many
  names as fit, then `+N more`), so the commit's status list says which
  rows to look for.
- **The log** of the runner job puts each job's output in its own
  collapsible group named by its row (`Unit Tests / medici:unit-tests`;
  the workflows pass `--log-groups` to `run-jobs` and `run-job`, which print
  `::group::` and `::endgroup::`: the tool itself never asks which platform
  it runs on). The group closes on the job's one-line result (its result
  and how long it took, `==> git-cicd: job test: passed in 41.2s`), and the
  same line is printed once more after the group, so a collapsed group
  still shows it.
- A job that declares a secret or a permission still runs apart from the
  jobs that hold nothing: alone, with its own check run
  `<name> / <repo>:<job>`, as before, or, when other jobs declare exactly
  the same, in their shared runner job, whose row lists their names.
- With `runner_jobs` `per-job` every job is a check run of its own again
  ([A runner job for each job](#a-runner-job-for-each-job)); the rest of this
  list holds for both.
- **A tool that reads the verdict changes nothing**: it reads the commit
  status `Verdict / git-cicd:verdict`, as before, pending from the first
  step of the run and success or failure from its last, never green for a
  run that was cancelled or died. Branch protection that requires it keeps
  working. Branch protection that required a job's check run by name
  requires `Verdict / git-cicd:verdict` instead (a job that holds nothing
  has no check run any more).

`git-cicd check` prints the same table locally: every job by its row, its
result and time, and for a failed job the lines of its output that carry
the failure and its last lines (the same excerpt as the job summary).

### The report

The header names the change under test: the repository and the short head
commit (`git-cicd report: medici at 1a2b3c4 ...`). A pull request tests a
change, not a release, so the versions in the step lines are their owners'
last releases, never the version of the change.

Then one line per declared job, in config order, named like its row:
`passed`, `failed (step <step>, exit <code>)`, `could not run (setup failed)`
(or `(no result)` when a runner was lost), or `not needed (<reason>)`;
non-blocking jobs are marked. Under each job that ran, one line for setup and
for every step that ran, with its result and its time, so cost is visible in
every pull request:

    <name> / <owner>@<version>:<job>:<step>  passed  2.5s

`<step>` is the step's (or setup's) file name. `<owner>` and `<version>`:

| The file is | `<owner>` | `<version>` |
|---|---|---|
| under `.vendored/pkg/<vendor>/` | the vendor | the first line of `.vendored/manifests/<vendor>.version` |
| anywhere else | the repository (`<repo>`) | the first line of the version file the repository's git-semver config names (`version_file` in `.vendored/configs/git-semver.json`, default `VERSION`) |

When that file does not exist (or is empty) the line has no `@<version>`; a
version is never guessed. Step lines are in the report only: there is no row
or status per step, and the `Verdict / git-cicd:verdict` description is the
verdict line, the failed jobs named first (at most 140 characters).

`<repo>` is the config's `repository` when set; else the last path segment
of the `origin` remote's URL without `.git` (in Actions, the checkout's
`origin` is the repository itself); with no `origin` remote, the name of the
checkout's top-level directory. No environment variable is read for it (not
`GITHUB_REPOSITORY`, nothing platform-specific), so `generate`, `verify`,
`decide`, `run-job` and the report resolve the same name on every machine.
A check row's name in Actions is written by the workflow from
`github.event.repository.name`; set `repository` when a checkout's `origin`
does not end in the repository's name. When a committed manual workflow
differs from the config only in that name (read from its workflow name), `verify` says so and names both:
set `repository` to the committed one, or regenerate.

After the jobs: whether the generated workflows match the config, then one
verdict:

- **FAILED** when a blocking job failed or could not run, or the generated
  workflows do not match the config (including while the old single
  `.github/workflows/git-cicd.yml` is still there);
- **PASSED** otherwise, e.g. `PASSED - 2 of 3 jobs needed, 2 passed`. A change
  that needs nothing is green with the explanation:
  `PASSED - 0 of 3 jobs needed: only needs_nothing files changed`.

In GitHub Actions the report is also written to the job summary of the job
that reported (`Checks / git-cicd:run`, or `Report / git-cicd:report` in
a run with a job that runs alone; see
[Where a job's row is](#where-a-jobs-row-is-for-someone-who-watched-per-job-check-rows)),
and the verdict is the one always-present status with the fixed name
**`Verdict / git-cicd:verdict`**.

**`Verdict / git-cicd:verdict` is pending from the start of the run.** It is
a *commit status* on the pull request's head commit, not a job: GitHub
creates a job's check run only when the job is queued, and the job that
reports is queued after every other job, so a job could not be present from
the start. The first step of the first job (`Checks / git-cicd:run`) sets
the status to **pending**; the last step of the run (of `Checks /
git-cicd:run`, or of `Report / git-cicd:report` when a job ran alone)
sets it to **success** or **failure** with the verdict line as its
description (for example `PASSED - 0 of 3 jobs needed: only needs_nothing
files changed`; when jobs failed, their names come first), and to failure
when the report did not run to the end. One object carries the
name: no job's check run is called `Verdict / git-cicd:verdict`.

What a reader can rely on, and from when:

- From the moment GitHub creates the run for a push, the head commit has a
  `Checks / git-cicd:run` check (queued, then in progress), and a few
  seconds later, when that job's first step runs, the pending
  `Verdict / git-cicd:verdict` status. This holds when the push supersedes an
  older run too: the newer run's `decide` cancels the older one's (a
  concurrency group per pull request) and starts as soon as it has gone,
  seconds later.
- Before GitHub has created the run (usually seconds after the push), the
  commit may have no git-cicd check or status at all; that gap is the
  platform's. A reader should treat an absent `Verdict / git-cicd:verdict`
  like a pending one.
- A run that is cancelled, superseded or dies leaves its commit's status
  pending or failed, never green without a verdict. A superseded run fails
  its `decide` job once it sees that the pull request's head has moved on,
  and its report is FAILED for every job it needed.

**The status when there is no pull request.** A `merge`, `cron` or manual
run's verdict is the same `Verdict / git-cicd:verdict` commit status, on the
commit the run is for (the landed commit, the head of each branch a schedule
runs on, or the commit a manual run was started on):
pending from the first step of decide, final from the last step of the run,
and failure when the report did not run to the end. One exception keeps the
status the pull request's: a push to a branch with an open pull request
starts both `Open` and `Merge` on the same commit, and both would write the
same status (the last writer wins, so a `Merge` run that needs nothing could
turn a failed `Open` verdict green). So a run of any trigger but `open` posts
the status, pending and final, **only when no open pull request has that
commit as its head**. Otherwise the `Open` run owns the status, and the other
run's verdict is the check run of the job that reported (`Checks /
git-cicd:run`, or `Report / git-cicd:report`), which fails on a FAILED
verdict, and its job summary.

**Wait on the `Verdict / git-cicd:verdict` status.** In branch protection,
require `Verdict / git-cicd:verdict` on `main` (a required check matches a
status of that name; `git-host.requires.json` states it, see "What the host
must provide" under Installing). A script should read the commit's statuses
(`GET /repos/{owner}/{repo}/commits/{ref}/status`, or `statusCheckRollup` in
`gh pr view --json statusCheckRollup`, where it is a `StatusContext` with that
`context`), and wait while it is pending or absent. The check runs are for
reading: the job that reported holds the full report, and its state follows
the verdict. A repository that required the old name `git-cicd
verdict` changes its branch protection to the new name when it upgrades.

## The generated workflows

git-cicd generates **one workflow per trigger**, each its own file with its
own GitHub event, its own permissions (at the top level or per job) and its own
overlap rule, and each named for its trigger, so a row reads
`Open / Unit Tests / medici:unit-tests`:

| Trigger | Workflow name | File | Generated |
|---|---|---|---|
| `open` | `Open` | `.github/workflows/git-cicd-open.yml` | yes, when a job has `open` in `on` |
| `merge` | `Merge` | `.github/workflows/git-cicd-merge.yml` | yes, when a job has `merge` in `on` |
| `cron` | `Cron` | `.github/workflows/git-cicd-cron.yml` | yes, when a job has `cron` in `on` |
| manual | the job's row, `<name> / <repo>:<job>` (e.g. `Release / medici:release`) | `.github/workflows/git-cicd-manual-<job>.yml`, `<job>` the config key | one per job that allows manual runs |

A repository whose config has a `merge` job, a `cron` job and two jobs that
allow manual runs, `release` and `update-vendored`, gets
`git-cicd-open.yml`, `git-cicd-merge.yml`, `git-cicd-cron.yml`,
`git-cicd-manual-release.yml` and `git-cicd-manual-update-vendored.yml`; a job
that says `"manual": false` gets no manual workflow. Every file matches
`.github/workflows/git-cicd-*.yml`, the pattern the vendor check allows, so
regenerating them is an ordinary pull request.

The trigger names and file names are fixed for good: each trigger was built
by adding its own file, changing no other. The names are the trigger words
(not `CI`/`CD`): the config already says `"on": ["open"]`, and a trigger is
not a kind of job.

`git-cicd generate` writes every generated file. **Every generated file is
fixed text except the cron workflow's schedule block** (one entry per distinct
cron expression in the config), **each manual workflow's name, job and form**
(its job's row name, config key and input fields), **the Open
workflow's pull request `branches` and the Merge workflow's push
`branches`** (the branches of the `open` and of the `merge` jobs, below)
**and the runner job of each job that declares a secret or a permission**
(below; with [`runner_jobs`](#a-runner-job-for-each-job) `per-job`, of each
job), and the tool path, which follows where git-cicd is installed. Jobs
are decided when a workflow runs, so without such a declaration `Open` and
`Merge` change with the config only in their `branches`, and two configs
that differ only in jobs that are neither `cron` nor manual (or only in
their `paths`, `steps` or `name`, or in the `branches` of jobs on neither
`open` nor `merge`) generate the same files.

### The names a run's page shows

The names of the runner jobs and their steps are part of the runner
adapter (the templates); the tool's rows (`<name> / <repo>:<job>`, or
`<name> / <source>:<job>` for a job taken from a file naming its source)
keep their form. Every generated workflow has these runner jobs, and no others
(with `runner_jobs` `per-job`, `Checks / git-cicd:run` runs no job of the
config, has no step `Run the config's jobs`, and every job is a `run-<job>`
row; see [A runner job for each job](#a-runner-job-for-each-job)):

| Runner job | Id | What it does | Steps, in the order they run |
|---|---|---|---|
| `Checks / git-cicd:run` | `decide` | always runs: decides which jobs are needed, runs every needed job that holds nothing (each in its own log group) and, when no job runs in a runner job of its own or of a group, reports and posts the verdict | `Mark the verdict pending`, `Wait for earlier runs on this branch to finish` (merge and manual only), `Check out the commit`, `Decide which jobs this change needs` (cron: `... this schedule needs`; manual: `Read the starter's role`, `Decide whether the job may run`), `Stop if a newer push replaced this run` (open only), `Run the config's jobs (each in its own log group)`, `Upload decisions and results`, `Check the workflows match the config`, `Write the report`, `Post the verdict` (cron marks the verdict pending after deciding, once it knows the branches) |
| the row, `<name> / <repo>:<job>` (`<source>` for a taken job whose file names it), or `<name> + <name> / <repo>:<job>+<job>` for a group (`<source>` when every job of the group shares it) | `run-<job>`, `run-<job>-<job>` | runs a job that declares a secret or a permission, or a group of jobs declaring the same; a failed non-blocking job leaves it green (`run-job` exits 0) and the report shows the job as failed (non-blocking) | `Check out the commit`, then for each job `Run <job> (its own log group)` and `Upload its result` (in a group of several: `Upload the result of <job>`) |
| `Report / git-cicd:report` | `verdict` | only in a run with such a runner job: collects every result, reports and posts the verdict | `Check out the commit`, `Download decisions and results`, `Check the workflows match the config`, `Write the report`, `Post the verdict` |

The first job's id stays `decide`: `needs: decide` and
`needs.decide.outputs` name it, and the run's page shows only the name.
The config's jobs are not steps of their own: which jobs a run needs is
decided when it runs, after the workflow file was generated, so one step
runs them all. A job's row is the name of its log group in that step (the
group closes on its result line), a row of the job summary and a row of the
report. **A job's name is never the thing to require or wait on**: require
and wait on the commit status `Verdict / git-cicd:verdict`, which keeps its
name and meaning.

### One runner job where it can be

This is `runner_jobs` `single`, the default; the other value is described
under [A runner job for each job](#a-runner-job-for-each-job). GitHub bills every runner job rounded up
to a whole minute, so a run is one runner job where it can be
([what a run costs](docs/what-a-run-costs.md)). The first job,
`Checks / git-cicd:run`, posts the pending status, decides, then runs
every needed job that **holds nothing** (declares no `secrets` and no
`permissions` beyond its trigger's default) one after another in the same
runner job (`git-cicd run-jobs`, each job with its own setup and its own
result; a job that fails does not stop the jobs after it), and reports and
posts the final status itself. A run whose needed jobs all hold nothing is
that one runner job, and so is a run that needs nothing. The jobs share the machine and the checkout, one after another:
what one job leaves in the working tree or installs, the next one sees.

**Jobs that declare the same secrets and permissions share a runner job;
nothing that holds less ever shares with something that holds more.** The
jobs on a trigger that declare a secret, or a permission beyond the
trigger's default, are put in groups: jobs whose declared secrets (as a
set) and effective permissions (the default merged with the declaration)
are identical are one group, and jobs that differ in anything are in
different groups; an included job is grouped by what it declares (within
its include line's limit), like any other. The jobs that hold nothing are
never in a group. For every group `generate` writes one runner job from the
template's `run` job:

- A group of one is the job's runner job of its own, `run-<job>`, with its
  row name `<name> / <repo>:<job>`, exactly as before: a repository whose
  jobs all declare different things sees no change.
- A group of several is `run-<job>-<job>...`, its jobs' names in config
  order joined by `-` (derived from the members rather than from the set,
  so a reader finds a job's runner job by the job's name; `validate`
  refuses a config where two runner jobs would get the same id), with the
  row `<name> + <name> / <repo>:<job>+<job>`. When every job of the group
  is taken from files naming one same `source`, the row shows that source,
  `<name> + <name> / <source>:<job>+<job>` (for example `Check Version +
  Release / git-semver:check-version+release`); when its jobs have
  different sources, or one of them is the repository's own or taken from
  a file without `source` (which count as `<repo>`), it shows `<repo>`, where
  the mixed group runs, so a row never claims a job comes from a package it
  does not. Its jobs run one after
  another in it, each in its own steps (`Run <job> (its own log group)` and
  `Upload the result of <job>`) that run only when decide needed that job, with its own
  setup and its own result; a job that fails does not stop the jobs after
  it. They share the checkout, as the jobs in decide do.

Each runner job gets its row name (literal text, a JSON string; `validate`
refuses `${{` in the name of a job that declares something), its
`permissions` (the default plus the declaration, the higher level winning,
written literally from the validated scope and level words: GitHub takes no
expression in a job's `permissions`; the same for every job of a group) and,
in each job's steps, one env line per secret that job declares (the same
set for every job of a group),

```yaml
CICD_WRITE_TOKEN: ${{ secrets.CICD_WRITE_TOKEN }}
```

from the documented set only; the tool still removes every documented name
the job does not declare, and an empty one, before a script runs. A runner
job runs only when decide's `own` output names one of its jobs (a job-level
`if`, which is safe because the names hold no expression: a skipped job
shows its row name). Then the last job, `Report / git-cicd:report`, needs
decide and every such runner job, collects every result (the shared job's are uploaded as the
`git-cicd-shared` artifact) and reports; it runs only when decide's
`own_any` output is true, so it exists only in runs that have such a job,
and decide does not report then. A config without such a declaration
generates neither job. `generate` writes them and `verify` fails when a
declaration was added, changed or removed without regenerating, and so when
the grouping changed, naming the command to run.

### A runner job for each job

With `"runner_jobs": "per-job"` in the config, on every trigger:

- `Checks / git-cicd:run` posts the pending status and decides; it runs no job
  of the config.
- Every job the trigger can need has a runner job of its own, id `run-<job>`,
  named by its row, with its own secrets and permissions only. It starts when
  the decision is made (unless `max_parallel` holds it back, below) and is
  skipped when the job is not needed. Jobs that
  declare the same secrets are not grouped.
- `Report / git-cicd:report` collects the results and posts the one verdict,
  each job its own row, as in `single`. A run that needs no job is still the
  one `Checks / git-cicd:run`, which reports.

Setup, results and artifacts are the same in both. What differs:

| | `single` | `per-job` |
|---|---|---|
| **The checks list** of a pull request | `Checks / git-cicd:run`; a row for each job or group that declares something, skipped when not needed; `Report / git-cicd:report` when the config has such a job. The other jobs are rows of the report only | `Checks / git-cicd:run`; a row for every `open` job, skipped when it is not needed; `Report / git-cicd:report` |
| **Time** | the jobs that hold nothing run one after another, and the others wait for them | as long as the longest job (without `max_parallel`), with deciding and the report around it |
| **Cost** (runner jobs are billed per started minute in private repositories, [what a run costs](docs/what-a-run-costs.md)) | one runner job when every needed job holds nothing | the decision, the report and one for each needed job, each rounded up to a whole minute: a manual run of a job that holds nothing is three runner jobs where `single` has one |
| **What jobs share** | the jobs of one runner job share its machine and checkout, in config order | nothing: no machine, no checkout, no order |

**`max_parallel` bounds how many run at once.** Without it in the config every
job of an `open` or `merge` run starts on the decision. With `max_parallel` N
at most N of the config's jobs run at once, those with secrets included.
`generate` deals the trigger's jobs, in config order, into N **lanes** (with N
of 2: the first, third and fifth job in one, the second and fourth in the
other), and a job waits for every earlier job of its lane:

- an earlier job that failed or was not needed does not stop it; one that was
  cancelled does (a newer push superseded the run);
- a job that is not needed is skipped at once and holds nothing up;
- the lanes are fixed when the workflow is generated, whichever jobs a change
  needs and however long they take: a lane with long jobs can still be running
  while another is done, so put two long jobs next to each other in the config
  to have them in different lanes;
- changing `max_parallel` in `per-job` changes the workflows: run `generate`
  and commit them.

On `cron` the field keeps its one meaning in both modes, how many branches of
one runner job run at once (3 without it), and it does not bound how many jobs
do. A manual workflow has one job.

So **in `per-job` a job that relied on what an earlier one left behind breaks**
(a built file, an installed tool): give it a `setup` that makes what it needs.
On `cron` a job runs as a matrix over its branches, as a job of its own does
in `single`. Either way the status to require is
`Verdict / git-cicd:verdict`, which does not change with the setting. A change
of the setting changes the workflows: run `generate` and commit them, or
`verify` fails. `git-cicd check` runs the needed jobs one after another in the
checkout whatever the setting is.

<a id="branch-filters"></a>**Branch filters.** The Open and Merge workflows start only for the
branches their jobs name: `generate` writes each event's `branches` as the
union, in config order and without duplicates, of the `branches` of every
job whose `on` includes the trigger, after the include lines are applied (an
include line's limit `branches` replaces the file's), each a single-quoted
string. git-cicd's branch patterns and GitHub's filter patterns
([filter pattern cheat sheet](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#filter-pattern-cheat-sheet))
are not the same language. A pattern is written into a trigger only when
GitHub reads it as the config does: literal characters, `*` (any characters
but `/`) and `**` (any characters) pass through as they are, for example
`main`, `release/*` or `plan/**`. A pattern holding `?` (one character in
the config, "zero or one of the preceding character" on GitHub), `+`, `[`,
`]`, `!`, `\`, a `**/` segment (which in the config may also match no
directory) or `***` cannot be expressed exactly, so the filter is wider,
never narrower: Merge falls back to `branches: ['**']`, Open to no
`branches` filter at all, and `generate` says so in one line naming the
pattern and its job. `**` alone means no filter. A workflow that starts and
finds nothing needed is correct; one that does not start for a job's branch
is a defect. The tool still decides each job against the branch, as before.
A branch pattern of a job on `open` or `merge` holding `${{` or a control
character is refused by `validate`, naming the workflow whose trigger it
cannot be written into.

The `open` workflow (`Open`):

- Generated only when a job has `open` in `on`: without one no branch is
  named, so no pull request may start a run (`generate` removes one left
  from before, and `verify` fails while it is there).
- Event: `pull_request` (opened, synchronize, reopened) into the branches
  the `open` jobs name: `generate` writes `branches:` as the union, in
  config order and without duplicates, of the `branches` of every job whose
  `on` includes `open`, after the include lines are applied (see
  [Branch filters](#branch-filters)): with every open job on `main` that is
  `branches: ['main']`. When the union holds `**`, or a pattern cannot be
  passed through, the event has no `branches` key, as every Open workflow
  had before 0.11.0. There is no `paths` filter: a pull request into a
  branch a job names always gets a verdict, as before, even when nothing is
  needed. **A pull request into any other branch starts no workflow**: no
  workflow run, no `Checks / git-cicd:run` check and no
  `Verdict / git-cicd:verdict` status, nothing at all. A tool that waits on
  the verdict must first know whether the target is one a job names (for
  example medici, `.medici/local-check.yaml` `host_checks`);
  `git-cicd decide` and a local `git-cicd check --target <branch>` are
  unchanged and remain the way to ask, offline, whether anything is needed
  for a target.
- Token: `contents: read` at the top level. `Checks / git-cicd:run` and
  `Report / git-cicd:report` also get `statuses: write`, the one write
  permission on `open`, to set the `Verdict / git-cicd:verdict` status
  (pending at the start, the verdict at the end); the jobs that hold nothing
  run in decide with that token. A job of its own has the read-only default,
  and a job's `permissions` may add only `read` levels on `open`.
- Secrets: a job gets `GITHUB_TOKEN` and only the secrets its config job
  declares, as on every trigger (see
  [What a script is given](#what-a-script-is-given)).
- Overlap: a newer push to the same pull request supersedes the older run.
  It cancels the older run's decide (a `concurrency` group per pull request)
  and its runner jobs of jobs that declare something (a group per pull
  request and runner job, so the jobs of one group are cancelled together);
  there is
  none on the workflow, so the newer run's decide shows as queued at once.
  `decide` also stops when the pull request's head has moved on.
- `decide` works out the needed jobs (its `own` and `own_any` outputs name
  the jobs that declare something), runs the ones that hold nothing with
  setup, and without such a job verifies the workflows, reports and sets the
  `Verdict / git-cicd:verdict` status; otherwise each runner job of a job of
  its own or of a group runs on its own runner (`ubuntu-latest`), always
  with setup, and `verdict` (`Report / git-cicd:report`) does the
  reporting.
- Only GitHub's own `actions/checkout`, `actions/upload-artifact` and
  `actions/download-artifact`; no Python version is written anywhere: setup
  scripts install the Python they need (for example from `requires-python`).

The `merge` workflow (`Merge`):

- Generated only when a job has `merge` in `on`: without one no push could
  need anything, so there is no Merge workflow (`generate` removes one left
  from before, and `verify` fails while it is there).
- Event: `push` (no tags) to the branches the `merge` jobs name. `generate`
  writes `branches:` as the union, in config order and without duplicates,
  of the `branches` of every job whose `on` includes `merge`, each a
  single-quoted string (see [Branch filters](#branch-filters)): with one
  `release` job on `main` that is
  `branches: ['main']`, so a push to any other branch (a unit branch, a merge
  into an integration branch) starts no run. The tool still decides each job
  against the branch the push landed on, as before; a push the trigger lets
  through that no job matches still reports `Nothing needed`.
- Which patterns are passed through: see [Branch filters](#branch-filters);
  a pattern that cannot be falls back to `branches: ['**']`, a push to any
  branch (what every Merge workflow did before 0.3.0). A run that needs
  nothing is the safe side; a release that never starts is not. Every job
  skips a push that deletes a branch (`github.event.deleted`): there is no
  commit to run on or to put a status on.
- Token: `contents: read` at the top level. The jobs that run the config's
  scripts get the trigger's default, `contents: write` and
  `pull-requests: write` (a release pushes a commit and tags, or opens a
  pull request): decide, which runs the jobs that hold nothing, and each
  runner job of a job of its own or of a group, plus what its jobs declare
  in `permissions`. Both check out
  the landed commit on its branch with full history and tags
  (`fetch-depth: 0`, `fetch-tags: true`). `Checks / git-cicd:run` also gets
  `statuses: write` and `actions: read` for the queue;
  `Report / git-cicd:report` gets `statuses: write` and
  `pull-requests: read` (to see whether an open pull request owns the
  status).
- Overlap: runs on one branch go **one at a time and are never cancelled**.
  The file has no `concurrency` key: a GitHub concurrency group keeps only
  one pending run, and cancels the pending one when a newer run joins, even
  with `cancel-in-progress: false`. Instead `decide`, right after posting
  pending, waits until no earlier run (a lower run id) of
  `git-cicd-merge.yml`, of every per-job manual workflow
  `git-cicd-manual-<job>.yml`, or of the single `git-cicd-manual.yml` of
  0.4 and earlier (a run still queued across an upgrade) on the same branch
  is queued or in progress, and of no other workflow (it polls `repos/{owner}/{repo}/actions/runs` for the
  branch's latest 100 runs), so a manual run of a release job shares the
  queue. The jobs of a group run one after another in their runner job, so
  they too go one at a time and are never cancelled. The wait is a billed
  step of decide; measured, it takes seconds on
  a branch that takes one merge at a time
  ([what a run costs](docs/what-a-run-costs.md)).
- Jobs as on `open`: `decide` runs the jobs that hold nothing and reports,
  or a job of its own runs alone, or a group in its runner job, and
  `verdict` (`Report / git-cicd:report`) reports; the verdict is the status on the landed commit under the rule
  above.

The manual workflows, one per job that allows manual runs
(`git-cicd-manual-<job>.yml`, named `<name> / <repo>:<job>`):

- Start one from the Actions tab: pick the workflow named for the job (for
  example **Release / medici:release**), choose *Run workflow*, pick the
  branch to run on and fill the job's own fields. From the command line, the
  job's workflow file and one `-f` per field:
  `gh workflow run git-cicd-manual-release.yml --ref main -f bump_type=minor`.
- **Through 0.4.2 there was one `Manual` workflow** (`git-cicd-manual.yml`)
  with a `job` dropdown. It no longer exists: a script that started that
  file with a `job` value runs `gh workflow run git-cicd-manual-<job>.yml
  -f ...` instead, with no `job` field (a manual workflow has none, and
  GitHub refuses an input the workflow does not declare). Branch protection or anything else
  that names the `Manual` workflow names the job's workflow.
- Event: `workflow_dispatch`, for the one job written into the file as its
  config key (`--job=<key>`, a validated word; no form value selects the
  job), with the form generated from the job's [declared inputs](#declared-inputs),
  in the order declared. For a config with a `release` job (inputs
  `bump_type` and `changelog_description`) and an `update-vendored` job
  (input `vendor`, no `name`) in a repository named `medici`,
  `git-cicd-manual-release.yml` is named and starts:

  ```yaml
  name: "Release / medici:release"

  on:
    workflow_dispatch:
      inputs:
        bump_type:
          description: "Version bump type"
          required: false
          default: "patch"
          type: choice
          options:
            - "patch"
            - "minor"
            - "major"
        changelog_description:
          description: "Changelog entry"
          required: false
          type: string
  ```

  and `git-cicd-manual-update-vendored.yml`:

  ```yaml
  name: "Update Vendored / medici:update-vendored"

  on:
    workflow_dispatch:
      inputs:
        vendor:
          description: "Vendor to update (or all)"
          required: false
          default: "all"
          type: string
  ```

  A job without inputs has a workflow with no form fields (no `inputs:`).
  Names are validated identifiers, written bare; the workflow's name,
  descriptions, defaults and options are JSON strings, so no character in
  them can change the file (`${{` is refused by `validate`). The values
  reach the tool only as the one `env:` entry
  `CICD_MANUAL_FORM: ${{ toJSON(inputs) }}`, never `${{ }}` inside `run:`;
  the env lines are fixed text. `decide --trigger manual --job NAME` decides
  (`NAME` is the bare config key the workflow passes, or the row name the old
  dropdown passed, still taken for scripts that send it; anything else is an
  unknown job, refused with the reason): the job is needed
  (`manual run`) when the person who started the run holds the config's
  `manual_role` (see [Who can start a manual run](#who-can-start-a-manual-run)),
  and the job exists, allows manual runs and its `branches` match
  the branch; every other job is `not needed (not the job asked for)`.
  Inputs that fail (see [Declared inputs](#declared-inputs)) are refused the
  same way. A refusal is recorded in the decisions (`refused`), needs no job,
  and the report is `FAILED - <reason>` in the report, the job summary and the
  status description. Fields the job does not declare are recorded
  (`ignored`) and listed in the report when not empty.
- **No manual job, no file.** `generate` writes a manual workflow for each
  job that allows manual runs and removes every `git-cicd-manual-*.yml` no
  job accounts for (a job that now says `"manual": false`, or is gone) and
  the single `git-cicd-manual.yml` of earlier versions, printing each file it
  writes and removes (commit them); `verify` fails while one is missing,
  stale or left over, naming each file and `run: <tool> generate and commit
  ...`. With no job that allows manual runs there is no manual workflow: a
  workflow with nothing to run must not exist.
- `verify` covers the forms like the schedule block: a change to a manual
  job's inputs, a new manual job or a changed `manual` without `generate`
  fails the verdict with the diff or the file named.
- Token, checkout, queue and verdict as on `Merge`: write permissions on the
  jobs that run the config's scripts, full history and tags, and manual and
  merge runs on one branch go one at a time, never cancelled. A manual run
  of a job that holds nothing is one runner job; a job with a secret (such
  as `update-vendored`) runs alone in its own runner job, between decide and
  the report, in its own workflow.

### The runner

`runner` is **a setting of the runner adapter, the generated workflows**, not
of the tool: git-cicd itself never reads it to decide anything. It is the one
setting that names something of the runner. Its value is written as
`runs-on` of every generated runner job (decide, each job of its own and the
report job, in every generated workflow); absent, it is `ubuntu-latest`.

```json
"runner": "ubuntu-24.04-arm"
"runner": ["self-hosted", "linux", "x64"]
```

A smaller or larger hosted runner takes its label; a self-hosted runner
takes the labels it was registered with, as an array (GitHub then picks a
runner that has every label). Each label is letters, digits, `.`, `_` and
`-` only, validated before anything is written, so no expression or YAML
can reach a workflow from the config: `validate` refuses anything else
(`config: runner must be a runner label ... or a non-empty array of them`).
A list is written as a YAML flow list (`runs-on: [self-hosted, linux,
x64]`), a label YAML would read as something else (`1.0`, `on`) in single
quotes. Changing it means running `generate` and committing; `verify` fails,
naming the command, until you do. There is no runner per job.

### Who can start a manual run

The tool holds the rule and the config names it in words that belong to no
platform (`manual_role`); only the generated manual workflows, the
platform's adapter, knows how GitHub says who started a run and what they may
do.

- **The default, `"manual_role": "admin"`**: only someone with the admin role
  on the repository starts a manual run. `"write"` lets anyone with write
  access start one (what every version before 0.4.0 did).
- **How.** `manual_role` applies to every per-job manual workflow: the
  `Checks / git-cicd:run` job of each reads the repository
  permission of the person who started the run (`github.triggering_actor`)
  with the workflow's own token, and passes it to `decide` in
  `CICD_ACTOR_ROLE` (`admin`, `write`, `read`, or empty when it could not be
  read or is anything else), with the name in `CICD_ACTOR`; both are fixed
  `env:` lines, never part of a command. `decide --trigger manual` refuses
  the run when the role is below `manual_role`, and always when the role is
  empty or unknown (fail closed): the reason names the person and the role
  required (`octo has role write; a manual run needs role admin
  ("manual_role": "admin")`, or `the role of octo could not be read; ...`),
  the run needs no job and the verdict is `FAILED - <reason>`.
  `run-job --trigger manual` on a laptop is not a manual run in this sense
  and is not asked for a role; `decide --trigger manual` run by hand needs
  `CICD_ACTOR_ROLE` set, or it refuses.
- **What it protects against.** The public can never start a manual run:
  GitHub lets only people with write access start one. So the default closes
  the remaining gap, a collaborator who can write but is not an admin
  starting a job that holds the write token (a release, `update-vendored`)
  on a branch whose workflow file has the check, such as a protected
  default branch.
- **What it does not.** A manual run uses the workflow file **of the branch
  it is started on**. A writer can push a branch of their own whose workflow
  (or tool) drops the check and start the run there; the check binds only
  where the workflow file cannot be changed without review.
- **Upgrading to 0.4.0.** The default changed: a repository whose writers
  who are not admins start manual runs sets `"manual_role": "write"`. Either
  way, run `generate` and commit what it writes (then `git-cicd-manual.yml`;
  after 0.4.2 the per-job `git-cicd-manual-<job>.yml`; `verify` fails until you
  do).

**Upgrading from a version with the two free-text fields** (`job` and
`inputs`; historical, before the `job` dropdown of 0.3 and the per-job
workflows after 0.4.2): run `generate` and commit what it writes (`verify`
fails until you do). The `inputs` field, `-f inputs='{...}'` and
`CICD_MANUAL_INPUTS` no longer exist: anything that starts a run with
`gh workflow run git-cicd-manual.yml ... -f inputs='{"bump_type": "minor"}'`
switches to one `-f <name>=<value>` per input
(after 0.4.2, `gh workflow run git-cicd-manual-release.yml -f bump_type=minor`),
and a script that read `CICD_MANUAL_INPUTS` reads its `CICD_INPUT_<NAME>`
variables. Every job gets a manual workflow unless it says
`"manual": false`: set that on jobs that should not be started by hand (for
example jobs that only check pull requests).

The cron workflow (`Cron`):

- Event: `schedule`, one entry per distinct `cron` expression among the
  config's jobs with `cron` in `on`, sorted and quoted
  (`    - cron: "0 9 * * 1"`). This schedule block and the manual workflows'
  names, jobs and forms are among the parts of the generated files that vary
  with the config; `verify` fails when any of them and the config disagree.
- **No cron job, no file.** With no job that has `cron` in `on`, `generate`
  writes no `git-cicd-cron.yml` and removes an existing one (saying so; commit
  the removal), and `verify` fails while it is still there: GitHub needs an
  event under `on:`, and a schedule must never fire with nothing to run. The
  template is installed either way.
- **Schedules must be enabled.** GitHub disables a scheduled workflow after
  a period without activity, and a cron job then silently never runs; re-enable
  it from the Actions tab (`git-cicd workspace check` reports it, as
  `ci.schedules_enabled`; see [A workspace](#a-workspace)).
- **GitHub runs schedules only from the default branch's copy of the file**,
  on the default branch's ref. A schedule added on another branch does
  nothing until it reaches the default branch, and decide reads the default
  branch's config.
- `decide --trigger cron --cron EXPR` gets the expression that fired
  (`github.event.schedule`, through `env:`) and needs every job whose `cron`
  is that expression, once for each of its literal `branches`; other cron
  jobs are `not needed (scheduled at <their expression>)`. It resolves each
  branch's head once, from `origin/<branch>` after a full checkout, so every
  job on a branch runs on the same commit, and a branch that does not exist
  is reported as failed. Its decisions list the runs, `{key, job, branch,
  sha}`. A job that holds nothing runs in decide once per branch: on the
  branch whose head decide checked out, in place; on any other branch, in a
  git worktree of that branch's head, with that commit's git-cicd and
  config. A job of its own runs as a matrix over its branches (decide's
  `own_branches` output; its row is the job's row name with the branch
  appended), at most `max_parallel` at once, each checking out its branch's
  head. A group's runner job runs as a matrix over the branches any of its
  needed jobs runs on (decide's `group_branches` output), at most
  `max_parallel` entries at once; in each entry, on that branch's head, its
  jobs whose branches include that branch run one after another, each with
  its own result, and the others' steps are skipped. So branches and groups
  combine as one runner job per branch and group, never one per job, and
  `max_parallel` still bounds how many branches of one runner job run at
  once.
- Token: write permissions (`contents: write`, `pull-requests: write`, plus a
  job's declared `permissions` on its runner job) on the jobs that run
  the config's scripts (decide and each runner job of a job of its own or
  of a group), which check out
  with full history and tags; decide and report get `statuses: write`, and
  report `pull-requests: read`.
- No queue: a schedule event carries the default branch's ref, not the job's
  branch, so cron runs do not join the queue of `Merge` and the manual workflows (the one cron
  job planned, a weekly update, only opens pull requests).
- Verdict: one `Verdict / git-cicd:verdict` status on the head commit of
  **each branch** the run is for, set to pending as soon as decide has
  resolved the heads and to the branch's verdict by the last step of the run
  (failure when the report did not run to the end), under the no-open-pull-
  request rule. The report has one section and one verdict per branch, then
  the run's verdict (`PASSED - schedule 0 9 * * 1 on 1 branch`), which the
  check of the job that reported follows; a missing branch has no commit to
  carry a status and fails the run.

**The generate/verify rule.** The generated workflows are the repository's to
commit (see "Who owns what" under Installing). The platform's token cannot push
workflow files, so CI never regenerates. Whoever upgrades
git-cicd or changes the config runs `generate` and commits what it writes in
the same pull request, from any branch; the vendor check accepts it.
`git-cicd verify` regenerates every file in memory, compares each whole file,
and fails naming the command to run when one is missing or differs, or when
the old single file is still there; that catches a stale file and any hand
edit.

### Migrating from the single `git-cicd.yml`

git-cicd up to 0.0.2 generated one file, `.github/workflows/git-cicd.yml`, for
every trigger. In a repository that still has it, `generate` writes
`.github/workflows/git-cicd-open.yml` and **removes the old file**; commit
the new file and the deletion together. Until then `verify` fails (and so does
the verdict), naming the command to run. Every install runs `generate`, so the
install pull request of an upgrade does this for you when it may carry workflow
files; otherwise run `generate` and commit from any branch. Then point
branch protection and anything else that waited on `git-cicd verdict` at
`Verdict / git-cicd:verdict`.

### Upgrading to 0.2.0: a job declares its secrets and permissions

0.2.0 passes nothing undeclared: a job on `merge`, `cron` or a manual run that
used the repository's token secret without declaring it no longer receives it, and a
documented secret in the environment of a job that does not declare it is
removed, locally too. In order:

1. **Declare** on each job what it needs: `CICD_WRITE_TOKEN` for one that
   proposes changes, `CICD_READ_TOKEN` for one that only reads private
   repositories (the old name of the write token, declarable then, is
   refused since 0.8.0),
   and `"permissions"` on a job whose token needs more than its trigger's
   default (see
   [Declared secrets and permissions](#declared-secrets-and-permissions)).
2. **Add the renamed secrets** `CICD_WRITE_TOKEN` and `CICD_READ_TOKEN` in the
   repository's settings (*Settings → Secrets and variables → Actions*), with
   the fine-grained permissions above.
3. **Run `generate`** (`.vendored/pkg/git-cicd/git-cicd generate`).
4. **Commit** the config and the generated workflows together, in one pull
   request; `verify` fails the verdict until the workflows match.

### Upgrading to 0.3.0: the Manual form names jobs by their rows

0.3.0 changes the values of the Manual workflow's `job` dropdown: each option
is the job's row name, `<name> / <repo>:<job>` (for example
`Update Vendored / git-cicd:update-vendored`), as a pull request's checks
show it, and an input field's description names its jobs the same way
instead of `(job <key>)`. After upgrading, **run `generate`** and commit the
Manual workflow. A run started from the command line could keep passing the
bare config key as the `job` value (through 0.4.2; later versions have one workflow per
job and no `job` field). `<repo>` no longer comes from
`GITHUB_REPOSITORY`: it is the config's new `repository` key when set, else
the `origin` remote's last path segment, else the directory's name.

### Upgrading from 0.4.2: one workflow per manual job

The single `Manual` workflow (`git-cicd-manual.yml`, a `job` dropdown over
every manual job's fields) is replaced by one workflow per job that allows
manual runs, `git-cicd-manual-<job>.yml`, named `<name> / <repo>:<job>`, whose
form is only that job's inputs. Nothing in the config changes. `generate`
writes the new files and removes `git-cicd-manual.yml`; the install pull
request of this version carries both (or, when it arrives without the
workflows, run `generate` and commit what it writes). Then:

- A person starts a job by picking the workflow named for it in the Actions
  tab, instead of **Manual** and the dropdown.
- **A script that starts manual runs must change**: the old file and its
  `job` value no longer exist. Start the job's own file instead and drop
  the `job` field, for example
  `gh workflow run git-cicd-manual-release.yml --ref main -f bump_type=minor`.
  `decide --job` still takes the row name the dropdown passed.
- Two jobs may now declare an input of one name differently, `job` is no
  longer a reserved input name, and the 25-input limit is per job.
- A run of the old `git-cicd-manual.yml` still queued across the upgrade
  keeps its place in the one-at-a-time queue.

### Upgrading from 0.5.x: the first job is `Checks / git-cicd:run`

The first runner job of every generated workflow, `Decide /
git-cicd:decide` up to 0.5.1, is now `Checks / git-cicd:run` (its id stays
`decide`), and the steps of every runner job are named for what they do
(see [The names a run's page shows](#the-names-a-runs-page-shows)). Run
`generate` and commit what it writes, as for every upgrade. Nothing else
changes: the commit status `Verdict / git-cicd:verdict` keeps its name and
meaning. A branch rule or a script that required or waited on the
`Decide / git-cicd:decide` check requires `Verdict / git-cicd:verdict`
instead (a job's name is never the thing to require).

### Upgrading to 0.11.0: the Open workflow starts only for branches a job names

The Open workflow's `pull_request` event now has `branches`, the union of
the `open` jobs' branches (see [Branch filters](#branch-filters)), and is not
generated when no job has `open` in `on`. The workflows regenerate on
update: run `git-cicd generate` and commit what it writes, the Open
workflow (and its removal when no job is on `open`). A config whose open
jobs name `**` (or a pattern that cannot be passed through) gets the Open
workflow it had. What changes for the rest:

- A pull request into a branch no `open` job names starts no workflow: no
  `Checks / git-cicd:run` check and no `Verdict / git-cicd:verdict` status.
  Branch protection that requires `Verdict / git-cicd:verdict` on such a
  branch would wait for ever: change the rule, or let a job name the
  branch.
- A tool waiting on the verdict (medici's `.medici/local-check.yaml`
  `host_checks`) must first know whether the target is one a job names;
  `git-cicd decide` and a local `git-cicd check --target <branch>` answer
  that offline, unchanged.
- The Merge workflow is unchanged: it has started only on pushes to the
  branches a `merge` job names since 0.3.0.

## Starting a job from a script or another repository

A person starts a manual run from the host's page. A script starts one with
`git-cicd start`, in this repository or in another:

```
git-cicd start <job> [--repo <url>] [--branch <name>] [--input <name>=<value> ...]
```

- `<job>` is the job's config key in the target repository.
- `--repo` is a URL git can fetch (`https://<host>/<owner>/<repo>`,
  `git@<host>:<owner>/<repo>.git`, ...); absent, this repository's `origin`.
- `--branch` is the branch the run is on; absent, the target's default
  branch (this checkout's `origin/HEAD` when it knows it, else what the
  remote's `HEAD` points at, read with `git ls-remote`; another repository's
  with the token, see below).
- `--input` may repeat; each name and value is passed as one of the job's
  declared inputs, as given.

It prints one line naming what it started and exits 0:

```
started update-vendored in github.com/acme/web on main: https://github.com/acme/web/actions/runs/123
```

(the link is there when the runner gives one). When it could not start the
run it exits 1 with the reason in plain words: no token, the token may not
start runs there, the repository has no manual workflow for the job (the job
may not allow manual runs, or the repository is on a git-cicd older than
per-job manual workflows), an input or branch the runner refused, or a host
git-cicd has no runner adapter for. A malformed `--input` exits 2. It never
prints the token, nor credentials in a URL.

**The token** is `CICD_WRITE_TOKEN` from the environment and nothing else
(a git-cicd job's script holds it only when the job declares it). It must
be allowed to start runs in the target repository; the permission's name on
each host is under [The runner adapter](#the-runner-adapter-starting-a-run)
below. A repository that only *receives* such runs needs nothing new: the
permission is on the caller's token, and `git-host.requires.json` does not
change.

Without `--branch`, the token also reads another repository's default branch,
so for a private one it must be allowed to read its contents (on GitHub,
"Contents: Read" of a fine-grained token). It is offered for that one
`git ls-remote`, to an `https://` URL only, as a header in git's environment
(never on a command line, in a URL or in a config file) that replaces the
one a CI checkout left for its own repository. If the host refuses it, the
read is tried once more with git's own credentials; an ssh URL is read with
those alone. When neither can read it, `start` names the repository and asks
for `--branch`. `CICD_READ_TOKEN` is not used; when it is set, that message
says so.

**It decides nothing about the target.** It does not read the target's
config, check its `manual_role` or validate the inputs: the target's own
run does all of that with its own git-cicd, exactly as for a run a person
starts. It is no way round `manual_role`: the run is started as the token's
owner, and the target applies its rule to that actor (a run started with a
token of someone holding only `write` is refused by a job that requires
`admin`).

**The tool starts one run; which repositories is the caller's list.** A
roll-out over many repositories is a few lines the caller owns, around this
command.

### Example: rolling a vendor out over a workspace

A workspace repository declares a job that only runs by hand (no trigger in
`on`; manual runs on `main`), with one input and the secret:

```json
"roll-out": {
  "name": "Roll Out",
  "on": [],
  "branches": ["main"],
  "steps": ["ci/roll-out.sh"],
  "inputs": {"vendor": {"description": "the vendor to update, for example mangimangi/git-cicd", "required": true}},
  "secrets": ["CICD_WRITE_TOKEN"]
}
```

and its step loops over the repositories it keeps, goes on past a
repository that fails, and fails at the end if any did:

```bash
#!/bin/bash
# ci/roll-out.sh - start update-vendored for one vendor in every repository
# of the workspace.
set -uo pipefail

REPOS=(
    https://github.com/acme/web
    https://github.com/acme/api
    https://github.com/acme/tools
)

failed=0
for url in "${REPOS[@]}"; do
    .vendored/pkg/git-cicd/git-cicd start update-vendored --repo "$url" \
        --input "vendor=$CICD_INPUT_VENDOR" || failed=1
done
exit "$failed"
```

A person starts **Roll Out** once instead of starting **Update Vendored**
in each repository; each target still checks who may update it.

### The runner adapter: starting a run

Until `start`, the runner adapter (the generated workflows) only received
runs. Starting one is the one act git-cicd performs against a runner itself,
so everything specific to the runner (its host, its API, how a job's manual
workflow is named for it and how inputs are sent) is kept in one delimited
section of `git-cicd`, the platform adapter, which also holds the reading of
host facts for [`workspace check`](#the-runner-adapter-reading-host-facts):
one client sends every request, one function reads the token and one kind
of failure is reported. Which adapter is used is decided
by the host in the repository's URL; no environment variable decides it.
The request is made with Python's standard library.

**GitHub** (`github.com`): `start` dispatches the job's manual workflow,
`.github/workflows/git-cicd-manual-<job>.yml`, with `--branch` as the ref and
the inputs as its form (`POST /repos/<owner>/<repo>/actions/workflows/<file>/dispatches`
on `api.github.com`); GitHub answers with the run's link. The token in
`CICD_WRITE_TOKEN` needs, on the target repository, the repository
permission **"Actions: Read and write"** (a fine-grained token) or the
**repo** scope (a classic token). The run's actor is the token's owner, and
the manual workflow reads that person's role for `manual_role`. A token that
cannot see a private repository gets the same answer as a repository
without the workflow, and the message says so. GitHub Enterprise Server
hosts have no adapter yet.

**Another runner** takes one function that starts a manual run
(`start(path, job, branch, inputs, token)`, returning the run's link or
nothing, and raising with the reason in plain words), registered under its
host in that section. Any other host is refused plainly:
`git-cicd has no runner adapter for <host>`.

## A workspace

A workspace is a repository an owner keeps for the repositories they manage.
Its file `git-cicd.workspace.json`, at its root, names those repositories
and, both optional, where in each the installed tools' requirement files are
found and the owner's own policy for them. Two commands read it:

```
git-cicd workspace check [--file PATH] [--json]
git-cicd workspace list [--file PATH] [--json]
```

With no `--file`, both read `git-cicd.workspace.json` at the root of the
checkout they run in (outside a checkout, `--file` is needed); a missing or
invalid file is an error naming the file (exit 2).

A repository lives in git, but it is hosted somewhere, and the place it is
hosted holds settings git does not: which branches take only reviewed change
requests, which statuses must pass before a merge, whether a tag may move,
which secrets CI can read, whether scheduled runs happen. Tools rely on those
settings without git ever showing them. A tool states what it requires of its
host in a file `git-host.requires.json` it ships at its root (git-cicd ships
one, see [Installing](#installing)); `workspace check` gathers those files
from each repository through git, joins them with the policy, reads each fact
from the host and reports, per repository and statement, whether it is met,
where it differs, where two statements conflict, and what could not be read.
The formats, the check and its report name no platform; only the runner
adapter's reading of host facts does (see
[The runner adapter: reading host facts](#the-runner-adapter-reading-host-facts)).

**Somewhere private.** The report names the secrets a repository is missing,
who may bypass a branch's rules and which roles can, and the token it needs
can read repository settings. Run it in a private workspace, keep its output
(and any CI logs of it) private, and give the token only read permissions.

**Its scheduled jobs can be started by hand only.** An include line's limit
can state a taken job's triggers, schedule and branches (see
[Inheriting a job from a file](#inheriting-a-job-from-a-file-include)), so a
private workspace that pays for runner minutes keeps a scheduled job as a
manual one. medici-dev takes git-vendored's daily `update-vendored-workspace`
this way:

```
"update-vendored-workspace": {"secrets": ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"], "on": []}
```

**It reports; it does not apply.** There is no `apply`. The check only reads:
it writes nothing to any repository and nothing to the host, and the adapter
issues only read requests. Changing a host's settings to match is left to the
owner.

### Running it: the check-host job

A workspace runs the check with the job git-cicd ships, `check-host`
(weekly, Mondays 06:00 UTC, on `main`, and by hand; see
[The jobs git-cicd ships](#the-jobs-git-cicd-ships)), taken with this include
line in its `.vendored/configs/git-cicd.json`:

```
"include": [{"path": ".vendored/pkg/git-cicd/jobs.json", "jobs": {"check-host": {"secrets": ["CICD_READ_TOKEN"]}}}]
```

then `git-cicd generate`, committed. A workspace that pays for runner minutes
can take it without its weekly schedule, to start it by hand only:
`"check-host": {"secrets": ["CICD_READ_TOKEN"], "on": []}`. Give the workspace the secret
`CICD_READ_TOKEN`: a token that can read the covered repositories and what
[Token permissions](#token-permissions) lists for the facts stated. The
job's step is `.vendored/pkg/git-cicd/git-cicd workspace check`; it fails
when anything differs or conflicts, or when facts are unknown (exit 1, 2 or
3). By hand, from the workspace's checkout:

    CICD_READ_TOKEN=... .vendored/pkg/git-cicd/git-cicd workspace check

### The formats

Two files are declared, both JSON and both carrying `"format": 1`:

- **`git-host.requires.json`**: what one tool needs of the place a repository
  using it is hosted. The tool ships it at its root, as public
  documentation; a repository using the tool needs nothing else.
- **`git-cicd.workspace.json`**: the policy, what an owner has chosen for
  their repositories, which repositories it covers and where in each the
  installed tools' requirement files are found (only the repositories are
  required). It is kept in the owner's private workspace.

Both are made of **statements**. A statement names a fact in neutral words,
what the fact must be, and a `why` in one sentence. Each file is validated
when it is read; an invalid file is an error (exit code 2) whose message
names the file, the statement (its index and fact, e.g.
`requires[1] (branch.up_to_date_before_merge)`) and what is wrong. An unknown
key anywhere is an error, so a typo never passes silently. The JSON Schemas
`templates/requires.schema` and `templates/workspace.schema` of the package
describe the same rules; git-cicd validates with its own code, and one rule
no schema can express, that a policy statement's `repositories` are keys of
the top-level `repositories`, is checked by git-cicd only.

#### git-host.requires.json

```json
{
  "format": 1,
  "tool": "git-semver",
  "requires": [
    {"fact": "tag.protected", "pattern": "v*", "move": false, "delete": false,
     "why": "a released version's tag must never point at another commit"},
    {"fact": "branch.up_to_date_before_merge", "pattern": "main", "is": true,
     "why": "two pull requests can otherwise bump to the same version"}
  ]
}
```

| Key | Value |
|---|---|
| `format` | `1` |
| `tool` | the tool's name, a non-empty string |
| `requires` | a list of statements |

#### git-cicd.workspace.json

The smallest file names the repositories and nothing else, enough for
`workspace list` and what reads it:

```json
{
  "format": 1,
  "repositories": {
    "git-semver": {"url": "https://example.org/someone/git-semver"}
  }
}
```

One that `workspace check` has something to check in:

```json
{
  "format": 1,
  "repositories": {
    "git-semver": {"url": "https://example.org/someone/git-semver"}
  },
  "requirements": [".vendored/pkg/*/git-host.requires.json"],
  "policy": [
    {"fact": "merge.methods", "is": ["squash"], "why": "one commit per pull request on main"},
    {"fact": "branch.required_approvals", "pattern": "main", "is": 0,
     "repositories": ["git-semver"], "why": "the owner merges; there is no second reviewer"}
  ]
}
```

| Key | Value |
|---|---|
| `format` | `1` |
| `repositories` | an object: name → `{"url": "..."}`; the URL is any URL git can fetch, a local path and a `file://` URL included |
| `requirements` | a list of path globs relative to a repository's root, where its installed tools' requirement files are found; `*` matches within one path segment. Optional: absent means `[]` |
| `policy` | a list of statements, the owner's own. Optional: absent means `[]` |

#### Statements

| Key | Value |
|---|---|
| `fact` | a fact of the vocabulary below |
| `why` | required: one sentence, a non-empty string |
| `pattern` | branch and tag facts only, and required for them: a glob on the branch or tag name |
| `name` | `secret.present` only, required: the secret's name |
| `is` | what the fact must be, in the fact's value form (every fact but `tag.protected`) |
| `exactly` | `branch.required_statuses` only: `true` means no statuses other than those listed (default `false`) |
| `create`, `move`, `delete` | `tag.protected` only, at least one: `true` or `false`, whether that is allowed; a key left out is not constrained |
| `repositories` | policy statements only: a list of names from the top-level `repositories`; the statement applies only to them (without it, to every covered repository) |

#### The vocabulary of format 1

| Fact | Scope | Value |
|---|---|---|
| `repository.visibility` | repository | `"public"` or `"private"` |
| `merge.methods` | repository | the set allowed, a list of `"merge"`, `"squash"`, `"rebase"`, each at most once |
| `merge.delete_source_branch` | repository | `true` or `false` |
| `merge.auto_merge_allowed` | repository | `true` or `false` |
| `branch.change_request_required` | a branch pattern | `true` or `false` (changes arrive only by a reviewed request, not a direct push) |
| `branch.required_statuses` | a branch pattern | a list of status names; `"exactly": true` means no others |
| `branch.up_to_date_before_merge` | a branch pattern | `true` or `false` |
| `branch.required_approvals` | a branch pattern | a non-negative whole number |
| `branch.force_push` | a branch pattern | `true` or `false` (allowed) |
| `branch.deletion` | a branch pattern | `true` or `false` (allowed) |
| `branch.bypass` | a branch pattern | a list of who may bypass the rules, each `<kind>:<name>` with kind `user`, `team`, `role` or `app` (e.g. `"role:admin"`), compared as a set; `[]` means nobody |
| `tag.protected` | a tag pattern | `create`, `move`, `delete`: each `true` or `false` (allowed) |
| `secret.present` | repository, and a `name` | `true` or `false`. A secret's value is never read, stored or printed |
| `ci.may_open_change_requests` | repository | `true` or `false` (the CI runner's own token may open change requests) |
| `ci.schedules_enabled` | repository | `true` or `false` |

A repository-scoped fact must not carry `pattern`. An unknown fact makes a
file invalid.

Facts are only added within one `format`: a fact, once in format 1, never
changes meaning or value form and is never removed. A later git-cicd release
may add facts to format 1 (an older git-cicd then rejects a file using a
newer fact as an unknown fact); any change other than an addition needs a
new `format` number.

### git-cicd workspace check

    git-cicd workspace check [--file PATH] [--json]

| Option | Meaning |
|---|---|
| `--file PATH` | the workspace file (default: `git-cicd.workspace.json` at the root of the checkout) |
| `--json` | print one JSON object instead of the text report |

For each repository the workspace file covers, the check:

1. **Gathers** the requirement files through git: a shallow fetch (depth 1)
   of the repository's default branch into a temporary repository outside
   any other, removed afterwards even on error. Every file on that commit
   matching one of the workspace's `requirements` globs is read and
   validated; `*` matches within one path segment, so a tool's own
   `git-host.requires.json` at a repository's root is gathered only when a
   glob names it. Each file's statements are labelled with its tool and
   path, e.g. `git-semver (.vendored/pkg/git-semver/git-host.requires.json)`.
   An invalid requirements file is an error for that repository (naming
   file, statement and problem; exit 2); its other files and the policy are
   still checked.
2. **Joins** those statements with the policy's statements that apply to the
   repository (a policy statement with `repositories` applies only to those
   listed; without it, to every covered repository).
3. **Reads** each fact the statements name from the host, through the
   reader chosen by the host in the repository's URL (`https://`, `ssh://`,
   `git://` or `user@host:path`), once per fact and scope. A host without a
   reader, and a URL without a host (a local path, `file://`), make every
   fact unknown: `no host adapter for <host>` (or `<url>`).
4. **Reports** each statement:

| Outcome | Meaning |
|---|---|
| `met` | the host's fact is what the statement says |
| `differs` | it is not: the report gives what was expected, what was found, which tool's file or the policy stated it, and its `why` |
| `unknown` | the fact could not be read, and why |
| `conflict` | statements about the same fact and scope that cannot all hold; each source and its `why` are named, nothing is resolved silently, and the host is not asked |

Statements are about the same scope when they name the same fact with the
identical `pattern` string (no reasoning about overlapping globs) and, for
`secret.present`, the same `name`. Identical statements from several sources
are compared once and every source is listed.

When a statement is met: booleans, `repository.visibility` and
`branch.required_approvals` are equal (approvals is an exact number);
`merge.methods` and `branch.bypass` are equal as sets;
`branch.required_statuses` found holds every listed status, and with
`"exactly": true` no others; for `tag.protected`, each key stated (`create`,
`move`, `delete`) equals what was found.

When statements conflict: different values for any fact other than
`tag.protected` and `branch.required_statuses`; for `tag.protected`, the
same key with different values; for `branch.required_statuses`, a statement
with `"exactly": true` whose list lacks a status another requires. Two
non-exact status lists never conflict: both must hold.

`requirements` and `policy` are optional, and an absent one is the same as an
empty list. With neither, the check prints one line,
`nothing to check: no requirement files named, no policy`, fetches nothing
and exits 0. With one of them, it first prints a line saying which is absent
(`"policy" is absent or empty: ...`) and checks the other.

A repository that cannot be fetched has every statement that applies to it
(the policy's) unknown, with git's error as the reason, and a note that its
requirement files could not be gathered; its host is not asked.

#### Exit codes

| Code | Meaning |
|---|---|
| 0 | everything met, or nothing to check |
| 1 | a difference or a conflict (also when some facts are unknown) |
| 2 | a file or the command line is wrong |
| 3 | facts were unknown and nothing else was found |

#### --json

One object, `"format": 1`; within one format, keys are only added:

```
{"format": 1,
 "repositories": [
   {"name": "...", "url": "...",
    "results": [
      {"fact": "...", "scope": "<pattern, secret name or null>",
       "outcome": "met | differs | unknown | conflict",
       "expected": ..., "found": ...,
       "sources": [{"source": "...", "why": "..."}],
       "reason": "<why unknown, or null>"}],
    "notes": ["..."], "errors": ["..."]}],
 "exit": 0}
```

When `requirements` or `policy` is absent or empty, the object also has
`"notes": ["..."]` beside `repositories`, the line the text report starts
with; with neither, every repository's `results` is empty.

`expected` is the statement's value (for `branch.required_statuses`,
`{"is": [...], "exactly": ...}`); `found` is the host's value in the same
neutral form, or `null` when unknown or in conflict. A conflict's `expected`
lists each distinct value and each of its `sources` carries its own
`expected`. When the workspace file or the command line is wrong, the object
is `{"format": 1, "repositories": [], "error": "...", "exit": 2}`.

#### CICD_READ_TOKEN

When set, `CICD_READ_TOKEN` is used to read private repositories through git
and to read the host. It never appears in a command line, a log line, an
error message or the report: git receives it from a small `GIT_ASKPASS`
helper written to the check's temporary directory, which answers a username
prompt with `git-cicd` and a password prompt with the token from its
environment (the token is never written to the file), with
`GIT_TERMINAL_PROMPT=0`; any text the check prints has the token's value
replaced with `***`.

#### Safety

The check reads only. It writes nothing to any repository and nothing to the
host, only its temporary directories, which it removes. For `secret.present`
it reports a name as present or absent and nothing more.

### git-cicd workspace list

    git-cicd workspace list [--file PATH] [--json]

Prints the repositories the workspace file names, one per line, its name
then its URL (`git-semver https://example.org/someone/git-semver`); with
`--json`, one object, the file's `repositories` as it writes them (name →
`{"url": "..."}`). It reads only the file, never a repository or the host.
Exit 0, or 2 when the file or the command line is wrong.

### The runner adapter: reading host facts

The host is read through one reader per platform, chosen by the host in a
repository's URL, in the same delimited section of `git-cicd` as starting a
run (the platform adapter), through the same client. This release has
one, for **GitHub** (`github.com`).

- It has one function per fact of the vocabulary. Each fetches its fact for
  a repository (and a pattern or secret name) and hands it over in the
  vocabulary's neutral form, or says it is unknown and why. It decides
  nothing: comparing is the check's.
- It reads only, with the standard library, from `api.github.com`: HTTP
  `GET` requests to the GitHub REST API and one fixed GraphQL query (a
  `POST` to `/graphql` that changes nothing). It is authenticated with
  `CICD_READ_TOKEN` when that is set (sent as an `Authorization` header,
  never printed).
- The merge settings (`merge.methods`, `merge.delete_source_branch`,
  `merge.auto_merge_allowed`) are taken from the REST answer for the
  repository when it carries them. GitHub leaves them out for a token that
  may not push to the repository or administer it, a read-only one with
  Administration: read included; then they are asked of GraphQL, which
  shows them to any token that can read the repository, in one query per
  repository. GraphQL takes a token: without `CICD_READ_TOKEN` it is not
  asked. When neither carries a setting the fact is unknown, and its line
  says what was tried and what the host answered, naming no permission.
- An answer saying the token may not read something (HTTP 401, 403, or 404
  on a settings endpoint) makes any other fact unknown, naming the permission
  the token needs (the table below); so do other HTTP errors, network errors
  and answers missing
  the setting. Never met, never a crash.
- Branch and tag facts are answered from every rule GitHub holds for the
  pattern, whichever mechanism holds it: classic branch protection and
  repository rulesets (branch and tag rulesets, the organization's
  included). A ruleset applies when its ref conditions include the pattern
  verbatim (`refs/heads/<pattern>`, `refs/tags/<pattern>`), `~ALL`, or
  `~DEFAULT_BRANCH` for the default branch, or when the pattern is a plain
  name its globs match, and do not exclude it the same way; only rulesets
  enforced as active count. Classic protection is read for every protected
  branch the pattern names or matches. When several rules apply, the
  effective (strictest) value is reported: a change request is required if
  any rule requires one, required statuses are the union, required approvals
  the maximum, up-to-date-before-merge if any rule asks it, force push and
  deletion are allowed only if no rule forbids them, bypass is the union of
  who may bypass. When no rule applies (and the rules could be read) the
  host's defaults are reported: no change request required, no statuses,
  approvals 0, not up to date, force push and deletion allowed, nobody
  bypasses, tags may be created, moved and deleted. GitHub's retired
  tag-protection feature is not read.
- `branch.bypass`: classic protection without "include administrators" gives
  `role:admin`; its pull-request bypass allowances give `user:<login>`,
  `team:<slug>` and `app:<slug>`. A ruleset's bypass actors give
  `role:admin`, `role:maintain`, `role:write` (repository roles),
  `role:organization-admin`, `team:<id>`, `app:<id>` (an installed app) and
  `app:deploy-key`.
- `tag.protected`: a tag ruleset's `creation` rule forbids create, its
  `update` or `non_fast_forward` rule forbids move, its `deletion` rule
  forbids delete.
- `secret.present`: the repository's Actions secrets and the organization's
  secrets shared with the repository both count; names only, a value is
  never read. The name is absent when neither lists it.
- `ci.may_open_change_requests`: the repository's workflow permission "Allow
  GitHub Actions to create and approve pull requests"
  (`can_approve_pull_request_reviews`).
- `ci.schedules_enabled`: true when Actions is enabled for the repository
  and none of its workflows is disabled for inactivity
  (`disabled_inactivity`, the state GitHub puts a scheduled workflow in
  after a period without activity).
- `repository.visibility`: GitHub's `internal` visibility (inside an
  enterprise only) is reported as `private`.

#### Token permissions

What `CICD_READ_TOKEN` needs to read each fact, as fine-grained token
repository permissions (a classic token needs `repo`, and an admin of the
repository for the settings marked Administration):

| Fact | What is read | Permission the token needs |
|---|---|---|
| `repository.visibility` | the repository | Metadata: read |
| `merge.methods` | the repository's merge settings (REST, else GraphQL) | Metadata: read |
| `merge.delete_source_branch` | the repository's merge settings (REST, else GraphQL) | Metadata: read |
| `merge.auto_merge_allowed` | the repository's merge settings (REST, else GraphQL) | Metadata: read |
| `branch.change_request_required` | branch protection and rulesets | Administration: read |
| `branch.required_statuses` | branch protection and rulesets | Administration: read |
| `branch.up_to_date_before_merge` | branch protection and rulesets | Administration: read |
| `branch.required_approvals` | branch protection and rulesets | Administration: read |
| `branch.force_push` | branch protection and rulesets | Administration: read |
| `branch.deletion` | branch protection and rulesets | Administration: read |
| `branch.bypass` | branch protection and rulesets' bypass actors | Administration: read |
| `tag.protected` | tag rulesets | Metadata: read |
| `secret.present` | secret names of the repository and those its organization shares | Secrets: read |
| `ci.may_open_change_requests` | the workflow permissions | Administration: read |
| `ci.schedules_enabled` | the Actions settings and the workflows' states | Administration: read and Actions: read |

#### Another platform

Another platform takes one reader with the same functions, one per fact,
each returning the neutral form or unknown, registered for its host name in
the same way (`ADAPTERS["<host>"] = ...`), in that section. Nothing else
changes: the formats, the check and the report name no platform.

## A documentation site

`git-cicd docs build` writes a static site from data the packages already
have: each package states what it reads, writes and offers in a
`contract.json` at its root (the format is
[templates/contract.schema](templates/contract.schema): its config files with
their schemas, its jobs file, its commands' `--help` as a generated
`docs/cli.md`, the files and environment variables it uses in a repository,
its `git-host.requires.json` and its documents). A file or variable several
packages use is defined by the one that owns it; the others name it with
`owner` and state only their own access. The renderer reads these files and
never runs a package's tool.

The config's `docs` section says what to render (its fields are described in
[templates/config.schema](templates/config.schema), field `docs`):

```json
{
  "docs": {
    "title": "my tools",
    "intro": "Two programs that live in a repository under `.vendored/`.",
    "flow": [
      {"label": "Change", "text": "A pull request opens."},
      {"label": "Verdict", "text": "One status says whether it may merge."}
    ],
    "contracts": ["tool-a/contract.json", "tool-b/contract.json"],
    "out": "_site",
    "steps": [["ci/docs-pages.sh", "--all"]],
    "branch": "gh-pages"
  }
}
```

- **Front page.** The title, large; `intro` (optional), a paragraph written as
  one line of Markdown, so it can hold `` `code` ``; `flow` (optional), a
  strip of steps, each an object with a `label` and a `text`, both one line of
  plain text, the last one drawn inverted. Without them the page has neither.
  Then each package as a large row: its name, its summary, its version (the
  line in the `VERSION` file beside its `contract.json`; without that file no
  version is shown, and one that is not a single non-empty line fails the
  build, exit 2) and how many config files, jobs and commands its contract
  has, zero left out. Last, the page of shared files and variables and the
  pages the steps wrote. A hyphen that ends a word of the title (`git- tools`)
  is drawn as a heavy bar.
- **Contracts.** One page each, in this order: its config files (each
  section headed by the file it comes from, with the keys its schema
  declares: git-vendored's `fields` format or JSON Schema), its jobs, its
  commands' `--help`, its files and variables, what it requires of the host
  and its documents (`README.md` and `docs/*.md`, each a page). One more page
  joins the files and variables several contracts share. A contract that is
  not valid, or points at a file that is not there, fails the build with one
  line per problem (exit 2).
- **Steps.** Run in order before rendering, from the repository's root and
  without a shell, exactly like a job's steps, with a temporary build
  directory appended as the last argument. A step writes Markdown pages
  there, `<slug>.md`, each starting with

  ```text
  ---
  name: <page name>
  description: <a few words>
  ---
  ```

  Each becomes a page the front page lists. A failing step, or a page
  without that front matter, fails the build (exit 1). This is how another
  tool adds pages: the renderer has no code of any one tool.
- **Output.** `out` (default `_site`, at the repository's root; `--out DIR`
  names another) is emptied and rewritten each build; a non-empty directory
  that holds no site `docs build` wrote (its marker file `.git-cicd-docs`)
  is refused. The site is static HTML, one CSS file and the fonts it uses,
  with relative links only, so `index.html` opens from disk; a page fetches nothing from another
  host (a link in a document to another host, or to a file that is not a
  rendered page, is shown as its text). The same inputs give the same bytes:
  no time, no absolute path, a fixed order.
- **Branch.** `branch` (default `gh-pages`) is where `docs publish` pushes the
  site ([Publishing it](#publishing-it)); `docs build` does not read it.
- **Fonts.** The site carries its own, in `fonts/`: Bricolage Grotesque, IBM
  Plex Sans and IBM Plex Mono (Latin subset, about 170 KB of woff2), each with
  its licence beside it (SIL Open Font License 1.1, `OFL-*.txt`). They ship
  with git-cicd in [templates/fonts/](templates/fonts/), are installed under
  `.vendored/pkg/git-cicd/templates/fonts/`, and are read beside the tool;
  one that is missing there ends the build (exit 2) before the output is
  emptied. [SOURCES.md](templates/fonts/SOURCES.md) records the npm package,
  version and sha256 of each file.
- **Markdown.** Rendered with the Python package
  [markdown](https://pypi.org/project/Markdown/), the one dependency of a
  git-cicd command and imported only by `docs build` and `docs publish`;
  without it, both print `git-cicd docs build: needs the Python package markdown
  (pip install markdown)` and exit 2. Every other command needs only the
  standard library.

### The pages

Every page has the same frame and no theme: ink on paper (black, white and
greys; light, or dark when the reader's system asks for it), the fonts above,
one heavy rule over hairlines. No page has a script. At phone width rows and
columns stack, and only a code block or a table scrolls sideways.

- **The frame.** The top bar has the site's title, which leads to the front
  page, and a link to each package, the current one marked. The footer says
  what built the page and whose it is, a package's with its version.
- **A package's page** starts with its name, its summary and its facts (its
  version, its contract's path and the front page's counts), and has a column *on this page*: each section with its count (keys, jobs,
  commands, files, variables, requirements, documents). A section has a title
  (a config file's name, or Jobs, Commands, Files, Environment, Host
  requirements, Documents) and, at the right, the path it comes from.
- **A row** (a config key, a variable, a host requirement) is its name with
  its pills at the left and what it means at the right: the first sentence of
  its description, the rest closed under *More*. A key's pills are its type,
  `required` (inverted) and `default X`, shown when its schema has a
  `default` value; one that stands only in a description stays there.
- **A job** is a card: its key and name, its triggers, branches and secrets
  as pills with an icon each, and its steps as a numbered list.
- **Commands** are a table: each subcommand (`docs`, `docs build`) with its
  description. Both come from the package's generated `docs/cli.md`, the
  description from the `positional arguments:` of the parent command's own
  `--help`, so nobody types it twice; one the help does not describe is a row
  with its name only. The full `--help` of the command and of each subcommand
  is closed under the table, verbatim. A command without subcommands shows
  its `--help` openly. The section's count is every row plus each command
  without subcommands.
- **Files** are a directory tree, access (`r`, `w`, `rw`) and `optional` at
  the right of each, its format as a comment under it.
- **A Markdown page** (a package's document, a page a step wrote) and the
  page of shared files and variables have the same frame, type and rules.

### Publishing it

`git-cicd docs publish` builds the site and pushes it to a branch of the
repository's `origin`: the `docs` section's `branch`, `gh-pages` without one.

- The branch then holds exactly what `docs build` writes and an empty
  `.nojekyll` (so the host serves the files as they are): one commit on top of
  the branch's history, or a first commit when the branch does not exist. A
  file an earlier publish left and the site no longer has is gone.
- When the branch already holds this site, nothing is committed or pushed and
  one line says so.
- It builds in a temporary directory: `out`, the checkout, its index and its
  branch stay as they were.
- It pushes with `CICD_WRITE_TOKEN`, handed to git in its environment and
  offered to an `https://` origin only: never on a command line, in a URL, in
  a git config or in the output. Without it, it exits 1.
- The push is never forced. When the branch moved in between, it fails with
  one line; run it again.
- It refuses (exit 2) to publish to the repository's default branch, to the
  branch it runs on (the one checked out, or `CICD_TARGET_BRANCH` in a job),
  and when the default branch cannot be read.

**In CI**, take the shipped job `publish-docs`
([The jobs git-cicd ships](#the-jobs-git-cicd-ships)), which runs this command
when a change lands on `main`, and by hand:

```json
"include": [{
  "path": ".vendored/pkg/git-cicd/jobs.json",
  "jobs": {"publish-docs": {
    "secrets": ["CICD_WRITE_TOKEN"],
    "paths": [
      ".vendored/configs/git-cicd.json",
      "tool-a/contract.json", "tool-a/VERSION", "tool-a/README.md",
      "tool-a/docs/**", "tool-a/templates/**", "tool-a/git-host.requires.json",
      "ci/docs-pages.sh"
    ]
  }}
}]
```

1. **`secrets`**: the job pushes with `CICD_WRITE_TOKEN`, so the line allows it,
   and the token may write the repository's contents.
2. **`paths`**: what the site is built from, which a shipped job cannot know.
   Name the config, each contract in `docs.contracts` and the files it points
   at (its config schemas, jobs file, `docs/cli.md`, `git-host.requires.json`
   and documents) with the `VERSION` beside it, and the scripts of `docs.steps`
   with what they read. Without `paths` any change outside `needs_nothing`
   needs the job, which does no harm: an unchanged site pushes nothing.
3. Run `generate` and commit the workflows it writes. A repository whose
   default branch is not `main` gives its name in the line's `branches`.
4. **Once, on the host**: after the first publish made the branch, set the
   host to serve the site from the `gh-pages` branch (on GitHub: *Settings*,
   *Pages*, *Deploy from a branch*, `gh-pages`, `/ (root)`).

**A site published from a private repository is public** on the host's free
plans: anyone can read its pages, so publish only what may be read by anyone.

**Pages of your own** come from `docs.steps`: a script that writes
`<slug>.md` files with front matter into the directory it is given (*Steps*,
above). The step runs in the job with the job's environment, its token
included.

The job's setup, `setup-docs.sh`, installs a pinned version of the Python
package markdown into the runner's user site when `python3` does not have it.
Run by hand without the package, the command prints the one line above and
exits 2.

### Looking at it locally

From the repository's root, with a `docs` section in the config:

```sh
python3 -m pip install markdown      # once; ci/setup.sh installs it for the test jobs
git-cicd/git-cicd docs build         # or .vendored/pkg/git-cicd/git-cicd docs build
open _site/index.html                # xdg-open on Linux; any browser, from disk
```

`--out DIR` writes elsewhere (`--out "$(mktemp -d)"` leaves the checkout
alone), and `--config PATH` reads another config, for example one that adds
a `docs` section to a copy of this repository's.

## Installing

**git-cicd is the package `git-cicd` of `mangimangi/git-cicd`: its vendor
address is `mangimangi/git-cicd:git-cicd`.** It is installed and updated by
[git-vendored](../git-vendored/README.md) (0.4.0 or later,
which installs a package from `git-cicd/install.sh` at the package's tags
`git-cicd/vX.Y.Z`), through git-vendored's `update-vendored` job. Nothing else
is the way to install or upgrade it.

1. A repository takes the `update-vendored` job from git-vendored's
   `.vendored/pkg/git-vendored/jobs.json` with an `include` line in its
   config (this repository's is described under
   [Developing git-cicd](#developing-git-cicd)). Start it (the workflow
   **Update Vendored / <repo>:update-vendored**, *Run workflow* on `main`, or
   `git-cicd start update-vendored`) with `mangimangi/git-cicd:git-cicd` as
   the vendor (the version defaults to the latest).
2. The job opens the install pull request from the branch
   `chore/install-git-cicd`. That pull request carries the tool, the
   templates, the schema and the config when it is missing. The install also
   regenerates the workflows
   (`.github/workflows/git-cicd-open.yml` when a job has `open` in `on`,
   `git-cicd-merge.yml` when a job has `merge` in `on`, `git-cicd-cron.yml` when a job has `cron` in `on`,
   and `git-cicd-manual-<job>.yml` for each job that allows manual runs; on
   the first upgrade from the single file, also the deletion of
   `.github/workflows/git-cicd.yml`, and on the upgrade from 0.4.2 the deletion
   of the single `git-cicd-manual.yml`), but the pull request may arrive without
   them: one pushed with a token that may not write workflow files leaves
   them out. Review and merge it like any other.
3. Then, if the workflows are missing or stale (`git-cicd verify` fails),
   run `generate` and commit what it writes, from any branch (see below).
4. Upgrades are the same job, started with the vendor `git-cicd` (or `all`);
   each one opens a new install pull request.

**An install from before the package is refused.** git-cicd is installed only
as the package `mangimangi/git-cicd:git-cicd`. git-vendored (from 0.8.0 on)
stops in one line, with nothing changed, on a git-cicd registered to the root
of `mangimangi/git-cicd` (a registry with no `package`, from before 0.6.0);
its README, "An install that is refused", has the remedy. The installer takes
a version (`X.Y.Z`, `vX.Y.Z`), the package's tag (`git-cicd/vX.Y.Z`) or a full
commit id (an override of git-vendored). The version an install reports is
`git-cicd/VERSION` at the commit it installs.

**The one exception is git-vendored itself.** A repository with no `.vendored/`
yet gets git-vendored once from git-vendored's documented bootstrap (the
`curl ... install.sh | bash` in git-vendored's README). Everything after it,
git-cicd included, goes through the `update-vendored` job.

**Do not run `.vendored/install` by hand in a checkout to install or upgrade.**
The job runs `.vendored/install` with `--pr` for you;
run by hand and pushed from an ordinary branch, the same command produces a
pull request that `.vendored/check` (the Check Vendored job) rejects with
"Protected vendor files were modified": the check lets vendor-managed files
through only from the vendor's own install branch (`chore/install-git-cicd`).
An agent session never writes, copies or edits a vendor-protected file at all;
when a task needs a vendored tool installed or upgraded, that is a step for the
repository's owner (starting the job), and the session stops and says so.

What lands where:

| Path | What | On upgrade |
|---|---|---|
| `.vendored/pkg/git-cicd/git-cicd` | the tool | replaced |
| `.vendored/pkg/git-cicd/git-host.requires.json` | what git-cicd requires of its host (below) | replaced |
| `.vendored/pkg/git-cicd/jobs.json` | the jobs git-cicd ships for a repository to include: `check-host` and `publish-docs` ([The jobs git-cicd ships](#the-jobs-git-cicd-ships)) | replaced; runs only where an include line takes it |
| `.vendored/pkg/git-cicd/setup-docs.sh` | the setup of the shipped job `publish-docs`: the Python package markdown | replaced; runs only with that job |
| `.vendored/pkg/git-cicd/templates/workflows/<trigger>.yml` | the templates `generate` fills, one per generated trigger | replaced |
| `.vendored/pkg/git-cicd/templates/fonts/` | the fonts `docs build` writes into a site, their licences (`OFL-*.txt`) and `SOURCES.md` | replaced |
| `.vendored/manifests/git-cicd.schema` | the config schema, for `.vendored/audit` | replaced |
| `.vendored/configs/git-cicd.json` | your config: the jobs | **created once**, only when missing; never overwritten |
| `.github/workflows/git-cicd-<trigger>.yml` | the generated workflows: **the repository's**, not in the install manifest | **regenerated on disk on every install**; you commit them (the install pull request may not carry them) |

The default config declares no jobs (`"jobs": {}`, `"needs_nothing": []`), so
a fresh install validates and needs nothing until you declare jobs.

**Who owns what.** The install manifest (`.vendored/manifests/git-cicd.files`)
lists only what git-cicd owns: the tool, its templates, its shipped jobs and
the schema; those
are protected. The generated workflows are the repository's, allowed and never
protected: `install.sh`
writes them to disk but never lists them in the manifest, and the installed
config lists them as editable (`_vendor.allowed`, the pattern
`.github/workflows/git-cicd-*.yml`, which covers the files of triggers still
to come) along with the config itself. So the fix for a missing or stale
workflow is always the same: run `generate` and commit the result from any
branch, which the vendor check accepts. (A repository registered before this
pattern keeps the editable list it was registered with; add
`.github/workflows/git-cicd-*.yml` to `_vendor.allowed` in
`.vendored/configs/git-cicd.json`.)

**What the host must provide.** Two settings of the place the repository is
hosted, which git cannot hold: `main` requires the `Verdict / git-cicd:verdict`
status before a change lands (without it a failed verdict holds nothing back),
and scheduled CI runs are enabled (without them a job with `cron` in `on`,
such as the weekly vendor update, silently never runs). The same two are
stated in `git-host.requires.json`, which ships in the package's directory
(`git-cicd/git-host.requires.json`) and is installed next to the tool;
`git-cicd workspace check`, run in an owner's workspace (the shipped job
`check-host`), reads it from each repository the workspace names and compares
the host with it (see [A workspace](#a-workspace)). git-cicd never reads the
file in the repository it is installed in.

**Whoever changes the config runs**

```bash
.vendored/pkg/git-cicd/git-cicd generate
```

**and commits the generated workflows (`.github/workflows/git-cicd-*.yml`) in
the same pull request.**

## Running the checks locally

The same jobs CI runs on a pull request run on your machine, or in a session
container, with one command and no GitHub (no network, no GitHub environment
variables):

```bash
.vendored/pkg/git-cicd/git-cicd check            # in a repository that installed git-cicd
git-cicd/git-cicd check                          # in git-cicd itself
```

`check` decides which jobs the change needs (the `open` trigger), runs the
needed jobs **one after another** (never in parallel locally), then prints the
same report and verdict as the `Verdict / git-cicd:verdict` status.

```
git-cicd check [--target BRANCH] [--source BRANCH] [--base REV] [--head REV]
               [--job NAME ...] [--any-target] [--force] [--setup]
```

Defaults, chosen so that a branch is checked against its target without
arguments:

| Option | Default |
|---|---|
| `--source` | the current branch (`git rev-parse --abbrev-ref HEAD`) |
| `--head` | `HEAD` |
| `--target` | `CICD_TARGET_BRANCH` when it is set and not empty, else the upstream's branch name if one is set (and it is not the branch's own remote copy), else the remote default branch (`origin/HEAD`), else `main` |
| `--base` | `origin/<target>` if it exists, else `<target>` |

Revisions are resolved to commits with `git rev-parse` before deciding. The
changed files are `git diff BASE...HEAD`: what the branch changed since it
left the target.

**A change going into an integration branch** (a unit branch whose pull
request targets `plan/x`, not `main`) passes `--target plan/x`, or sets
`CICD_TARGET_BRANCH=plan/x`: a unit branch that tracks only its own remote
copy has no upstream to guess from, so without either the target is the
remote default branch, and jobs whose `branches` name only `main` (a version
check) run although the change is not going there. `--target` wins over the
variable; an empty variable is ignored. `CICD_TARGET_BRANCH` is the neutral
fact the generated workflows hand every job, so a `check` started from
inside a job checks against that job's target; no platform variable is read
for this. `check` prints the target it used and where it came from first,
so a wrong guess is visible:

```
git-cicd check: target plan/x (from CICD_TARGET_BRANCH; pass --target or set CICD_TARGET_BRANCH to name another)
```

**A pull request below the default branch** (into `plan/x`, in a repository
whose jobs say `"branches": ["main"]` so that such pull requests spend no
runner minutes) gets no verdict from the host. One command checks it locally,
in every repository, whatever its jobs are:

```bash
.vendored/pkg/git-cicd/git-cicd check --target plan/x --any-target --setup
```

`--any-target` does not apply the jobs' `branches` and decides everything else
as the host does for a pull request into `main`: the trigger, `paths`,
`needs_nothing` and what forces a job. So it names no jobs: the config says
which ones the change needs.

What it does not cover: **a needed job that declares a secret which is not
set** (or is empty) where the command runs. That job is not run; its row says
`not run locally (declared secret <NAME> is not set)`, a line of the report
lists every such job with the names of its missing secrets, and the verdict
does not fail for it, unless the job was named with `--job` (below). A
`PASSED` with such a line says nothing about those jobs: the host runs them on
the pull request into `main`. Set the secret in the environment to run one
locally. A version check that declares a secret
(git-semver's `check-version`) is left out this way too.

**A job named with `--job` that is not run for a missing secret fails the
verdict**, blocking or not: it was asked for and nothing was checked. The exit
status is 1 and the last line names the job and the secret:

```
FAILED - 2 of 7 jobs needed, 1 passed, 1 not run locally; named with --job and not run, a declared secret is not set: contract (CICD_READ_TOKEN)
```

A job that was not named (every job is considered, as with `--any-target`
alone) is reported and does not fail the verdict.

**A job that needs a secret on the host only says so** with
`secrets_optional_locally`, the names of the declared secrets it can do without
in a local check:

```json
"contract": {
  "on": ["open"], "branches": ["main"], "steps": ["ci/contract.sh"],
  "secrets": ["CICD_READ_TOKEN"],
  "secrets_optional_locally": ["CICD_READ_TOKEN"]
}
```

Its script clones with the token on the host and with the machine's own git
access when the variable is absent. When every secret such a job lacks is on
that list, `check` runs it without those variables; its row says
`run without CICD_READ_TOKEN, optional locally`, and a line of the report lists
every such job. When it also lacks a declared secret that is not on the list,
it is not run locally, and the report names that secret. The field works the
same in a config's own job and in an included file: the job's owner writes it
there, the include line does not repeat it (a limit has no such field), and the
limit's `secrets` still bounds the job's. A name the job does not declare in
`secrets` is a config error. On the host nothing changes: the generated
workflows are the same with and without it, and `run-job` does not read it.

- `--setup` runs each job's `setup` script first. It is off by default because
  locally setup installs things for real; without it the report notes
  `setup skipped (pass --setup to run it)` for every job that declares one.
  Pass it the first time.
- `--job NAME` considers only that job; give it more than once
  (`--job test --job check-vendored`) and exactly those jobs are considered,
  every other one is reported as not selected. Without `--any-target` or
  `--force` each stays bound by its `branches` and by the decision: a job the
  change does not need is reported as not needed. An unknown job name exits 2.
- `--any-target` leaves the jobs' `branches` unapplied and nothing else. The
  decision and the report say so on a line of its own (`--any-target: branches
  were not applied, so this verdict is not the host's for target plan/x`).
  With `--job` it decides exactly the named jobs this way. With `--force`,
  `--force` decides: it sets `paths` aside too.
- `--force` runs the jobs (with `--job`, exactly those) of the `open` trigger
  whatever their `branches` and their `paths` say. The report says so on a
  line of its own (`--force: branches and paths were not applied, so this
  verdict is not the one the host would compute`), and each forced job's
  reason is `forced with --force (branches and paths not applied)`. Without
  the flag nothing changes. A job that is not an `open` job is never run.
- A needed job with a declared secret that is not set, and not in its
  `secrets_optional_locally`, is not run, whatever the flags (see above):
  neither `--any-target`, `--job` nor `--force` runs it. Named with `--job`, it
  fails the verdict.
- A local check that runs no job says so on its last line, with the reason,
  and names the flag that runs jobs left out by their `branches` or `paths`;
  the exit status stays 0. For example
  `PASSED - nothing was run: no job is for target plan/x (run with
  --any-target to leave only branches unapplied, or with --force to run them
  anyway)`, or `PASSED - nothing was run: no changed file matches a
  job's paths (run with --force to run them anyway)`. The host's verdict
  keeps its wording (`0 of N jobs needed: ...`).
- Scripts get the same environment as in CI: every `CICD_` variable, and
  `GITHUB_TOKEN` passed through unchanged when it is set. A documented secret
  (`CICD_WRITE_TOKEN`, `CICD_READ_TOKEN`) in the caller's
  environment reaches a script only when its job declares it and it is
  non-empty; every other one is removed, as on every trigger in CI.

Exit codes:

| Code | Meaning |
|---|---|
| 0 | verdict PASSED |
| 1 | verdict FAILED (a blocking job failed or could not run, a local `check` did not run a job named with `--job` because a declared secret is not set, or the generated workflows do not match the config) |
| 2 | config or usage error, or a refused manual `run-job` |

## Commands

| Command | What |
|---|---|
| `validate [--config PATH]` | load and validate the config: `config ok: N jobs` or every error |
| `decide --trigger open\|merge\|manual --target B --source B --base SHA --head SHA [--job NAME] [--json] [--changed-files-out PATH]`, or `decide --trigger cron --cron EXPR [--json]` | one decision per declared job, with the reason; `--job` names the job of a manual run (required with `--trigger manual`, refused with any other); `--cron` is the schedule that fired (required with `--trigger cron`, refused with any other); in Actions also writes `own` (the needed jobs that declare a secret or a permission, each of which runs in a runner job of its own or of its group; with `runner_jobs` `per-job`, every needed job) and `own_any` to `GITHUB_OUTPUT`, and on cron `own_branches` (job → branches), `group_branches` (runner job id of a group of several → the branches any of its needed jobs runs on), `heads` (branch → commit) and `max_parallel` |
| `run-jobs --decisions FILE --results DIR [--setup]` | run every needed job that holds nothing (no secret, no permission beyond the trigger's default; none with `runner_jobs` `per-job`, where each has a runner job of its own), one after another, each with its own result in `DIR/git-cicd-result-<key>/result.json`; a failing job does not stop the next; exits 0 whatever the results (the report gives the verdict) |
| `run-job JOB --trigger open\|merge\|cron\|manual --target … --head SHA [--setup] [--result PATH]` | setup when asked, then the steps; result JSON with the times |
| `generate` / `verify` | write / check the generated workflows (`.github/workflows/git-cicd-open.yml` when a job has `open` in `on`, `.github/workflows/git-cicd-merge.yml` when a job has `merge` in `on`, `.github/workflows/git-cicd-cron.yml` when a job has `cron` in `on`, and `.github/workflows/git-cicd-manual-<job>.yml` for each job that allows manual runs); `generate` removes, and `verify` fails on, every git-cicd workflow the config does not generate: a `git-cicd-manual-*.yml` no job accounts for, the old single `git-cicd-manual.yml` and the old `.github/workflows/git-cicd.yml` |
| `report --decisions FILE --results DIR [--trigger open\|merge\|cron\|manual] [--verdict-out PATH]` | the report and verdict from `decide --json` and `run-job --result` files; `--verdict-out` writes the status state (`success`/`failure`) and description, one per line (on cron one line per branch head: `<sha> TAB <state> TAB <description>`) |
| `check [--target B] [--job NAME …] [--any-target] [--force] [--setup] […]` | the local command above; `--job` (repeatable) considers exactly the named jobs, `--any-target` does not apply their `branches`, `--force` runs them whatever their `branches` and `paths` say |
| `start JOB [--repo URL] [--branch NAME] [--input NAME=VALUE …]` | start one manual run of JOB in this repository (its `origin`) or the one at URL, on NAME (default: its default branch), with `CICD_WRITE_TOKEN`; decides nothing about the target ([Starting a job from a script or another repository](#starting-a-job-from-a-script-or-another-repository)) |
| `workspace check [--file PATH] [--json]` | for each repository the workspace file (`git-cicd.workspace.json` at the checkout's root) names, gather its tools' requirement files through git, join them with the policy, read each fact from the host with `CICD_READ_TOKEN` and report met, differs, unknown or conflict; exit 0, 1, 2 or 3 ([A workspace](#a-workspace)) |
| `workspace list [--file PATH] [--json]` | the repositories the workspace file names, one `name url` per line, or as JSON |
| `docs build [--out DIR] [--config PATH]` | run the `docs` section's steps and write its site: a page per contract, the shared files and variables, the documents and the steps' pages ([A documentation site](#a-documentation-site)); exit 0, 1 (a step failed) or 2 (an invalid config or contract, or no markdown) |
| `docs publish [--config PATH]` | build the site as `docs build` does and push it to the `docs` section's `branch` of `origin` (default `gh-pages`) as one commit on its history, with `CICD_WRITE_TOKEN`; nothing is pushed when the branch already holds it ([Publishing it](#publishing-it)); exit 0, 1 (a step, the token, the remote or the push failed) or 2 (a refused branch, an invalid config or contract, or no markdown) |

Every command's `--help` ends in `FILES` (what it reads and writes) and
`EXIT STATUS`; [docs/cli.md](docs/cli.md) holds each `--help`, generated by
`tests/test_cli_md.py`.

## Not built yet

- Secrets outside the documented set (`CICD_WRITE_TOKEN`, `CICD_READ_TOKEN`),
  and a GitHub App as the identity behind a token.
- An image or runtime per job.

## Developing git-cicd

git-cicd checks, releases and updates itself with itself. It is the package
`git-cicd/` of the repository `mangimangi/git-cicd` (the script
`git-cicd/git-cicd`, its installer `git-cicd/install.sh`, templates under
`git-cicd/templates/`, tests under `git-cicd/tests/` and
`git-cicd/tests/bats/`); the job scripts are in `ci/` at the repository's
root. Its workflows run the installed release,
`.vendored/pkg/git-cicd/git-cicd`; the code in the pull request is proved by
its tests and the install and upgrade checks. Its own
config declares the jobs below (with git-vendored's own `check-install` and
`check-vendor-contract`, described in git-vendored's README) and takes
`update-vendored` and `remove-vendored` from git-vendored's `jobs.json`,
`publish-docs` from git-cicd's own, and
`check-version` and `release` from git-semver's
(`.vendored/pkg/git-semver/jobs.json`, with the limits
`{"check-version": {"secrets": ["CICD_WRITE_TOKEN"]}, "release": {}}`: what
each declares), with include lines:

| Job | Row | Trigger | Script | What |
|---|---|---|---|---|
| `test-git-cicd` | `Open / Test git-cicd / git-cicd:test-git-cicd` | `open`, every branch, `paths` what the suite reads; not by hand (`"manual": false`) | `ci/setup-git-cicd.sh`, `ci/test.sh git-cicd` | setup installs pytest, pytest-cov, coverage (7.10 or later), pytest-xdist, jsonschema, pyyaml and markdown for the Python floor (`>=3.11` in `git-cicd/pyproject.toml`), and bats-core when `bats` is not on PATH; the step runs, from the package's directory, its pytest suite, prints the line coverage of its script with the missing lines and fails below 99%, then runs its bats tests (`git-cicd/tests/bats/`: `install.sh` and the `ci/` scripts) |
| `test-git-vendored`, `test-git-semver` | `Open / Test git-vendored / git-cicd:test-git-vendored`, `Open / Test git-semver / git-cicd:test-git-semver` | the same | `ci/setup-<package>.sh`, `ci/test.sh <package>` | the package's own `ci/setup.sh` and `ci/test.sh`, run from its directory, at its own 99% gate |
| `test-ci` | `Open / Test CI Scripts / git-cicd:test-ci` | the same | `ci/setup-ci.sh`, `ci/test.sh ci` | the tests of `ci/check-upgrade` (`ci/tests/`), failing below 99% line coverage of it, then the build of the documentation site of the three packages into a temporary directory; setup installs a virtualenv of its own, without jsonschema, pyyaml and bats |
| `check-vendored` | `Open / Check Vendored / git-cicd:check-vendored` | `open`, every branch, `paths` `.vendored/**` and the generated `.github/workflows/git-cicd-*.yml`; not by hand (`"manual": false`) | `ci/check-vendored.sh` | `python3 .vendored/check --base "$CICD_BASE"`; it sets `GITHUB_HEAD_REF` from `CICD_SOURCE_BRANCH` when unset, so a local `check` lets `chore/install-*` branches through like Actions does |
| `check-version` | `Open / Check Version / git-semver:check-version` | git-semver's, included from `.vendored/pkg/git-semver/jobs.json` with the limit `{"secrets": ["CICD_WRITE_TOKEN"]}`; `open`, pull requests into `main`; not by hand (`"manual": false`) | `.vendored/pkg/git-semver/git-semver check-bump` | fails a pull request that changes a file of a component in `.vendored/configs/git-semver.json` without raising that component's version above the base's: the component `git-cicd` (the package's files, `git-cicd/VERSION`) or the root (the root `install.sh`, `VERSION`) |
| `release` | `Merge / Release / git-semver:release` | git-semver's, included from `.vendored/pkg/git-semver/jobs.json` with an empty limit; `merge` on `main`; by hand (no inputs) | `.vendored/pkg/git-semver/release` | git-semver's `release` with no subcommand; with `"bump_on": "pull_request"` it tags the landed commit with each component's version that has no tag yet (`git-cicd/vX.Y.Z` from `git-cicd/VERSION`, `vX.Y.Z` from the root `VERSION`), pushes the tag and creates its GitHub release. It never bumps, commits or pushes to `main` |
| `check-upgrade` | `Open / Check Upgrade / git-cicd:check-upgrade` | `open`, every branch, `paths` the three packages and `ci/`; by hand too (no inputs); no secret | `ci/setup-check-upgrade.sh`, `ci/check-upgrade`, `ci/check-installed-tools.sh` | the upgrade check, then this repository's tests that use the installed tools, with the commit under test installed (below); setup is `test-git-cicd`'s |
| `update-vendored` | `Update Vendored / git-vendored:update-vendored` | git-vendored's, included from `.vendored/pkg/git-vendored/jobs.json` with the limit `{"secrets": ["CICD_WRITE_TOKEN"]}`; started, never scheduled (`"on": []`): by the workspace's `update-vendored-workspace` (git-vendored's), `git-cicd start update-vendored` or by hand, on `main`, with the inputs `vendor` (default all), `version` (default latest), `private` (false or true; default false) | `.vendored/pkg/git-vendored/update-vendored.sh` (shipped by git-vendored) | runs `.vendored/install` for the vendor and opens the install pull request with `CICD_WRITE_TOKEN` (git-vendored's README, "The jobs git-vendored ships"); only CI runs it |
| `publish-docs` | `Merge / Publish Docs / git-cicd:publish-docs` | git-cicd's own shipped job, included from `.vendored/pkg/git-cicd/jobs.json` with the limit `secrets` `["CICD_WRITE_TOKEN"]` and `paths` what the site is built from (the config, the installed fonts, and each package's contract, version, README, changelog, `docs/`, schemas, jobs file and host requirements); `merge` on `main`; by hand (no inputs) | `.vendored/pkg/git-cicd/setup-docs.sh`, `.vendored/pkg/git-cicd/git-cicd docs publish` | builds the documentation site of the three packages with the installed release and pushes it to the branch `docs`; an unchanged site pushes nothing ([Publishing it](#publishing-it)) |
| `remove-vendored` | `Remove Vendored / git-vendored:remove-vendored` | git-vendored's, included like `update-vendored` with the same limit; started, never scheduled (`"on": []`): by hand or `git-cicd start remove-vendored`, on `main`, with the one required input `vendor` | `.vendored/pkg/git-vendored/remove-vendored.sh` (shipped by git-vendored) | runs `.vendored/remove <vendor> --pr`, which pushes `chore/remove-<vendor>` and opens the removal pull request with `CICD_WRITE_TOKEN`; it never requests auto-merge; only CI runs it |

This repository has no update or removal script of its own: git-vendored
ships both jobs and tests their scripts, and this config takes them through
its `include` (git-cicd the tool knows nothing of git-vendored); git-semver
ships `check-version` and `release` the same way, and this config writes
neither by hand.
`update-vendored`, `remove-vendored`, `check-version`, `check-install` and
`publish-docs` declare the secret
`CICD_WRITE_TOKEN` (`check-version` so that `git-semver check-bump` can push
a missing bump); the `test-` jobs, `check-vendored`, `check-upgrade` and `release` declare
no secrets and
no permissions, so `release` runs with `merge`'s default token and no secret.

**A runner job per job.** The config sets `"runner_jobs": "per-job"`
([A runner job for each job](#a-runner-job-for-each-job)) and no
`max_parallel`: the needed jobs of a pull request all start on the decision,
each on a machine and a checkout of its own, so a pull request takes as long
as its longest job, with deciding and the report around it.

**An install pull request needs only cheap jobs.** Its files (`.vendored/**`
and the regenerated `.github/workflows/git-cicd-*.yml`) are in the `paths` of
`check-vendored` and in no `test-` job's, so it runs `check-vendored` and
`check-version`. The `test-` jobs name `.vendored/configs/**`, and
`test-git-cicd` also `.vendored/manifests/*.registry`: what is edited here by
hand. A test that reads an installed tool and would break with its new
release is found before that release, by `check-upgrade` (below).

**How this repository is updated.** Nothing here runs on a schedule: the
workspace's `update-vendored-workspace` job (git-vendored's, which looks
daily for newer releases) starts `update-vendored` in the repositories that
need it, and the owner can start it by hand. **Updates of the owner's tools
merge on green:** the registries of git-vendored, git-semver and git-cicd
(`.vendored/manifests/<vendor>.registry`)
say `"automerge": true`, a field the repository owns and every install keeps,
so an install pull request that changes only those vendors requests
auto-merge and merges once its verdict is green; an update that also changes
another vendor waits for the owner. **A vendor is removed** by starting
`remove-vendored` (the workflow **Remove Vendored /
git-vendored:remove-vendored**, its `vendor` field the vendor's name, for example
`pearls`); the owner merges the removal pull request.

**Every pull request that changes a package or `ci/` runs the upgrade
check.** `check-upgrade` (row `Open / Check Upgrade / git-cicd:check-upgrade`,
`open` on every branch, `paths` `git-cicd/**`, `git-vendored/**`,
`git-semver/**` and `ci/**`) is this repository's own job: it tests the three
packages together, so its script is `ci/check-upgrade` (baselines in
`ci/check-upgrade.baselines.json`, tests under `ci/tests/`), not a package's.
It declares no secret and no permission. In a scratch repository it installs
each baseline of the three packages (`released` and `previous`), upgrades
them to the newest releases with `.vendored/install all` as the update job
does, then to the commit under test, and after each step proves the
versions, the vendor check, `git-cicd generate` and `verify`, `decide`,
git-semver, and that a second update changes nothing; it changes nothing
outside its scratch directory and pushes nothing. Run it by hand from the
repository's root with `python3 ci/check-upgrade`.

**The same job proves this repository's own update.** Its second step,
`ci/check-installed-tools.sh`, installs the three packages from the commit
under test into a scratch copy of this repository and runs there the tests
that use the tools installed under `.vendored/`, so a release that would
break them fails before its tag, not after its install here (which needs no
suite). They are the pytest tests marked `installed_tools`, of every suite. A
test that reads anything under `.vendored/` but `.vendored/configs/` without
the marker fails in its own suite (the guard
`ci/pytest-plugins/installed_tools.py`, which every suite's `conftest.py`
loads), so none is left out; a bats test may not read it. The step only reads
the checkout and fetches nothing; `bash ci/check-installed-tools.sh` runs it
by hand on the committed `HEAD`, pushed or not.

**How a release happens.** git-cicd's version is raised in the pull request,
not after the merge (`"bump_on": "pull_request"` in
`.vendored/configs/git-semver.json`). The package is git-semver's component
`git-cicd` there, with its own version (`git-cicd/VERSION`), changelog
(`git-cicd/CHANGELOG.md`) and tags (`git-cicd/vX.Y.Z`). A change to one of
its `files` (the tool, `git-cicd/install.sh`, `git-host.requires.json` and
the templates) raises the package's version in the same pull request: run
`.vendored/pkg/git-semver/git-semver bump patch --subdir git-cicd --no-push`
(or `minor`, `major`; `--description "..."` sets the changelog entry) on the
branch, which updates `git-cicd/VERSION` and `git-cicd/CHANGELOG.md` and
commits them, and push that commit. `check-version` fails the pull request until the version is
higher than `main`'s. Merging into `main` runs `release`, which tags the
merged commit with that version (`git-cicd/vX.Y.Z`) and publishes its GitHub
release; nothing is pushed to `main` and no `latest` tag is moved. A merge
that leaves `VERSION` at a version already tagged releases nothing. Two pull
requests that raise to the same version: the second merge is refused by
`release` (nothing tagged); raise the version again in a new pull request.

Run `release` by hand from the Actions tab (the workflow
**Release / git-semver:release**, *Run workflow* on `main`) to tag a merged
version whose release did not run; it takes no fields. Start an update the
same way from the workflow **Update Vendored / git-vendored:update-vendored**
and its own fields: `vendor` (for example `mangimangi/git-cicd:git-semver`),
`version` and `private` (a dropdown of false, true). From the command line:
`gh workflow run git-cicd-manual-update-vendored.yml --ref main -f vendor=mangimangi/git-cicd:git-semver`,
and a removal from **Remove Vendored / git-vendored:remove-vendored**
(`gh workflow run git-cicd-manual-remove-vendored.yml --ref main -f vendor=pearls`).
The `test-` jobs, `check-version` and `check-vendored` run on pull requests and have no
manual workflow (`"manual": false`). `check-upgrade` has one too (the
workflow **Check Upgrade / git-cicd:check-upgrade**, no fields), since its
job does not say `"manual": false`. A change to a job's inputs
(or its `manual`) changes that job's manual workflow: run
`.vendored/pkg/git-cicd/git-cicd generate` and commit what it writes and removes with the change.

The vendor-installed workflows these jobs replace (git-semver's version bump
workflow, git-vendored's vendor check and install workflows) are removed from
this repository;
git-semver and git-vendored still install them into other repositories.

**One test job per suite.** `ci/test.sh` runs every suite, `ci/test.sh
<suite>` one: `git-cicd`, `git-vendored`, `git-semver` (a package's pytest and
bats) or `ci` (the tests of `ci/check-upgrade`, then the documentation site's
build). Each is the step of a job of its own, `test-<suite>`, whose `paths`
name every file the suite reads, also outside its own directory (another
package's files, `ci/`, `.vendored/configs/`; not what an install writes, above), so a
change runs the suites that read it and no other. A test that starts to read a file
outside those `paths` adds it there.

`ci/setup.sh` installs the test-only dependencies (pytest, pytest-cov,
coverage, pytest-xdist, jsonschema, pyyaml and markdown; of git-cicd's commands only
`docs build` needs one of them, markdown)
into a virtualenv, and each package's own `ci/setup.sh` installs pytest-xdist
into its own. `ci/setup.sh <suite>` installs only what that suite uses; a job's
`setup` takes no arguments, so each job names `ci/setup-<suite>.sh`, which
calls it. The step runs pytest in parallel (pytest-xdist, `-n auto`:
one worker per core) when pytest-xdist is installed, and serially, with one
line saying so, when it is not; a missing pytest-xdist never fails the step.

The suite `git-cicd` measures line coverage of `git-cicd` in the pytest process
(each pytest-xdist worker) and in every `python3 git-cicd …` a test starts as a subprocess, including
the copies tests install into temporary repositories; `git-cicd/pyproject.toml`
(`[tool.coverage]`) maps them onto one `git-cicd` row. Each run writes its
data into a fresh temporary directory, so two runs give the same figure.
The step fails below 99% line coverage of `git-cicd` (`fail_under` in
`git-cicd/pyproject.toml`, so a local `coverage report` reads the same rule): a change
that lowers coverage below 99% fails the verdict and adds its tests in the
same pull request. A line is excluded (`# pragma: no cover`) only when no test
can reach it, with a comment on that line saying why. Without pytest-cov the
step fails in CI; locally (no `--setup`) it runs the suite and says coverage
was not checked.

The bats tests (`git-cicd/tests/bats/*.bats`, with
`git-cicd/tests/bats/helper.bash`) run each `ci/` script, the package's
`install.sh` and the root `install.sh` in a temporary git repository with fake
vendored tools that log their arguments and environment, and use no network.
`ci/setup.sh` installs bats-core 1.11.1 (its npm tarball, checked against a
pinned sha256) into `${XDG_CACHE_HOME:-~/.cache}/git-cicd/bats` when `bats`
is not on PATH. bats runs its tests in parallel (`bats --jobs <cores>`) when GNU parallel is
on PATH and there is more than one core (setup does not install it: it is a
system package), and one after another, with one line saying so, otherwise;
neither is a failure. The step runs pytest and then bats, and fails when either
fails; without bats it fails in CI and, locally, says to run setup, from
the repository's root:

```bash
git-cicd/git-cicd check --setup     # the first time
git-cicd/git-cicd check
```
