# The workspace update job and the upgrade check come in from git-dev

Plan `git-dev-f30c`, units B7 and B8 (one release). Repository: `mangimangi/git-cicd` (packages `git-cicd/`, `git-vendored/`, `git-semver/`). Base: `plan/git-dev-f30c`.

## Why

The private workspace `mangimangi/git-dev` still carries two pieces of the tools' own work: the script that starts vendor updates across a workspace's repositories (`ci/roll-out.sh`, job `roll-out`) and the upgrade check (`checks/upgrade-check`, shipped to this repository as the vendor `git-dev`). The plan ends with git-dev shipping nothing: both move here, under their agreed names. The next unit (B11) then empties git-dev.

Read both in git-dev at its `main` before writing anything (a sibling checkout may be at `../git-dev`; this repository also has the upgrade check installed at `.vendored/pkg/git-dev/`). Read their tests too (`tests/bats/roll-out.bats`, and the upgrade check's tests) and bring across every test that still describes wanted behaviour. Do not change git-dev.

The consumers migrate after this plan from very old versions, by a guide, and are not supported on an old update path. **No alias for an old name, and no baseline for a release of the old repositories**, unless this brief says so.

## Part 1 (B7): git-vendored ships `update-vendored-workspace`

A job in `git-vendored/templates/jobs.json`, manual and on a schedule, with a script beside `update-vendored.sh`, that starts `update-vendored` in every repository of a workspace that needs it. It is git-dev's `roll-out`, with these changes:

- **The list of repositories comes from `git-cicd workspace list`**, not from reading a workspace file. git-vendored does not read git-cicd's files. If `git-cicd workspace list` does not give what the script needs (each repository's name and url, machine-readable), add that to git-cicd in this unit and say so.
- **The start is `git-cicd start update-vendored`**, as today.
- **It knows packages.** A vendor installed from `owner/repo:package` is behind when its installed version is lower than the source's newest `<package>/vX.Y.Z` tag. Read how the installer resolves "latest" and use the same rule; do not write a second one if the installer's can be called or shared.
- **Labels are read.** A release ruled out by a label in the source's `release-labels.json` (`defect`, `eol`) is not "newest": the job starts an update only where a vendor is behind its newest unlabelled release. See `.pearls/docs/ideas/a-read-of-what-is-outdated-that-respects-labels.md`. If the installer already has this read, use it.
- Inputs as today: `vendor` (default `all`) and `mode` (`outdated`, the default and what the schedule runs; `everywhere`).
- Secrets: what it needs and no more. It reads other repositories (`CICD_READ_TOKEN`) and starts workflows in them (`CICD_WRITE_TOKEN`); if one token can do both in practice, still declare the two by their purpose.
- A repository that cannot be read is named with git's reason and started, as today. Exit 1 when any start failed, 2 for a usage error. No token is ever printed.

This repository is not a workspace and does not take the job. Its proof is its tests and one `check-install` case that runs it against scratch repositories through git.

git-vendored's README gets a short section: what the job does, what a workspace must have for it (git-cicd installed, a `git-cicd.workspace.json`), its two inputs, its secrets.

## Part 2 (B8): `check-upgrade` lives in this repository

The upgrade check proves that a repository on an earlier release of the three packages can take the commit under test. It tests the three packages together, so it is this repository's own check, not part of a package: put it under `ci/` (script, baselines file, tests), as the job `check-upgrade`, in place of the job `upgrade-check` that runs `.vendored/pkg/git-dev/upgrade-check`.

- **Baselines: `released` and `previous` only**, each naming the three packages of this repository (`mangimangi/git-cicd:git-vendored`, `:git-semver`, `:git-cicd`) by the requests `latest` and `previous`. `tools-2026-11-28` and `consumers-2026-11` are dropped, with the code that exists only for them (the `gh` and token need of old git-vendored, the old repositories as sources, `git-host` as a tool). Say in the pull request what was deleted.
- The "as released" rehearsal step stays: before a merge releases, the check installs what the merge would release.
- **A local mode, if it is simple**: the check can prove a commit that is not pushed, reading the packages from the local checkout. Three documents describe the need: `upgrade-check-fails-locally-before-push.md`, `local-cicd-check-needs-push-and-bump-writes-auto-changelog.md`, `real-install-override-to-head-needs-pushed-commit.md` (find them under `.pearls/docs/`). If it is not simple, leave it, say why, and keep the documents.
- The line "kept equal to git-dev's VERSION" and its test go; the check has no version of its own.
- The job's `paths` cover what can break an upgrade: the three packages and `ci/`.

Then this repository stops using the vendor `git-dev`: no job, test, script or document here calls or reads `.vendored/pkg/git-dev/`. **Do not remove the installed vendor's files yourself** (sessions do not run `.vendored/install` or `.vendored/remove`); the planning session starts this repository's Remove Vendored job after the merge. Tests must pass both with the vendor's files present and absent.

## Part 3: this repository takes git-semver's shipped jobs

git-semver 0.7.0 ships `check-version` and `release` in `.vendored/pkg/git-semver/jobs.json`, and it is installed here. `.vendored/configs/git-cicd.json` takes both by an include line; the hand-written copies go; `git-cicd generate` is run and its output committed. The generated workflows' steps for those two jobs are the same as before (a test or a diff in the pull request shows it).

## Part 4: one small fix

**A release per new version tag.** When a release run pushes a tag and then fails, the next run finds the tag and makes no release page for it (this happened: `git-cicd/v0.7.0` has a tag and no release). `release` creates the release page for any version tag of the commit that has none, whether or not this run created the tag. Test it. If it is not simple, leave it and file a headache.

## What you must not do

- No change to `mangimangi/git-dev` or any other repository.
- No rename beyond `roll-out` → `update-vendored-workspace` and `upgrade-check` → `check-upgrade`.
- No baseline, source or code path for the old repositories (`mangimangi/git-vendored`, `git-semver`, `git-host`).

## Proof

- Each package's tests and `ci/`'s tests pass. **This unit changes this repository's jobs and what it uses of its installed vendors, so run the suites in both states**: the branch as it is, and a scratch copy with the packages built from this branch installed over it, the workflows regenerated, and `.vendored/pkg/git-dev/` with its manifest removed. Tests read job names and tool paths from this repository's files.
- `git-cicd verify` reports the workflows match the config.
- `check-upgrade` passes on this branch for both baselines, run once before pushing.
- `check-install` passes, with its new case for `update-vendored-workspace`.

While working, run only the tests for what you changed. Run the full `ci/test.sh` once before pushing.

## Release

git-vendored 0.7.0 (a new shipped job). git-semver: a patch if the release fix goes in. git-cicd: a minor only if `workspace list` gains output, otherwise nothing. Each CHANGELOG says what came from git-dev.
