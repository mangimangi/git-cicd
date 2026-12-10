# git-vendored comes into this repository as the package `git-vendored/`

> Unit B4b of plan `git-dev-f30c` (the owner's planning workspace `mangimangi/git-dev`, private). Agreed with the owner on 2026-12-10. Facts below were read at git-vendored `main` (0.4.1) and git-cicd `main` (0.6.1) and must be re-checked before use.

## Problem

The suite's three tools are becoming three packages of this repository (rule 1 in `AGENTS.md`). git-cicd is one already: `git-cicd/` with its own `VERSION`, `install.sh`, tests, changelog and tags `git-cicd/vX.Y.Z`; `ci/test.sh` runs a package's tests and takes another package by name; git-semver's config has a component per package. git-vendored still lives in `mangimangi/git-vendored`, releases on that repository's root tags, and installs itself from there: its bootstrap is that repository's root `install.sh`, and its self-update (the handover in `templates/install`) has `mangimangi/git-vendored` and a root tag series written into it.

This unit brings git-vendored's code, with its history, into `git-vendored/` here, makes it a package like `git-cicd/`, and teaches its bootstrap and self-update that git-vendored may itself be a package of a repository. Nothing about what git-vendored does for a repository changes.

Nothing is released by this unit. The owner releases `git-vendored/v0.5.0` later, together with the git-semver package, after a rehearsal; until then `mangimangi/git-vendored` stays the released source, and this repository goes on running the git-vendored it has installed from there.

## The rules this unit is held to

The fifteen rules in `AGENTS.md`. In particular: no behaviour, name or interface changes beyond what is stated here (the agreed renames are a later unit: every job, file, variable and command keeps today's name); packages meet only through documented files, the repository's config, or an optional call; tests build the world they describe; read how the code does a thing before changing it, and run a fix on the real path. Never edit a file under `.vendored/`. When this document is silent or a boundary is unclear, stop and ask (`madp stop "<question>"`); do not decide by building.

## How to work

While working, run the tests for what you changed. Run `ci/test.sh` for the package once before pushing. Run `real-install` locally only for the entry that changes it, and the upgrade check not at all: the pull request's checks run them.

## Decided by the owner (do not reopen)

1. The package is `git-vendored`, in `git-vendored/`. Its version continues git-vendored's numbering with a minor bump: `git-vendored/VERSION` is `0.5.0`, to be tagged `git-vendored/v0.5.0` when the owner releases.
2. History comes across if it can be done cleanly (`git subtree add --prefix=git-vendored https://github.com/mangimangi/git-vendored main`, or an equivalent merge that keeps the commits); if it cannot, say why in the pull request and bring the files across as a copy with a line in the package's changelog naming the commit of `mangimangi/git-vendored` they came from. Do not force it.
3. Code comes across unchanged, then is changed only as the entries below say. No rename of any job, file, variable or command.
4. What git-vendored installs into a repository does not move: `.vendored/install`, `.vendored/check`, `.vendored/remove`, `.vendored/feedback`, `.vendored/audit`, `.vendored/lib/`, `.vendored/pkg/git-vendored/` and the manifests stay where they are, so a repository sees no difference.

## What ships

- git-vendored's files, with history, under `git-vendored/`
  - issue: gcd-ab12.1
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: new `git-vendored/` holding from `mangimangi/git-vendored` `main`: `install.sh`, `validate`, `templates/`, `git-host.requires.json`, `pyproject.toml`, `README.md`, `CHANGELOG.md`, `VERSION`, `docs/`, `tests/`, and its `ci/` scripts that are the package's own (`real-install.sh`, `validate.sh`, and what `ci/test.sh` there does that the root `ci/test.sh` does not) as `git-vendored/ci/`
  - shape: what belongs to a repository and not to a package does not come into `git-vendored/`: `.github/`, `.vendored/`, `.pearls/`, `.madreperla/`, `.codex`, `.gitignore`, `LICENSE`, `AGENTS.md`, `madreperla.yaml`, `pearls.yaml`, `git-deps.labels.json` (the labels of the old repository's own releases stay there). If history was brought with a subtree merge, remove those from `git-vendored/` in a following commit. git-vendored's ideas and headaches that are still kept (`mangimangi/git-vendored` `.pearls/docs/ideas/` and `headaches/`, not `.pearls/archive/`) are copied into this repository's `.pearls/docs/ideas/` and `headaches/`, with `git-vendored-` put before a file name only where one of that name exists; its tracker is not copied. Anything in `AGENTS.md` there that a session working on the package needs (where things are, how to run its checks) goes into this repository's `AGENTS.md` in a few lines; the rules are not repeated.
  - acceptance criteria: `git log --oneline -- git-vendored/templates/install` shows git-vendored's commits from before the move (or the pull request says why not, as decision 2 allows); none of the repository-level files listed is under `git-vendored/`; every kept idea and headache of git-vendored is under this repository's `.pearls/docs/`.

- The package is versioned, tested and checked as part of this repository
  - issue: gcd-ab12.2
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `.vendored/configs/git-semver.json` (a `git-vendored` component); `.vendored/configs/git-cicd.json` (jobs); `ci/test.sh`, `ci/setup.sh`; `git-vendored/pyproject.toml`, `git-vendored/tests/conftest.py`; the generated workflows
  - shape: git-semver's config gains a component `git-vendored` with `version_file` `git-vendored/VERSION`, the `files` the package ships (what `mangimangi/git-vendored`'s config lists today, under `git-vendored/`, without `AGENTS.md`) and its changelog (`git-vendored/CHANGELOG.md`). `git-vendored/VERSION` is `0.5.0`. `ci/test.sh` runs the package's pytest and bats suites from `git-vendored/` at git-vendored's own coverage gate, beside git-cicd's; the `test` job's `paths` cover both packages so a change to one runs its tests. The repository's config gains git-vendored's own jobs under today's names, with `paths` under `git-vendored/` and steps under `git-vendored/ci/`: `real-install` (declaring `CICD_WRITE_TOKEN`, not offered by hand) and `validate` (by hand only). Workflows are regenerated with `python3 git-cicd/git-cicd generate` and committed.
  - acceptance criteria: `ci/test.sh` passes both packages, each at its own gate, with at least as many git-vendored tests as `mangimangi/git-vendored` `main` has (state both numbers), none skipped or deleted; `.vendored/pkg/git-semver/git-semver version --subdir git-vendored` prints `0.5.0`; `check-bump --base origin/main --no-fix` passes; a change under `git-vendored/` alone requires a bump of that component only and one under `git-cicd/` alone of that one only (shown on scratch commits); `python3 git-cicd/git-cicd verify` passes.

- The package installs, bootstraps and updates itself as a package
  - issue: gcd-ab12.3
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-vendored/install.sh`; `git-vendored/templates/install` (the handover: `_HV_DEFAULT_REPO`, `_hv_resolve`, `handover`, and the registry default near line 2706 that names `mangimangi/git-vendored`; `unregistered_git_vendored`); `git-vendored/templates/config.json` or wherever its shipped registry is; `git-vendored/tests/test_handover.py`, `test_installer.py`, `test_unregistered_git_vendored.py`, bats
  - shape: `git-vendored/install.sh` is the package's installer under the package contract (files taken from `$VENDOR_CHECKOUT/git-vendored/…`; a version given as `git-vendored/vX.Y.Z`, `vX.Y.Z` or `X.Y.Z`; checked the way `git-cicd/install.sh` checks what it is handed since 0.6.1, never gluing a prefix onto a string) and still works as the bootstrap a person runs from a checkout. The registry it ships is `"repo": "mangimangi/git-cicd", "package": "git-vendored"` with today's other fields. The self-update (handover) takes git-vendored's source from its own registry: when the registry names a `package`, the newest version is resolved in that package's tag series, the target installer is `<package>/templates/install` at that tag, and labels are read as for any package vendor; when it names none, everything is as today. A repository with no registry for git-vendored (the `unregistered_git_vendored` path) keeps today's default source, `mangimangi/git-vendored`, so nothing changes for it until that repository's last release points it here (a later unit).
  - acceptance criteria: tests that build their own scratch repositories and a local vendor repository reached by `file://` (a copy of this checkout committed and tagged `git-vendored/v0.5.0` and `git-vendored/v0.5.1` inside the test): a bootstrap from the checkout installs the same files into the same places as `mangimangi/git-vendored`'s installer does at 0.4.1 (compare the manifests in the test), with the registry naming the package; `.vendored/install git-vendored` then updates 0.5.0 to 0.5.1 through the handover, running the 0.5.1 installer, and a second run changes nothing; a label on `git-vendored/v0.5.1` is honoured; a repository whose registry names `mangimangi/git-vendored` and no package behaves exactly as before (the existing handover tests pass unchanged).

- `real-install` proves the package on the real path
  - issue: gcd-ab12.4
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-vendored/ci/real-install.sh`, `git-vendored/tests/bats/ci-real-install.bats`
  - shape: the script's candidate is the `git-vendored` package of this checkout. Its cases that prove one commit's command behaviour (`install`, `labelled`, `override`, `remove`, `unreadable`, `package`, `package-labelled`, `package-override`, `package-bare`, and the regenerate and registry cases added in 0.4.1) run against that candidate as they do today. Its cases that start from a released git-vendored and move to the candidate (`upgrade`, `first`) start from a release of `mangimangi/git-vendored` and reach the candidate through an override that names this repository's source and the package; if an override cannot express a move to another repository and package, do not invent a mechanism: keep those two cases running against the old layout's last release only where they still mean something, say in the pull request exactly what is no longer proved, and stop for the owner if that is the move itself. It still runs once without a token and once with the declared one.
  - acceptance criteria: the `real-install` job passes on the pull request and prints a `passed` line for every case it keeps, in both runs; the pull request lists the cases kept, changed and dropped, each with its reason.

- The documents say where git-vendored lives
  - issue: gcd-ab12.5
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-vendored/README.md` ("Quick Start", "Adding a Vendor", "Developing git-vendored"), the root `README.md`, `AGENTS.md`, `git-vendored/CHANGELOG.md`
  - shape: the package README's bootstrap and update instructions name `mangimangi/git-cicd:git-vendored` and say that an existing install keeps updating from `mangimangi/git-vendored` until that repository's last release hands it over. The root README lists the package. The changelog entry for 0.5.0 says what an adopter needs: nothing to do; the files installed are the same.
  - acceptance criteria: every path and command the documents name exists at the commit.

## Acceptance criteria

- Every entry's criteria hold. No test is skipped, deleted or loosened.
- On the pull request: `Verdict / git-cicd:verdict` is success with `test`, `real-install`, `vendor-check` and `upgrade-check` among the jobs that ran. (`version-check` runs only into `main`.)
- git-cicd's own package is untouched: `git diff --stat` shows nothing under `git-cicd/` except what an entry names.

## Out of scope

- Releasing: no tag is made by this unit, and the integration branch is not merged into `main` by it.
- The last release of `mangimangi/git-vendored` that hands its installs over to this package, and any change in that repository.
- This repository running the package it holds instead of the git-vendored it has installed.
- Any rename, any fix to git-vendored's behaviour, any change to git-cicd.
- Which release of this repository the host marks as "latest" (settled with the git-semver package).

## Issues

Order: gcd-ab12.1 → gcd-ab12.2 → gcd-ab12.3 → gcd-ab12.4 and gcd-ab12.5 (each blocked by the one before; .4 and .5 by .3).

| Issue | Entry |
|---|---|
| gcd-ab12.1 | git-vendored's files, with history, under `git-vendored/`; its ideas/headaches; its `AGENTS.md` lines |
| gcd-ab12.2 | `git-vendored/VERSION` 0.5.0, git-semver component, `ci/test.sh`/`ci/setup.sh`, jobs `real-install` and `validate`, regenerated workflows |
| gcd-ab12.3 | `git-vendored/install.sh` as package installer and bootstrap; handover from a package registry |
| gcd-ab12.4 | `git-vendored/ci/real-install.sh` against the package candidate |
| gcd-ab12.5 | `git-vendored/README.md`, root `README.md`, `AGENTS.md`, `git-vendored/CHANGELOG.md` |

Facts re-checked at refinement (2026-12-10) against `mangimangi/git-vendored` `main` `cbafc35` (0.4.1): `GIT_VENDORED_REGISTRY` at `templates/install` 2705-2711 (`repo` at 2706), `unregistered_git_vendored` 2722 (called in `main` at 2999), `_HV_DEFAULT_REPO` 3130, `_hv_registry` 3199, `_hv_resolve` 3303, `handover` 3368 (called at 3921); `templates/config.json` is `{"vendors": {}}` (no registry there); `install.sh` writes no registry. Test baseline: 1342 pytest tests collected, 292 bats tests. One headache name collides: `create-issue-long-body-argument.md`.

## Refinement decisions

- **History move keeps git-vendored's `ci/setup.sh` and `ci/test.sh` under `git-vendored/ci/`, not `ci/vendor-check.sh`** (gcd-ab12.1): they hold what the root `ci/test.sh` does not (pyyaml, coverage `.pth` subprocess hook, `GIT_VENDORED_ROOT`, per-file 99% check), which the doc says comes across as the package's own; `vendor-check.sh` is the repository's and exists here already.
- **Root `.gitignore` gains `.real-install.*/`** (gcd-ab12.1): git-vendored's `.gitignore` is not brought across, but `real-install.sh` makes scratch repositories under the checkout with that name.
- **Root `ci/test.sh`/`ci/setup.sh` hand a package with its own `<package>/ci/test.sh`/`setup.sh` to them, from the package directory; git-cicd keeps the generic path** (gcd-ab12.2): the doc requires each package at its own gate, and git-vendored's gate (per-file check, subprocess hook, pyyaml) differs from git-cicd's pytest-cov run; delegating keeps it exactly without loosening.
- **Tests of root `ci/` under `git-cicd/tests/bats/` may change in gcd-ab12.2** (gcd-ab12.2): `ci/test.sh` changes need tests in the same pull request (AGENTS.md) and those tests live there; they are not in the `git-cicd` component's semver `files`, so no git-cicd bump.
- **No `git-vendored/*.md` or `git-vendored/docs/**` in `needs_nothing`** (gcd-ab12.2): git-vendored's tests read its README and docs, so a docs change must run them.
- **`real-install` job may land together with gcd-ab12.4 in one pull request** (gcd-ab12.2, gcd-ab12.4): the job is added in .2 but its script is only adapted in .4; the epic's acceptance is on the one pull request.
- **The bootstrap writes `.vendored/manifests/git-vendored.registry` naming `mangimangi/git-cicd` + package `git-vendored` when no registry exists; `GIT_VENDORED_REGISTRY` (line 2706) and `_HV_DEFAULT_REPO` (line 3130) keep `mangimangi/git-vendored`** (gcd-ab12.3): the doc wants a bootstrap that leaves "the registry naming the package" and an unregistered repository that keeps today's default source; the handover runs before `main` registers an unregistered git-vendored, so without a registry from the bootstrap a 0.5.0 install would hand over to `mangimangi/git-vendored`'s 0.4.1. Writing it only when absent changes nothing for existing installs.
- **0.4.1's installer for the manifest comparison is taken from the history brought across, not the network** (gcd-ab12.3): rule 13; the test builds its world.
- **`git-vendored/VERSION` stays 0.5.0 through all five issues** (gcd-ab12.2–.5): owner decision 1 names 0.5.0 as the release; nothing is released by this unit.
