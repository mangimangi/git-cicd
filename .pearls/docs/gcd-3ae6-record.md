# gcd-3ae6: one pattern matcher, one shape of a version, and what nothing uses goes

The record of gcd-3ae6. Versions: git-cicd 0.33.0, git-vendored 0.19.0, git-semver 0.18.0, git-docs 0.7.2. "Before" is
`b4faac9`, the releases 0.32.0, 0.18.1, 0.17.1 and 0.7.1.

## The six decisions

Tests are named by file and function; `cicd`, `semver`, `vendored` and `shared` stand for the `tests/` of each.

| Decision | Done | Test |
|---|---|---|
| 1. One pattern matcher | `matches_pattern` and `glob_match` are gone. git-semver's `files` ask `common.matches`, a workspace's `requirements` `common.matches_any`; the facts file of a host is given `common.matches`. The schemas of both say what a pattern is in the words of git-cicd's `paths` | semver `test_patterns.py`: `test_files_selects` (a row for each difference), `test_a_pattern_selects_the_same_files_in_git_cicds_paths`; cicd `test_workspace_check.py`: `test_the_files_a_requirement_glob_reads`; cicd `test_workspace_adapter_github.py`: `test_a_ruleset_for_a_set_in_brackets` |
| 2. A version is `X.Y.Z` | `parse_version` in `shared/common.py`: three numbers or `None`. git-semver raises in `require_version`; `_try_parse_version`, `VERSION_TAG_RE` and `install`'s `_parse_version` are gone. `ci/check-upgrade` uses the shared one below its own function, which takes the `v` off | shared `test_parse_version`; semver `test_version.py`: `test_a_bump_of_what_is_no_version_is_an_error`, `test_a_version_tag`, `test_the_highest_tag_is_among_versions_only`; vendored `test_install.py`: `test_a_tag_that_is_no_version_is_skipped` |
| 3. From a subdirectory | `main` finds the root with `repo_root` and works from there (`go_to_root`); `load_config` reads with `read_config`. `docs` needs no repository, as in the other two | semver `test_subdirectory.py` |
| 4. `git-semver check` | Gone with `--since` and `get_changed_files`; the parser refuses it (exit 2) | semver `test_commands.py`: `test_no_command_or_flag_commits_tags_or_pushes_a_bump` |
| 4. The three `VENDORED_` variables | `apply_env_args` and `_given` are gone. One that has a value is refused by name (exit 2), except with `--list` | vendored `test_install.py`: `test_a_variable_that_stood_for_an_argument_is_refused` |
| 4. The registry field `protected` | Out of `install.schema`, the four `install.json`, `check`, `audit install-doc`, what `install` prints and `docs/registry.md`. In an installed registry it is ignored on read and dropped on the vendor's next install | vendored `test_package_self_update.py`: `test_a_registry_that_still_holds_protected`; `test_check.py`: `test_without_a_manifest_only_the_vendors_records_are_protected`; `test_install_json.py`: the case `unknown field protected`, and `test_an_update_keeps_what_is_the_repositorys` |
| 4. The boolean `changelog` | An object or absent; the error names `{"enabled": false}`, also for `null` and in a component | semver `test_config.py`: `test_a_value_of_a_wrong_type_is_a_config_error` |
| 5. No `version_file` | A config error that names the component; `required` in the schema | the same test, and `test_config_schema.py`: `test_what_is_no_components_name_is_refused` |
| 6. The default branch only | `is_release_branch` is gone; `push_refusal` compares with `default_branch(config)`. No branch is named in the code, in no message either | semver `test_check_bump.py`: `test_source_is_the_default_branch_origin_names`, `…_the_config_names`, `test_a_branch_named_like_a_default_one_is_pushed_to`, `test_the_default_branch_is_not_known`, `test_the_remote_is_asked_with_the_write_token` |

"License" is spelled so in the repository's own text. Left as they are: `.vendored/pkg/` (installed), and the tracker's
`issues.jsonl` and archive, which are data.

### What was decided on the way

- **`01.2.3` is no version.** Semantic Versioning 2.0.0, item 2: the numbers "MUST NOT contain leading zeroes". The
  schema of the labels file says the same.
- **A relative path on the command line of git-semver starts where it is typed**, as `--config` and the directory of
  `docs` do in git-cicd and git-docs. `--subdir` is a component's name, no path.
- **Where nobody says which the default branch is, `check-bump` pushes nothing** and prints the reason and the command
  that raises the version; with `--fix` it makes the commit and does not push it. The pull request's branch may be the
  one that is released from, which a bump is never pushed to, and only a guess could say that it is not. The question
  to the remote carries the write token, as the push does, so a private repository can answer. The check itself needs
  no answer and asks none.
- **The variables are refused, not ignored.** A run that still sets `VENDORED_VERSION` would install the newest version
  without a word. Looked for in the templates, the shipped jobs and scripts, `ci/`, the documents and the generated
  workflows: nothing sets one. `update-vendored.sh` passes arguments.
- **A vendor that ships `registry.protected` is refused**, since its key is unknown to the schema. That includes the
  older releases of these four packages, so 0.19.0 cannot install git-semver 0.17.1.
- **A ruleset's pattern is the host's.** `glob_match` was also handed to the facts file, which holds GitHub's ruleset
  patterns against a branch's name, and those have sets in brackets. The shared matcher would answer wrongly for one, so
  the fact is unknown, with the reason, where such a pattern could decide: that is, where it would match with `?` in the
  set's place.

## What a repository can notice

| Where | Input | Before | After |
|---|---|---|---|
| git-semver `files` | `src/**/x/*.js`, `src/q/x/a.js` | not selected | selected |
| | `**/tests/**`, `a/tests/b/c.py` | not selected | selected |
| | `src/**/a*.py`, `src/a/b/c.py` | selected | not selected |
| | `[ab].py`, `a.py` | selected | not selected; `[ab].py` is the file of that name |
| | `docs/**`, a file `docs` | selected | not selected |
| a workspace's `requirements` | `tools/**/x.json`, `tools/a/b/x.json` | not read | read |
| | `tools/[ab]/x.json`, `tools/a/x.json` | read | not read |
| | `/tools/x.json` or `tools/x.json/`, `tools/x.json` | read | not read |
| `workspace check` | a ruleset for `refs/heads/**/x`, the branch `a/b/x` | not covered | covered |
| | a ruleset for `release/[0-9]*`, the branch `release/2.x` | covered | `unknown`, with the reason |
| git-semver, a version file | `01.2.3`, `bump patch` | `1.2.4` | `Invalid version format: 01.2.3`, exit 1 |
| git-semver, a tag | `v01.2.3` at the commit, `released` | printed | not printed |
| `.vendored/install` | a vendor's newest tag `v1.2` or `v1.2.3.4`, `latest` | installed | skipped |
| | an override at the tag `v1.2` | recorded as `1.2` | recorded as `v1.2` |
| git-semver | `version` in a directory below the root | `Config not found`, exit 1 | the version |
| | `version` outside a repository | the version, or `Config not found`, exit 1 | `git-semver: not inside a git repository: …`, exit 2 |
| | a config that is not there | `Config not found: <path>` | `config: cannot read <path>: No such file or directory` |
| | a config that is not JSON | `<path>: invalid JSON: …` | `config: <path> is not valid JSON: …` |
| | `check --since <commit>` | an answer by exit code | refused, exit 2 |
| | `"changelog": true`, `false` or `null` | on, off, on | a config error that names the object |
| | a component without `version_file` | the root's `VERSION` | a config error that names the component |
| `check-bump`, which would push | the source branch `master`, the default `main` | refused | pushed |
| | the source `trunk`, the default `trunk`, another target | pushed | refused |
| | the default branch not known | pushed | not pushed, with the reason |
| `.vendored/install` | `VENDORED_VERSION=1.2.3` | installs 1.2.3 | refused, exit 2 |
| | a vendor whose `install.json` has `registry.protected` | installed | refused: `unknown field protected` |
| | its output | a line `protected: …` | without it |
| `.vendored/check` | a vendor without a `.files` manifest | its registry's `protected` | its own files under `.vendored/manifests/` |

A version named with `--version` is still looked up as the tag of that name, so `--version 1.2` finds a tag `v1.2`, as it
finds any other text.

## What a consumer has to edit

All packages are updated in one run. Then, once:

1. `.vendored/configs/git-semver.json`: `"changelog": true` or `null` is deleted (in a component: `{}`), `false` becomes
   `{"enabled": false}`; each component gets a `version_file`; `files` with `[…]`, or with `dir/**` for a file `dir`, are
   written out. `default_branch` is set where `origin` does not say it.
2. A workspace file: `requirements` with `[…]` or a `/` at the start.
3. A script that calls `git-semver check`: `check-bump --base <commit> --no-fix`, whose exit codes are the other way round.
4. A job that sets a `VENDORED_VENDOR`, `VENDORED_VERSION` or `VENDORED_PRIVATE`: arguments.
5. A vendor's publisher: `registry.protected` out of `install.json`, and tags of three numbers.

An installed registry needs no edit.

## This repository's patterns

The 37 patterns of `.vendored/configs/git-semver.json` were held against its 618 tracked files with the installed 0.17.1 and with
the new code: each selects the same files. None has a set, two `**` or a `dir/**` for a file. No shipped template or
`jobs.json` has a pattern in `files` or `requirements`; the one the documents and the workspace schema give,
`.vendored/pkg/*/git-host.requires.json`, means what it did. The patterns of git-cicd's config were read by the shared
matcher already. No config under `.vendored/configs/` had to be edited.

## Proofs

| What | Result |
|---|---|
| `ci/test.sh`, the five suites | pass, at their coverage gates. In the pull request's first run `test_a_registry_that_still_holds_protected` failed: `check` in its scratch repository read the branch of the run (`CICD_SOURCE_BRANCH`, `GITHUB_HEAD_REF`). The test takes both away now; the five suites pass with both set, as a run sets them |
| `ci/check-upgrade --local` | both baselines pass |
| `ci/check-installed-tools.sh` | failed first: a test of git-vendored asked the installed git-semver for `matches_pattern`. It asks for what both versions have; passes |
| `git-vendored/ci/check-install.sh`, anonymous, the pushed commit | passes without the session's global git config, whose credential helper answers the test's proxy (as gcd-7d65's record says); with it the case `refused-header` fails |
| A scratch copy of this repository, `.vendored/install all` by the installed 0.18.1, the new versions tagged in a copy of the source | one run, handed over to 0.19.0: 4 registries held `protected`, 0 do. `.vendored/check` passes on the update; with the field put back it passes on an ordinary branch, also for a file the field names, and still refuses an edited vendor file |
| `check-bump --base <target> --no-fix` and `version --subdir git-docs` with this repository's config, from the root, `git-semver/tests` and `git-cicd/docs` | the same output, exit 0 |

## Lines

| File | Before | After |
|---|---|---|
| `git-cicd/git-cicd` | 5,237 | 5,226 |
| `git-cicd/facts/github.com.py` | 681 | 690 |
| `git-semver/git-semver` | 1,996 | 1,872 |
| `git-docs/git-docs` | 1,874 | 1,874 |
| `git-vendored/templates/install` | 3,311 | 3,264 |
| `git-vendored/templates/check` | 597 | 586 |
| `git-vendored/templates/audit` | 439 | 438 |
| `git-vendored/templates/remove` | 495 | 495 |
| `git-vendored/templates/update-vendored-workspace` | 340 | 340 |
| `git-vendored/check-vendor-contract` | 270 | 270 |
| `shared/common.py` | 580 | 593 |
| `ci/check-upgrade` | 1,604 | 1,601 |
| Together | 17,424 | 17,249 |

## Found and left

- The shared matcher has `?` too, one character but `/`, which the unit's text does not name. It stays.
- `updates` of git-semver finds the version to replace as digits, dots and digits, also `01.2.3`: it repairs what is there
  and reads no version.
- `null` still has a meaning for `files`, `push_bump`, `default_branch`, `changelog.enabled` and
  `changelog.ignore_prefixes`; only `changelog` itself was decided.
- `ci/check-upgrade` still reads a component without `version_file` as `VERSION`: it also reads older releases' configs.
- Vendors outside this repository may ship `registry.protected`. Their next release has to drop it before
  a repository with git-vendored 0.19.0 can update them; until then they stay at the installed version and the run says so.
- What `gcd-7d3e`'s record left, but for these six, is as it was.
