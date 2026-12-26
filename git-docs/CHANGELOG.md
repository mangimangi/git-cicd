# Changelog

Releases of git-docs. Each entry is written by `git-semver bump` in the pull request that raises the version; merging it into `main` tags and publishes that version.

## [0.3.0] - 2026-12-26

### Added
- `git-docs pages <directory>` writes a page of its commands as Markdown, from the `--help` of each, in the form its own `steps` take. [How a tool writes its own reference](docs/site.md#pages-of-your-own) is described there. `build` and `publish` have not changed (gcd-d162)

### Removed
- `docs/cli.md`. A contract's `commands` works as before; the four packages here no longer use it (gcd-d162)

## [0.2.0] - 2026-12-26

### Upgrading
- A schema a contract names must be a JSON Schema, with `$schema`. One in git-vendored's older format, `{"fields": {...}}`, fails the build: put each field under `properties` and the required ones in the list `required`.
- A JSON Schema with a word git-docs does not know, or a definition nothing refers to, fails the build too, naming it.

### Added
- A package's page shows the whole schema of each config file: a table for the file and for each object in it, with the type, default, allowed values, limits, examples and meaning of every field, and a section for each definition, linked where it is used ([how](docs/site.md#a-schema-on-the-site)). It showed the top-level keys only (gcd-6e6c)
- A document's link to a schema, or to a part of it (`config.schema#/$defs/job`), leads to that part of the reference; one that names nothing fails the build (gcd-6e6c)

### Changed
- `templates/config.schema` is a JSON Schema and has every setting. The pages link to it in place of their table (gcd-6e6c)

### Removed
- The older schema format (gcd-6e6c)

## [0.1.0] - 2026-12-24

### Upgrading
- Coming from `git-cicd docs`, see "Upgrading" of git-cicd 0.20.0. A `_site/` that git-cicd wrote is refused by `build`: remove it once.

### Added
- The package git-docs: the documentation site, moved out of git-cicd. `git-docs build` and `git-docs publish` do what `git-cicd docs build` and `docs publish` did; the config is `.vendored/configs/git-docs.json`, and the job `publish-docs` ships in git-docs's `jobs.json` (gcd-54f8)
