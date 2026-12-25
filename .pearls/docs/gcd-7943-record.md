# gcd-7943: a verdict for an increment says so

The record of gcd-7943. Version: git-cicd 0.21.3.

## The note

The notes of `--any-target` and `--force` are strings `check` puts in the decision's `ignored` list; `format_decision`,
`format_report` and `format_markdown` print that list in the decision, the report and the job summary. The new one is one
more entry of that list, made by `increment_note`:

```text
--base: this verdict covers only the changes from 01e4af2, so it is not the runner's for target main
--head: this verdict covers only the changes from <base> to <head>, so it is not the runner's for target main
--base and --head: this verdict covers only the changes from <base> to <head>, so it is not the runner's for target main
```

- **The order** is `--base`/`--head`, `--any-target`, `--force`, whatever the order on the command line.
- **The last line** (the verdict) names none of them: the notes of the other two are not in it either, and the issue asks
  for the same mechanism.
- **What counts as the default** is the commit, not the spelling: `--base main`, or its SHA, where the default base is
  `main` leaves no note; neither does `--head feature` on the branch `feature`.
- **The merge base given as `--base`** gets the note although the changed files are the same: it is another commit than
  the default, and the scripts are given it as the base.

## The counts

Searched: every f-string of `git-cicd/git-cicd`, `hosts/github.com.py` and `runners/github-actions.py` with a value
before a word (by a scan of the syntax tree), and every `%`, `.format` and `str()` of a number. All go through one helper,
`counted(n, one, many)`.

| Where | At 1, was | At 1, is | At 2 |
|---|---|---|---|
| the decision's list of files | `1 changed files` | `1 changed file` | `2 changed files` |
| a job's reason, by its `paths` | `1 changed file match paths` | `1 changed file matches paths` | `2 changed files match paths` |
| the verdict, nothing needed | `0 of 1 jobs needed` | `0 of 1 job needed` | `0 of 2 jobs needed` |
| the verdict, some needed | `1 of 1 jobs needed` | `1 of 1 job needed` | `2 of 2 jobs needed` |
| `validate` | `config ok: 1 jobs` | `config ok: 1 job` | `config ok: 2 jobs` |

Already right, moved to the helper with the same words: a job's reason without `paths` (`1 changed file outside
needs_nothing`), and the verdict of a schedule (`on 1 branch`, `on 2 branches`).

Left as they are:

- `<n> fields (one per input)` and `at most <limit> inputs` (`runners/github-actions.py`): printed only above GitHub's
  limit, so never at 1.
- Numbers beside no noun or verb that changes: `1 passed`, `1 failed`, `1 not run locally`, `(1 non-blocking)`,
  `(and 1 more)`, `+1 more` (`hosts/github.com.py`), `step 1/2`, `exit 1`, `HTTP 404`, times.
- `declared secret X is not set` / `declared secrets X, Y are not set`: agree already and print no number.

## What reads the changed lines

- **The generated workflows** run `decide` with `--json` or for its outputs and compare no text. A reason is a field of
  that JSON, which `report` only shows; no code of the tool compares a changed one. The templates and the fixtures in
  `git-cicd/tests/fixtures/` are unchanged, and the fixture tests pass.
- **The commit status** `Verdict / git-cicd:verdict` carries the verdict line as its description, so a repository with one
  job sees `1 of 1 job needed` there. The state is what is to be waited on.
- **The other packages' code** reads none of them.
- **Tests**: git-cicd's `test_decide.py`, `test_include_on.py`, `test_report.py` and `test_run_commands.py`, and, for
  `config ok: 1 job`, `git-vendored/tests/test_shipped_jobs.py` and `git-docs/tests/test_install.py`, which run the source
  of git-cicd. All are updated here.
- **A consumer** whose own script compares such a line whole at a count of one has to adjust it; the changelog says so.

## The tests

| Claim | Test in `git-cicd/tests/` |
|---|---|
| the note in the decision, the report and the summary, once each | `test_check.py::test_base_is_noted_in_decision_report_and_summary` |
| none at the default, given or not, by name or by SHA | `test_no_note_at_the_default_base_and_head`, `test_no_note_when_the_commit_given_is_the_default_base` |
| every combination of the three, in both orders on the command line | `test_the_notes_compose_in_a_fixed_order` |
| `--head`, alone and with `--base` | `test_another_head_is_noted`, `test_another_base_and_head_share_one_note` |
| each count at 1 and at 2 | `test_report.py::test_counts_of_changed_files`, `test_counts_of_jobs`, `test_cron_on_one_branch_counts_one_branch`, `test_cron_all_passed` |

The output in `docs/check-locally.md` and `docs/report.md` is from a scratch repository with the tool of this commit, the
one of `gcd-9fc6`'s record built again; `...` marks lines left out. The page's sentence "The verdict covers only that
increment" is gone, since the note says it.
