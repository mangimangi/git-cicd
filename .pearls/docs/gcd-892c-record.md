# gcd-892c: residue removed; a base is reported as what it is

The record of gcd-892c. Version: git-cicd 0.21.4 (part B). Part A raises none.

## A. Residue

- **Removed:** `medici.yaml`, and its entry in the list of repository-internal paths in
  `git-vendored/tests/test_git_semver_config.py`.
- **Searched:** `git grep` for the file's name over every tracked file. What is left is under `.pearls/`: the issue,
  this record, and archived issues and documents (`gcd-3617`, `gcd-e74c`).

`madreperla.yaml`:

| Field | Before | After |
|---|---|---|
| `description` | `git platform hooks for managing cicd` | `four small programs, vendored into a repository, that decide which jobs a change needs, run them, release what merges, and publish its documentation` |
| `docs` | `[AGENTS.md, README.md, docs/]` | `[AGENTS.md, README.md]` |

`providers` is unchanged.

## B. The messages

`<t>` is the target. The notes are still one entry of the decision's list, made by `increment_note`, so each is in the
decision, the report and the job summary.

| Case | Before | After |
|---|---|---|
| the base is an ancestor | `--base: this verdict covers only the changes from <base>, so it is not the runner's for target <t>` | the same |
| a commit, not an ancestor | the same as above, not true | `--base: <base> is not an ancestor of the head, so this verdict covers the changes from their common ancestor <commit> and is not the runner's for target <t>` |
| not a commit | the same as above, not true | `--base: base '<base>' is not a commit in this repository, so every job for target <t> was needed and this verdict is not the runner's` |
| the default base, by name or SHA, ancestor or not | no note | no note |
| `decide` and `check`, the diff cannot be computed: the files | `0 changed files` | `changed files not known: <why>` |
| the same: a job it forces | `needed (cannot compute the diff: <why>)` | `needed (cannot compute the diff)` |

Cases beside the three, which the same code answers:

- **`--head`** shares the line: `--base and --head: ... from <commit> to <head> ...`. Alone, with a default base that is not
  an ancestor, it names the common ancestor as the start, where it named the base. A head that is not a commit reads
  `--head: head '<head>' is not a commit in this repository, so every job ...`.
- **A base with no common ancestor** (unrelated histories, or a shallow clone that lacks it) is a commit but cannot be
  compared: the note gives git's reason, `git diff failed: fatal: <base>...<head>: no merge base`, and that every job
  was needed.

"Every job for target `<t>`" and not "every job": a job of another trigger or another branch is still not needed.

No exit status changes and `check` refuses nothing new: the change is in the words and in `diff_error`.

## What reads the changed `decide` line

`decide --json` has a new field, `diff_error`, only when the diff cannot be computed; `format_decision` reads it. The
reasons of the jobs in the JSON are unchanged (`cannot compute the diff: <why>`), and so is `changed_files` (`[]`).

Searched for `changed file`, `cannot compute` and `format_decision` over the repository:

- **Code:** none reads the text. `format_decision` prints it for `decide` and `check`. The runner hands decisions over by
  the JSON and the step outputs. The other packages do not run `decide`.
- **The generated workflows:** they compare no text. Templates and `git-cicd/tests/fixtures/` are not changed, and the
  tests that compare the generated workflows with the fixtures pass.
- **Tests:** `test_decide.py`, `test_report.py` and `test_check.py` read the line with a count, which is unchanged. The
  tests of `cannot compute the diff` read the JSON.
- **Documents:** `check-locally.md` shows it. No other page quoted `0 changed files`.

## The tests

In `git-cicd/tests/`:

| Claim | Test |
|---|---|
| an ancestor | `test_check.py::test_base_is_noted_in_decision_report_and_summary` (from 0.21.3) |
| not an ancestor: the commit the comparison starts from, with `--head` too | `test_a_base_that_is_not_an_ancestor_names_where_the_comparison_starts` |
| not a commit, base or head; the decision's line from `check`; exit 0 | `test_a_revision_that_is_not_a_commit_is_noted` |
| no common ancestor | `test_a_base_without_a_common_ancestor_is_noted` |
| no note at the default base, also when it is not an ancestor | `test_no_note_at_the_default_base_and_head`, `test_no_note_when_the_commit_given_is_the_default_base`, `test_no_note_at_a_default_base_that_is_not_an_ancestor` |
| `--head` alone names the true start | `test_another_head_names_where_the_comparison_starts` |
| the decision's line from `decide`, on `open` and `merge`, the reason once | `test_decide.py::test_an_unknown_diff_is_not_counted_as_no_files` |

The output in `docs/check-locally.md` and `docs/report.md` is from a scratch repository with the tool of this change: a
branch whose second commit was dropped and replaced, checked with `--base <dropped>` and with a commit it does not have.
