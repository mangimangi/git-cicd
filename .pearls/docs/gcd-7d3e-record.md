# gcd-7d3e: fixes an audit found, and the thin code beside them

The record of gcd-7d3e. Versions: git-cicd 0.32.0 (an option is removed), git-vendored 0.18.1, git-semver 0.17.1,
git-docs 0.7.1. Each item was looked at on `8997bc4`, after `gcd-7d65`.

## The 21 items

Tests are named by file and function; `cicd`, `semver`, `docs`, `vendored` and `shared` stand for the `tests/` of each.

| Item | Done | Test |
|---|---|---|
| 1. A name with a newline | `fullmatch`, the patterns without `^` and `$`: git-cicd's repository, source, job, input, actor and tool path, its runner adapter's label and manual workflow's job; git-semver's label `commit`, `date` and version tag; git-docs' generated file. The installer's package name ended in `\Z` already; it uses `fullmatch` too | cicd `test_config.py`: `test_a_name_with_a_newline_at_its_end_is_refused`, `test_a_source_with_…`, `test_an_actor_with_a_newline_is_shown_as_data`; docs `test_build.py`: `test_a_generated_file_whose_name_ends_in_a_newline_fails`; semver `test_labels.py`: `test_a_newline_at_the_end_of_a_field_is_refused`; vendored `test_install.py`: `test_a_package_name_is_the_whole_text` |
| 2. An empty pattern | `_empty_pattern`, for `branches`, `paths` and `needs_nothing`; the schema says `minLength` for the three | cicd `test_config.py`: `test_an_empty_pattern_is_refused_in_every_list` |
| 3. A job that can never run | Refused for an own and a taken job by one check. **The exception for `local` was left out, see below** | cicd `test_config.py`: `test_a_job_that_can_never_run_is_refused`, `test_a_taken_job_that_can_never_run_is_refused`, `test_a_local_check_does_not_run_a_job_without_a_trigger` |
| 4. An untracked setup of a job's own | `untracked_setups` reads both setups. As before, only `validate` asks | cicd `test_config.py`: `test_a_jobs_own_setup_must_be_tracked` |
| 5. git-semver's value types | `wrong_values`, by the tables `VALUES` and `CHANGELOG_VALUES`, called by `load_config`. `null` is taken where it had a meaning: `files`, `changelog`, `push_bump`, `default_branch`, `changelog.enabled`, `changelog.ignore_prefixes`. Elsewhere it ended in a traceback or an error, and is a config error | semver `test_config.py`: `test_a_value_of_a_wrong_type_is_a_config_error` (with `"false"` for `push_bump`), `test_what_had_a_meaning_keeps_it`, `test_null_means_what_it_did` |
| 6. `v1.².0` | `isdecimal`, which is what `int()` takes. It was the only place that paired the two | vendored `test_install.py`: `test_what_int_does_not_take_is_no_version`, `test_a_tag_with_a_digit_that_is_no_number_is_skipped` |
| 7. A registry that is not JSON | `read_registry` names the file and ends with 1, also for JSON that is no object, which ended in a traceback later. `remove` reads through it. `--list` was not affected: it reads the names of the `.version` files only. No other manifest is JSON to the installer | vendored `test_install.py`: `test_a_registry_that_is_no_json_object`; `test_handover.py`: `test_a_registry_that_is_not_json_stops_the_run` |
| 8. `check`'s `tracked_files` | `-z`, and a git that fails ends the check with 1 | vendored `test_check.py`: `TestTrackedFiles` |
| 9. Markdown writers | `md_cell`, `md_code`, `md_table` in `shared/common.py`, git-cicd's; `audit` uses them | shared `test_common.py`: `test_md_code_shows_what_it_is_given`, `test_md_table_keeps_a_cell_in_its_place`; vendored `test_docs.py`: `test_install_doc_of_values_that_would_break_the_page` |
| 10. A `VERSION` file | `version_text` in `shared/common.py`: the text, and whether it is one line. Reactions kept: git-cicd shows no version, git-docs refuses, git-semver says that the text is no X.Y.Z | shared `test_version_text`; cicd `test_report.py`: `test_a_version_is_the_file_without_the_space_around_it`; docs `test_build.py`: `test_white_space_around_a_version_is_not_its`; semver `test_version.py`: the same name |
| 11. Matching | `matches` and `matches_any` in `shared/common.py`, used by git-cicd, `install` and `check` | shared `test_matches`; the tests of each caller |
| 12. Reading a config | `read_config`, for git-cicd and git-docs | shared `test_read_config` |
| 13. `_git_quiet` | the shared `git` at its seven call sites | the tests of `install` |
| 14. Writers of a document | `write_document`. It lets the `OSError` out, since each tool words it and ends in its own way | shared `test_write_document`; the site, below |
| 15. Underscore aliases | the shared name at the call sites, in git-cicd, git-docs and `remove` | the tests of each |
| 16. Names | git-semver's `git` is `run_git`, a wrapper of the shared one; `norm` of `update-vendored-workspace` is `bare_address`; `_check_file` of git-cicd is `_check_executable`; `load_config` of `install` is `registered_vendors` and returns the mapping | the tests of each |
| 17. One expression, one caller | all inlined; `registry_field_sets` had two callers, and each reads the one or two it needs. `pick_version` is in `check-vendor-contract` | `test_check_vendor_contract.py`: `TestPickVersion`, moved with it |
| 18. `get_subdir_config(config, None)` | gives the root's; the five choices are gone | semver `test_config.py`: `test_the_config_of_no_subdirectory_is_the_roots` |
| 19. Copied constants | `check`, `remove` and `audit` read them from the installer they load; `REMOVE_BRANCH_PREFIX`, which it did not have, is there now | vendored `test_check.py`: `test_the_names_check_shares_are_the_installers` |
| 20. `decide --changed-files-out` | Removed. Looked for in the workflow templates, the generated workflows, the shipped jobs, `ci/` and the documents: only its own test passed it | - |
| 21. `is_release_branch` | **Left**, see below | the present tests |

### 3: `local` does not make such a job run

The item keeps such a job valid when a local check can still run it. None can: `check` decides on the trigger `open`,
and neither `--job` nor `--force` starts a job whose `on` has no `open`. Tried on the code before the change, with
`"on": [], "manual": false, "local": true`: `validate` said `config ok`, and `check --job a --force` said
`a: not needed (not an open job)`. The condition never holds, and since `local` is true by default an exception for it
would have accepted the very config the item names. The include line's check refused it whatever `local` said, too.

### 21: the answer would change

A repository whose default branch is `main` may have a branch `master`. `check-bump` refuses to push a bump to it now,
and would push to it if only the default branch counted. The item says to stop then. The default branch may also take a
question to the remote, or be unknown, where the present answer needs neither. What the owner may decide: whether the
two names are to stay beside the default branch, which would be the third.

## Unchanged

`matches_pattern` of git-semver and `glob_match` of git-cicd (neither is in the diff), the shape of a version, `git-semver check`, the `VENDORED_` variables, the registry's `protected`, the boolean
`changelog`, `audit`'s config check, `load_common`, and the programs of git-vendored, each with its own loader of the
installer. `check` and `audit` load the installer when they start, where they did it a few lines later.

## The site

Built with `git-docs/git-docs build` from `8997bc4` (before) and from this change, and compared with `diff -r`.

- **Written by the new code from the old content, all 74 files are the same bytes.** For this a copy of the working tree
  got back `git-cicd/templates/config.schema`, the four `VERSION` and `CHANGELOG.md` files of `8997bc4`, and the two help
  entries of `--changed-files-out`: what this change alters on purpose, and nothing of a writer.
- As it is, the pages also differ in the versions they show, the help of `git-cicd decide`, and three lines of git-cicd's
  config reference (items 2 and 3).

## Lines

| File | Before | After |
|---|---|---|
| `git-cicd/git-cicd` | 5,294 | 5,237 |
| `git-cicd/runners/github-actions.py` | 895 | 895 |
| `git-semver/git-semver` | 1,964 | 1,996 |
| `git-docs/git-docs` | 1,884 | 1,874 |
| `git-vendored/templates/install` | 3,328 | 3,311 |
| `git-vendored/templates/check` | 611 | 597 |
| `git-vendored/templates/audit` | 449 | 439 |
| `git-vendored/templates/remove` | 498 | 495 |
| `git-vendored/templates/update-vendored-workspace` | 339 | 340 |
| `git-vendored/check-vendor-contract` | 254 | 270 |
| `shared/common.py` | 508 | 580 |
| Together | 16,024 | 16,034 |

git-semver grows by its type check (item 5).

## Found beside these and left

- **`.vendored/check` does not see a change to a protected file whose name git quotes** (a letter outside ASCII, a quote,
  a newline). `_diff_names`, `get_staged_files` and `get_unread_local_files` read `git diff --name-only` without `-z`,
  so the quoted name matches no manifest. It is item 8's defect in the lists of changes; mending it makes the check
  refuse branches it passes today, which is more than the item names. It deserves a unit of its own.
- git-semver reads the changed files the same way (`get_changed_files`, `get_changed_files_between`).
- `git-cicd validate` does not say that a step's file is not tracked by git; only setups are asked about.
- A config that is not UTF-8 ends git-cicd, git-docs and git-semver in a traceback.
- `_URL_RE` and `_SCP_RE` of `shared/common.py` end in `$` and are used with `match`. They split an address, they do not
  accept a name: with `fullmatch` an address with a newline at its end would count as one without a host.
- `ci/check-upgrade` has three name patterns with `$` and `match`. It is no tool a repository installs.
- `audit` ends in a traceback on a schema or config that is not JSON. Its config check is the owner's to decide.
