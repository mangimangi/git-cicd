# gcd-a30a: three small fixes, and the bootstrapping of releases no baseline starts from

Versions: git-cicd 0.33.1, git-vendored 0.20.1, git-semver 0.18.2, git-docs 0.7.4. Looked at on `6bb00b1`. In the tables
`cicd`, `semver`, `docs`, `vendored` and `shared` stand for the `tests/` of each.

## The six items

| Item | Done | Tests |
|---|---|---|
| 1. Names without `-z` | `git_names` in `shared/common.py` gives the command `-z` and decodes the names; every reader of names below uses it. A name that is not UTF-8 keeps its bytes, and stdout prints what it cannot encode escaped (`hide_output`): before, such a name came quoted, in ASCII | shared `test_common.py`: `test_git_names_are_the_files_names`; `test_tokens.py`: `test_a_name_the_output_cannot_hold_is_printed_escaped`; vendored `test_check.py`: `TestNamesGitQuotes` (changed, staged, unread; each with a letter outside ASCII, with spaces and quotes, and not UTF-8), `test_a_vendor_whose_name_git_quotes_is_found_at_a_ref`; `test_install.py`: `test_a_staged_workflow_whose_name_git_quotes`; `test_update_vendored_workspace.py`: `test_a_vendor_whose_name_git_quotes_is_looked_at`; semver `test_check_bump.py`: `test_a_file_whose_name_git_quotes_asks_for_the_bump`, `test_a_name_that_is_not_utf_8_is_printed_escaped` |
| 2. Text that is not UTF-8 | `read_config`, through which the three tools read, says `config: <file> is not UTF-8 text`; exit code 2 in git-cicd and git-docs, 1 in git-semver, as for one that is not JSON. The other files: below | shared `test_read_config`, `test_git_shows_a_file_that_is_not_utf_8`; cicd `test_config.py`: `test_a_config_that_is_not_utf_8`; docs `test_config.py`: `test_a_config_that_cannot_be_read`; semver `test_invalid_config.py`: `test_a_config_that_is_not_utf_8_is_named` |
| 3. A step git does not track | `untracked_scripts`, which was `untracked_setups`, asks for setups and steps with one wording | cicd `test_config.py`: `test_a_jobs_steps_must_be_tracked` |
| 4. `ci/check-upgrade` | The branch, its environment, `scripted` of the stand-in source and the test are gone | the suite `ci` |
| 5. `check-install.sh` | The branch stays, for the case `regenerate` alone; see below | `ci-check-install.bats`, as it was |
| 6. Other code for old releases | See below | the suite `ci` |

**Item 3, a program on the path.** The issue says that such a step is not asked about. The config has none: every step is
an executable file of the repository (`_check_executable`), and `true` is refused as `not a file in the repository`. So
every step is asked about, also one without a slash, which is a file at the root. (A command of a git-docs config may be
a program on the path; that is another tool.) `docs/getting-started.md` ran `validate` before its first `git add`; it adds
first now. A step that git tracks under another path only, through a directory that is a symbolic link, or in a submodule,
is refused, as a setup is since 0.32.0.

## Every place a tool reads file names from git

| Where | Command | Before | Now |
|---|---|---|---|
| `check`: `get_changed_files` (`_diff_names` is gone) | `diff --name-only`, twice | lines, quoted names | `git_names` |
| `check`: `get_staged_files` | `diff --cached --name-only` | lines, quoted names | `git_names` |
| `check`: `get_unread_local_files` | `diff --name-only`, also `--cached` | lines, quoted names | `git_names` |
| `check`: `_list_dir` | `ls-tree --name-only` | lines, quoted names | `git_names` |
| `check`: `tracked_files` | `ls-tree -r`, `ls-files` | `-z` | `git_names` |
| `install`: `staged_workflow_files` (also for `remove`) | `diff --cached --name-only` | lines, quoted names | `git_names` |
| `install`: `read_labels` | `ls-tree --name-only`, for one name | split at white space | `git_names` |
| `install`: `copy_repository` | `ls-files` | `-z` | as it was |
| `update-vendored-workspace`: `should_start` | `ls-tree --name-only` | split at white space, quoted names | `git_names` |
| git-semver: `get_changed_files_between`, its only one | `diff --name-only` | lines, quoted names | `git_names` |
| git-cicd: `changed_files`, `tracked_files` | `diff --name-only`, `ls-files` | `-z` | `git_names` |
| git-cicd: `Fetched.paths` (workspace) | `ls-tree -r` | `-z`, U+FFFD for bytes that are no text | as it was |
| git-docs, `shared/hosts/`, `shared/runners/`, git-cicd's adapters | none | - | - |

Not read as names: `remove --pr` looks whether `git status --porcelain` says anything, and shows it.
`ci/check-upgrade` and `check-install.sh`, which nobody installs, look for fixed names in ASCII in such lists.

## Files that are not UTF-8

Fixed, each ended in a traceback:

| File | Now | Test |
|---|---|---|
| git-semver: version file, changelog, a file of `updates`, `release-labels.json` | `<file> is not UTF-8 text`, exit code 1. They are read and written as UTF-8 whatever the locale | semver `test_invalid_config.py`: `test_a_file_that_is_not_utf_8_is_named`, `test_a_bump_keeps_the_text_of_a_file_whatever_the_locale` |
| git-semver: the version file at a commit; any file `common.git` shows | U+FFFD for the bytes, so no valid X.Y.Z | semver `test_check_bump.py`: `test_a_version_that_is_not_utf_8_is_malformed` |
| git-cicd: workspace and requirements files | `<file>: is not UTF-8 text`, exit code 2 | cicd `test_workspace_formats.py`: `test_a_file_that_is_not_utf_8_is_named`; `test_docs.py` |
| git-cicd: a committed workflow, in `verify` | does not match, with the diff | cicd `test_workflow.py`: `test_a_committed_workflow_that_is_not_utf_8_does_not_match` |
| git-docs: a document, a package's or one a command wrote | an error that names it, exit code 2 and 1 | docs `test_build.py`: `test_a_document_that_is_not_utf_8_is_named` |
| `check`: a registry and a manifest | a registry is no valid JSON object, a finding; a manifest's names keep their bytes | vendored `test_check.py`: `test_a_registry_that_is_not_utf_8_is_a_finding`, `TestNamesGitQuotes` |
| `install`: `.files`, `.version`, `.commit` | names keep their bytes; the others are no known version or commit | vendored `test_install.py`: `test_a_manifest_that_is_not_utf_8_ends_in_no_traceback` |

They were right already: `install.json`, a registry, `VENDORED_OVERRIDES`' file and `install-doc` in `install`, which
catch `ValueError`; git-cicd's included files, result files and version files; git-docs' schemas and version files.

Left:

- What a tool writes itself and reads back in the same run: `report`'s verdict file, which `post-status` reads.
- What is installed with a tool: `common.py`, the installer, the schema, the workflow templates.
- What another program prints: `gh`, a vendor's `generates` command, `git-cicd workspace list`. Not a file.

## Item 4: where the baselines start

By the tags, `git-vendored/v0.15.0` is the last with `git-vendored/install.sh`. The repository has no
`release-labels.json`, so no release is ruled out: `latest` is 0.20.0 and `previous` 0.19.0, and both only go up. A label
could take `previous` back to 0.15.0 only if it ruled out all but one of the seven releases from 0.16.0 on.

## Item 5: the release each case of `check-install.sh` starts from

`bootstrap` installs the candidate with its own `templates/install`. Only `bootstrap_release`, which `regenerate` and
`previous` call, installs a release, and only it has the branch.

| Case | git-vendored starts at | The `install.sh` branch |
|---|---|---|
| `install`, `override`, `remove`, `registry`, `upgrade`, `unreadable` | the candidate | never had it |
| `labelled` | the candidate; later its manifest is made to say 0.7.1, which is not installed | never had it |
| `package`, `root`, `package-labelled`, `package-override`, `package-bare` | the candidate; the vendors are built by the case | never had it |
| `refused-header`, `manifest-drop`, `current`, `workspace` | the candidate | never had it |
| `previous` | the newest release, 0.20.0 | does not need it: it has `templates/install` as the installer |
| `regenerate` | 0.7.2, with git-cicd 0.8.2 | **needs it, so it stays** |

`regenerate` proves that an update whose `jobs.json` differs writes the workflows anew, and fails when the two files are
the same. `git-vendored/templates/jobs.json` is one blob, `69869d3`, in every release from 0.7.3 to 0.20.0 and in this
commit. So 0.7.2 is the newest release that proves it, and it has an `install.sh`. **The branch can go once a commit changes
`jobs.json`**: then a release from 0.16.0 on differs from it, and the case starts there. The comments at
`bootstrap_release` and `REGEN_FROM` say so.

## Item 6: what else is there for old releases

Cut:

- `ci/check-upgrade`: `extend_config` deleted the `_comment` keys that git-semver before 0.12.0 put in a new config. The
  baselines start at 0.18.0, and no package's template has such a key.
- `ci/tests/standins/git-vendored/stand-in.sh`: the branch for a run without `VENDOR_MANIFEST`, which only the stand-in
  `install.sh` made.

Left:

- `check-install.sh`, `NOT_CONSULTED`: no installer of today prints that text. It is part of what `install` proves, and
  two tests of git-vendored ask the same.
- `check-install.sh`, `GV_WORKFLOWS` in `manifest-drop`: files that a release before 0.12.0 installed. The case is about a
  repository that was updated from there, such as those the handover serves.
- `ci/tests/test_install_together.py` (from git-cicd 0.8.2, git-vendored and git-semver 0.7.2) and
  `ci/tests/test_install_and_update.py` (from 0.15.0, 0.16.0, 0.17.1): they start at old releases on purpose and prove the
  handover, which this unit does not touch.
- `ci/check-upgrade.baselines.json` says git-docs is `none` in `previous` until it has two releases. It has eleven. The
  baseline is also the only one that adds a package, so what to do is not plain.

## Lines

| File | Before | After |
|---|---|---|
| `ci/check-upgrade` | 1,601 | 1,587 |
| `git-vendored/ci/check-install.sh` | 1,498 | 1,502 |

The second grew by the comments that say when the branch goes.

## Proofs

| Proof | Result |
|---|---|
| `ci/test.sh`, each of the five suites | passes; coverage 99% and more, `check`, `install` and `update-vendored-workspace` in full |
| `ci/check-upgrade --local`, `released` | passed, on `557a429` |
| `ci/check-upgrade --local`, `previous` | **does not start**, on this commit and on `6bb00b1` alike: the first entry of the next section |
| the same with a baselines file whose `previous` has git-cicd at `latest` (0.33.0), the rest as committed (git-vendored 0.19.0, git-semver 0.18.0, no git-docs) | passed, on `557a429` |
| `ci/check-installed-tools.sh` | passes, on `557a429` |
| `git-vendored/ci/check-install.sh`, anonymous | all 18 cases pass, on `557a429`, in 82 s |

The last ran with `GIT_CONFIG_GLOBAL=/dev/null`. In a cloud session git has a credential helper of its own, which answers
before the one the case `refused-header` gives: the case fails there, on `6bb00b1` too.

## Found beside these and left

- **The baseline `previous` of `ci/check-upgrade` cannot start since git-vendored 0.20.0 was tagged.** It takes the
  release before the newest of each package by itself: git-vendored 0.19.0, which refuses the key `registry.protected`, and
  git-cicd 0.32.0, which has it. `installing git-cicd 0.32.0 failed`, on `6bb00b1` as on this commit. The job
  `check-upgrade` fails for it on any commit now. It ends by itself with the next release of git-cicd, 0.33.1 of this
  unit: `previous` is 0.33.0 then. Until then the owner may start git-cicd at `latest` in that baseline, or label 0.32.0.
  This unit does not change what a baseline starts from.
- **A protected file that is moved away is not seen by `check`** when git takes it for a renaming: `git diff --name-only`
  names the new path only. git-cicd asks with `--no-renames`. `check-bump` of git-semver has the same for a file moved out
  of `files`. To mend it refuses more branches, which the three fixes do not include.
