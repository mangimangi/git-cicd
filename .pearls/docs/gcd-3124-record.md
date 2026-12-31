# gcd-3124: the packages drop `moved_to`

Versions: git-cicd 0.35.3, git-vendored 0.25.2, git-semver 0.21.3, git-docs 0.10.1.

The known consumers have taken the versions that carried the field, and their registries name `mangimangi/git-tools`.
A package that kept it would send the consumers of a mirror or a fork to the original at every update.

## What was removed

- `moved_to` from the four `install.json`.
- The paragraph in `AGENTS.md`, "Old releases", that said when they drop it.
- `forget_the_move` in `ci/pytest-plugins/adapter_cases.py` and its two callers, `copy_git_vendored` in
  `git-vendored/tests/conftest.py` and `project` in `git-docs/tests/test_install.py`. It took the field out of a copied
  package, and there is no field to take out.
- `MOVED_TO` in `ci/check-installed-tools.sh`, its two `insteadOf` lines, its test
  `test_the_commit_under_test_is_at_the_address_it_moved_to`, and what that file's `INSTALLER` and `step` had for it.
  Without the field it was always the address in the registries, which the script replaces already.

## What was kept

No helper was kept. A future move of these packages would need the last two again while the registries here still name
the old address, but nothing uses them today; `gcd-fc70-record.md` says what each was for.

`moved_to` as a feature of git-vendored is untouched: the schema, the installer, `check-vendor-contract`, their tests
and documents. Those tests write the field themselves and do not depend on this repository's packages.

## What a consumer sees at its next update

- Its registries name `mangimangi/git-tools`: an ordinary update. The registry keeps its address, no move is reported,
  and the pull request merges as the registry's `automerge` says.
- It has not updated since before git-vendored 0.25.1, so its registries name the old address: an ordinary update too.
  It reaches the packages through the host's redirect from the old name, and its registries keep that name.

## Proof

- `ci/test.sh` for all five suites: pass, with the coverage gates.
- `ci/check-installed-tools.sh` with this change committed: exit 0, without `MOVED_TO`.
- `ci/check-upgrade --local` in a clone with the origin `https://github.com/mangimangi/git-tools`: the baselines
  `released` and `previous` pass.
