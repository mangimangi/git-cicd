# Old Unreleased sections in our own changelogs

## What happened

gt-b4c8 says that this repository's own changelogs have no Unreleased section. Three have an old `## [Unreleased]` with
content. With git-semver 0.22.0 a bump moves what is under that heading into the new version's section.

## Where

`git-cicd/CHANGELOG.md`, `git-semver/CHANGELOG.md` and `git-vendored/CHANGELOG.md`; `git-semver bump`, once 0.22.0 is
installed here by `update-vendored`. See `.pearls/docs/gt-b4c8-record.md`.

## Impact

None yet. After that install, the next bump of each of the three packages moves the old text into its new version.

## Possible fix

Tidy the three sections before the `update-vendored` pull request for git-semver 0.22.0 is merged.
