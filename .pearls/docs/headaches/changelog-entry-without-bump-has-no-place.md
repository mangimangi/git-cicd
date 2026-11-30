# A CHANGELOG entry without a version bump has no place to go

> Captured: 2026-11-29

## What was happening

Implementing gcd-0297.2 (scope: "`CHANGELOG.md`: describe the rename (no version bump)") and gcd-0297.1 ("entry under the unreleased section only if the repo's pattern has one"). `CHANGELOG.md` has only versioned `## [x.y.z] - date` sections, written by `git-semver bump`. `update_changelog` in `.vendored/pkg/git-semver/git-semver` (~line 362) inserts the new entry before the first `"\n## ["`. So a hand-written `## Unreleased` or `## [Unreleased]` section would end up below the next released entry and go stale. gcd-0297.2 added no entry and left the integration PR's bump description to describe the change.

## Headache

Issues ask for a CHANGELOG entry without a version bump, but CHANGELOG.md has no unreleased section and git-semver bump inserts its entry above the first '## [' heading, so a hand-written section would go stale; gcd-0297.2 skipped it and left the bump's description to carry the change
