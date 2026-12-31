# gcd-073e: the repository is mangimangi/git-tools

The record of gcd-073e. Versions: git-cicd 0.35.1, git-vendored 0.24.1, git-semver 0.21.1, git-docs 0.9.1.

## The search

`git grep -nE 'mangimangi/git-cicd|github\.io/git-cicd' -- ':!.pearls' ':!*CHANGELOG.md' ':!.vendored'`

- **Before**: 126 lines in 39 files.
- **After**: 1 line in 1 file, below.

A second search, for the name in another spelling, found three places: the title of the root `README.md`, which was
`# git-cicd` and is `# git-tools`; a pattern with an escaped slash in `ci-check-install.bats`; and an address with a
space in it in git-vendored's `test_install.py`. The scratch copies of the source that two tests make are named
`git-tools` too. Everything else that says `git-cicd` is the package, and is as it was.

## What stays on the old name, and why

| Place | Why |
|---|---|
| `ci/tests/test_install_and_update.py`, the second `insteadOf` of the fixture `env` | git-vendored 0.12.2 writes the old name in the registry it makes, and this repository's own registries have it. The host redirects it; the test has no network, so git reaches its copy by both names. |
| `.vendored/manifests/*.registry` | protected; they move by an update, after `moved_to` (gcd-1a84) |
| `"repository": "git-cicd"` in `.vendored/configs/git-cicd.json` | under `.vendored/`, which this unit does not touch. It is the name reports show for this repository, so it is a step for a later unit. |
| the changelogs, `.pearls/` | history; the four new entries name both |

`git-vendored/tests/bats/ci-check-install.bats` has a test that no retired repository is named by a command of
`check-install.sh`. The old name is now one of its retired names, as the pattern `mangimangi/git-(cicd|vendored|...)`.

## What was said twice, or could be read

- **`ci/check-upgrade.baselines.json`** had the source's URL four times, only to be compared with the checkout's origin.
  The field `source` is gone: `ci/check-upgrade` takes the source from the origin, without credentials. The comparison
  went with it, and so did `normalize_url` and `display_url` (`common.redact` does what is left of the second). The
  program is 54 lines shorter. The file names no host now, so its line left the scan's list in
  `shared/tests/test_adapters.py`.
  What changes: a caller with no origin is refused as before (exit 2); a checkout of something else is no longer refused
  at once, but fails at the first step, where its origin has no release of git-vendored (exit 1). An `ssh` origin is
  read over ssh.
- **`git-vendored/ci/check-install.sh`** had it four times (`VENDOR_SPEC`, `SOURCE_URL`, `UNREADABLE_URL`, `CICD_SPEC`).
  `CICD_SPEC` is read from the origin and the others are made from it.
- **`ci/check-installed-tools.sh`** had it once. It needs the name in the registries of the commit under test, which is
  still the old one, so it reads it there. With the new name written in, git would not have reached the local copy.
- The site's address is once, in the root `README.md`, as before. The packages' documents link to that file's sections.

The new code is one function, `caller_source` in `ci/check-upgrade`, in place of `caller_origin`: without it the check
does not know the source. No option, setting or variable was added.

## Baselines

None needed the new name for itself: both names give the same tags, and `check-upgrade` fetches the releases from the
origin. Only the test of the update from 0.12.2 needs the old name, as the table says.

## Versions

git-vendored, git-semver and git-docs changed files that `.vendored/configs/git-semver.json` lists (`README.md`,
`docs/`). git-cicd's documents are not on its list and nothing it installs changed; it has a patch release all the same,
because the issue asks for the changelog entry of each package whose documents changed. No package has `moved_to`.

## Proof

- `ci/test.sh` for `ci`, `git-cicd`, `git-vendored`, `git-semver` and `git-docs`: all pass, the coverage gates included.
- In a clone with the origin `https://github.com/mangimangi/git-tools` and this change committed:
  `ci/check-upgrade --local` for each of the baselines `released` and `previous`, exit 0;
  `ci/check-installed-tools.sh`, exit 0.
- `git-vendored/ci/check-install.sh` fetches the commit under test from the host, so it runs on the pushed branch.
