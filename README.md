# mangimangi/git-cicd

The tool repository of the git suite: each tool is a package of this
repository, a directory with its own version, installer, tests, changelog and
tag series (`<package>/vX.Y.Z`).

## Packages

| Package | Directory | What it does | README |
|---|---|---|---|
| git-cicd | [`git-cicd/`](git-cicd/) | decides which of a repository's jobs a change needs, runs them and reports one verdict | [git-cicd/README.md](git-cicd/README.md) |

git-vendored and git-semver are to come in beside it as packages of their
own, each in a directory named after it.

## Installing a package

A package is installed and updated by
[git-vendored](https://github.com/mangimangi/git-vendored) (0.4.0 or later)
from the vendor address `mangimangi/git-cicd:<package>`, e.g.
`mangimangi/git-cicd:git-cicd`; git-vendored runs the package's
`<package>/install.sh` at its tag `<package>/vX.Y.Z`. The package's README
says what it installs and how it is configured.

## Working on this repository

The repository's own jobs are in `.vendored/configs/git-cicd.json` and their
scripts in `ci/`; `ci/test.sh` runs each package's tests from that package's
directory (the list `PACKAGES` in it). From the root,
`git-cicd/git-cicd check --setup` the first time, then
`git-cicd/git-cicd check`, runs them as CI does. The root `install.sh` hands
installs of `mangimangi/git-cicd` made before git-cicd was a package over to
the package; its version is the root `VERSION`, whose last release is
`v0.6.0`. `AGENTS.md` has the rest.
