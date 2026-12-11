# Brief claims are stale against the code

> Captured: 2026-12-11

## What was happening

Refining epic gcd-56ee (plan git-dev-f30c units B4d/B6, `.pearls/docs/epics/gcd-56ee.md`) into issues and checking each claim of the brief against the code.

## Headache

The brief says the last unit's `ci/test.sh` already ran the suites in both states: once on the branch as it is, and once with the packages from the branch installed over a scratch copy. Nothing in `ci/`, `git-*/ci` or `git-*/tests` does that.

The brief also lists part 3 item 4 as work to do: retire `bump_on: merge`, `release bump`/`release publish`, `version-bump.yml`, `.semver/` and `templates/AGENTS.md`. git-semver 0.6.0 already did all of it (`git-semver/CHANGELOG.md`, the Removed lines).

The briefs from mangimangi/git-dev describe this repository from an older picture. So each claim has to be checked against the code before it becomes an issue.
