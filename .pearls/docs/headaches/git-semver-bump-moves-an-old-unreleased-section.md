# git-semver bump moves an old Unreleased section

## What happened

`git-semver bump minor --subdir git-cicd` moved the entries of an old `## [Unreleased]` section, in the middle of the changelog, into the new 0.38.0 entry. It left an empty `## [Unreleased]` at the top.

## Where

`.vendored/pkg/git-semver/git-semver bump`, on `git-cicd/CHANGELOG.md`, where that section stands just above `## [0.4.2] - 2026-11-28`. Met in gt-f145.

## Impact

The new entry held changes that are not of this release. The changelog had to be restored with git and the entry written by hand.

## Possible fix

Remove the leftover section from `git-cicd/CHANGELOG.md`, or have `bump` read an Unreleased section only above the newest version.
