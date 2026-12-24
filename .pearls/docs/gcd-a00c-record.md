# gcd-a00c: git-vendored and the install scripts, old layouts out, contradictions fixed

The record of gcd-a00c. Versions: git-vendored 0.9.0, git-cicd 0.17.0, git-semver 0.7.7.

## Line counts

| File | Before | After |
|---|---|---|
| `git-vendored/templates/install` | 4119 | 3711 |
| `git-vendored/ci/check-install.sh` | 1591 | 1426 |
| `git-vendored/templates/remove` | 849 | 842 |
| `git-vendored/install.sh` | 548 | 468 |
| `git-cicd/install.sh` | 243 | 233 |
| `git-semver/install.sh` | 162 | 157 |

## `_maybe_reexec` / `--post-install-only`: removed

Nobody but this repository's own check needed it. It re-executed the `.vendored/install` on disk when the
running installer was another file and an install had just written a new one. A consumer runs the
installer in two ways, and it returned early in both:

- `.vendored/install` itself (the `update-vendored` job, `install-vendored.yml`, a person): the running
  file is the one on disk;
- the target version's installer, from its checkout, started by the handover: `GIT_VENDORED_HANDOVER` is set.

What reached it was `git-vendored/templates/install` run from this checkout, by the cases `override` and
`regenerate` (and the two removed `regenerate-` cases) of `check-install.sh`. Those two now run
`.vendored/install`, as a consumer does, and go through the handover. `ci/check-upgrade` and
`ci/check-installed-tools.sh` always ran `.vendored/install`.

## Removed

From `templates/install`:

- `.vendored/config.json` as a registry: `migrate_config`, `_should_migrate_config`, the fallback of
  `load_config`, the read of it on the add path, `_clean_legacy_entry`, its part of `_shipped_registry` and of
  the snapshot a failed install restores, `save_config` and `delete_vendor_config` (no caller).
- The merge of `.<vendor>/config.json`: `migrate_project_configs`, `_should_migrate_project_configs`.
- `get_current_version`, the version guess for v1 vendors; the manifest's `.version` is the version.
- `_vendor` and a top-level `repo` in `.vendored/configs/<vendor>.json` as registrations
  (`_extract_vendor_registry`, and the same two in the handover's `_hv_registry`), and the stripping of
  registry fields from a config's top level, which served only that form.
- `_maybe_reexec`, `_coordinator_hash`, `_file_hash`, `--post-install-only` and its plumbing.
- `GIT_VENDORED_NO_REGENERATE` (from `templates/remove` and `contract.json` too).

From the install scripts:

- All three: the branch for git-vendored before 0.4.0 (`VENDOR_REF=v<tag>`).
- `git-vendored/install.sh`: the creation of `.vendored/config.json` (and `templates/config.json`, which only it
  read), three of the four places a registration was read from, and the clean-up of `.vendored/add`,
  `.vendored/update` and `.vendored/.version` (the last also as a sign of an earlier install).
- `git-semver/install.sh`: the clean-up of `bump-and-release` and `semver`.
- `git-cicd/install.sh`: the clean-up of `templates/workflow.yml`; the root tag for a bare version; installing
  from another package's tag with a warning.

From `check-install.sh`, with the claim no longer proved on the real path:

- `regenerate-control`: that without the regeneration `git-cicd verify` fails after the same update. The case
  existed to prove the switch's effect. `regenerate` still asserts that the update changed the workflow, that
  the change is in the commit and that `verify` passes.
- `regenerate-old-limit`: that an adopter whose include line has the limit from before git-vendored 0.6.0 gets
  the update installed, a failing run naming `CICD_READ_TOKEN`, and a clean state after widening the line. The
  general behaviour, a failing generate named in the pull request and a non-zero exit, stays proved by
  `tests/test_regenerate_workflows.py`.
- `registry-protected`: that an update replaces medici's old `protected` (`.github/**`) by what git-vendored
  declares, once, leaving a generated workflow editable. `declare_protected` stays and is proved by
  `tests/test_declared_protected.py` and `tests/bats/install.bats`.

The documents lost the sentences about all this, `README.md`'s section "From v1 to v2" among them: its steps
were the removed clean-ups and migration.

## Decided

- **A `config.json` that lists vendors** is one more state of `refuse_unsupported`, so it is refused in the
  same line, with the same remedy, as 0.8.0's other old states, whatever the target; `install.sh` refuses it
  too. A file with no vendors, or that is not JSON, is ignored.
- **The `.vendored/config.json` entry of git-vendored's `allowed` list** is no longer written by a bootstrap. It let
  a repository edit its settings in a file that now has none, and an ordinary pull request listing vendors
  there would stop every later install. Existing registries keep theirs (git-vendored's updates never touch
  `allowed`), which is useful: it lets those repositories delete the empty file in an ordinary pull request.
- **`_vendor`** is only the way a package's `install.sh` hands its registry over: the installer takes a block
  written during that install and moves it to the `.registry` file. A block already there registers nothing.
- **One token rule: `GITHUB_TOKEN`, then `GH_TOKEN`**, the installer's own order for a public vendor
  (`get_auth_token`), which `git-vendored/install.sh` already used.
- **`--pr` with HEAD detached is refused** before anything changes, as `remove --pr` is: there is no branch to
  open the pull request into. The `update-vendored` job and `install-vendored.yml` check out a branch.
- **`check-vendor-contract`'s sandbox** is made with `git init`.

## Kept

- `declare_protected`: an update still corrects `protected` when a repository drops one of the two workflows.
- The version as `install.sh`'s first argument beside `VENDOR_REF`: the bootstrap uses it.
- `find_new_entry`: a vendor's installer may name its config other than the vendor name given.

## Found and left

- `templates/check`, `remove`, `audit` and `feedback` still read a registry from `_vendor`, a top-level `repo` and
  `.vendored/config.json`. The issue names the installer and `install.sh` only. With the installer refusing or
  ignoring those forms, the fallbacks look removable the same way; `check` also reads them at a pull request's
  base. The comment at the top of `templates/github/workflows/check-vendor.yml` goes with them.
- `git-cicd/install.sh` does not refuse a `VENDOR_PACKAGE` naming another package, as the other two do.
- `tests/test_installer.py` mostly tests a copy of `install.sh` written in the test, not the script; the bats
  tests cover the script itself.
- `README.md` "Upgrading to 0.6.0" and most of `docs/vendor-install-dir-guide.md` describe old moves; left to the
  unit that rewrites the documents.

## Checks

Tests added: `tests/test_pull_request_base.py` (the pull request goes into the branch the run started from; a
refused one names it; a detached HEAD is refused), and in `tests/test_check_vendor_contract.py`
`test_package_whose_installer_needs_a_git_repository`.

Run on the pushed commit 3272626, in the implementing session, without a token:

- `git-vendored/ci/check-install.sh`: passed, every case (the anonymous run only).
- `check-upgrade`: `ci/check-upgrade` passed on both baselines, `ci/check-installed-tools.sh` passed (56 tests).
- `git-vendored/check-vendor-contract mangimangi/git-cicd:git-cicd`: 8 of 8 checks passed.
- `ci/test.sh` for each suite: `git-vendored`, `git-semver` and `ci` passed; `git-cicd` had two failures in
  `test_install.py`, tests of the removed root tag and `workflow.yml` clean-up, corrected before that commit; run again, it passes.
