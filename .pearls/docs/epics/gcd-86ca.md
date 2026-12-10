# git-semver comes into this repository as the package `git-semver/`

> Unit B4c of plan `git-dev-f30c` (the owner's planning workspace `mangimangi/git-dev`, private). Agreed with the owner on 2026-12-10. Facts below were read at git-semver `main` (0.5.1) and this repository's `plan/git-dev-f30c` (git-vendored already a package) and must be re-checked before use.

## Problem

The suite's three tools are becoming three packages of this repository (rule 1 in `AGENTS.md`). `git-cicd/` and `git-vendored/` are packages already. git-semver still lives in `mangimangi/git-semver` and releases on that repository's root tags.

This unit brings git-semver's code into `git-semver/` here and makes it a package like the other two. It also removes the parts of git-semver no repository will use (entry 3) and fixes two small, certain defects (entry 4). Nothing else about what git-semver does changes.

Nothing is released by this unit. The owner releases `git-vendored/v0.5.0` and `git-semver/v0.6.0` together later; until then this repository goes on running the git-semver it has installed from `mangimangi/git-semver`.

## The rules this unit is held to

The fifteen rules in `AGENTS.md`. In particular: no behaviour, name or interface changes beyond what is stated here (the agreed renames are a later unit); packages meet only through documented files, the repository's config, or an optional call; tests build the world they describe; read how the code does a thing before changing it. Never edit a file under `.vendored/`. When this document is silent or a boundary is unclear, stop and ask (`madp stop "<question>"`); do not decide by building.

Follow what `git-vendored/` did in this repository (commit `e7f3cf7`) wherever this document does not say otherwise: where its `ci/` scripts live, how `ci/test.sh` and `ci/setup.sh` hand over to a package, how its component and jobs are written.

## How to work

While working, run the tests for what you changed. Run `ci/test.sh` for the package once before pushing. Do not run `real-install` or the upgrade check locally: the pull request's checks run them.

## Decided by the owner (do not reopen)

1. The package is `git-semver`, in `git-semver/`. `git-semver/VERSION` is `0.6.0`, to be tagged `git-semver/v0.6.0` when the owner releases.
2. History comes across: `git subtree add --prefix=git-semver https://github.com/mangimangi/git-semver main` (or an equivalent merge that keeps the commits), as `git-vendored/` was brought (see commit `0986d5e` in this branch's history); what does not belong to a package is removed from `git-semver/` in a following commit. This repository now allows merge commits, and this unit's pull request will be merged with one, so do not squash or rebase the brought commits yourself. If it cannot be done cleanly, say why in the pull request and bring the files as a copy with a changelog line naming the source commit. Do not force it.
3. The old update path of consumers (git-vendored 0.0.31, git-semver 0.1.x) is not supported: do not add or keep anything for it.
4. What git-semver installs into a repository does not move (`.vendored/pkg/git-semver/…`, its config at `.vendored/configs/git-semver.json`).

## What ships

- git-semver's files under `git-semver/`, versioned, tested and checked as part of this repository
  - issue: gcd-86ca.1
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: new `git-semver/` holding from `mangimangi/git-semver` `main`: `git-semver`, `release`, `install.sh`, `git-host.requires.json`, `templates/`, `pyproject.toml`, `README.md`, `CHANGELOG.md`, `VERSION`, `docs/`, `tests/`, and its own `ci/` scripts as `git-semver/ci/`; `.vendored/configs/git-semver.json` (a `git-semver` component); `.vendored/configs/git-cicd.json`; `ci/test.sh`, `ci/setup.sh`; the generated workflows; `AGENTS.md`
  - shape: what belongs to a repository and not to a package does not come in (`.github/`, `.vendored/`, `.pearls/`, `.madreperla/`, `.codex`, `.gitignore`, `LICENSE`, `AGENTS.md`, `madreperla.yaml`, `pearls.yaml`, any labels file). git-semver's kept ideas and headaches (`.pearls/docs/ideas/`, `headaches/`, not the archive) are copied into this repository's `.pearls/docs/`, with `git-semver-` before a file name only where one of that name exists; its tracker is not copied. git-semver's config here gains the component `git-semver` (`version_file` `git-semver/VERSION`, the `files` the package ships, its changelog). `ci/test.sh` runs the package's pytest and bats suites at git-semver's own coverage gate; the `test` job's `paths` cover the package. The existing `version-check` and `release` jobs of this repository are not changed: they keep running the installed git-semver. Workflows are regenerated with `python3 git-cicd/git-cicd generate` and committed. `AGENTS.md` gains the few lines a session working on the package needs.
  - acceptance criteria: `ci/test.sh` passes all three packages, each at its own gate, with at least as many git-semver tests as `mangimangi/git-semver` `main` has before entry 3 removes any (state both numbers); `.vendored/pkg/git-semver/git-semver version --subdir git-semver` prints `0.6.0`; `check-bump --base origin/plan/git-dev-f30c --no-fix` passes; a change under `git-semver/` alone requires a bump of that component only (shown on a scratch commit); `python3 git-cicd/git-cicd verify` passes.

- The package installs as a package
  - issue: gcd-86ca.4
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-semver/install.sh`, its tests; the registry it ships
  - shape: `git-semver/install.sh` is the package's installer under the package contract, written the way `git-cicd/install.sh` and `git-vendored/install.sh` are (files taken from `$VENDOR_CHECKOUT/git-semver/…`; a version given as `git-semver/vX.Y.Z`, `vX.Y.Z` or `X.Y.Z`, checked, never built by gluing a prefix onto a string). The registry it ships names `"repo": "mangimangi/git-cicd", "package": "git-semver"` with today's other fields. No root installer and nothing for installs made from `mangimangi/git-semver`: those move by the owner's migration guide.
  - acceptance criteria: a test that builds a scratch repository and a local vendor repository reached by `file://` (a copy of this checkout committed and tagged `git-semver/v0.6.0` and `git-semver/v0.6.1` in the test): `.vendored/install mangimangi/git-cicd:git-semver` with the package's git-vendored installs the files `mangimangi/git-semver`'s installer installs at 0.5.1, less what entry 3 removes (compare the manifests in the test), then updates 0.6.0 to 0.6.1, and a second run changes nothing. `git-vendored/ci/real-install.sh` gains nothing; if one of its `package` cases can take `git-semver` as a second real package without new machinery, say so in the pull request and leave it.

- What no repository uses is removed
  - issue: gcd-86ca.2
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-semver/release`, `git-semver/git-semver`, `git-semver/templates/`, `git-semver/install.sh`, the package's tests, README, `templates/config.schema`
  - shape: removed, with their tests and every mention: `bump_on: merge` (the version is always bumped in the pull request; `bump_on` stays accepted only with the value `pull_request`, any other value is refused with a message saying bump-on-merge was removed in 0.6.0 and what to do), `release bump` and `release publish`, `templates/github/workflows/version-bump.yml`, the `.semver/` config location and `templates/semver/`, `templates/AGENTS.md`, the `install` config object (`on_merge`, `automerge`) if nothing else reads it. Before removing each, show with `grep` across this repository and the checkouts of `mangimangi/git-vendored`, `git-semver`, `git-host` that nothing configured there uses it; if something does, leave that one and say so. Do not remove anything not named here.
  - acceptance criteria: the pull request lists each thing removed with the evidence that nothing used it; `release` on a merge and by hand behaves as today for `bump_on: pull_request` (its existing tests pass unchanged); a config with `bump_on: merge` or none fails with the stated message; the changelog's 0.6.0 entry says what was removed and what a repository on the old flow does.

- Two small defects
  - issue: gcd-86ca.3
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-semver/git-semver`, `git-semver/release`, `git-semver/templates/config.schema`, tests
  - shape: (a) a config file that is not valid JSON is reported by every command that reads it as one named error (the file, the parse error, non-zero exit), never a traceback; reproduce it first. (b) `templates/config.schema` describes `changelog` as the code accepts it: check whether the code accepts a boolean as well as an object; make the schema say exactly what the code accepts, and do not change the code. If either turns out not to be a defect at this commit, say so and change nothing for it.
  - acceptance criteria: a test for each that fails before and passes after; nothing else changes.

- The documents say where git-semver lives
  - issue: gcd-86ca.5
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-semver/README.md`, the root `README.md`, `AGENTS.md`, `git-semver/CHANGELOG.md`
  - shape: install and update instructions name `mangimangi/git-cicd:git-semver`. The root README lists the package.
  - acceptance criteria: every path and command the documents name exists at the commit.

## Acceptance criteria

- Every entry's criteria hold. No test is skipped or loosened; tests deleted are only those of what entry 3 removes.
- On the pull request: `Verdict / git-cicd:verdict` is success with `test`, `real-install`, `vendor-check` and `upgrade-check` among the jobs that ran.
- `git diff --stat` shows nothing under `git-cicd/` or `git-vendored/` except what an entry names.

## Out of scope

- Releasing; any change in `mangimangi/git-semver`; any handover from it.
- This repository running the package it holds instead of the git-semver it has installed.
- Any rename; shipping `check-version` and `release` as jobs a repository includes (a later unit); any other fix.

## Issues

| Issue | Entry | Blocked by |
|---|---|---|
| gcd-86ca.1 | git-semver's files come in as `git-semver/` with history; CI, config, workflows, AGENTS.md | — |
| gcd-86ca.2 | removals (bump-on-merge, `release bump`/`publish`, `version-bump.yml`, `.semver/`, `templates/semver/`, `templates/AGENTS.md`, `install` object) | gcd-86ca.1 |
| gcd-86ca.3 | two defects (invalid JSON config; `changelog` in `config.schema`) | gcd-86ca.1 |
| gcd-86ca.4 | `git-semver/install.sh` as the package installer | gcd-86ca.1, gcd-86ca.2 |
| gcd-86ca.5 | documents name `mangimangi/git-cicd:git-semver` | gcd-86ca.2, gcd-86ca.4 |

Facts re-checked at refinement (mangimangi/git-semver `main` fd3565d, 0.5.1): 576 pytest and 62 bats tests; the doc's file list holds (`ci/` has `setup.sh`, `test.sh`; `tests/bats/` has `guard`, `install`, `setup`, `test`); no copied idea or headache name collides with one here.

## Refinement decisions

- `templates/semver/config.json` is moved to `git-semver/templates/config.json`, not deleted (gcd-86ca.2, gcd-86ca.4): it is the default config and the only file holding the `_vendor` registry, which entry 2 requires the package to ship; the path follows `git-cicd/templates/config.json`.
- The bump-on-merge refusal is made only where the code reads `bump_on` today (`release`'s `read_bump_on`, git-semver's `push_bump` default and `check-bump`); other commands are unchanged (gcd-86ca.2): the doc says nothing else about what git-semver does changes.
- `install` stays a reserved config key after the `install` object is removed from schema and docs (gcd-86ca.2): otherwise an old config's `install` object would be read as a subdirectory component, a behaviour change the doc does not ask for.
- The `changelog` field of `config.schema` loses its `type` and its description says object or (deprecated) boolean (gcd-86ca.3): git-vendored's audit format has one type per field and no union, and skips a field without one; the doc forbids changing the code.
- `git-semver/ci/test.sh`'s setup hint becomes `git-cicd/git-cicd check --setup (from the repository's root)` (gcd-86ca.1), as `git-vendored/ci/test.sh` line 20 does; the package's own gate (99% total and per file of `git-semver`, `release`) is kept.
- git-semver's tags are not fetched or pushed with the subtree (gcd-86ca.1): this repository's root tags `vX.Y.Z` belong to its root component.
- Order: removals (gcd-86ca.2) before the installer (gcd-86ca.4) because the installer's manifest test compares against 0.5.1 less the removals; documents (gcd-86ca.5) last so they describe what exists.

## For the pull request

State in the pull request's body (gcd-86ca.1's acceptance criteria, gcd-86ca.7):

- git-semver's tests before the removals (gcd-86ca.2): source `mangimangi/git-semver` `main` fd3565d, 576 pytest and 62 bats (install 35, setup 14, test 9, guard 4); here at 5f75679 (gcd-86ca.1, `git-semver/`), the same 576 pytest and 62 bats (`python -m pytest --collect-only -q tests` with git-semver's CI venv; `grep -c '^@test' tests/bats/*.bats`).
- `ci/test.sh` from the root, `git-cicd/git-cicd check --setup --job test` on a full checkout at e9bf81a (after gcd-86ca.6): passed. git-cicd 907 pytest, 52 bats, 100% of `git-cicd`; git-vendored 1373 pytest, 311 bats, 100% of its six scripts; git-semver 526 pytest, 54 bats, 100% of `git-semver` and `release` (fewer than 576/62 because gcd-86ca.2 removed bump-on-merge, `release bump`/`publish` and the `.semver/` location with their tests).
- gcd-86ca.6: git-vendored's `released_commit()` (`git-vendored/tests/conftest.py`) did not find the pre-move releases 0.1.0, 0.2.0 and 0.4.1 through the merge 5b719d6 (no file changes) without `--full-history`; that failed 1 test and errored 9 on any full checkout, `plan/git-dev-f30c` included.
