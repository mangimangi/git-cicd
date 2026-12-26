# gcd-32ff: git-vendored: the audit goes, and its commands get a home

The record of gcd-32ff. Versions: git-vendored 0.20.0, git-semver 0.18.1, git-docs 0.7.3; git-cicd stays at 0.33.0 (only
pages under its `docs/` change, which its version does not cover). "Before" is `3e5cec5`.

Tests are named by file and function; without a directory they are in `git-vendored/tests/`.

## The five items

### 1. `.vendored/audit`'s config check is removed

**Done.** `templates/audit`, its entry in `install.json`, its page in `docs/layout.md`, `test_audit.py` and
`ci/tests/test_shipped_schemas.py` are gone.

**The copy `.vendored/manifests/<vendor>.schema` goes too: nothing else read it.** Looked at: the installer (wrote it),
`check` (protected it by name), `remove` (deleted it), the three other tools, the shipped jobs and their scripts,
`ci/`, and this repository's `git-docs.json`, which names the schemas at their source, `git-*/templates/*.schema`.
`check` no longer names it; a copy that is still there is protected because the vendor's list of files has it. `remove`
still deletes one, for a vendor that has not been updated since.

**The update removes both.**

- `.vendored/audit` as any file no longer shipped. The copy is not such a file for the installer (it leaves
  `manifests/` alone there), so `install_from` deletes it by name.
- A vendor that is at its newest version is not installed again, so its copy would have stayed for as long as it
  releases nothing. `tidy_manifest` (was `drop_missing_from_manifest`), which already ran for such a vendor, deletes it
  and takes it off the list.
- A run for git-vendored alone leaves the copies of the others: `check` refuses a change of their files on the branch of
  that update. The next run for `all` deletes them.

**`config.schema` of `install.json` is kept.** Its uses:

- `install-doc` prints it ("Its schema"), and item 2 asks for the same bytes;
- an install and the contract check refuse a file there that is no JSON Schema, and item 3 keeps every check;
- without the field in `install.schema`, every released version of git-cicd, git-semver and git-docs, and of any other
  vendor that names its schema, would be refused as having an unknown field.

So no other `install.json` changes. The field's description in `install.schema` says what is left.

**Tests.** `test_audit_removed.py`: `test_an_update_removes_the_audit_and_every_schema_copy` (from the real 0.19.0, with
a second vendor that is current: both gone, `check` passes, a second run changes nothing),
`test_an_update_of_git_vendored_alone_and_back`. `test_install_json.py`:
`test_a_vendor_that_is_current_is_left_as_an_install_would`, `test_files_config_and_registry`,
`test_an_update_keeps_what_is_the_repositorys`. `test_removed_features.py`:
`test_an_update_removes_the_installed_feedback` (from the real 0.8.0).

### 2. `docs` and `install-doc` are commands of the installer

**Done.** `.vendored/install docs <directory>`, `.vendored/install install-doc <install.json> <directory>`, in a
checkout `git-vendored/templates/install …`. They run before the adapters are checked and before the handover, and read
no token to use it and no network. Changed with them: `git-docs.json`, `AGENTS.md`, the README, git-docs's
`docs/site.md`.

**The handover.** Its contract is unchanged, and the commands cannot meet it:

- *An older installer that is given a new command* reads the first word as a vendor's name and refuses the second as an
  unknown argument (exit 2). It hands over only for `all`, `git-vendored` or git-vendored's address, so never here.
- *This installer handed an older one's command line*: the line names one of those three, so its first word is no
  command. Besides, while `GIT_VENDORED_HANDOVER` is set no command is looked for: such a run is always an install.
  Options it does not know are ignored with a warning, as before.
- *A vendor that is registered as `docs`, `install-doc` or `check-vendor-contract`* is still updated by its name alone or
  with options. The command is meant when an argument follows, which was an error before.

**Tests.** `test_docs.py` (the page, both commands, what is refused); `test_audit_removed.py`:
`test_the_older_installer_does_not_hand_a_new_command_over`; `test_check_vendor_contract.py`:
`test_a_command_and_a_vendor_of_that_name`; `test_removed_features.py`: `TestUnknownOptions`;
`ci/tests/test_own_site.py`.

### 3. The contract check is a command of the installer

**Done**: `.vendored/install check-vendor-contract <address> [--version <version>]`.

**The word** is the one it had. `check-vendor` is two letters from `check-vendored`, the job here and in the README that
runs `.vendored/check`, the very thing it must not be read as. The full word names what is checked, is known from the
changelog and is the job's name, which therefore stays.

**Kept**: the eight checks in their order and words, and the exit codes 0, 1 and 2. Labels and overrides are still not
consulted. **Gone**: its loader; its token order, now the installer's `read_token() or public_token(repo)`; its result
class, now a list and a function of five lines; its own version picking, now `choose_version` called directly.

`git-vendored/check-vendor-contract` is deleted. `ci/check-vendor-contract.sh` stays, as the call: a job's step gets its
inputs as variables, and something has to make arguments of them. The job runs the source, as it did.

**Documented** in `docs/writing-a-vendor.md`, "3. Check it": the commands, a table of the checks, the exit codes, how to
run it from a clone, and that it is not `.vendored/check`.

**Tests.** `test_check_vendor_contract.py` (the version, the token, the command line, each failure, packages, and
`test_what_passes_is_installed_at_the_same_version`); `test_adapters.py`: `test_the_contract_check_names_the_file`;
`test_tokens_hidden.py`; `bats/ci-check-vendor-contract.bats` (the job's script).

### 4. One way to load the installer

**Done**: `load_installer(path)`, the same lines in `check`, `remove` and `update-vendored-workspace`. When the installer
is not there or cannot be parsed: `error: <command> cannot read the installer <path>: <why>` and exit code 2, as
`load_common` has it. Before, there were three wordings, with 1, 1 and 2.

**Not a function of `shared/common.py`.** `check` and `remove` get that file through the installer. To take the loader
from it they would first need `load_common`, 21 lines each, to save 16. It would also put a function only
git-vendored uses into the copy of all four packages, and raise the version of each.

It reads the text and runs it, as `load_common` does, so it writes no `__pycache__` and `importlib` is not needed.

**Tests.** `shared/tests/test_loading.py`: `test_one_way_to_load_the_installer` (the same source in the three, and no
other way), `test_no_helper_is_written_twice`. `test_common.py`:
`test_a_command_without_the_installer_says_so_and_exits_2`, `test_the_same_when_it_is_run`.

### 5. The help

**Done**: `install` with its three commands, `check`, `remove` and `update-vendored-workspace` take `common.help_epilog`
and, where argparse is used, `common.HelpFormatter`. No output loses anything: some lines break elsewhere. Three texts
changed with what they describe: `install` no longer names the schema copies and `audit`, `check` and
`update-vendored-workspace` say that 2 is also a missing or broken file of git-vendored.

**Tests.** `test_docs.py`: `test_the_page_holds_every_commands_help`,
`test_the_page_has_every_program_that_is_installed`.

## What an installed repository notices

| Loses | Instead |
|---|---|
| `.vendored/audit` and its config check | each tool checks its own config, in full |
| `.vendored/manifests/<vendor>.schema` | the schema at its publisher; git-docs reads it there |
| `.vendored/audit docs`, `.vendored/audit install-doc` | `.vendored/install docs`, `.vendored/install install-doc` |
| exit code 1 of `check` and `remove` without the installer | 2 |

**Gains**: `.vendored/install check-vendor-contract`.

One limit: an installer of 0.20.0 *run from a checkout* cannot install git-vendored 0.19.0 or older, since those ship
`.vendored/audit`, which is no longer a file git-vendored may write. An installed 0.20.0 goes back with `--version`,
because the older version does that run (tested). The contract check fails for git-vendored 0.19.0 for the same reason.

## The site, before and after

Built twice with the source `git-docs build --out`, from `3e5cec5` and from this change, and compared with `diff -r`.
The installed git-docs 0.7.2 builds the same bytes from this change as the source does.

41 pages differ, 29 of them in version numbers alone (each page shows its package's). With the numbers masked, 12 are
left:

- **The generated pages.** `git-vendored-commands`: the sections `audit` and `check-vendor-contract` are gone,
  `install docs`, `install install-doc` and `install check-vendor-contract` are new, `install` names them, and the FILES
  and EXIT STATUS sections differ as item 5 says. `git-vendored-install`: the row of `templates/audit` is gone. The
  `-install` pages of the other three packages, and every `-jobs`, `-requires` and rules page: no difference.
- **The written pages** this change edits: git-cicd's `config`, `installing` and `shipping-a-job`, git-docs's `site`,
  git-semver's `config`, and git-vendored's README, `layout`, `tokens`, `writing-a-vendor` and `index`.

`install-doc` alone, given the four `install.json` of before: the old `audit install-doc` and the new
`install install-doc` write the same bytes (`diff -r`).

## Lines

| Program | Before | After |
|---|---|---|
| `templates/audit` | 438 | 0 |
| `check-vendor-contract` | 270 | 0 |
| `ci/check-vendor-contract.sh` | 23 | 19 |
| `templates/install` | 3264 | 3563 |
| `templates/check` | 586 | 576 |
| `templates/remove` | 495 | 491 |
| `templates/update-vendored-workspace` | 340 | 348 |
| Together | 5416 | 4997 |

## Proofs

Run on this change's tree, with Python 3.11.

- **Suites**, `ci/test.sh` with its coverage gate, all pass: git-vendored 1302 pytest and 214 bats tests, 100% of each of
  its four programs; git-cicd 2333; git-semver 588; git-docs 370; ci 221, with 186 of `shared/`.
- **`ci/check-upgrade --local`**: both baselines, `released` and `previous`. **`ci/check-installed-tools.sh`**: passes.
- **`git-vendored/ci/check-install.sh`**, without a token, against GitHub: its 18 cases pass. It was run with a global git
  config without a credential helper. With the helper of the machine it ran on, the case `refused-header` fails, on
  `3e5cec5` as on this change: that helper answers before the case's own.
- **An update in a scratch repository** with the four released versions (0.33.0, 0.19.0, 0.18.0, 0.7.2): one
  `.vendored/install all` left neither `.vendored/audit` nor any of the four schema copies, git-cicd's among them, which
  was current and not installed again. `.vendored/check --base main` passed on `chore/install-vendors`, and a second
  `all` changed nothing.
- **The contract check, old program and new command**, on a clone of this repository with the packages tagged at this
  change: the same output and exit code for the four packages (0), for a version that has no tag, a package that does
  not exist and the repository without a package (1). They differ for git-vendored 0.19.0 alone, as said above. The job's
  script, given `mangimangi/git-cicd:git-semver`, passes against GitHub.

## Found and left

- `remove` lists a file twice when the vendor's list names it and it is one of the manifests, as a leftover schema copy
  is. It is deleted once; the count of files in the question is one too high. It was so before.
- `check` accepts `tidy_manifest`'s changes on `chore/install-vendors` and, for the vendor itself, on its own branch. A
  run for `all` that finds only current vendors changes files and opens no pull request, as it did for a listed file
  that was gone: the change is made again by the next run that installs something.
