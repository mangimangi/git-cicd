# gcd-0c45: git-cicd's config names no runner

The record of gcd-0c45. Versions: git-cicd 0.34.0, git-semver 0.19.0, git-vendored 0.21.2, git-docs 0.7.7.

The rule from now on: the schema says what a job needs; the runner adapter owns what its runner cannot express.

## What a consumer must do

Before the update, write the include line of git-semver's release as `"release": {"secrets": ["CICD_WRITE_TOKEN"]}`; the
versions before accept it. Have the secret `CICD_WRITE_TOKEN` set with Contents: read and write. In the update's pull
request, remove every `permissions` from the jobs and the include lines: for each, make a token that has that right and
nothing else, store it as a secret under a name of your own (medici's `publish-base-image`: `PACKAGES_WRITE_TOKEN`),
declare the name in the job's `secrets`, and in the limit for a taken job, and use it in the script in place of
`GITHUB_TOKEN`. Do the same for a job that had no `permissions` and pushed, tagged or opened a pull request on `merge`, on
`cron` or by hand with `GITHUB_TOKEN` or the checkout's credentials: that token now only reads. Then run
`.vendored/pkg/git-cicd/git-cicd validate` and `generate`, and commit.

## The rights the run's own token keeps

One table, `TOKEN_RIGHTS` in `git-cicd/runners/github-actions.py`. A runner job of a workflow has a right when one of its
steps needs it (`token_rights`), so the templates write none, and a step that goes takes its right along. The workflow's
top level is `permissions: {}`.

| Right | Why | Runner jobs that have it |
|---|---|---|
| `contents: read` | the checkout reads the repository, which may be private | all |
| `statuses: write` | `post-status` sets the verdict | the one that decides, the one that reports |
| `pull-requests: read` | `post-status` asks whether an open pull request owns the commit's status | the same, but not on `open`, where it does not ask |
| `actions: read` | `wait-turn` lists the earlier runs of the branch | the one that decides, on `merge` and by hand |

Artifacts need no right: the actions use a token of the run's service. A runner job of a job with secrets has
`contents: read` alone. With `runner_jobs` `single`, a job without secrets still runs beside the deciding steps, so its
`GITHUB_TOKEN` has that machine's rights, as before, now without `contents` and `pull-requests` write.

**Not proved by a run (rule 14).** `read-role` asks for a person's permission in the repository
(`collaborators/<person>/permission`). No row of the table is for it: GitHub lists the endpoint under Metadata: read, which
every token has. This is from memory of GitHub's reference; the page could not be opened from this session. Until now the
token had `contents: write` there. Should it not be enough, a manual run is refused with "the role of ... could not be
read", never let through. The first manual run after the update shows it: start a harmless one by hand, such as
`check-vendor-contract`, before the update is rolled out.

**This repository's jobs.** None had a `permissions` entry, and none of the four packages' shipped jobs has one. One relied
on what the trigger gave: git-semver's `release` pushed its tags with the credentials of the checkout and made its pages
with `GITHUB_TOKEN`. It now declares `CICD_WRITE_TOKEN` and uses it for both, and this repository's include line allows
it. Keeping `contents: write` for it was the other way; it would have left every script on `merge` a right that no job
declares, which is what item 1 ends. The issue did not foresee this change of git-semver.

## Secrets of a repository's own name

- **The pattern is `^[A-Z][A-Z0-9_]*$`**: what POSIX gives names of environment variables, which is also what stores of
  secrets take. No leading `_`, because `_` itself is a variable every shell sets.
- **Refused**, in a job and in a limit: every other `CICD_` name (the tools'), a name the host's command line reads
  (`own_names` of the host's adapter, the list it had: `GH_TOKEN` and the like), and one the machine's programs read
  (`MACHINE_NAME_RE`: `PATH`, `HOME`, `LD_PRELOAD`, ... and git's own, the list the tool had). The runner's names
  (`GITHUB_...`, `RUNNER_...`, `ACTIONS_...`, `CI`) and what the step that runs a job sets (`BRANCH`, `BASE`, ... read from
  the templates) are the runner adapter's to refuse, for every job, a taken one too.
- **The host's file has one function more, `own_names`**, though the issue leaves the host's adapter out: item 2 wants the
  host's names from its adapter, and nothing in it gave a name. It returns the list that was there.
- **Hidden**: `hidden_forms` reads `HIDDEN_NAMES`, which holds what the config declares, in jobs and limits. It is filled
  when a command starts, so a command that reads no config hides them too, and when a config is validated, before an error
  is printed.

## The checks that moved to the runner adapter

`check_field` is gone. `check_jobs` returns the errors of `LIMITS`, a function for each limit; its docstring is the text
that `git-cicd docs` prints as the document "Limits of this runner".

| Check | Function |
|---|---|
| `${{` or a control character in `branches` of a job on `open` or `merge` | `branch_limit` |
| `${{` in the name of a job with a workflow or a runner job of its own | `name_limit` |
| `${{` in an input's description, default or choice; more than 25 inputs | `input_limit` |
| a secret's name that the runner or a step sets | `secret_limit` (new) |
| two groups of jobs with one runner job id | `runner_id_limit` |

The first was called from `_validate_job`. The next two and the last were in the adapter already, described in the schema.
An error of a taken job's `branches` no longer starts with its include line, like the other errors of `check_jobs`.

## The checks that stayed, or came to the tool

All of `_validate_job`, line by line:

| Check | Why it is true on any runner |
|---|---|
| a job's name: letters, digits, `-`, `_` | it is in rows, result files and commands. Arguable, as it is also a file's name on Actions: the tool's own files need it |
| the display name: one printable line, not blank | the report and the status show it in a line. Arguable, as it covers control characters: they would break the report on any runner |
| `on`: known triggers, once each; `cron` with it and five fields | the triggers are the tool's. Arguable, as another runner's schedule may be written otherwise: it is the config's one form, and an adapter translates it |
| literal `branches` on `cron` | the tool runs the job on each branch's head |
| `branches`, `paths` as lists without an empty pattern | the tool matches them |
| setup and steps: tracked, executable files | the tool runs them |
| an input's name, its fields, `required` against `default`, a default among the choices | the tool makes the variable and checks the value |
| an input's description: one printable line | Arguable, as only a form shows it: `jobs-doc` shows it in a line too |
| `secrets`: the pattern and the refused names above; `secrets_optional_locally` among them | the tool makes the script's environment |
| `manual`, `blocking`, `local`; a job nothing can start | the tool's own |

Three settings were checked in the runner's adapter and are now the tool's, because their form is the schema's and holds on
any runner: `runner_jobs` (`single` or `per-job`), `manual_role`, and the characters of a `runner` label (arguable: another
runner might take more; the form is what any runner's file can hold without quoting). What a missing `runner` means is the
adapter's: the schema has no default, and the tool hands over none.

## `manual_role`

**Was.** Two words in the schema, `admin` and `write`, whose list, order and default were in the runner's adapter, which has
nothing to do with roles. The role of a person comes from the host's adapter (`role`), was compared with that list, and
any other word was "unknown" and refused.

**Is.** The same two words, the same default and the same comparison: git-cicd's own list (`ROLES`: read, write, admin), in
the tool. The code meant this already: it knows three roles and no other, whatever the host says, and the schema describes
them without the host. GitHub's `permission` field answers in the same words, so its adapter maps by passing it on. The
schema and the interface say so.

## What is new, and what breaks without it

git-cicd's program has some 50 lines more, for item 2.

| New | For |
|---|---|
| `SECRET_NAME_RE`, `_validate_secrets` | the one check of a list of secrets, of a job and of a limit, which each had their own; without it any name is accepted |
| `MACHINE_NAME_RE` | without it a secret named `PATH` replaces the script's, and nothing starts |
| `declared_secrets`, `HIDDEN_NAMES` | without them a secret of another name is printed, and reaches a job that does not declare it |
| `limits_page`, the adapter's `limits` | without them the limits, gone from the schema, are nowhere |
| `own_names` of a host's adapter | without it a secret named `GH_TOKEN` turns the host's command line to another account |
| `TOKEN_RIGHTS`, `token_rights` | the rights once, in place of twelve blocks in the templates and a table |

## Tests

- `test_own_secrets.py` (was `test_permissions.py`): the names accepted and refused, the limit, a local check, the rights
  of each runner job, the generated workflows
- `test_run.py`: a script has `PACKAGES_WRITE_TOKEN` only when its job declares it and it is not empty, on every trigger
- `test_tokens_hidden.py`: its value is hidden in a job's output, the result, and by commands that read no config
- `test_adapters.py::test_validate_follows_the_runners_limits_both_ways`: the stand-in runner accepts 26 inputs, `${{` and
  `RUNNER_KEY`, and refuses a third step, which Actions accepts
- `test_adapters.py::test_the_schema_names_no_runner_and_no_limit_of_one`

The scan of the program for a host's or runner's words (`ALLOWED` in `test_adapters.py`) had an empty list before this
issue, so it could not get shorter; none was added.
