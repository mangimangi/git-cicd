# gcd-e266: a file in both lists; the result of a check for a program

The record of gcd-e266. Version: git-cicd 0.22.0, minor: a decision changes and `validate` refuses configs it accepted.

The output below is real, from one scratch repository (`shop`) with the installed 0.21.4 ("before") and the tool of this
change ("after"). Its config has `"needs_nothing": ["docs/**"]` and four `open` jobs: `check-docs` with the `paths`
`docs/*.md`, `test-api` and `contract` (which declares `CICD_READ_TOKEN`) with `api/**`, and `test-web`, not blocking,
with `web/**`.

## A. A file in both lists

The last commit changes `docs/start.md` only; `check --base <the commit before>`:

Before (exit 0):

```text
  check-docs: not needed (only needs_nothing files changed)
  test-api: not needed (only needs_nothing files changed)
  contract: not needed (only needs_nothing files changed)
  test-web: not needed (only needs_nothing files changed)
...
PASSED - nothing was run: only needs_nothing files changed (run with --force to run them anyway)
```

After (exit 0, and `check-docs` ran):

```text
  check-docs: needed (1 changed file matches paths and also needs_nothing: the job's paths win)
  test-api: not needed (only needs_nothing files changed)
  contract: not needed (only needs_nothing files changed)
  test-web: not needed (only needs_nothing files changed)
...
PASSED - 1 of 4 jobs needed, 1 passed
```

When only some of the matching files are in both lists the reason counts them: `3 changed files match paths, 1 of them
also needs_nothing: the job's paths win`.

`validate` on the same config, before (exit 0):

```text
config ok: 4 jobs
```

After (exit 2):

```text
job check-docs: 2 tracked files match both needs_nothing ("docs/**") and the job's paths ("docs/*.md"): docs/config.md, docs/start.md; narrow one of the two
```

- A job taken from a file is named `job <name> (taken from <file>)`, and counts with the `paths` it has after the include
  line. When several patterns of a list match such files, each is named. At most three files are.
- Only `validate` lists files. `decide`, `check`, `generate` and `verify` load the config without it.
- **Outside a git repository**: the check finds no tracked files and gives no error. The command line itself refuses to
  start there, as every command that reads the config did before (`not inside a git repository`); that is unchanged, so
  the test calls validate's function (`cmd_validate`) on a tree without `.git`.
- When git cannot list the files of a repository (a broken index), `validate` says so and exits 2: an empty list would
  pass quietly.
- This repository's config has no such file: `git-cicd/git-cicd validate` prints `config ok: 14 jobs`.

### What a consumer changes

Run `validate` after the update. For each job it names, narrow one of the two patterns:

- the job reads the file: narrow `needs_nothing`. In `shop`, `docs/**` became `docs/**/*.css`, and `validate` printed
  `config ok: 4 jobs`;
- the job does not read it: narrow the job's `paths`;
- `"paths": ["**"]` beside any `needs_nothing`: drop `paths` (tried in `shop` too: refused with it, `config ok: 4 jobs`
  without).

Dropping `paths: ["**"]` decides the same **for that job**. One difference for the others: `**` covered every file, so
the rule "a changed file is in no job's `paths`" never held. Without it, a file that no other job's `paths` cover makes
every job needed. That is the safe direction, and `docs/config.md` says it.

Until a consumer does this nothing stops: the runs decide by the new rule, and only `validate` refuses.

## B. The result of `check` as JSON

**The option is `--result PATH`.** `run-job --result PATH` already means "write the result, as JSON, to this file", which
is what this does for a check. `report --verdict-out` writes two lines of text for a commit status, not JSON, so its name
would promise another format. `decide --json` takes no file: it replaces what is printed, and here the printed report
must stay.

The `api/` file changed, `CICD_READ_TOKEN` not set, `check --base <the commit before> --result ../result.json`, exit 0:

```json
{
  "verdict": "passed",
  "line": "PASSED - 2 of 4 jobs needed, 1 passed, 1 not run locally",
  "target": "main",
  "base": "b851f2b37a28c688600e9fef72884499d24d504e",
  "head": "75511b559d81b0d32a9b305b87eb9f7e06253505",
  "notes": [
    "--base: this verdict covers only the changes from b851f2b, so it is not the runner's for target main",
    "not run locally, a declared secret is not set: contract (CICD_READ_TOKEN)"
  ],
  "jobs": [
    {
      "name": "check-docs",
      "needed": false,
      "reason": "no changed file matches paths",
      "outcome": "not needed",
      "blocking": true,
      "seconds": null
    },
    {
      "name": "test-api",
      "needed": true,
      "reason": "1 changed file matches paths",
      "outcome": "passed",
      "blocking": true,
      "seconds": 0.001
    },
    {
      "name": "contract",
      "needed": true,
      "reason": "1 changed file matches paths",
      "outcome": "not run locally",
      "blocking": true,
      "seconds": null,
      "not_run_reason": "declared secret CICD_READ_TOKEN is not set"
    },
    {
      "name": "test-web",
      "needed": false,
      "reason": "no changed file matches paths",
      "outcome": "not needed",
      "blocking": false,
      "seconds": null
    }
  ]
}
```

Choices:

- `target` is the branch's name; `base` and `head` are commits, `null` when what was given is not one (the note says
  what it was).
- A job that `could not run` (its setup failed) has the outcome `failed`: the four words are fixed, and it counts as a
  failure in the verdict.
- `not_run_reason` is there only for `not run locally`; `reason` is always the decision's.
- It is built from the decision and the rows `report` returns; nothing is computed again.
- Without a verdict (exit 2) nothing is written. A file that cannot be written is exit 2 with the path, not a traceback
  with the status of a failed verdict.

## The tests

In `git-cicd/tests/`:

| Claim | Test |
|---|---|
| the job with the paths is needed, another and one without `paths` are not, on `open` and `merge` | `test_decide.py::test_a_file_in_both_lists_makes_the_job_with_the_paths_needed` |
| the count beside other files; a job without `paths` as before | `test_files_in_both_lists_are_counted_beside_the_others` |
| the rule for a file in no job's `paths` is unchanged | `test_a_file_in_both_lists_does_not_touch_the_uncovered_rule` |
| one error per job, patterns and files; tracked files only; an unmerged file once | `test_config.py::test_validate_refuses_a_tracked_file_in_both_lists`, `test_validate_counts_tracked_files_only`, `test_a_file_left_unmerged_is_counted_once` |
| an included job, with the paths of its include line | `test_an_included_job_counts_with_the_paths_it_has_here` |
| outside a git repository; a list git cannot give | `test_outside_a_git_repository_no_file_is_tracked`, `test_validate_says_when_the_tracked_files_cannot_be_listed` |
| loading the config runs no program | `test_loading_the_config_for_a_run_lists_no_files` |
| the JSON: a pass, a failure, not run locally, a `--base` note, nothing run | `test_check.py::test_result_of_a_pass`, `test_result_of_a_failure`, `test_result_of_a_job_not_run_locally`, `test_result_holds_the_note_of_a_base`, `test_result_when_nothing_was_run` |
| the option changes nothing that is printed; no file without a verdict; a path that cannot be written | `test_result_changes_nothing_else`, `test_no_result_without_a_verdict`, `test_a_result_that_cannot_be_written_is_an_error` |

`test_needs_nothing_file_does_not_make_job_needed` stated the old rule for a file in both lists and is replaced by the
first.
