# Changelog

All notable changes to git-semver are recorded here.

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

