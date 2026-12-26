# gcd-b789: one source for the helpers the tools repeat

The record of gcd-b789. Versions: git-cicd 0.30.0, git-vendored 0.17.0, git-semver 0.16.0, git-docs 0.6.0. "Before" is
the target branch, 507063c.

## The count

Over the twelve Python programs and adapters: `git-cicd/git-cicd`, its two adapters, `git-semver`, `git-docs`, the five
of git-vendored that are Python, `check-vendor-contract` and `ci/check-upgrade`. A helper is a function or class at the
top of a file; two are the same when their syntax trees are, without docstrings and layout. The same body under two
names counts too. A constant is counted with the helper that needs it.

| | Before | After |
|---|---|---|
| the same body in two or more programs | 23 | 6, all host pieces (and the loader) |
| of these, moved | 17 | |
| the same work, written differently | 2 | 0 |
| one name, with or without a leading `_`, whose copies are not all the same | 41 | 36 |

The five names that left the last row are the two written differently, and `git`, `help_epilog` and `norm`: of each the
equal copies moved, and one other helper of that name stayed. All 36 are in the two sections on what stayed.

`shared/tests/test_loading.py` keeps it so: it fails when a second program defines the same function or class.

## What moved

In `shared/common.py`. A tool keeps the name it had, bound at its top; five lost the underscore in the shared file.

| Helper | Was in |
|---|---|
| `ConfigError`, `repo_root`, `git`, `git_config_env`, `remote_location` (with its two patterns), `shown_url` | git-cicd, git-docs |
| `_norm`, `_is_str_list`, `_is_count`, `_check_relpath`, `_git_out` | git-cicd, git-docs |
| `UsageError` | git-cicd, git-docs, ci/check-upgrade |
| `HelpFormatter`, `man_sections`, `command_helps`, with `MAN_SECTIONS` and `HELP_WIDTH` | git-cicd, git-semver, git-docs |
| `help_epilog` | git-semver, git-docs (and git-cicd, see below) |
| `git(…, env=)`, called `_git` in one | git-vendored's `remove`, `update-vendored-workspace` |
| `compile_pattern` | git-cicd, git-vendored's `install` |
| `format_tag` | git-semver, ci/check-upgrade |

The 17 and the two that were written differently are 18 here: `git` was two, the pair with `cwd` and `check` and the
pair with `env`.

| Program | Lines before | Lines after |
|---|---|---|
| `git-cicd/git-cicd` | 5453 | 5306 |
| `git-docs/git-docs` | 2026 | 1921 |
| `git-semver/git-semver` | 2080 | 2057 |
| `git-vendored/templates/install` | 3335 | 3353 |
| `git-vendored/templates/remove` | 493 | 488 |
| `git-vendored/templates/update-vendored-workspace` | 305 | 335 |
| `ci/check-upgrade` | 1574 | 1600 |
| `shared/common.py` | | 204 |

The loader with its comment is about 35 lines in each of six programs. `install`,
`update-vendored-workspace` and `check-upgrade` are longer for one or two helpers each: they gain one source, not fewer
lines.

## What was unified

| Helper | The difference | Why nothing depends on it |
|---|---|---|
| `compile_pattern` | git-cicd's walks the pattern by character and keeps its own cache; `install`'s splits it with a regex under `lru_cache`. The second is kept | both give the same regex, character for character, for each of the 97,656 patterns of up to seven characters from `*`, `/`, `?`, `a`, `.` |
| `format_tag` | an `if` with two returns; one conditional expression | the same two results; an empty subdirectory is the root in both |
| `git` | two take `cwd` and `check`, two take `env` | the shared one takes all three, each with the default it had |
| `help_epilog` | the same in git-semver and git-docs, reading the tables of the tool; git-cicd's calls a function for the first | the tables are arguments now: a shared file reads nothing of its tool |

## What stayed for the next unit: host pieces

- The same in two or more: `github_credentials` (four), `github_identity`, `github_in_run`, `github_annotation`
  (git-semver, `install`), `_basic` and `token_git_env` (git-cicd, git-docs). The last two name no host, but exist to
  hand a token to one. `TOKEN_SCHEMES`, `GITHUB_HOST` and `HOSTS` go with them.
- Alike and not the same: `host_adapter` (git-cicd's loads a file, the others look in a table; an unknown host gets the
  first), `say` (git-semver's asks every host whether this is its run, `install`'s one), `_basic` in `install` and
  `basic_auth` in git-semver (other arguments), `token_git_env` in git-semver (its own key, and it replaces
  `GIT_CONFIG_COUNT`), `get_auth_token`, `github_open_request` and `github_words` (other questions under one name), and
  what keeps a token out of a text: `redact` (git-cicd's the values of named variables, git-semver's one token with its
  header form, a method in check-upgrade) and `scrub` (git-cicd's one variable's value, `update-vendored-workspace`'s
  two with their header forms, `install`'s `_scrub` one token, its header form for every host, and spaces around the
  text).

## What stayed for a decision: the behaviour differs

| Helper | Where | The difference |
|---|---|---|
| path patterns: `matches_pattern` | git-semver | `**` is a prefix and a suffix, the suffix also tried on the file's name alone; `[…]` is a set |
| `glob_match` | git-cicd | `fnmatch` by segment, no `**`, `[…]` is a set |
| `match_any`, `matches_any_pattern` | git-cicd, `install`, `check` | arguments in another order; `check` calls `install`'s |
| `_check_file` | git-cicd, git-docs | git-cicd's file must also be executable |
| `load_config` | all four | git-cicd's keeps the path and git-docs's does not, each around its own validation; git-semver's has other errors; `install`'s reads registries |
| `default_branch` | git-cicd, git-semver, git-docs | git-cicd's may read another repository with a token; git-semver's reads the config first and never the address; the errors |
| `git` | git-semver | raises `SemverError` unless told not to |
| `_git_quiet` | `install` | takes a whole command, `git` included |
| `_read_json` | git-docs, `install` | returns errors; returns nothing for a file that is missing or broken |
| `read_version` | git-cicd (`_read_version`), git-semver, git-docs | git-cicd's takes the first line, and nothing for a path outside the repository or a file it cannot read; git-semver's takes the whole text and raises without a file; git-docs's wants exactly one line and returns errors |
| `parse_version` | git-semver, `install` (`_parse_version`), check-upgrade | git-semver's raises on anything but `X.Y.Z`; `install`'s takes any number of parts and gives nothing for the rest; check-upgrade's allows a `v` and spaces around it |
| `format_version` | git-semver, check-upgrade | three arguments, or one tuple |
| `parse_labels` | git-semver, `install`, check-upgrade | git-semver's checks each tag and label and raises; `install`'s returns the reason; check-upgrade's raises `ValueError` |
| `ruling_labels` | `install`, check-upgrade | the labels, or their names |
| `read_registry` | `install`, `check` (`_read_registry`) | `install`'s reads the disk and raises on broken JSON; `check`'s can read a commit or the index, and gives `{}` for what is no JSON object |
| `read_manifest` | `install`, `check` | `check`'s can read a commit or the index |
| `get_changed_files` | git-semver, `check` | from a commit to HEAD, the first commit included; `check`'s counts what the branch's own commits touched and still differs, and exits 1 when git fails |
| `tracked_files` | git-cicd, `check` | git-cicd's reads the index, any file name, and raises when git fails; `check`'s reads a commit too, and takes a failure for no files |
| `load_installer`, `installer` | `check`, `remove`, `update-vendored-workspace` | when it cannot be read, `check` and `remove` print different words and exit 1, `update-vendored-workspace` raises its usage error (exit 2); that one does not keep Python from writing bytecode, the others do; `check`'s loads once, when first asked |
| `md_table` | git-cicd, `audit` | git-cicd's escapes a bar in a cell and joins its lines; `audit`'s writes the cell as it is |
| `md_code` | git-cicd (`_md_code`), `audit` | git-cicd's escapes through `_md` and makes the fence longer than any in the text; `audit`'s escapes the bar only, with a fence of one backtick, or of two when the text has one |
| `write_documents`, `write_document` | git-cicd, `audit` | many documents and one; `audit`'s keeps the body as it is, prints the error and exits 2 |
| `refuse` | `install`, `remove` (`_refuse`) | `install`'s indents the details and raises `VendorRefused`; `remove`'s says that nothing was changed and exits 1 |
| `read_vendors`, `load_config` | `check`, `install` | the same list, `check`'s also at a commit, through the two `read_registry` |
| `cmd_docs` | git-cicd, git-semver, git-docs | the error's class and the return value; git-cicd's writes other documents |
| `help_epilog` | `install` | a text of its own |
| `result_line`, `run` and the class `Run`, `_result` and the class `Result`, `_same`, `_value`, `build_parser`, `main`, `cmd_check`, `norm` (a path in the shared file, a URL in `update-vendored-workspace`) | two or more | other work under one name |

Two more kinds are not helpers and stay where they are. **Exceptions of one docstring** (`SemverError`, `PublishError`,
`FetchError`, `StartError`, `RunError`, `Usage`, `_GitHubUnknown`) have the same empty body, but each is told from the others by its
class. **Constants with the same value** (`READ_TOKEN_ENV`, `START_TOKEN_ENV`, `TARGET_ENV`, `LABELS_FILE`,
`LABELS_FORMAT`, `RULES_OUT`, `EXIT_USAGE`, and within git-vendored `CONFIGS_DIR`, `MANIFESTS_DIR`, `INSTALLER_PATH` and
two branch names) are names of formats and variables the tools meet through, documented as such; no moved helper reads
one. `PACKAGE_NAME_RE` is not the same: git-docs's also takes a name with a line break after it.

## The loader

`load_common(copy, source)`, 21 lines, the same in each of the six programs that have it. A test compares them. It runs
the file's text in a new module, as git-cicd loads an adapter: no bytecode, no `sys.path`, nothing in `sys.modules`.

| Program | Its copy, from its own directory | In the source |
|---|---|---|
| `git-cicd`, `git-semver`, `git-docs` | `common.py` | `../shared/common.py` |
| `.vendored/install` | `pkg/git-vendored/common.py` | `../../shared/common.py` |
| `update-vendored-workspace` | `common.py` | `../../shared/common.py` |
| `ci/check-upgrade` | not installed | `../shared/common.py` |

- **git-vendored's copy is `.vendored/pkg/git-vendored/common.py`.** `to` permits a vendor its own directory, and
  git-vendored four files beside it, by name: a `.vendored/common.py` would need a fifth exception in the installer, and
  0.16.0, which installs this release in part, does not have it. `install` finds `install.schema` there in the same way.
- **`remove` takes `git` from `install`**, which it has always loaded whole and which holds the shared helpers already.
  A loader of its own would be a function copied from the installer, which a test of `remove` forbids.
- **`check`, `audit` and `check-vendor-contract` load nothing.** They repeat no helper that moved. `check` asks
  `install`, as before.
- **From an install, only the copy is looked for.** `../../shared/common.py` from `.vendored/install` is a directory
  beside the repository, which could hold anything. A path with `.vendored` in it is an install.
- **Without the file: one line on stderr and exit code 2**, the same in every tool, since the loader is the same. 1 is
  an answer in several of them: `git-semver check` says "no bump is needed" with it, `.vendored/check` "a protected file
  was changed". 2 is what they give for a command or a config that cannot be used. A file that is no Python ends so too.
- An update hands over to the new installer in a whole checkout of the source, where it reads `shared/common.py`.

## Versions and jobs

`shared/common.py` is in the `files` of the four packages in `.vendored/configs/git-semver.json`, so a change to it
fails `check-version` until all four are raised. It is in the `paths` of the four `test-` jobs, `check-install`,
`check-upgrade` and `publish-docs`; `test-ci` has `shared/**`. The generated workflows did not change.

`shared/tests/` runs in the suite `ci` of `ci/test.sh`, after `ci/tests/`, with a gate of its own at 99% of
`shared/common.py`. A suite and a job of its own would have needed a machine and a setup for tests that take seconds,
and `test-ci` already runs on a change to any program the loader's tests read.

## Proofs

`ci/tests/test_install_and_update.py`, with the real packages of the working tree:

- **a first install** by the README's lines: git-vendored, then git-cicd, each with its copy, and both work;
- **an update from 0.16.0** (with git-cicd 0.29.0, git-docs 0.5.0, git-semver 0.15.0): `all` hands over, every package
  gets its copy, `.vendored/check` passes, a second update changes nothing;
- **0.16.0 itself installs** git-semver, git-docs or git-cicd alone, the first real use of `../`; the tool runs with its
  copy beside three packages that have none, so versions may be mixed;
- **an update of this repository**, and, as before, one from 0.15.0.

`shared/tests/test_loading.py` puts each program where its manifest says, with other `common.py` files around it: it
reads its own and none of those, and without its own it stops as described.

The `--help` of every command, and all that `docs` writes in the four tools, is byte for byte what it was.

Run on this change (the commit differs from the one tested in this record only):

| | |
|---|---|
| `ci/test.sh`, each suite | git-cicd 2189, git-vendored 1273, git-semver 536, git-docs 323, ci 222 and shared 57 tests passed, with the bats tests; every coverage gate met, `shared/common.py` at 100% |
| `ci/check-upgrade --local` | both baselines passed |
| `ci/check-installed-tools.sh` | the 170 marked tests passed with this change installed |
| `git-vendored/ci/check-install.sh` | every case of the anonymous run passed, from GitHub at the pushed commit. The run with a token was not made: there was none |

In the session's own environment the case `refused-header` of the last one fails, before this change as after it: a
credential helper in the global git config offers the session's token to the test's proxy. The run above is without it.

## Tests that changed

No expectation of behaviour changed.

- **Three lists of what an install writes** have the new file: `test_install.py` of git-cicd and of git-docs,
  `test_package_install.py` of git-semver.
- **Three lists that pin a job's `paths`** have it, as the brief asks of the jobs: `check-install` in
  `test_git_cicd_config.py` and `test_own_jobs.py`, `check-upgrade` in `test_own_jobs.py`, which also has two new rows
  for the shared files.
- **Patches of `subprocess.run` through `remove`** (`test_remove_pr.py`, `test_packages.py`,
  `test_regenerate_workflows.py`) name the installer's or the standard module: the same object, which `remove` itself no
  longer imports.
- **`test_the_core_reaches_an_adapter_through_the_loader_only`** (git-cicd) counts `exec(` in the core without
  `load_common`: what it asks is that no second place runs an adapter.
- **Fixtures that copy a tool or a package by hand** copy the shared file too: `conftest.py` of git-cicd and of
  git-vendored, and `test_own_jobs.py`, `test_install.py` (git-cicd, git-docs), `test_build.py`, `test_shipped_jobs.py`
  (git-semver, git-vendored), `test_check.py`, `test_docs.py`, `test_refused_header.py`, `test_unreadable_vendor.py`,
  `test_update_vendored_workspace.py`, `test_own_site.py`, `test_install_together.py`, `test_install_and_update.py`.