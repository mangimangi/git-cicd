# gcd-73fa: `registry.protected` is ignored, and the baseline `previous` starts again

Continues [gcd-a30a](gcd-a30a-record.md), whose work is kept as it was. Version: git-vendored 0.20.1, the one gcd-a30a
raised it to and which is not released; no other package's files change here.

## What failed and why

`ci/check-upgrade`, baseline `previous`, step "start": git-vendored 0.19.0 did not install git-cicd 0.32.0, `install.json:
registry: unknown field protected`. gcd-3ae6 (0.19.0) took the field out of `install.schema`, and what the schema does not
have is refused. By the tags, these releases with an `install.json` ship the field, so 0.19.0 and 0.20.0 install none of them:

| Package | Ship it | First without it |
|---|---|---|
| git-cicd | 0.29.0 to 0.32.0 | 0.33.0 |
| git-semver | 0.15.0 to 0.17.1 | 0.18.0 |
| git-docs | 0.5.0 to 0.7.1 | 0.7.2 |

## Decided

The owner, 2026-12-26: the field is ignored, not refused. `read_install_json` of the installer drops it from `registry`
before the check against the schema, so an install, a rollback and `check-vendor-contract` all follow such a manifest,
without a word. Nothing else is forgiven: `protected` outside `registry`, or another field beside it, is refused.

**`install.schema` does not have the field.** The schema is what an author reads to write an `install.json`, and an
editor checks against it: a field that does nothing should be flagged there, not offered. It is also a document of the
site, which is to be without the field, and its `registry` fields are what an install writes to the registry. The price:
the schema is stricter than the installer in this one field. The comment in `read_install_json` and the changelog say so.

## The baseline `previous`

It starts from released versions, so the fix above does not reach it: the released installer refuses the field until
git-vendored 0.20.1 is itself the release the baseline starts at. By the tags, on `6bb00b1`:

| Package | Newest | `previous` | Ships the field | Entry |
|---|---|---|---|---|
| git-vendored | 0.20.0 | 0.19.0 | no | `previous`, as it was |
| git-semver | 0.18.1 | 0.18.0 | no | `previous`, as it was |
| git-cicd | 0.33.0 | 0.32.0 | **yes** | **`latest` for now** |
| git-docs | 0.7.3 | - | - | `none`, as it was |

**It goes back to `previous` once `git-cicd/v0.33.1` is tagged**, the release that follows (gcd-a30a raised the version to
it): the release before the newest is then 0.33.0. The `description` of `ci/check-upgrade.baselines.json` says so and why,
and `test_the_shipped_baselines_file_loads` pins the entry. Until then `previous` does not prove an update of git-cicd
from release to release. `ci/check-upgrade` is not changed: a baseline that cannot start fails.

The same pairing elsewhere: none.

- `git-vendored/ci/check-install.sh`: only `regenerate` installs a released git-cicd with a released installer, 0.8.2 with
  git-vendored 0.7.2, which runs the vendor's script and reads no `install.json`. Its other vendors are the commit
  under test or built by the case.
- `ci/check-installed-tools.sh` installs the commit under test only.

## Tests

| What | Where, in `git-vendored/tests/` |
|---|---|
| Installed, whatever the field holds; no such field in the registry; nothing said | `test_install_json.py`: `test_registry_protected_is_ignored` |
| Back with `--version` to a release that ships it | `test_install_json.py`: `test_back_to_a_release_that_ships_registry_protected` |
| Every other unknown field refused, also beside it | `test_install_json.py`: `test_an_install_json_that_cannot_be_followed` |
| The contract check passes | `test_check_vendor_contract.py`: `test_a_vendor_that_still_ships_registry_protected_passes` |
| `install-doc` leaves it out | `test_docs.py`: `test_install_doc_leaves_out_what_is_ignored` |

## Proofs

On `501a857`; the commits after it change this record and the tracker only.

| Proof | Result |
|---|---|
| `ci/test.sh`, each of the five suites | passes, each at its coverage gate; `install` in full |
| `ci/check-upgrade --local`, `released` | passed |
| `ci/check-upgrade --local`, `previous` | passed, from git-vendored 0.19.0, git-semver 0.18.0, git-cicd 0.33.0 |
| `ci/check-installed-tools.sh` | passes |
| `git-vendored/ci/check-install.sh`, anonymous, with `GIT_CONFIG_GLOBAL=/dev/null` for the reason gcd-a30a's record gives | passed |
| This installer, by hand, with the real releases: git-cicd 0.33.0 and back to 0.32.0, git-semver 0.17.1, git-docs 0.7.1 | installed, no registry has the field |
