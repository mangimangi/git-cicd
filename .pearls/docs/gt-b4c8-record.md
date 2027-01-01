# gt-b4c8: a bump takes the changelog's Unreleased section

git-semver 0.22.0. No new setting, option or command.

## The rule as built

`update_changelog` in `git-semver/git-semver`, for the root's changelog and a component's alike:

- The section is the first level-two heading whose whole text is `Unreleased` or `[Unreleased]`, in any letter case. Its
  content is everything up to the next level-two heading, or the end of the file.
- The content moves as it is under `## [X.Y.Z] - date`; only the blank lines at its two ends become one. No `### Changed`
  is added.
- The heading stays in its spelling, empty, directly above the new version.
- No commit subjects are read, also when the section was empty: the new version then has its heading only.
- A section that stands below a released version, where older bumps left a `## [Unreleased]`, is taken too. Its heading and
  the new version go above the first `## [`, where a bump without the section writes.
- Without such a section the code path and its output are what they were.

## A description on the command line

`bump --description "<text>"` with an Unreleased section is one more written entry: the written ones move too, and none is
lost. It stands first, above any subheading, since placed last it would fall under whichever subheading ends the section
(`### Fixed`, say). With an empty section it is the only entry.

## What the longer program is for

- `UNRELEASED`, a pattern: finds the heading and its content. Without it a bump cannot tell the section from a version's.
- The branch in `update_changelog`: writes the moved section. Without it the new version buries the section, or never
  empties it.

## Before and after

`git-semver bump minor --description "Needs Python 3.9"` in a scratch repository whose last commit is `feat: csv`.

Before:

```markdown
# Changelog

## [Unreleased]

### Added
- Export as CSV

### Fixed
- An empty file is read

## [0.1.0] - 2026-11-02

### Added
- First release
```

After:

```markdown
# Changelog

## [Unreleased]

## [0.2.0] - 2027-01-01

- Needs Python 3.9

### Added
- Export as CSV

### Fixed
- An empty file is read

## [0.1.0] - 2026-11-02

### Added
- First release
```

## For the owner: three old sections in this repository

The issue says that this repository's own changelogs have no Unreleased section. Three have an old one, far down and with
content: `git-cicd/CHANGELOG.md`, `git-semver/CHANGELOG.md` and `git-vendored/CHANGELOG.md` (`grep -n '^## \[Unreleased\]'
*/CHANGELOG.md`). They are left as they are, as the issue says. Once git-semver 0.22.0 is installed here, the first bump of
each package would move that old text into its new version, so the three are to be tidied before that update is merged.
