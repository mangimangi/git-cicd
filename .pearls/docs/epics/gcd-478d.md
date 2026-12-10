# This repository runs its own packages

> Unit B9 of plan `git-dev-f30c` (the owner's planning workspace `mangimangi/git-dev`, private). Agreed with the owner on 2026-12-10. Facts below were read at `main` after `git-vendored/v0.5.0` and `git-semver/v0.6.0` were released and must be re-checked before use.

## Problem

`mangimangi/git-cicd` holds and releases the three packages `git-cicd/`, `git-vendored/` and `git-semver/`, but under `.vendored/` it still runs git-vendored 0.4.1 and git-semver 0.5.1 installed from `mangimangi/git-vendored` and `mangimangi/git-semver`, and a git-cicd installed through the root installer. Those two repositories will be archived. Until this repository runs what it releases, nothing proves the packages by use, and every other repository that will be moved (the owner's migration guide) has no proven way to point an existing install at a package.

## The rules this unit is held to

The fifteen rules in `AGENTS.md`. No behaviour, name or interface changes beyond what is stated here. Never edit a file under `.vendored/` by hand: everything there changes only by running the installer, and the pull request says which command wrote what. When this document is silent or a boundary is unclear, stop and ask (`madp stop "<question>"`); do not decide by building.

The old update path of consumers (git-vendored older than 0.1.0) is not supported: add nothing for it.

## How to work

While working, run the tests for what you changed. Run `ci/test.sh` for a package once before pushing if you changed it. Do not run `real-install` or the upgrade check locally unless an entry changes what they prove.

## What ships

- An installed vendor can be pointed at a package of another repository, by a documented command
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-vendored/templates/install` and its tests; `git-vendored/README.md`; `git-vendored/ci/real-install.sh`
  - shape: first find out what happens today, on a scratch repository with git-vendored 0.4.1, git-semver 0.5.1 and git-cicd 0.6.1 installed from the old repositories, when a person runs the released 0.5.0 bootstrap (`git-vendored/install.sh` from a checkout of this repository) and then `.vendored/install mangimangi/git-cicd:git-semver` and `.vendored/install mangimangi/git-cicd:git-cicd`. State in the pull request exactly what each leaves in the registry, the manifests and the files. If that already moves each vendor to its package cleanly (registry names `mangimangi/git-cicd` and the package, version from the package's tag series, no file of the old install left behind that the new one does not own, `.vendored/check` clean, a second run changes nothing), change no code: document the three commands in `git-vendored/README.md` as "Moving an install to the packages" and add one `real-install` case that proves it from the old repositories' releases. If it does not, make the smallest change in git-vendored that makes exactly those commands do it, with tests, and bump the package. Do not add a migration command, a flag or a compatibility path.
  - acceptance criteria: the `real-install` case passes on the pull request, starting from released git-vendored 0.4.1, git-semver 0.5.1, git-cicd 0.6.1 and ending with all three registered as packages of `mangimangi/git-cicd`, `.vendored/check` clean and a second `.vendored/install all` changing nothing; the README section's commands are the ones the case runs.

- This repository is moved with those commands
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `.vendored/` (written only by the installer), `.vendored/configs/`, `.github/workflows/` (regenerated), `AGENTS.md`, the root `README.md`
  - shape: run the documented commands here. Afterwards `.vendored/manifests/git-vendored.registry`, `git-semver.registry` and `git-cicd.registry` name `mangimangi/git-cicd` with their package; the installed versions are the released ones (`git-vendored` 0.5.0 or the version entry 1 released nothing newer than, `git-semver` 0.6.0, `git-cicd` 0.6.1). This repository's own configs keep working with git-semver 0.6.0 (bump-on-merge is gone: the config already says `bump_on: pull_request`; remove from it only what 0.6.0 refuses). Workflows are whatever the install regenerates; commit them. git-dev and git-host stay installed as they are. `AGENTS.md` and the README say that this repository runs its released packages, and how a change to a package reaches `.vendored/` (a release, then the update job).
  - acceptance criteria: `.vendored/check` passes; `python3 git-cicd/git-cicd verify` passes; `.vendored/pkg/git-semver/git-semver check-bump --no-fix` passes against the base; the pull request lists each command run and the files it wrote; nothing under `.vendored/` differs from what those commands write (a second `.vendored/install all` changes nothing).

- The root installer and the root version go when nothing needs them
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: root `install.sh`, root `VERSION`, `.vendored/configs/git-semver.json` (the root component), tests of the root installer, README
  - shape: the root `install.sh` exists to hand an install of git-cicd made before the package over to it. Show which installed versions of git-vendored still reach it (a registry naming `mangimangi/git-cicd` with no package, read by git-vendored 0.1.0 and newer). If entry 1's commands move such an install without the root installer, remove the root installer, the root component and the root `VERSION`, with their tests, and say in the README that `mangimangi/git-cicd` is installed only by package. If an install on a supported version (0.1.0 and newer) can still only arrive through it, keep it, say so in the pull request, and change nothing in this entry.
  - acceptance criteria: either the root installer is gone and `git-semver` lists three components, or the pull request shows the supported install that still needs it.

## Acceptance criteria

- Every entry's criteria hold. No test is skipped or loosened.
- On the pull request: `Verdict / git-cicd:verdict` is success with `test`, `real-install`, `vendor-check` and `upgrade-check` among the jobs that ran.
- If the upgrade check fails because its baselines assume the tools live in the old repositories, do not change this repository to satisfy it: stop and say what it assumes.

## Out of scope

- Any rename; any change to `mangimangi/git-vendored`, `git-semver`, `git-host` or `git-dev`; folding git-host in; consumers.
