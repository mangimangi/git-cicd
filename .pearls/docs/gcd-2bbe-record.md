# gcd-2bbe: the runner and the host each behind one named adapter

The record of gcd-2bbe. Version 0.17.2. `git-cicd/git-cicd`: **7,578 lines before, 7,737 after**. The runner's
section is 828 lines, the host's 752; the interface's comment block with its two small functions is about 80, which
is most of the growth.

## The interface as built

Listed above `RUNNERS` and `HOSTS` in the tool. The core reaches an adapter only through `runner_adapter()["..."]`,
`host_adapter(url)["..."]` (which falls back to the first host registered), and `HOSTS` in `start_run` and
`adapter_for`, which refuse an unknown host, as before. A mapping of plain functions; no class, no loading.

Runner, 11 functions (`RUNNERS["github-actions"]`):

| Function | Gives | Why it is needed |
|---|---|---|
| `check_field` | errors and value of `branches`, `manual_role`, `permissions`, `runner`, `runner_jobs` | the words are the runner's; one function for five fields, called where each error was raised, so the order of errors stays |
| `check_jobs` | errors of jobs its files cannot hold | the form's limit, `${{`, equal runner job ids |
| `job_groups` | the jobs that do not run on the machine that decides, by machine | `run-jobs`, the outputs and the report's "Ran in" |
| `files` | path, text and note of each file | `generate`, `verify` |
| `stale_files` | files the config does not call for | `generate` removes them, `verify` fails on them |
| `manual_file` | the file of a job's manual run | the host starts a run by it; `verify` finds a job by it |
| `row_in` | the row name in a file | `verify`'s message for a file generated under another repository name |
| `hand_over` | (writes the step's outputs) | `decide` |
| `summary` | (appends to the run's page) | `report` |
| `log_group` | the line that opens or closes a group | `--log-groups` |
| `words` | names for help and messages, the secret variables to redact, the roles in rank order | `--help`, `redact`, `role_refusal` |

Host, 4 functions (`HOSTS["github.com"]`): `start` (a manual run), `read_fact` (one fact or why it is unknown),
`status` (state and description of a verdict), `credentials` (`user:password` for git).

An adapter returns its reason instead of raising the core's `StartError` or returning its `Unknown`: that way a
section uses no name of the core but its registry, which a test checks on the syntax tree.

## What moved where

Every entry of the old header's list ("GitHub is assumed outside this section too"):

| Entry | Now |
|---|---|
| `PERMISSION_SCOPES`, `PERMISSION_LEVELS`, `TRIGGER_PERMISSIONS`, `ACTOR_ROLES`, `DEFAULT_RUNNER`, `RUNNER_LABEL_RE`, `MANUAL_FORM_LIMIT`, `EXPRESSION_MARK` (and `RUNNER_JOBS`, `MANUAL_ROLES`) | runner |
| `_validate_permissions`, `_validate_manual_form`, `_validate_own_rows`, `_validate_runner_ids`; the `${{` check of `_validate_job` (`_validate_branches`) | runner, behind `check_field` and `check_jobs` |
| `effective_permissions`, `holds_nothing`, `held_set`, `own_runner_jobs`, `runner_groups`, `runner_job_id` | runner, behind `job_groups` |
| the workflow files, their syntax and events, all but the two below | runner, behind `files`, `stale_files`, `manual_file`; `generated_files` there is now `workflow_files` |
| `verify_workflow`, `_committed_repo` | core: they compare text; the parsing of `name:` is the runner's `row_in` |
| `write_github_output`, `_write_summary` (now `write_github_summary`) | runner |
| `log_group`, `close_log_group` | core; the marks are the runner's `log_group` |
| `script_env`, `redact` | core; `GITHUB_TOKEN` is in the runner's `words` |
| `status_description`; the states of `write_verdict` and `write_cron_verdicts` | host, behind `status`; the two writers stay |
| `_basic` | core (base64); the user name is the host's `credentials` |
| `build_parser`, `HELP_FILES` (now `help_files()`), `HELP_WORKFLOWS` | core; every file, variable and mark they name is from `words` |
| `cmd_docs_publish` (`.nojekyll`) | the allowlist |
| `DECLARABLE_SECRETS` | stays: `CICD_WRITE_TOKEN` and `CICD_READ_TOKEN` are git-cicd's own names; how a runner passes a secret is in its files |
| `REPOSITORY_RE` | stays: characters that are safe in a row, the same rule as an included file's `source` |
| `DEFAULT_DOCS_BRANCH` (`gh-pages`) | stays: a documented config default that may not change; it goes with the docs generator |

`platform_token` moved the other way, into the core: the core reads the token and gives the adapter its name and value.

Two things a reader could expect and will not find. Messages still say "workflows" (`workflows match config`): no
output may change in this unit, and the word names no platform. The limit check of an include line (`_limit_errors`)
still compares the levels `read` and `write` in the core, since the config's own schema has those two words.

## The allowlist

In `git-cicd/tests/test_adapters.py`, one entry: the section **"Docs publish"**. It writes `.nojekyll`, the file that
tells a host that serves a branch as a site to serve it as it is; the docs generator leaves this file in a later unit.
The brief also allowed "Docs build"; it names neither, so it has no exception, and a test fails when an exception is
not needed.

## The host facts nothing uses

Requirement files (`git-host.requires.json` of the three packages) use 5 of the 15: `branch.required_statuses`,
`branch.up_to_date_before_merge`, `tag.protected`, `secret.present`, `ci.schedules_enabled`.

Test workspaces (a workspace file or a covered repository's requirement file written by a test) use 8 more:
`repository.visibility`, `merge.methods`, `merge.delete_source_branch`, `merge.auto_merge_allowed`,
`branch.required_approvals`, `branch.force_push`, `branch.deletion`, `ci.may_open_change_requests`.

**Used by neither: `branch.change_request_required` and `branch.bypass`.** Only the unit tests of the reader, the
comparison and the formats name them. Nothing was removed. The owner's real workspace file is in another repository
and was not read.

## Proof that nothing changed

- `test_runner_jobs.py` compares the workflows of four configs, byte for byte, with what the tag `git-cicd/v0.17.1`
  generates (`tests/fixtures/workflows-0.17.1.json`): this repository's, a default one, one with secret-holding, cron
  and manual jobs, and that one with `per-job`. The comparison with 0.13.2 stays.
- `docs/cli.md`, every command's `--help`, is unchanged.
- Once, by hand: 115,200 random configs, valid and invalid, through 0.17.1 and this version. The errors and their
  order, the normalized config, the workflows and each job's place were equal.
- One difference is possible in theory: the report's "Ran in" for a job the decision does not list at all and that
  does not run on the trigger says `decide` where it said `own`. `decide` lists every job, so no run reaches it.

## One test outside this unit

git-vendored's `test_an_update_removes_the_installed_feedback` failed on every branch from `main` since #156: it starts
from release 0.9.0, which that squash merge left out of the history. It now starts from 0.8.0, the release before,
which is tagged and still ships `feedback` and `--deps`. Only the test changed, so git-vendored's version stays.
