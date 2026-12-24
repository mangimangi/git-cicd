# gcd-e329: the install scripts need nothing but the checkout

The record of gcd-e329. Versions: git-cicd 0.19.0, git-semver 0.8.0, git-vendored 0.11.0.

## Line counts

| File | Before | After |
|---|---|---|
| `git-cicd/install.sh` | 230 | 205 |
| `git-semver/install.sh` | 157 | 125 |
| `git-vendored/install.sh` | 478 | 400 |
| `git-vendored/templates/lib/vendor-helpers.sh` | 271 | 147 |

## Removed

- From the three `install.sh`: `gh api` and `curl`, `GITHUB_TOKEN` and `GH_TOKEN`, the address of
  `raw.githubusercontent.com`, and the tag built for it.
- From git-cicd's and git-semver's: `VENDOR_REPO`, which they only downloaded from.
- From git-vendored's: `git ls-remote` for a tag's commit. The commit is the checkout's HEAD, else a commit id given as
  the version, else none is recorded and one line says so. `.vendored/install` writes the commit it resolved after the
  script, as before.
- From git-vendored's: the `github.com` pattern in `refused_source`. A retired repository is recognised by its
  name, alone or in an address of any host; a local path is not one, as before.
- From `vendor-helpers.sh`: the download, the listing by API, the token order and `_vendor_auth_header`.

`VENDOR_REPO` stays in git-vendored's script for one thing: the name a first install writes into the registry. Nothing
is read from it.

## What the three scripts share, and why

One part, 56 lines, word for word the same between two marker lines: reading and refusing the version, `VENDOR_PACKAGE`,
the refusal without a checkout, `copy_file`, `fetch_file` and `write_manifest`. Above it each sets three values: its
name, its usage line and the command that runs it. Below it is what each installs.
`ci/tests/test_install_shape.py` fails when the three parts differ, or when a download comes back.

**The copy stays; `vendor-helpers.sh` is not sourced.** Sourcing would save git-cicd and git-semver about 30 lines
(`copy_file`, `fetch_file`, `write_manifest`). It would cost them a second thing to be given besides the checkout, the
installed git-vendored's library, whose version is not theirs: a release of git-cicd would then copy its files with
whichever library the repository has. git-vendored's own script must hold the lines in any case. A test keeps the copies
equal, which was the risk of having three.

To read the same, small things changed:

- git-cicd says the version it was given, as the other two do. It read its `VERSION` before, which differs only for an
  override at a commit: the message then shows the commit.
- git-cicd refuses a `VENDOR_PACKAGE` that is not its own, as the other two do.
- git-vendored fails on a workflow template the checkout lacks, as on any file. Leaving it out silently was there for a
  failed download.

## How other vendors' use of the helper library was checked

Read on 2026-12-24 in fresh clones:

| Vendor | At | Its `install.sh` |
|---|---|---|
| pearls | `266492a` | none now; the last, v0.2.59, had its own `fetch_file` and did not source the library |
| madreperla | `fcc8e6f` | none now; the last, v0.0.67, the same |
| medici | `1568fbf` | none, and none in any earlier commit |
| toolchain-contract, a package of `mangimangi/medici-dev` | `1f9c00e` | its own `fetch_file`, which copies from `VENDOR_CHECKOUT`; does not source the library |

So none of them calls the library today. For one that does, the old and the new library were run on those four clones:
`fetch_file` of one file with `+x` and `fetch_dir` of a directory (87 files in all, toolchain-contract as a package).
Files, modes and manifests are identical. `git-vendored/tests/bats/vendor-helpers.bats` installs a stand-in vendor that
uses the library, with neither `gh` nor `curl` on the path.

The three `install.sh`, old and new, were run on the same checkout too: the installed trees, modes and manifests are
identical.

`.vendored/install` has handed over `VENDOR_CHECKOUT` on every install since it reads vendors with git, so no install
through it took the removed path.
