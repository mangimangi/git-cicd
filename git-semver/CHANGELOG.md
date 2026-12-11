# Changelog

All notable changes to git-semver are recorded here.

## [0.7.0] - 2026-12-11

### Changed
- chore: bump version to git-vendored/v0.6.0
- pearls: gcd-56ee.7 implemented
- pearls: gcd-56ee.4 implemented
- pearls: gcd-56ee.9 implemented
- pearls: gcd-56ee.2 implemented
- pearls: gcd-56ee.8 implemented
- pearls: gcd-56ee.3 implemented
- gcd-56ee.3: cover templates/remove's once-a-run notice with the old override name
- implement gcd-56ee.7: update-vendored reads private vendors and their dependencies with CICD_READ_TOKEN
- implement gcd-56ee.4: VENDOR_PAT is no longer a declarable secret in git-cicd
- implement gcd-56ee.9: one order for the public read token in every git-vendored reader
- pearls: gcd-56ee.6 implemented
- implement gcd-56ee.6: git-semver ships check-version and release in templates/jobs.json
- implement gcd-56ee.8: first install writes only vendor-owned registry fields
- implement gcd-56ee.3: git-vendored stops reading VENDOR_PAT; GIT_DEPS_OVERRIDES and git-deps.labels.json kept as one-deletion fallbacks
- pearls: gcd-56ee.1 implemented
- pearls: gcd-56ee.5 implemented
- implement gcd-56ee.5: git-semver writes release-labels.json and reads VENDORED_OVERRIDES, old names as one-deletion fallbacks
- implement gcd-56ee.2: rename git-vendored validate to check-vendor-contract (command, ci script, job, workflow)
- implement gcd-56ee.1: rename jobs real-install -> check-install, vendor-check -> check-vendored, version-check -> check-version
- estimate: finalization commit (uncommitted changes)
- pearls: estimate gcd-56ee.9
- pearls: estimate gcd-56ee.8
- pearls: estimate gcd-56ee.7
- pearls: estimate gcd-56ee.6
- pearls: estimate gcd-56ee.5
- pearls: estimate gcd-56ee.4
- pearls: estimate gcd-56ee.3
- pearls: estimate gcd-56ee.2
- pearls: estimate gcd-56ee.1
- refine: finalization commit (uncommitted changes)
- refine gcd-56ee: ten issues, planning doc decisions
- pearls: create issue gcd-56ee.10
- pearls: create issue gcd-56ee.9
- pearls: create issue gcd-56ee.8
- pearls: create issue gcd-56ee.7
- pearls: create issue gcd-56ee.6
- pearls: create issue gcd-56ee.5
- pearls: create issue gcd-56ee.4
- pearls: create issue gcd-56ee.3
- pearls: create issue gcd-56ee.2
- pearls: create issue gcd-56ee.1
- create epic gcd-56ee: The agreed names, and git-semver ships check-version and release
- chore: install git-cicd v0.7.0, git-semver v0.6.1, git-vendored v0.5.2 (#92)

## [Unreleased]

### Changed
- renamed: the README's example job `version-check` -> `check-version` (gcd-56ee.1)
- renamed: git-deps.labels.json -> release-labels.json (old name still read) (gcd-56ee.5)
- renamed: GIT_DEPS_OVERRIDES -> VENDORED_OVERRIDES (old name still read) (gcd-56ee.5)

### Added
- added: `templates/jobs.json` shipping the git-cicd jobs `check-version` (Check Version: `check-bump` on pull requests into `main`, with `CICD_WRITE_TOKEN`) and `release` (Release: on merge into `main`), installed as `.vendored/pkg/git-semver/jobs.json` and listed in the manifest; a repository takes them with the include line in the README's "The jobs git-semver ships" instead of writing them (gcd-56ee.6)

## [0.6.1] - 2026-12-11

### Changed
- README: the requirement file is read by git-cicd workspace check, not git-host (gcd-36c3.4)

## [0.6.0] - 2026-12-10

### Changed
- gcd-86ca: **git-semver now lives in [`mangimangi/git-cicd`](https://github.com/mangimangi/git-cicd) as its package `git-semver/`**, released as the tags `git-semver/vX.Y.Z` of that repository and installed by git-vendored as `mangimangi/git-cicd:git-semver` (see the README's Installation). Its files came across with their history up to 0.5.1 (brought across from `mangimangi/git-semver` `main` at `fd3565d`). The package is versioned by `git-semver/VERSION` (the component `git-semver` of that repository's `.vendored/configs/git-semver.json`) and tested by that repository's `test` job at its own gate (99% line coverage of `git-semver` and `release`, in total and per file). `ci/test.sh` names `git-cicd/git-cicd check --setup` (from the repository's root) as the setup to run.
- `install.sh` is the package's installer under git-vendored's package contract (vendor address `mangimangi/git-cicd:git-semver`): it copies the files from the checkout's `git-semver/` (a download reads `git-semver/...` at the tag `git-semver/vX.Y.Z` of `mangimangi/git-cicd`, the default repository); it takes the version as `git-semver/vX.Y.Z`, `vX.Y.Z`, `X.Y.Z` or a commit id and refuses anything else, another package's tag or a `VENDOR_PACKAGE` other than `git-semver` among it, naming what it was given. The registry it ships (`templates/config.json`, `_vendor`) names `"repo": "mangimangi/git-cicd", "package": "git-semver"`. What it installs does not move (`.vendored/pkg/git-semver/`, `.vendored/configs/git-semver.json` created only when missing, `.vendored/manifests/git-semver.schema`). A repository that installed git-semver from `mangimangi/git-semver` keeps updating from there until it is moved.

### Fixed
- gcd-86ca: **A config that is not valid JSON is one named error.** Every git-semver command that reads `.vendored/configs/git-semver.json` (or the file `--config` names) — `version`, `check`, `check-bump`, `bump`, `bump-all`, `tag`, `releasable` — printed a Python traceback for a config with a typo; each now prints `Error: <file>: invalid JSON: <parse error>` and exits 1. `release` already did (`Error: <file> is not valid JSON: <parse error>`).
- **`templates/config.schema` describes `changelog` as git-semver accepts it**: an object (`enabled`, `file`, `ignore_prefixes`) or a boolean (deprecated). The field had `"type": "object"`, so git-vendored's audit failed a config with `"changelog": false` (`[FAIL] changelog: expected object, got bool`) although git-semver reads it; the field now has no `type` (the audit format has no type for both, and checks no type where none is given) and its description says what is accepted. The code is unchanged.

### Removed
- gcd-86ca: **bump-on-merge.** The version is always bumped in the pull request. `"bump_on"` is accepted only as `"pull_request"`; `release` (on a merge or a manual run) and `git-semver check-bump` refuse a config with any other value, or with no `"bump_on"`, with one error naming the config file, saying bump-on-merge was removed in 0.6.0 and what to do, and exit 1. Commands that never read `bump_on` (`version`, `bump`, `bump-all`, `tag`, `released`, `releasable`, `build-name`, the label commands) are unchanged.
- **`release bump` and `release publish`**, and the code only they used (the merge bump: `bump-all` after a merge, the push-or-pull-request fallback on a protected branch, publishing a `chore: bump version` commit). `release` takes no subcommand and refuses one; with none it tags the landed commit exactly as before for `"bump_on": "pull_request"`.
- **`templates/github/workflows/version-bump.yml`** and everything in `install.sh` that installed it or reasoned about it (first-install detection, the git-cicd release detection); the registry no longer protects `.github/workflows/version-bump.yml`. `install.sh` installs nothing under `.github/`.
- **The `.semver/` location**: `release` no longer reads `.semver/config.json`, and `install.sh` no longer looks for `.semver/git-semver`.
- **`templates/AGENTS.md`**, and the `install` config object (`on_merge`, `automerge`) from the schema and the README. An `install` object left in a config is ignored as before (it stays a reserved key, never read as a subdirectory component).
- `templates/semver/` is gone: the default config and registry it held is now `templates/config.json`, which `install.sh` reads; the default config sets `"bump_on": "pull_request"`.

**A repository on the old flow** (bump on merge, `version-bump.yml`): set `"bump_on": "pull_request"` in `.vendored/configs/git-semver.json`; run `git-semver check-bump` in pull requests (a git-cicd `version-check` job on `open`) and `release` with no subcommand on merge (a git-cicd `release` job on `merge`), as the README's "Releasing with git-cicd" shows; delete `.github/workflows/version-bump.yml`; raise the version in each pull request with `git-semver bump <patch|minor|major> --no-push`.

## [0.5.1] - 2026-11-29

### Changed
- gsv-4fd1: check-bump makes no commit it is not going to push (#139)
- gsv-3405: the README stops pointing at git-deps (#138)
- chore: install git-dev v0.1.1 (#137)
- chore: install git-vendored v0.2.3 (#136)
- Revert "git-dev is a private vendor: say so in its config" (#135)
- git-dev is a private vendor: say so in its config (#134)
- Every pull request runs the upgrade check (plan git-dev-0b7f) (#133)
- chore: install git-dev v0.1.0 (#131)
- chore: install git-semver v0.5.0, git-vendored v0.2.1 (#130)
- chore: install git-deps v0.2.0 (#129)
- chore: install git-cicd v0.4.2, git-semver v0.3.0, git-vendored v0.1.0 (#128)

## [Unreleased]

### Fixed
- check-bump in fixing mode decides whether the bump could be pushed (token, source branch on origin, not the target or a release branch, not moved on) before writing anything; by default, when it cannot, it makes no commit and changes no file, fails with the reason and the git-semver bump command, so a local run (git-cicd check) no longer leaves an unpushed bump commit in the checkout. An explicit --fix still makes the commit and says it was not pushed; --no-fix and CI pushes are unchanged

### Changed
- README, AGENTS.md, the labels schema's description and the code comments no longer point at git-deps: git-deps.labels.json is described as what an installer (git-vendored first) reads before it installs a version, and GIT_DEPS_OVERRIDES as the variable under which an installer installs a tool at an unreleased ref for one run; both names are historical and kept. Behaviour, file name, variable name and file format are unchanged

## [0.5.0] - 2026-11-28

### Added
- git-host.requires.json: what git-semver requires of its host (version tags v* and */v* never moved or deleted; main up to date before a merge with bump_on pull_request), in git-host format 1; install.sh installs it next to the tool and lists it in the manifest, and copies files from VENDOR_CHECKOUT when the framework gives one

## [0.4.0] - 2026-11-28

### Changed
- tag, a tagging bump or bump-all, and release with or without a subcommand refuse (non-zero, one message naming GIT_DEPS_OVERRIDES, nothing tagged, pushed or released) while the git-deps override variable GIT_DEPS_OVERRIDES is set to a non-empty value; unset or empty, and for read-only commands and --no-push bumps, nothing changes

## [0.3.0] - 2026-11-28

### Added
- build-name subcommand: prints dev-<12 hex> (or 0.0.0-dev.<12 hex> with --semver) for a build of an unreleased commit, from the commit alone, and refuses a released commit
- releasable subcommand: exits 0 when a commit is on the default branch, the check every tagging path makes
- default_branch config key: the branch whose commits may be tagged (default: the remote's HEAD)

### Changed
- tag, a tagging bump or bump-all, and release in every mode refuse (non-zero, nothing tagged, pushed or released) a commit that is not reachable from the default branch's tip as the remote has it; a command that used to tag on any branch now refuses off the default branch, and a repository that releases from another branch sets default_branch

## [0.2.0] - 2026-11-28

### Added
- git-deps.labels.json: a documented, versioned labels file (format 1) git-semver reads and writes
- label, unlabel and labels subcommands record, withdraw and list labels of released versions

### Changed
- latest is no longer created or moved on any path and tags are never force-pushed; a repository or script that fetched from the latest ref names a version tag (vX.Y.Z) or the default branch instead, and an existing latest tag is left in place and ignored

## [0.1.2] - 2026-11-28

### Changed
- Python 3.11 or later is required (requires-python >=3.11; 3.10 reached end of life), and the test job runs on 3.11; the bats tests of ci/setup.sh no longer depend on the Pythons or tool cache of the machine running them
- check-bump fixing mode: with bump_on pull_request (push_bump, --fix/--no-fix) it commits a missing patch bump and pushes it to the pull request branch with CICD_WRITE_TOKEN, refusing target/release branches, forks and moved-on branches; the test suite strips real tokens

