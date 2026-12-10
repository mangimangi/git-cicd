# mangimangi/git-cicd

The tool repository of the git suite: each tool is a package of this
repository, a directory with its own version, installer, tests, changelog and
tag series (`<package>/vX.Y.Z`).

## Packages

| Package | Directory | What it does | README |
|---|---|---|---|
| git-cicd | [`git-cicd/`](git-cicd/) | decides which of a repository's jobs a change needs, runs them and reports one verdict | [git-cicd/README.md](git-cicd/README.md) |

git-vendored and git-semver are to come in beside it as the packages
`git-vendored/` and `git-semver/`.

## Installing a package

A package is installed and updated by
[git-vendored](https://github.com/mangimangi/git-vendored) (0.4.0 or later)
from the vendor address `mangimangi/git-cicd:<package>`, e.g.
`mangimangi/git-cicd:git-cicd`; git-vendored runs the package's
`<package>/install.sh` at its tag `<package>/vX.Y.Z`. The package's README
says what it installs and how it is configured.
