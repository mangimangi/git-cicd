# gcd-1342: git-vendored, four unused features removed

The record of gcd-1342. Version: git-vendored 0.10.0.

## Line counts

| File | Before | After |
|---|---|---|
| `git-vendored/templates/install` | 3711 | 3443 |
| `git-vendored/templates/remove` | 842 | 802 |
| `git-vendored/templates/check` | 730 | 726 |
| `git-vendored/templates/feedback` | 193 | gone |

## Decided: what is left of a removed feature is ignored

A registry that still carries `dogfood`, `support` or `dependency_mode`, and a vendor that ships `deps.json` or
`hooks/post-install.sh`, are ignored, the same for all four, because refusing would keep code that knows the removed
names, for something no registry sets and no vendor ships.

It is the rule for unknown fields, unchanged:

- The three fields are in neither of the installer's two sets now, so `.vendored/check` treats a change to one as it
  does any unknown field: protected. `dependency_mode` was the repository's own, and is not any more.
- An add never writes them, and an update of a vendor that ships its registry drops them. An update of a vendor that
  ships none keeps the registry file byte for byte, as before.
- `deps.json` is not read, and `hooks/post-install.sh` is a file like any other the vendor installs: never run.

`tests/test_removed_features.py` (`test_what_is_left_of_each_feature_is_ignored`) proves it on an add and an update.

## Removed

- `dogfood`: the field and its branches in `templates/install`; every vendor is given `.vendored/pkg/<vendor>/`.
  The comment naming a `dogfood.yml` caller in `install-vendored.yml`.
- `support`, `templates/feedback`, its installation, tests and documents.
- `run_post_install_hook`, the `.post-installed` stamp, its protection in `check` and its deletion in `remove`.
- `write_deps`, `read_deps`, `download_deps`, `check_deps`, `resolve_deps`, `_dep_target`, `_dep_address`,
  `_get_dep_mode`, `topological_sort`, the chain that found circular dependencies, `--deps`, `dependency_mode`, the
  `.deps` manifest with its protection, and `check_reverse_deps` with its prompt in `remove`.
- `--deps=install` from `update-vendored.sh` and `install-vendored.yml`.

## Where the code was not as the issue says

- **There was no removal of files no longer shipped.** An update replaced the manifest and left the file on disk,
  listed nowhere. `remove_no_longer_shipped` is new: it deletes what the previous manifest listed and the new one does
  not, under `.vendored/` only, never in `configs/` or `manifests/`, and never a file another vendor lists. A general
  rule, so no code names `.vendored/feedback`. Files outside `.vendored/` stay, because a workflow may have become
  the repository's own.
- **`all` did not install git-vendored first**, it went by name (the handover only runs its code first). It does now
  (`install_order`), then the others by name; `--list` prints the same order. git-cicd now comes after git-vendored,
  so in the case `regenerate` of `check-install.sh` git-cicd's own installer generates the workflows from the new
  `jobs.json`, and the case asserts that. The installer's own `git-cicd generate`, run when a vendor after git-cicd
  changed, is proved by `tests/test_regenerate_workflows.py` only.

## `--deps` on the way out

Dropping the option alone would have broken every update to this version. The installed `update-vendored.sh` passes
`--deps=install`, and the installed `.vendored/install` hands its arguments over unchanged to the new installer, which
would have refused them. Two things answer it, neither of which keeps the option:

- In a run handed over to (`GIT_VENDORED_HANDOVER` set), options this version does not have are ignored with one
  `::warning::` naming them. It names no option, so it serves any later removal too. The cost: a mistyped option is
  also only warned about in such a run. Any other run refuses it, as before.
- `install.sh` takes ` --deps=install` out of an installed `install-vendored.yml`. That file is written once and never
  updated, so its next run would fail. This is the one place that knows the old option; it can go when no
  repository is on a version before 0.10.0.

A repository's own script that passes `--deps` is refused after the update; the changelog says so.

## Proof

`test_an_update_removes_the_installed_feedback` installs the real release 0.9.0 (from this repository's history) and
updates it to this package with `all --version latest --deps=install`, through 0.9.0's own handover:
`.vendored/feedback` is deleted and out of the manifest, nothing else is deleted, the workflow has lost the option,
`.vendored/check` passes on the install branch, and a second `all` changes nothing.

Run on the implementation, in the implementing session, without a token:

- `ci/test.sh`, once: `git-vendored`, `git-semver` and `ci` passed; `git-cicd` had one failure, a count of
  git-vendored's commands in `test_docs_build.py` (7, now 6), corrected; those tests pass.
- `python3 ci/check-upgrade --local`: both baselines passed. `ci/check-installed-tools.sh`: passed.
- `git-vendored/ci/check-install.sh` on the pushed commit: the case `regenerate` failed on the new order, corrected
  as above; run again on the pushed correction, it passed, every case (the anonymous run only).

The recorded evaluation (pass) was made with `origin/main` as its base by the implementing session's mistake; the
pull request goes into `plan/git-dev-f30c`. That diff holds this unit's whole change and, beside it, the three units
merged before it (#151, #152, #153). A second evaluation against the right base was refused, the issue being closed.
