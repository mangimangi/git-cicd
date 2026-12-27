# gcd-f19f: four guards, and a host adapter that is given everything it uses

The record of gcd-f19f. Versions: git-vendored 0.21.0, git-cicd 0.33.2, git-semver 0.18.3, git-docs 0.7.5.

## 1. No test reads the run's own environment

**Was.** Each suite's `conftest.py` had a list and a fixture of its own (six files, five forms of it). git-cicd's and
git-docs's removed every `GITHUB_*` and `CICD_*`; git-vendored's and git-semver's the tokens, `GITHUB_ACTIONS` and
`VENDORED_OVERRIDES`; shared's the tokens. git-semver's subprocess and `world` fixtures filtered again.

**Is.** `ci/pytest-plugins/clean_environment.py`, named in the `pytest_plugins` of all six `conftest.py`. It removes the
names when it is loaded, for what a `conftest.py` or a test's module keeps of the environment, and in an autouse fixture
before each test. The variants are gone.

**Chosen: the names.** The platform's come from the adapters: the first word of each variable that `shared/hosts/` and
`shared/runners/` read (`GITHUB_`, `GH_`), and so every variable that begins with it. A new adapter needs no edit. What no
adapter reads is a short list in the plugin: the packages' own `CICD_`, `VENDOR_`, `VENDORED_`, `CHECK_UPGRADE_`, and
`RUNNER_`, `ACTIONS_`, `INPUT_` and `CI`, which a runner sets too.

**The bats suites** inherited all but what each of the three helpers listed: git-cicd's `helper.bash` removed `GITHUB_*`,
`CICD_*`, `INPUT_*`, `VENDOR_*` and the tokens; git-semver's and git-vendored's the tokens and a few names, so
`GITHUB_ACTIONS`, `CICD_TARGET_BRANCH` and the rest reached their tests. Now each helper's setup calls
`clean_environment` of `ci/clean-environment.sh`. That is a second list, in bash; a test compares it with the plugin's.

**Tests**, in `ci/tests/test_clean_environment.py`:

- `test_a_suites_tests_see_nothing_of_the_run[<suite>]`: a fresh pytest with each suite's `conftest.py` and 21 made-up
  variables; nothing is seen on import, nor in a test, nor by the test after one that leaves a variable behind
- `test_every_suite_is_asked`, `test_what_the_adapters_read_is_found`, `test_the_bats_tests_lose_the_same`

They replace the guard tests of each suite (`test_token_guard.py` of git-cicd, git-docs, git-semver, shared and ci,
git-cicd's `test_workspace_token_guard.py` and `token-guard.bats`, and the guard's part of git-vendored's
`test_token_guard.py`). `git-semver/tests/bats/guard.bats` stays.

**Proof.** Every suite was run by its name, `ci/test.sh <suite>`, with

```bash
export GITHUB_ACTIONS=true GITHUB_HEAD_REF=x GITHUB_BASE_REF=y GITHUB_REF=refs/pull/1/merge \
       CICD_SOURCE_BRANCH=x CICD_TARGET_BRANCH=y \
       GITHUB_TOKEN=fake GH_TOKEN=fake CICD_READ_TOKEN=fake CICD_WRITE_TOKEN=fake
```

(`ci/test.sh` then puts its own made-up value in the four tokens), the bats tests and the coverage gates included, and the
pytest suites once more without these variables. The same tests passed, and none failed, both times:

| git-cicd | git-vendored | git-semver | git-docs | ci | shared |
|---|---|---|---|---|---|
| 2334 | 1329 | 604 | 370 | 232 | 214 |

The first run with them had 8 failures, none of the environment: 7 tests of git-docs held the old words of an error, and
`test_every_suite_loads_the_guard` the old line of `pytest_plugins`. Both suites were run again, whole, after the fix.

## 2. The installer under test follows every released manifest

**Was.** Nothing. **Is.** `ci/tests/test_released_manifests.py`, in the suite `ci`: for each tag `<package>/vX.Y.Z` with an
`install.json` it unpacks the package from git and asks `read_install_json` and `vendor_files` of
`git-vendored/templates/install`, what an install asks before it writes. No network, nothing installed.

| Package | Releases | With an `install.json` | Followed | Refused |
|---|---|---|---|---|
| git-cicd | 39 | 7 (0.29.0 to 0.33.1) | 7 | 0 |
| git-vendored | 27 | 8 (0.16.0 to 0.20.1) | 2 | 6 |
| git-semver | 25 | 8 (0.15.0 to 0.18.2) | 8 | 0 |
| git-docs | 12 | 8 (0.5.0 to 0.7.4) | 8 | 0 |

**Refused**: git-vendored 0.16.0, 0.17.0, 0.17.1, 0.18.0, 0.18.1 and 0.19.0, each for the same reason: it ships
`.vendored/audit`, which 0.20.0 removed and no vendor may write since (gcd-32ff; its changelog says so). The installer is
not loosened. `REFUSED_UP_TO` in the test holds git-vendored from 0.20.0, and fails when 0.19.0 is followed again, so that
the line does not outlive its reason.

**Tests**: `test_every_released_manifest_is_followed[<package>]`; `test_a_clone_without_tags_is_no_pass`. A package without a
tag, or without one checked manifest, is an error that says `git fetch --tags`.

## 3. A vendor's name

**Was.** Only a package's name in an address was checked, in git-vendored and, with the same pattern, in git-docs;
`ci/check-upgrade` had it a third time. **Is.** `common.is_name` and `common.NAME_RULE`, one pattern for all: a package's
name is the name its vendor gets.

| Where a name comes in | What happens |
|---|---|
| `--name` | usage error, exit 2, with the rule |
| the name derived from an address | the same, and "give another with --name"; the contract check fails with it |
| a registry on disk: its file's name and its `package` | the same, before anything changes, with how to remove it and add it again. `.vendored/remove` takes such a name, or nobody could follow that |
| a package after `:` in an address | as before (exit 1), by the shared rule |
| an `install.json` | it has no field for a name: `{vendor}` in it is the name already checked |

`.vendored/check` does not refuse one: it protects what is registered, whatever its name. `install-doc` takes the name of a
directory for a document's title and installs nothing.

**Tests**: `git-vendored/tests/test_vendor_name.py` (`test_a_name_that_is_given`, `test_a_name_from_an_address`,
`test_the_contract_check_says_it`, `test_a_registry_that_is_there`), `test_is_name` in `shared/tests/test_common.py`,
`test_a_package_refused` in `git-docs/tests/test_config.py`.

## 4. Two helpers of one name are one helper

**Was.** `_auth_header`, `_auth_env` and `_git_env` in the installer, two of them used by `remove` too, beside
`common.token_git_env`; `GIT_CONFIG_COUNT` counted a third time in `ci/check-upgrade`.

**Is.** One function in the installer, `git_env`: with a token it is `common.token_git_env`; without one it drops inherited
headers with `common.git_config_env` and leaves git's own credentials on, which is the retry after a refused header.
`remove` uses it. `Baseline.redirect` of `ci/check-upgrade` uses `common.git_config_env`; the check hands git no token, so
there is nothing there for `token_git_env`.

**The credential helper.** The shared environment turns helpers and askpass off for the command that has the token:

- a read refused with 403: as before, a second read with git's own credentials, and a notice
- a read answered 401: git asked the helper inside the first read and nobody was told that the token did not work. Now the
  first read fails, the second asks the helper, and the notice is printed. It still installs
- a push (`--pr`) with a `CICD_WRITE_TOKEN` answered 401: git asked the helper and pushed as whoever that is, whose push may
  start no checks. Now it fails. Reads fall back, pushes do not

**Tests**: `test_a_token_that_is_not_known_falls_back_and_says_so` and `test_a_push_does_not_fall_back`, beside the tests of
the retry, which are unchanged, in `git-vendored/tests/test_refused_header.py`; `test_with_a_token_it_is_the_shared_environment`
in `test_install.py`; `test_the_redirect_adds_to_the_git_configuration_given` in `ci/tests/test_units.py`.

**The guard**: `test_one_name_is_one_helper` in `shared/tests/test_loading.py`, over the four tools, git-vendored's programs,
the adapters, `ci/check-upgrade` and `common.py`; a leading `_` does not count. An entry that excuses nothing fails too.

Fixed:

- `format_version` (git-semver, check-upgrade): in `common.py`, given the three numbers as `parse_version` returns them
- `parse_version` of check-upgrade also took a `v` and white space, unlike the shared one of that name, which it calls: it is
  `read_v`

Listed, 24 names:

| Name | Why each has its own |
|---|---|
| `main`, `build_parser`, `run`, `cmd_docs`, `load_config` | each program's own start, command line, work, reference and fields |
| `hide` | `redact` with the tokens that this program may hold |
| `host_adapter` | `Adapters` with this tool's config and its own error |
| `say` | the workspace step's lines begin with its name; git-semver's and the installer's differ in whose runner they ask |
| `default_branch` | each asks its own config first, with its own token |
| `help_epilog` | the installer's names the options of its other commands |
| `github_words` | a file of each of two interfaces: git-cicd's runner and the shared one |
| `parse_labels`, `ruling_labels` | git-semver writes the file and refuses more; check-upgrade never takes its expectation from the tool it checks |
| `read_registry`, `read_manifest`, `read_text`, `tracked_files` | `check` reads them at a commit too |
| `read_json`, `read_version`, `run_git` | what a failure is differs: an error's text, None, an exception, joined output |
| `run_command`, `refuse`, `result_line`, `same` | one word for two things |

## 5. The host adapter is given what it uses

| Function | Was given | Is given |
|---|---|---|
| `has_page`, `make_page` | address, tag | address, tag, token |
| `open_request` | title, text, branch, into, token | address, title, text, branch, into, token |
| `update_request` | branch, title, text, token | address, branch, title, text, token |

- `_gh` takes the variables gh would look in for a token, a repository or a host out of its environment, and gives it the
  token under one name. Its fall-back is gone; `gh pr create` and `gh pr edit` have `--repo`. Only the function `tokens`
  reads a token, and it is the caller that asks it.
- **An empty token** is still possible: on a person's machine with none set, gh uses the login it keeps itself
  (`gh auth login`), as before. That is gh's own store, not the environment or the directory.
- `git-semver release` passes the shell's token, else the run's: gh's own order until now. The installer passes
  `CICD_WRITE_TOKEN`, else the run's, else the shell's, which gh found itself until now; `remove` always has the first.
- The interface: git-cicd's `INTERFACE` does not have these four functions, since it calls none of them; the `HOST_NEEDS` of
  git-semver and git-vendored name them and what for, and not their arguments. So the signatures are in the adapter's
  docstrings, which are changed, and `test_the_stand_in_refuses_a_call_without_what_is_promised` compares the number of
  arguments of the real adapter and the stand-in. `HOST_NEEDS` of git-semver says that `tokens` is used for the page.
- The stand-in `shared/tests/stand_ins/hosts/forge.example.py` ends a call without a token or an address that is promised with
  an AssertionError, in all its functions that take one. Its docstring says what it proves and what not.
- **Left as they are**: `merge_request` (address, token) fits already; `start`, `read`, `set_status`, `has_request` and `role`
  take the repository's path first and the token, as (name, value), last; `request` has its token before an optional body;
  `credentials`, `header_key`, `repository_url`, `repository_path`, `tokens`, `identity`, `branch_files`, `request_words`,
  `refusal` and `status` take one thing or none of the two.

**Tests**: in `shared/tests/test_github.py` `test_a_pull_request`, `test_a_release_page` and
`test_another_instance_is_asked_itself`, where every variable gh looks in is set and none reaches it; in
`shared/tests/test_adapters.py` the one named above; in `git-vendored/tests/test_adapters.py`
`test_a_stand_in_carries_an_update_the_check_and_a_removal`, `test_a_stand_in_updates_the_request_that_is_open` and
`test_without_a_write_token_the_hosts_own_is_given`; in git-semver `test_a_stand_in_carries_a_pushed_bump_and_a_release` and
`test_a_release_page_is_made_with_the_hosts_token`.

git-vendored's tests have repositories whose origin is a path and stands for one on github.com. Its `conftest.py` now says
which: `https://github.com/o/r`.

## What changes for a consumer

- git-vendored: a vendor's name outside the rule is refused where it was accepted, also one that is registered: until it is
  removed and added again, no install runs in that repository.
- git-vendored: a notice where git's helper silently stood in for an unknown token, and a failed `--pr` push where it did so
  for `CICD_WRITE_TOKEN`.
- git-vendored: a pull request goes to the repository of `origin`'s address. gh chose from the directory's remotes, which in a
  fork's checkout with a second remote could be the original. An origin that is a path on an instance named by `host` has no
  repository to open one in, and the error says so.
- git-docs: the words of one error. git-semver and git-cicd: nothing.
