# gcd-7dec: the handover shares the installer's helpers

The record of gcd-7dec. Version: git-vendored 0.12.1. "Before" is `git-vendored/templates/install` of 0.12.0.

## Each pair, and which function remains

| Concern | Handover's, gone | Installer's, gone | The one that remains |
|---|---|---|---|
| Command line | `_hv_parse` | the parser inside `main`, the trimming in `run` | `parse_command_line` (with `argument_parser`, `apply_env_args`) |
| `owner/repo` to a URL | `_hv_url` | | `vendor_git_url` |
| Registry | `_hv_registry` | | `read_registry` |
| Installed version and commit | `_hv_read` | | `read_manifest_version`, `read_manifest_commit` |
| Token | `_hv_token` | | `get_auth_token`, new parameter `required` |
| Git's environment | `_hv_git_env` | | `_git_env` |
| A read, retried without the header | `_hv_read_git` | | the same function, named `read_git` |
| Scrubbing | `_hv_scrub`, `_hv_lines` | | `_scrub`, `label_lines` |
| Listing tags | in `_hv_resolve` | `list_tags`, `ls_remote_tags` | `ls_remote` |
| Fetching a commit | `_hv_fetch_commit` | the fetch in `resolve_override_ref` | `_fetch_commit` |
| Fetching a version | in `handover` | in `fetch_vendor` | `fetch_at` (a tag, or a commit through `_fetch_commit`) |
| Resolving a version | `_hv_resolve` | `vendor_override`, part of `resolve_version` | `look_up_version` |
| Naming the passed over versions | in `_hv_resolve` | | `_say_passed_over` |
| Refusing `--pr` under an override | `refuse_pr_while_overridden` | | `refuse_pr_under_override` |
| Splitting an address | in `override_matches` | | `parse_address` |

`look_up_version` returns the choice or what stands in its way, and prints nothing. `resolve_version` says it in an
install's words and `_handover_target` in the handover's, so each message is as it was.

The handover keeps `handover`, `_handover_target` and `_handover_failed`.

## Differences found, and their outcome

| Difference | Outcome |
|---|---|
| Without a read token, a private vendor stops an install; the handover went on with the run's token or none | Kept, as `required=False`. Stopping there would also stop the other vendors of an `all` run, which the target can update |
| The handover ignored options it does not know | Kept: `parse_command_line` returns them. The handover passes them on, `main` refuses them, or warns when it was handed over to |
| The handover's own messages, naming the bootstrap | Kept |
| It printed the bare version for one passed over, an install a package's full tag | Kept, by `_say_passed_over`'s `prefix` |
| A wrong command line (`--version` without a value, `--force=x`, a bad `VENDORED_PRIVATE`) was handed over, and the target refused it | Dropped: refused before anything is read, with the same message and exit code (2, or 1 for the variable) |
| It accepted `--version git-vendored/vX.Y.Z` | Dropped. Run on 0.12.0: it handed over, then the target said the version has no tag, exit 1. It is still exit 1, one step earlier, in the handover's words. No document names the form |
| It took any leading `v` off a named version, an install only in front of a version | Dropped: `bare_version` for both. A tag such as `vfoo` is found by its own name |
| A registry that is not JSON was no registry to the handover; `load_config` then stopped with the traceback | Dropped: the same traceback, from the handover |
| It took surrounding whitespace off a registry's `repo` | Dropped: no installer writes any |
| It read the files under `manifests/` ignoring errors | Dropped: a missing file is "none" in both; one that cannot be read stopped the run a moment later |
| An override's 40-digit commit was confirmed by a fetch without a checkout | Dropped: `_fetch_commit` also checks it out in the temporary directory |
| For a source without version tags the list of its packages came from the tags already read | `refuse_packages_only` lists them itself for both its callers: one more `git ls-remote`, only before that error |

Because it shares them, the handover no longer survives a fault in the command line, the registry's reading, git's reads
or the choice of a version; it did not survive one in the last two before either, except in listing tags. The test of a
broken installed installer breaks what runs after the handover.

**Compared.** Both installers were run on the same scratch repositories, 57 cases: `all`, by name and by address; named,
labelled and unknown versions; overrides; `--pr`; the variables; private, unreadable and broken registries. Output, exit
code and `git status` are equal but for the differences above. In one case git printed the two lines of its own message
in the other order.

## The protocol between two releases

As the comment above the handover in `templates/install` states it:

- Who hands over: the installed `.vendored/install`, when the run updates git-vendored (`all`, its name or its address)
  to another version. It reads `.vendored/manifests/git-vendored.registry` (`repo`, `package`, `private`), `.version`
  and `.commit`.
- Where the newer one is: the source's tag `<package>/vX.Y.Z` (`vX.Y.Z` without a package), or an override's commit,
  whole in a directory outside the repository; there the file `<package>/templates/install` (`templates/install`).
- How it is run: by the Python running the old one, in the repository's root, with the same arguments, word for word,
  and the same environment, plus `GIT_VENDORED_HANDOVER`, the version it is (an override's ref). Its output is the run's
  and its exit code the run's; its directory is removed then.
- What it does when `GIT_VENDORED_HANDOVER` is set and not empty: it does the whole run itself, git-vendored's own
  install included, and hands over to none; an option it does not know is ignored with a warning.

Both directions are tested. The previous release to this source: the new case `previous` of `ci/check-install.sh`
(the newest release, from GitHub), `check-upgrade` from both baselines, and
`test_the_previous_release_hands_over_to_this_source` (0.12.0 from this repository's history). This source to a later
one: `test_this_source_hands_over_to_a_later_release`, with a stand-in.

## The host line

`ALLOWED` in `git-vendored/tests/test_adapters.py` is empty, as gcd-bdaf left it, and the scan covers the handover. Only
the comment that explained why the handover needed no entry is gone.

## Also removed

- `validate_entry`: no caller but its tests. A vendor that registers nothing is registered by the installer.
- `resolve_version`'s `prefix`: only tests passed it. They pass `package`.
- `_for_package`: it hid a default argument.
- `overrides_value`, and the `name` parameters of `parse_labels` and `parse_overrides`: always the one constant.
- In `_add_from_checkout`, the branch for a missing name: its caller always gives one.
- `run`'s `parser`, and its check for a version that is `None`, which it never was.
- `_is_url`'s test for `://`, which has a `:`.
- `bump_on` in `.vendored/configs/git-semver.json`, the test that asked for it, and the `--no-commit` sentence in
  `AGENTS.md`.

`bump_on` stays in `ci/check-upgrade`: the baseline `previous` starts at git-semver 0.8.0, which refuses a config without
it. It can go when 0.9.0 is the release before the newest.

## Suspected and left

- `pick_version`: nothing in the file calls it; `check-vendor-contract` does.
- `download_and_run_install`'s defaults for `vendor_name`, `checkout` and `ref`: both callers pass all three; about 30
  tests rely on the defaults.
- `staged_workflow_files` tests that git's output is a string, which only a test's stand-in makes untrue. The same tests
  hold it.
- `_given` misses an abbreviated `--vers X`, so `VENDORED_VERSION` wins over it. Changing that is a change of behaviour.
- `get_pr_metadata` and `_pr_metadata`: one could be the other, but the split keeps the skipped vendors in one place.
- `find_new_entry` has one caller. It names what an installer that registers under another name does.
- The refusal of `.vendored/config.json` and of retired repositories: old installs, but a documented behaviour.

## Line count of `templates/install`, by section

| Before | Lines |
|---|---|
| Docstring, imports, constants | 139 |
| Adapters: the host | 82 |
| host adapter: GitHub | 143 |
| Config helpers | 81 |
| A vendor that cannot be read | 23 |
| Auth helpers | 42 |
| Git access | 169 |
| Vendor checkout | 142 |
| Version resolution | 262 |
| Manifest helpers | 112 |
| Package files | 44 |
| Install execution | 79 |
| Post-validation (add path) | 22 |
| Registry refresh (update path) | 140 |
| Core install logic | 293 |
| Output | 37 |
| PR creation | 501 |
| CLI | 478 |
| Handover to the target git-vendored | 422 |
| Labels and overrides | 230 |
| Overrides for one run (VENDORED_OVERRIDES) | 209 |
| **Total** | **3,650** |

| After | Lines |
|---|---|
| Docstring, imports, constants | 147 |
| Adapters: the host | 82 |
| host adapter: GitHub | 143 |
| The command line | 141 |
| Addresses | 89 |
| Registries | 83 |
| Manifests | 54 |
| Vendors that are not installed | 38 |
| Tokens | 49 |
| Git | 184 |
| Version numbers | 65 |
| Labels | 115 |
| Overrides | 171 |
| Choosing a version | 89 |
| Handover | 170 |
| Refused installs | 92 |
| Before anything changes | 185 |
| The version to install | 155 |
| The vendor's checkout | 142 |
| Running install.sh | 91 |
| After install.sh | 201 |
| Installing one vendor | 293 |
| git-cicd's workflows | 116 |
| Output | 55 |
| The pull request | 333 |
| The run | 184 |
| **Total** | **3,467** |
