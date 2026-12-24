# Changelog

Releases of git-docs. Each entry is written by `git-semver bump` in the pull request that raises the version; merging it into `main` tags and publishes that version.

## [0.1.0] - 2026-12-24

### Upgrading
- Coming from `git-cicd docs`, see "Upgrading" of git-cicd 0.20.0. A `_site/` that git-cicd wrote is refused by `build`: remove it once.

### Added
- The package git-docs: the documentation site, moved out of git-cicd. `git-docs build` and `git-docs publish` do what `git-cicd docs build` and `docs publish` did; the config is `.vendored/configs/git-docs.json`, and the job `publish-docs` ships in git-docs's `jobs.json` (gcd-54f8)
