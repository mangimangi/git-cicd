# The agreed names, and git-semver ships its two jobs

Plan `git-dev-f30c`, units B4d and B6 (one release). Repository: `mangimangi/git-cicd` (three packages: `git-cicd/`, `git-vendored/`, `git-semver/`). Base: `plan/git-dev-f30c`.

## Why

The owner agreed a set of names in the plan ("names say what a thing does or holds; jobs are verb first"). They are built once, now that all three packages are in one repository and the repository runs its own installed packages. The consumers (pearls, madreperla, medici, medici-dev) move after this plan by a migration guide, from very old versions; they have never seen the names this unit removes. **So an old name is not kept as an alias unless this brief says so.** The owner's words: "we only need what's required to migrate the consumers; we don't anticipate long term support".

The only other user of today's names is the private workspace `mangimangi/git-dev`, which moves over in a later unit (B11). What it needs kept is listed below.

## Part 1: the renames

| Today | Becomes | Where |
|---|---|---|
| job `real-install` (and `ci/real-install.sh` or its script, wherever it lives) | `check-install` | this repository's jobs and scripts |
| job `vendor-check` (and `ci/vendor-check.sh`) | `check-vendored` | this repository's jobs and scripts |
| job `version-check` | `check-version` | this repository's jobs; shipped by git-semver (part 2) |
| git-vendored's `validate` (job, workflow, script, command) | `check-vendor-contract` | git-vendored and this repository's jobs |
| `GIT_DEPS_OVERRIDES` | `VENDORED_OVERRIDES` | git-vendored |
| `git-deps.labels.json` | `release-labels.json` | git-vendored, git-semver |
| `VENDOR_PAT` | `CICD_READ_TOKEN` for reading a private vendor; `CICD_WRITE_TOKEN` for opening the pull request | git-vendored |
| `GIT_HOST_TOKEN` | gone (the workspace check reads `CICD_READ_TOKEN`) | git-cicd |

Not in this unit: `upgrade-check` → `check-upgrade` (unit B8, when that check moves in from git-dev; the copy this repository runs today is git-dev's installed file and keeps its name until then) and `roll-out` → `update-vendored-workspace` (unit B7). `check-host` is already done.

Kept as they are: `git-host.requires.json`, `test`, `release`, `update-vendored`, `remove-vendored`, `Verdict / git-cicd:verdict`, `Checks / git-cicd:run`, the `CICD_*` job variables, the `git-cicd`, `git-semver` and `.vendored/*` commands.

Old names still read after this unit, and only these, because git-dev uses them until B11:

- `GIT_DEPS_OVERRIDES`, read when `VENDORED_OVERRIDES` is not set.
- `git-deps.labels.json`, read when a repository has no `release-labels.json`. This repository's own labels file is renamed here.

Before removing any other old name, search `mangimangi/git-dev` at its `main` (a sibling checkout may be at `../git-dev`; if you cannot read it, say so in the pull request and keep the fallback) for a use of it. If git-dev's `main` would stop working once it takes this release, keep the fallback for that name and list it in the pull request. Do not change git-dev.

Write each fallback so removing it later is one deletion, and list every remaining fallback in one place in the package's README ("Old names still read").

Generated workflow files change name with their jobs. The old generated files are removed by the same regeneration, not left behind.

## Part 2: git-semver ships `check-version` and `release`

git-semver gets a `templates/jobs.json` in git-cicd's job format, as git-vendored and git-cicd have, holding:

- `check-version`: what this repository's `version-check` job does today (`git-semver check-bump`, with `CICD_WRITE_TOKEN`, on a pull request into `main`).
- `release`: what this repository's `release` job does today (on a merge into `main`).

`git-semver/install.sh` installs the file and lists it in the manifest. This repository then takes both jobs by include, and its hand-written copies go from `.vendored/configs/git-cicd.json`. Read how an including repository changes a shipped job's branches or paths, and state it in git-semver's README in two or three sentences; a private repository limits its jobs to `main`.

If the same mechanism lets a repository limit branches, git-vendored also ships `check-vendored` (runs `.vendored/check`) and this repository takes it by include. If it does not, leave `check-vendored` as a job each repository writes and say so in the pull request.

## Part 3: four small fixes (each already described in a document in this repository)

1. **One order for the public read token.** Every place git-vendored reads a public vendor uses the same order of tokens. Find the places, pick the order the installer uses, and test it.
2. **`update-vendored` reads private vendors**, and a private vendor's dependency, with `CICD_READ_TOKEN`.
3. **The first install takes no repository-owned field.** A first install writes the vendor-owned registry fields only (`private`, `automerge`, `dependency_mode` are the repository's).
4. **Retire what no repository uses in git-semver**: `bump_on: merge`, `release bump` and `release publish`, `version-bump.yml`, `.semver/`, `templates/AGENTS.md`. Search this repository and `../git-dev` for a use first; if one is found, leave that item and say so.

If any of the four turns out not to be simple, leave it out, say why in the pull request, and file it as a headache. Do not let it hold the renames.

## What you must not do

- No change to `mangimangi/git-dev` or any other repository.
- No alias for an old name beyond the two listed (plus any you had to keep for git-dev, listed in the pull request).
- No rename the table does not list.

## Proof

- Each package's tests pass. **This unit changes what this repository has installed and what its jobs are called, so run the suites in both states**: on the branch as it is, and on a scratch copy where the packages built from this branch have been installed over it and the workflows regenerated (the last unit's `ci/test.sh` already ran both states; keep that). Tests must read job names and tool paths from this repository's files, not state them.
- `git-cicd verify` reports the workflows match the config after regeneration.
- `check-install` (the renamed real install) passes, proving the new names through a real install: `VENDORED_OVERRIDES` honoured; `GIT_DEPS_OVERRIDES` honoured when the new one is unset; `release-labels.json` read; `git-deps.labels.json` read when the new file is absent.
- A test that a first install leaves `private`, `automerge` and `dependency_mode` unset in the registry.
- A test that the included `check-version` and `release` jobs generate the same workflow steps as the hand-written ones did.

While working, run only the tests for what you changed. Run the full `ci/test.sh` once before pushing. Do not run the real install or the upgrade check locally except to prove a change to what they prove.

## Release

Minor bump for each package whose commands, files or shipped jobs change (git-vendored 0.6.0, git-semver 0.7.0; git-cicd 0.8.0 if `GIT_HOST_TOKEN` or anything else it reads changes, otherwise a patch or nothing). Each CHANGELOG lists the renames as "renamed", with the old and new name on one line, and the retired items as "removed".

`.pearls/docs/rules.md`, if this repository holds the rules page, gets the two corrections: `VENDOR_PAT` did two jobs (read and write), and old names are no longer read for a release except the two listed here.
