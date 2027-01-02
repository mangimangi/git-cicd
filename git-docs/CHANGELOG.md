# Changelog

Releases of git-docs. Each entry is written by `git-semver bump` in the pull request that raises the version; merging it into `main` tags and publishes that version.

## [0.18.0] - 2027-01-02

### Added
- **`columns` and `totals` of a view take a path into an object**, with `*` for every key: `cost.*.output` is the sum of `output` over every key of `cost`, and `cost.*.*` gives a total or a column for each key the records have there. A key that is new in the records shows without a change to the view. [An example](docs/state.md#records-an-example), and [the whole form](templates/view.schema) (gt-fe90)

An older git-docs refuses a view with a path: update git-docs first. There is nothing else to do.

### Changed
- **A record's page says its title once**, above the record: the title's field is not among the others, and a Markdown text that begins with the title as a heading is shown without that heading (gt-fe90)

## [0.17.0] - 2027-01-02

### Added
- **`git-docs state <directory>`** hands git-docs's own settings to the state site. List it under `state.tools` to have the section: `{"name": "git-docs", "command": [".vendored/pkg/git-docs/git-docs", "state"]}`. There is nothing else to do (gt-7ba1.1)
- [Publishing](docs/publishing.md#two-sites-in-one-branch) says whose an entry of `links` is: it may lead anywhere, and the build does not check it. That is what every version did (gt-7ba1.5)

## [0.16.0] - 2027-01-02

### Added
- **The state site shows records**: a tool's data files as they are, as a list that can be filtered, sorted, grouped and summed, and each record in full at an address of its own. A state command hands over `<kind>.records/`, `<kind>.schema` and `<kind>.view.json`, and git-docs brings the one viewer: [an example](docs/state.md#records-an-example) (gt-9947)
- **The schema of a view**, `templates/view.schema`, is installed beside the config's. In the schema of a record a field may have a `title`, and `contentMediaType` for a text in Markdown (gt-9947)

An older git-docs refuses the files of a record: update git-docs before a tool whose state command writes them. A repository without such a tool has nothing to do.

## [0.15.0] - 2027-01-02

### Changed
- **The shipped jobs publish to a bucket too.** `publish-docs` and `publish-state` declare the write token and the bucket's two secrets and call all three optional, so an include line grants what the site's destinations need: [In CI](docs/publishing.md#in-ci) has the line for a branch, a bucket and both. A line that grants `CICD_WRITE_TOKEN` works as before. A job of your own for a bucket can go: take the shipped one in its place and run `git-cicd generate` (gt-f145)
- **The jobs file needs git-cicd 0.38.0 or newer.** An update of `all` brings both. An older git-cicd refuses the file with `unknown field secrets_optional`: where only git-docs is updated, update git-cicd first (gt-f145)
- The message of a publish whose token or access key is not set says that the include line is where a job is granted it (gt-f145)

## [0.14.0] - 2027-01-02

### Added
- **A site can be published to a bucket** of a store that speaks the S3 protocol, such as DigitalOcean Spaces. `bucket` and `endpoint`, optional settings at the top level and inside `state`, name it; the access key is in `DOCS_BUCKET_KEY_ID` and `DOCS_BUCKET_SECRET`. As in a branch, a publish removes only what the same site put there before. With `branch` and `bucket` a site goes to both. In CI a bucket takes a job of your own: [To a bucket](docs/publishing.md#to-a-bucket) has an example, and the stores it does not work with yet (gt-b37e)

An older git-docs refuses a config that has one of these settings: update git-docs first. A repository that publishes to a branch only has nothing to do.

### Changed
- **The top-level `branch` has its default, `docs`, only where no `bucket` is set** (gt-b37e)
- A message of a publish that failed or was refused begins with the branch or the bucket it is about (gt-b37e)

## [0.13.0] - 2027-01-02

### Added
- **Two sites can live in one branch.** `directory`, an optional setting at the top level and inside `state`, is where in its branch a site sits; without it, the top, as before. Two sites whose files would meet are refused when the config is read (gt-258c)
- **`git-docs publish-state`** builds the state site and pushes it as `publish` does, to the new setting `branch` inside `state`. Without that setting it is refused. The job **`publish-state`** is shipped beside `publish-docs` and is taken with a line of its own in the same include (gt-258c)
- **`links`**, an optional setting at the top level and inside `state`: links, each a `label` and a `url`, in the footer of every page of that site (gt-258c)

An older git-docs refuses a config that has one of these settings: update git-docs first.

### Changed
- **A publish removes only what its own site put in the branch before.** It was the whole branch that was replaced. `.git-docs`, which `build` writes at the top of a site, now lists the site's files; the next publish removes those the site has no longer and leaves everything else. There is nothing to do (gt-258c)
- **The first publish to a branch of an older version**, whose `.git-docs` has no list: all in the site's directory is taken for the old site and replaced, except what belongs to a site further down, which a `.git-docs` of its own marks. A branch with no `.git-docs` loses nothing: what a site does not write over stays (gt-258c)
- **A publish that another one overtakes is made again on top of it**, where it failed. It is still never forced (gt-258c)
- The last line of a `build-state` whose settings are wrong no longer names the directory (gt-258c)

## [0.12.0] - 2027-01-02

### Added
- **`git-docs build-state`** writes a second site, "Repository state": how the repository uses its tools. Each tool has a command that hands over Markdown documents, its config with the schema, or both; the config becomes a page with each setting's value, meaning and whether it is the default. [docs/state.md](docs/state.md) says how to write such a command (gt-1cb2)
- **`state`, an optional setting**: the `tools` of that site, each with a `name` and a `command`, and the directory it is written to, `out` (default `_state`). An older git-docs refuses a config that has it: update git-docs first. Without it there is nothing to do, and `build` and `publish` are as before (gt-1cb2)

## [0.11.0] - 2027-01-01

### Added
- **`license`, an optional setting**: the path of the repository's license file. The site then has a page with the file's text, the footer of every page names the license by the file's first line and links to that page, and a document's link to the file leads there. Without it the site is as before. An older git-docs refuses a config that has it: update git-docs first, then add `"license": "LICENSE"` to `.vendored/configs/git-docs.json` (gt-3fa0)

### Changed
- **The license is installed with the package**, as `.vendored/pkg/git-docs/LICENSE`: its one condition is that the notice goes with every copy. There is nothing to do (gt-3fa0)

## [0.10.1] - 2026-12-31

### Changed
- **The package no longer says that it moved**: `moved_to` is gone from its `install.json`. A registry keeps the address it has, and the next update is an ordinary one that merges as the registry's `automerge` says. A consumer that has not updated since before git-vendored 0.25.1 still follows the host's redirect from the old name (gcd-3124)

## [0.10.0] - 2026-12-31

### Changed
- **Every hyphen of the site's `title` is drawn as the heavy bar**, where only one that ends a word was. The text is the same. A title such as `my-tools` looks different; there is nothing to edit (gcd-fc70)
- **The package has moved to `mangimangi/git-tools`** (`moved_to` in its `install.json`) and is updated from there from now on. The update that records the new address does not merge itself: a person merges it. git-vendored 0.25.0 has to be installed first; an update of `all` does that by itself, an update of this package by its name does not (gcd-fc70)

## [0.9.1] - 2026-12-31

### Changed
- The repository of the four packages was renamed from `mangimangi/git-cicd` to `mangimangi/git-tools`, and the documents name it so. The old name redirects: a consumer has nothing to do (gcd-073e)

## [0.9.0] - 2026-12-29

### Changed
- **`publish` pushes to the branch `docs` when the config sets no `branch`**; it was `gh-pages`. A repository that publishes with no `branch` set does one of two things (gcd-b22e):
  - to keep publishing where it did, it adds `"branch": "gh-pages"` to `.vendored/configs/git-docs.json`;
  - to take the new default, it sets what serves its site to the branch `docs`. A branch `docs` that holds something else is replaced by the site, and git makes no branch `docs` beside one named `docs/...`: such a repository sets `branch`.

  A repository whose config sets `branch` does nothing.

## [0.8.1] - 2026-12-27

### Changed
- The program does what 0.8.0 does. The host's file that it installs, which the four packages share, needs no `gh` (gcd-f3dc)

## [0.8.0] - 2026-12-27

### Added
- **`git-docs check-config <schema> <file>`** checks a config, any tool's, against its JSON Schema, and prints a line for each finding (gcd-1417)

### Changed
- What is said of a wrong config has another wording, and names the place by its keys, counted from 0: `config: packages[0].documents[1]: ...`. The config is checked against its schema first; a file that is not there and the like is said once the schema allows the config (gcd-1417)
- **A schema whose `pattern` is no regular expression that Python reads fails the build**: a config could not be checked with it (gcd-1417)
- An install has `templates/config.schema` beside the tool, which reads it (gcd-1417)

## [0.7.7] - 2026-12-27

### Changed
- The guide to publishing elsewhere says that the job may declare the upload's credential as a secret of its own name, which git-cicd 0.34.0 allows (gcd-0c45)
- `hosts/github.com.py`, which the packages share, has what git-cicd 0.34.0 needs. Nothing a repository calls or configures changes (gcd-0c45)

## [0.7.6] - 2026-12-27

### Changed
- The README links the one place that says which Python and git the tools need (gcd-9b26)

## [0.7.5] - 2026-12-27

### Changed
- The error for a package's `name` that does not fit words the rule as git-vendored does. The rule is the same (gcd-f19f)

## [0.7.4] - 2026-12-26

### Fixed
- A config that is not UTF-8 ended in a Python traceback, and so did a document, a package's own or one that a command writes. Each is an error that names the file: exit code 2, and 1 for what a command writes (gcd-a30a)

## [0.7.3] - 2026-12-26

### Changed
- The guide names git-vendored's `.vendored/install docs`, which was `.vendored/audit docs`. Nothing a repository calls or configures changes (gcd-32ff)

## [0.7.2] - 2026-12-26

### Changed
- `common.py`, which the packages share, has its helper for a version. Nothing a repository calls or configures changes (gcd-3ae6)

### Removed
- `protected` in the package's `install.json` and so in its installed registry, with git-vendored 0.19.0. Nothing to do (gcd-3ae6)

## [0.7.1] - 2026-12-26

### Fixed
- A version file with a blank line before or after the version was refused. The version is the text without the white space around it, which must be one line (gcd-7d3e)
- A file a command wrote whose name ends in a newline was taken for a document (gcd-7d3e)

## [0.7.0] - 2026-12-26

### Changed
- What is particular to a host is in a file of its own beside the tool, `hosts/github.com.py`, which the four packages share (gcd-7d65)
- No host stands in for another: `publish` in a repository whose host has no adapter took GitHub's form of a token. It is refused, with the file that is missing (exit code 2) (gcd-7d65)
- Where `origin` is a path, the branch does not get the file `.nojekyll`: nobody serves pages from there (gcd-7d65)

### Added
- `host` in the config: what the repository's own host is an instance of, by the name of an adapter, for a repository on an instance of its own of a known platform ([config.schema](templates/config.schema#/properties/host)) (gcd-7d65)

### Fixed
- `publish` did not know the default branch that the checkout knows when a branch or tag is named `origin/<branch>` (gcd-7d65)

## [0.6.1] - 2026-12-26

### Fixed
Places that could have printed a token, with the form it could have had:
- A token is hidden in one way in every place below: its value, its basic and bearer header, each of these percent-encoded as in an address, and the credentials of any address in the text. A value shorter than three characters is not hidden, since it is in nearly every line (gcd-b400)
- `publish`: git's reason, a refusal and the line that says what was published could hold the percent-encoded form of the token, and any form of `CICD_READ_TOKEN`, `GITHUB_TOKEN` or `GH_TOKEN` (gcd-b400)
- `build` and `publish`: an error line of the build, and an error in the config or on the command line, hid nothing (gcd-b400)
- `build` and `publish`: what a package's command prints was printed as it is, in any form. It is printed when the command has ended, its output and then its errors (gcd-b400)
- An argument the command does not take was repeated by Python's argument parser with nothing hidden, such as an address with a token in it; so was the text of an error that ended in a Python traceback. All a command prints now goes through the hiding (gcd-b400)

## [0.6.0] - 2026-12-26

### Added
- An install brings one file more, `.vendored/pkg/git-docs/common.py`: helpers that the tool reads, which the tools of this repository had each written out. Nothing a repository calls or configures changes. A program without the file ends in one line and exit code 2; install the package again (gcd-b789)

## [0.5.0] - 2026-12-26

### Upgrading
- Update with git-vendored 0.16.0 or later, as `.vendored/install all` does: an older one does not install this version.
- **A `_vendor` key in the config is refused** as any unknown key. An install by git-vendored has always taken it out; delete one that is left.

### Added
- `install.json`, from which git-vendored installs the package (gcd-a4b8)

### Removed
- `install.sh`, and the `_vendor` block of the config template (gcd-a4b8)

## [0.4.0] - 2026-12-26

### Upgrading
- **The config has another shape**, and one of the old shape is refused. In `.vendored/configs/git-docs.json` replace `contracts` and `steps` by `packages`, with an entry for each package ([a worked config](docs/site.md#a-worked-config)):
  - `name` and `summary` are those of its `contract.json`;
  - `version_file` is the `VERSION` that was found beside the contract;
  - `schemas` are the contract's `config` schemas, and `documents` its `docs`, now as paths from the repository's root;
  - `commands` are the `steps` about this package, each an array: `"ci/pages.sh"` becomes `["ci/pages.sh"]`. A program without a slash is looked up on the path, so a script at the root is `./name`.
- **`contract.json` is no longer read.** Its `jobs` and `requires` become commands of git-cicd 0.27.0: `["…/git-cicd", "jobs-doc", "<jobs file>"]` and `["…/git-cicd", "requires-doc", "<requirements file>"]`. For `commands`, name a command of the tool that writes its own `--help`. Its `files` and `env` have no replacement: say them in the tool's help or a document. Then delete the file, unless something of yours reads it.
- `git-docs pages` is now `git-docs docs`; so it is in the other three tools (git-cicd 0.27.0, git-semver 0.14.0, git-vendored 0.15.0). The old names are refused.
- What a command writes is at `<package>/<slug>.html`, no longer at `pages/<slug>.html`, and `shared.html` is gone. Links from elsewhere to those pages change.
- In the `paths` of `publish-docs`, drop the contracts.

### Added
- A command can be a program on the path, so a tool installed another way than by git-vendored can write a part of the site ([how to add one](docs/site.md#adding-another-tools-renderer)) (gcd-bfb5)
- How to deliver the site somewhere else than a branch ([Delivering it elsewhere](docs/publishing.md#delivering-it-elsewhere)) (gcd-bfb5)

### Changed
- The site is composed package by package: a package's schemas, what its commands write and its documents are together, under its page (gcd-bfb5)
- Each command has a directory of its own. Two documents that would be one page fail the build, as does a command that writes nothing (gcd-bfb5)

### Removed
- `contract.json` with its schema, and git-docs's own reading of jobs files, host requirements files and help files (gcd-bfb5)

## [0.3.0] - 2026-12-26

### Added
- `git-docs pages <directory>` writes a page of its commands as Markdown, from the `--help` of each, in the form its own `steps` take. [How a tool writes its own reference](docs/site.md#what-a-command-does) is described there. `build` and `publish` have not changed (gcd-d162)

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
