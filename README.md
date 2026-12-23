# mangimangi/git-cicd

The tool repository of the git suite: each tool is a package of this
repository, a directory with its own version, installer, tests, changelog and
tag series (`<package>/vX.Y.Z`).

## Packages

| Package | Directory | What it does | README |
|---|---|---|---|
| git-cicd | [`git-cicd/`](git-cicd/) | decides which of a repository's jobs a change needs, runs them and reports one verdict; for a workspace (`git-cicd.workspace.json`), `git-cicd workspace check` reports where the hosts of the repositories an owner manages differ from what their tools require and the owner's policy, and `git-cicd workspace list` lists them | [git-cicd/README.md](git-cicd/README.md) |
| git-vendored | [`git-vendored/`](git-vendored/) | installs, updates, removes and protects the tools a repository embeds under `.vendored/` (vendors, a vendor may be a package of a repository) | [git-vendored/README.md](git-vendored/README.md) |
| git-semver | [`git-semver/`](git-semver/) | checks that a pull request raises a repository's version where configured files changed, and tags and releases the merged commit | [git-semver/README.md](git-semver/README.md) |

## Installing a package

A package is installed and updated by git-vendored (0.4.0 or later) from the
vendor address `mangimangi/git-cicd:<package>`, e.g.
`mangimangi/git-cicd:git-cicd`; git-vendored runs the package's
`<package>/install.sh` at its tag `<package>/vX.Y.Z`. The package's README
says what it installs and how it is configured. git-vendored is released
from here since `git-vendored/v0.5.0`, git-semver since `git-semver/v0.6.0`.
`mangimangi/git-cicd` is installed only by package: it has no root vendor
any more (the root `install.sh` that handed root installs over to the
package, and the root `VERSION`, ended with the root tag `v0.6.1`, which
keeps them). The way in is git-vendored's bootstrap from this repository
([git-vendored/README.md](git-vendored/README.md), "Quick Start"), then
`.vendored/install mangimangi/git-cicd:<package>` for the others. An install
from before the packages is refused, in one line naming the remedy (the same
README, "An install that is refused").

## Working on this repository

This repository runs its own released packages: `.vendored/` holds
git-vendored, git-semver and git-cicd installed from the packages of
`mangimangi/git-cicd` (`.vendored/manifests/<package>.registry` names this
repository and the package), so its jobs run the released tools, never the
source under change. A change to a package reaches `.vendored/` by a
release, then an update: the pull request raises the package's version, the
merge into `main` tags it `<package>/vX.Y.Z`, and the `update-vendored` job
installs that release here in a pull request of its own.

The repository's own jobs are in `.vendored/configs/git-cicd.json` and their
scripts in `ci/`, one test job per suite (`test-git-cicd`,
`test-git-vendored`, `test-git-semver`, `test-ci`), each needed only when a
file its suite reads changes; a pull request that installs a release here
needs no suite, only `check-vendored` and `check-version`: the job
`check-upgrade` has run the tests that use the installed tools with the
release's commit installed, before its tag. Each needed job
runs in a runner job of its own, at the same time as the others
(`"runner_jobs": "per-job"`), and one report gives the one verdict. A merge
into `main` that changes what the documentation site is built from publishes
it to the branch `docs` (the job `publish-docs`, which git-cicd ships).
`ci/test.sh` runs every suite and
`ci/test.sh <suite>` one (`git-cicd`, `git-vendored`, `git-semver` or `ci`):
it runs each package's tests from that package's
directory (the list `PACKAGES` in it), and hands a package that has its own
`<package>/ci/test.sh` (git-vendored, git-semver) to it, then, as the suite
`ci`, runs the tests of `ci/check-upgrade` and builds the
documentation site of the three packages (the config's `docs` section) into a
temporary directory; `git-cicd/git-cicd docs build` writes it to `_site/`
(ignored by git) to look at. From the root,
`git-cicd/git-cicd check --setup` the first time, then
`git-cicd/git-cicd check`, runs them as CI does. The root has no version of
its own: each package's version is raised in the pull request that changes
it. `AGENTS.md` has the rest.
