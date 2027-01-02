# Changelog

All notable changes to git-semver are recorded here.

## [0.23.0] - 2027-01-02

### Added
- **`git-semver state <directory>`** hands the state site of git-docs this repository's settings and a list of its components, each with its current version and the file that is read from. With git-docs 0.16.0 or newer, list it under `state.tools` to have the section: `{"name": "git-semver", "command": [".vendored/pkg/git-semver/git-semver", "state"]}`. There is nothing else to do (gt-7ba1.4)

## [0.22.1] - 2027-01-01

### Changed
- **The license is installed with the package**, as `.vendored/pkg/git-semver/LICENSE`: its one condition is that the notice goes with every copy. There is nothing to do (gt-3fa0)

## [0.22.0] - 2027-01-01

### Changed
- **A bump takes the changelog's Unreleased section**: where the file has `## Unreleased` or `## [Unreleased]`, in any letter case, what is under it moves into the new version's section, and the heading stays, empty, on top. No commit messages are added then, also when the section was empty; a `--description` is one more entry, before the moved ones. Before the first bump with this version, tidy what earlier releases left under that heading, wherever in the file it stands: all of it moves into the next version. A changelog without such a section is written as before (gt-b4c8)

## [0.21.3] - 2026-12-31

### Changed
- **The package no longer says that it moved**: `moved_to` is gone from its `install.json`. A registry keeps the address it has, and the next update is an ordinary one that merges as the registry's `automerge` says. A consumer that has not updated since before git-vendored 0.25.1 still follows the host's redirect from the old name (gcd-3124)

## [0.21.2] - 2026-12-31

### Changed
- **The package has moved to `mangimangi/git-tools`** (`moved_to` in its `install.json`) and is updated from there from now on. The update that records the new address does not merge itself: a person merges it. git-vendored 0.25.0 has to be installed first; an update of `all` does that by itself, an update of this package by its name does not (gcd-fc70)

## [0.21.1] - 2026-12-31

### Changed
- The repository of the four packages was renamed from `mangimangi/git-cicd` to `mangimangi/git-tools`, and the documents name it so. The old name redirects: a consumer has nothing to do (gcd-073e)

## [0.21.0] - 2026-12-27

### Changed
- **`git-semver release` needs no `gh`**: a release page is looked for and made with requests to the host's API. From a shell, set `CICD_WRITE_TOKEN`: the login that `gh auth login` stored is no longer used. Without any token the tags are pushed, no page is made, and the command says what to set (gcd-f3dc)

## [0.20.0] - 2026-12-27

### Changed
- **`default_branch` that is no branch's name alone (empty, with white space, or `refs/...`) is refused by every command that reads the config**, where only those that asked for the branch refused it (gcd-1417)
- **What is said of a wrong config has another wording**, `<config>: web.files: expected array or null, got {}`: it is checked against its schema. A typing slip in a key is `unknown field <key> (allowed: ...)` (gcd-1417)
- The schema says what `null` means at the five keys that take it; that they do is not new (gcd-1417)
- An install has `templates/config.schema` beside the tool, which reads it (gcd-1417)

## [0.19.0] - 2026-12-27

### Changed
- **The job `release` declares `CICD_WRITE_TOKEN`**, and `release` pushes the tags and makes their pages with it: with git-cicd 0.34.0 the run's own token only reads. Write the include line as `"release": {"secrets": ["CICD_WRITE_TOKEN"]}`, which the version before takes too, and have the secret set with Contents: read and write; without the line `git-cicd validate` refuses the config. Where the variable is not set, as in a shell, nothing changes. A tag pushed with it starts the workflows that wait for a tag, which one pushed with the run's token did not (gcd-0c45)

## [0.18.4] - 2026-12-27

### Changed
- The README links the one place that says which Python and git the tools need (gcd-9b26)

## [0.18.3] - 2026-12-27

### Changed
- The host's file is given the token a release page is made with, where GitHub's command line looked for one itself: `GH_TOKEN`, else `GITHUB_TOKEN`, as before. Nothing a repository calls or configures changes (gcd-f19f)

## [0.18.2] - 2026-12-26

### Fixed
- `check-bump` did not see a changed file whose name git quotes, such as `docs/café.md` or one with a quote or a tab, though a pattern of `files` matches it. **It asks for a bump on a branch that it passed until now**, where that was wrong (gcd-a30a)
- A config that is not UTF-8 ended in a Python traceback, and so did a version file, a changelog, a file of `updates` and `release-labels.json`. Each is an error that names the file, with exit code 1; in a commit that `check-bump` reads, such a version is no valid X.Y.Z (gcd-a30a)

## [0.18.1] - 2026-12-26

### Changed
- The guide no longer names `.vendored/audit` and the installed copy of the config's schema, which git-vendored 0.20.0 removes. git-semver refuses a config that breaks the schema itself, as before (gcd-32ff)

## [0.18.0] - 2026-12-26

### Changed
- `files` match as the `paths` of a git-cicd job do, and a pattern may have more than one `**`. Look through yours:
  - `src/**/x/*.js` matches `src/q/x/a.js`, and `**/tests/**` matches `a/tests/b/c.py`; neither did
  - `src/**/a*.py` no longer matches `src/a/b/c.py`
  - `[ab]` is no set: `[ab].py` matches the file of that name only, not `a.py`. Write a pattern for each, or `?`
  - `docs/**` no longer matches a file named `docs`. Add `docs` for one (gcd-3ae6)
- A version is `X.Y.Z` without leading zeros, as Semantic Versioning says: `01.2.3` in a version file, a command or a label is an error, where it was read as `1.2.3`, and a tag `v01.2.3` is no version tag. Write `1.2.3` (gcd-3ae6)
- Every command works from any directory of the repository and reads the config at its root. A relative path on the command line starts where the command is typed. Outside a repository a command ends with exit code 2, also `version` and `bump`, which needed none; `docs` still needs none (gcd-3ae6)
- A component without `version_file` is a config error that names it. It used the root's `VERSION`: write `"version_file": "VERSION"` to keep that, or name its own file (gcd-3ae6)
- `check-bump` pushes no bump to the default branch, `default_branch` of the config or else what `origin` says, where it had the names `main` and `master`. It pushes to a branch `master` in a repository whose default is `main`, and refuses `trunk` where that is the default. When nobody says which branch it is, it pushes nothing and says so: set `default_branch` (gcd-3ae6)

### Removed
- The command `check`, with `--since`. Use `check-bump --base <commit> --no-fix`, whose exit codes are the other way round: 0 when nothing is missing, 1 when a version has to go up (gcd-3ae6)
- `true`, `false` and `null` for `changelog`. Delete `true` and `null`, and write `{"enabled": false}` for `false`; any of them is a config error that says so. In a component `true` and `null` turned the changelog on whatever the top level says: write `{}` there (gcd-3ae6)
- `protected` in the package's `install.json` and so in its installed registry, with git-vendored 0.19.0. Nothing to do (gcd-3ae6)

## [0.17.1] - 2026-12-26

### Fixed
- The values of the config were not checked for their type. `"push_bump": "false"` turned pushing on, an unknown word in `updates` left the file as it was without a message, and `"changelog": "x"` or `"version_file": 5` ended in a Python traceback. Each is an error that names the key, from every command that reads the config. `null` and a boolean `changelog` mean what they did (gcd-7d3e)
- A newline at the end of a label's `commit` or `date` in `release-labels.json` was accepted (gcd-7d3e)

## [0.17.0] - 2026-12-26

### Changed
- What is particular to a host and to a runner is in files of their own beside the tool, `hosts/github.com.py` and `runners/github-actions.py`, which the four packages share (gcd-7d65)
- No host stands in for another. In a repository whose host has no adapter, `release` with a release page is refused before the first tag, where it tagged and made no page, and a bump that `check-bump` would push or commit without a configured identity is refused; the error names the file that is missing. `"release_page": false` and a configured `user.email` need no host (gcd-7d65)
- Where `origin` names no host, and git has nobody configured, git-semver commits and tags as itself, not as GitHub's bot (gcd-7d65)
- `host` at the top level of the config is a setting now, so no component can have that name (gcd-7d65)

### Added
- `host` in the config: what the repository's own host is an instance of, by the name of an adapter, for a repository on an instance of its own of a known platform ([config.schema](templates/config.schema#/properties/host)) (gcd-7d65)

### Fixed
- A bump that cannot be committed for want of an identity is refused before a file is written (gcd-7d65)

## [0.16.1] - 2026-12-26

### Fixed
Places that could have printed a token, with the form it could have had:
- A token is hidden in one way in every place below: its value, its basic and bearer header, each of these percent-encoded as in an address, and the credentials of any address in the text. A value shorter than three characters is not hidden, since it is in nearly every line (gcd-b400)
- `check-bump`: git's reason why a bump cannot be pushed could hold the percent-encoded form of the token, the credentials of an address, and any form of `CICD_READ_TOKEN`, `GITHUB_TOKEN` or `GH_TOKEN` (gcd-b400)
- Every command: the message of a git command that failed hid nothing, among them `release`'s push of a tag; it could hold a token in any form (gcd-b400)
- `release`: the reason why a tag has no release page, which is what `gh` prints, hid nothing (gcd-b400)
- Every error, warning and notice is printed without a token, in a run's log and elsewhere (gcd-b400)
- An argument the command does not take was repeated by Python's argument parser with nothing hidden, such as an address with a token in it; so was the text of an error that ended in a Python traceback. All a command prints now goes through the hiding (gcd-b400)
- `labels`, also with `--json`: the reason of a label hid nothing (gcd-b400)

Another fix:
- `check-bump` pushes with the git config the caller has in `GIT_CONFIG_COUNT`, such as an address written to another one; it replaced it. A `-c` of a git command around it no longer adds a header, and credential helpers are off, so a refused token does not make git forget a credential one holds. git-cicd and git-docs did so already (gcd-b400)

## [0.16.0] - 2026-12-26

### Added
- An install brings one file more, `.vendored/pkg/git-semver/common.py`: helpers that the tool reads, which the tools of this repository had each written out. Nothing a repository calls or configures changes. A program without the file ends in one line and exit code 2; install the package again (gcd-b789)

## [0.15.0] - 2026-12-26

### Upgrading
- Update with git-vendored 0.16.0 or later, as `.vendored/install all` does: an older one does not install this version.
- **A `_vendor` key in the config is refused** as any unknown key. An install by git-vendored has always taken it out; delete one that is left.

### Added
- `install.json`, from which git-vendored installs the package (gcd-a4b8)

### Removed
- `install.sh`, and the `_vendor` block of the config template (gcd-a4b8)

## [0.14.0] - 2026-12-26

### Upgrading
- `git-semver pages` is now `git-semver docs`. The old name is refused. Change it where you call it, in the `steps` of a git-docs config for example.

### Changed
- `git-semver pages <directory>` is `git-semver docs <directory>`; what it writes is the same but for the name (gcd-bfb5)

### Removed
- `contract.json`, which only git-docs read (gcd-bfb5)

## [0.13.0] - 2026-12-26

### Added
- `git-semver pages <directory>` writes a page of its commands as Markdown, from the `--help` of each, in the form the `steps` of git-docs take (gcd-d162)

### Removed
- `docs/cli.md`, and the table of `docs/jobs.md` that repeated `jobs.json` (gcd-d162)

## [0.12.0] - 2026-12-26

### Upgrading
- **A config with a key git-semver does not know is refused.** Delete such keys from `.vendored/configs/git-semver.json` in the update's pull request: the `_comment_*` keys that a first install wrote before this release, `bump_on`, which 0.9.0 to 0.11.0 ignored, and any misspelt one. The error names each.
- Update git-vendored, git-cicd and git-docs with it, as `.vendored/install all` does. `.vendored/audit` before git-vendored 0.13.0 does not read the new `.vendored/manifests/git-semver.schema` and warns of every key.

### Changed
- An unknown key at the top level, in a component or in `changelog` ends every command that reads the config with an error naming it. It was ignored without a word, so a misspelt key did nothing. An object under any other name at the top level is a component as before, unless the name starts with `_` (gcd-6e6c)
- `templates/config.schema`, the reference of the config, is a JSON Schema and has every key, those of a component, of `updates` and of `changelog` too. The pages link to it in place of their tables (gcd-6e6c)

### Removed
- The `_comment_*` keys of the config a first install writes (gcd-6e6c)

## [0.11.0] - 2026-12-25

### Upgrading
- The shipped `check-version` uses the job field `local`, which git-cicd before 0.23.0 refuses. Update git-cicd with it.

### Changed
- A local `git-cicd check` never runs `check-version`, also where `CICD_WRITE_TOKEN` is set: the job has `"local": false`. With the token it ran, failed work that was right (a change into a branch below `main`, a fix after a raise checked with `--base`) and could push a version commit. The runner answers as before. To ask by hand: `git-semver check-bump --base origin/main --no-fix`. A check that names the job (`--job check-version`) fails, with the token too (gcd-1247)

## [0.10.1] - 2026-12-25

### Fixed
- A local `git-cicd check` no longer runs `check-version` unless `CICD_WRITE_TOKEN` is set, as before 0.10.0: it reports the job as not run locally, and the verdict does not fail for it. Since 0.10.0 it ran without the token and failed work that was right: a change into a branch below `main` (`--any-target`), whose version is raised later, and a fix after a raise (`--base <commit that passed>`). The runner answers as before. To ask by hand: `git-semver check-bump --base origin/main`. A check that names the job (`--job check-version`) without the token now fails, since it was asked for and not run (gcd-2cdb)

## [0.10.0] - 2026-12-24

### Upgrading
- The shipped `check-version` uses the job field `secrets_optional_locally`, which git-cicd before 0.16.0 refuses. Update git-cicd first where it is older.

### Changed
- A local `git-cicd check` runs `check-version` also where `CICD_WRITE_TOKEN` is not set: it then only checks. It was reported as not run. Nothing changes on the host (gcd-54f8)

## [0.9.0] - 2026-12-24

### Upgrading
Update as usual (`.vendored/install git-semver`, or the job `update-vendored`). It deletes `.vendored/pkg/git-semver/release` and the shipped job runs the command instead; `git-cicd generate` has nothing to do for it. What is gone, and what to use:

| Gone | Use |
|---|---|
| `git-semver bump --no-push`, and `--no-commit` | `git-semver bump`, which now only edits files; then commit them yourself |
| `git-semver bump` that commits, tags and pushes | `git-semver bump` in a pull request; `git-semver release` tags after the merge |
| `git-semver bump-all --since <commit>` | `git-semver bump --subdir <component>` for each, or `git-semver check-bump --base <commit> --fix`, which raises every component that needs it by a patch |
| `git-semver tag`, `tag --push` | `CICD_TRIGGER=manual git-semver release`, or start the job `release` by hand |
| the script `.vendored/pkg/git-semver/release` | `.vendored/pkg/git-semver/git-semver release`; in a job of your own: `"steps": [[".vendored/pkg/git-semver/git-semver", "release"]]` |
| `GITHUB_EVENT_NAME`, `GITHUB_EVENT_BEFORE`, `GITHUB_SHA` | `CICD_TRIGGER` (`merge` or `manual`), `CICD_BASE`, `CICD_HEAD`, which git-cicd sets |
| `GITHUB_REPOSITORY` | nothing: the repository is read from the address of `origin` |
| `INPUT_BUMP_TYPE`, `INPUT_SUBDIRECTORY`, `INPUT_CHANGELOG_DESCRIPTION` | nothing: `release` takes no inputs |
| the config key `bump_on` | nothing: delete it. One that is left is ignored, whatever its value |
| the reserved config key `install` | nothing: delete an `install` object that is left, or it is read as a component named `install` |

A script that looks for `Error: ` in the output finds `error: ` on stderr, or in a run of GitHub Actions an annotation on stdout.

### Removed
- `bump` no longer commits, tags or pushes, and its options `--no-push` and `--no-commit` are gone with that; `bump-all` and `tag` are removed. `release` is the only code that creates or pushes a tag (gcd-feb1)
- The script `release`; it is the command `git-semver release`, and the config, the components and the tags are read in one place (gcd-feb1)
- What GitHub Actions says of a run (`GITHUB_EVENT_NAME`, `GITHUB_EVENT_BEFORE`, `GITHUB_SHA`, `GITHUB_REPOSITORY`, `INPUT_*`) is no longer read in place of git-cicd's variables (gcd-feb1)
- The config key `bump_on`, which had one accepted value, the reserved key `install`, and the messages about what 0.6.0 removed (gcd-feb1)

### Added
- The config key `release_page` (default `true`): `false` makes `release` tag without a release page (gcd-feb1)

### Changed
- What the tool knows of GitHub is in one marked section, a host adapter registered in `HOSTS`, and a test fails when GitHub is named outside it. The key under which `check-bump` hands its token to git follows the address of `origin` (gcd-feb1)
- `release` makes the release page after every tag is pushed, as an act of its own. One that fails still fails the run, says that the tag stays, and is made by the next run at the commit. Where `origin` is on a host without release pages known to git-semver, `release` tags and says so (gcd-feb1)
- The commit of `check-bump` and the tags of `release` are made in the same name where git has none configured, the host's own (`github-actions[bot]`); `check-bump` used a name of git-semver's. `release` no longer writes the name into the repository's git config, and leaves one that is configured (gcd-feb1)
- An error or a warning is an annotation in a run of GitHub Actions, and a plain line on stderr anywhere else (gcd-feb1)

## [0.8.0] - 2026-12-24

### Upgrading
- Nothing to do for a repository that installs through git-vendored. `install.sh` run by hand needs `VENDOR_CHECKOUT`, a checkout of `mangimangi/git-cicd` at the version.

### Removed
- `install.sh` downloads nothing: the fallbacks to `gh api` and `curl`, the tokens and `VENDOR_REPO` they read, and every host address are gone. Without `VENDOR_CHECKOUT` it stops in one line that says how it is run (gcd-e329)

## [0.7.8] - 2026-12-24

### Changed
- The README is an introduction; its reference is one page per subject under `docs/`. The example of `updates` for a `package.json` now matches one. No behaviour changes (gcd-0c92)

## [0.7.7] - 2026-12-24

### Upgrading
- Nothing to do under git-vendored 0.4.0 or later. `install.sh` run by hand without `VENDOR_CHECKOUT` hands `gh` `GITHUB_TOKEN` when it is set, before `GH_TOKEN`.

### Removed
- `install.sh`: the version form of git-vendored before 0.4.0, and the clean-up of the old scripts `bump-and-release` and `semver` (gcd-a00c)

### Fixed
- `install.sh` takes the token for a download as git-vendored does, `GITHUB_TOKEN` then `GH_TOKEN` (gcd-a00c)

## [0.7.6] - 2026-12-23

### Changed
- README: one way in, git-vendored's bootstrap from `mangimangi/git-cicd` and then `.vendored/install mangimangi/git-cicd:git-semver`; a git-semver registered to an earlier source is refused by git-vendored 0.8.0, no longer moved (gcd-4051)

## [0.7.5] - 2026-12-23

### Changed
- README: `mangimangi/git-semver` is retired (archived and private) and is no longer named as a source to install from (gcd-90b0)

## [0.7.4] - 2026-12-22

### Added
- `contract.json` at the package's root: its config (`.vendored/configs/git-semver.json`, `templates/config.schema`) and labels file (`release-labels.json`, `templates/labels.schema`), jobs file, commands, the files and variables it reads and writes (`VERSION`, the changelog, `release-labels.json` defined here; git-cicd's `CICD_*` and git-vendored's `VENDORED_OVERRIDES` referenced with `owner`), its host requirements and documents, in the format of git-cicd's `templates/contract.schema`; rendered by `git-cicd docs build` (gcd-03f3.1)
- Every command's `--help` ends in `FILES` and `EXIT STATUS`: `git-semver` and each of its subcommands (which now also print their one-line description), and `release`, which gains `-h`/`--help` (exit 0; any other argument still fails as before). `docs/cli.md` holds each `--help`, generated and kept current by `tests/test_cli_md.py` (gcd-03f3.2)

## [0.7.3] - 2026-12-13

### Upgrading
- Update git-cicd, git-vendored and git-semver together: one `.vendored/install all` (as `update-vendored` with vendor `all` runs it) takes git-cicd 0.9.0, git-vendored 0.7.3 and git-semver 0.7.3. A new job file (with `source`) beside an older git-cicd is not supported: git-cicd 0.8.2 refuses `source` as an unknown field of an included file. Whatever order the installer takes the three in, the config ends valid and `verify` passes (proved by `ci/check-upgrade`, whose scratch config takes jobs from all three job files, and `ci/tests/test_install_together.py`, which installs them in every order).
- What a consumer sees: the check runs and manual workflows of taken jobs are renamed to name the package they come from: `Check Version / medici:check-version` becomes `Check Version / git-semver:check-version`, `Update Vendored / <repo>:update-vendored` becomes `Update Vendored / git-vendored:update-vendored` (and `Remove Vendored / git-vendored:remove-vendored`, `Update Vendored Workspace / git-vendored:update-vendored-workspace`, `Release / git-semver:release`), `Check Host / <repo>:check-host` becomes `Check Host / git-cicd:check-host`. The manual workflow files' `name:` lines change with them, so `update-vendored`'s `generate` rewrites `.github/workflows/` in the install pull request. `Verdict / git-cicd:verdict` and `Report / git-cicd:report` do not change.
- What to look at: anything that matches a check run by name, such as a required check on the host (branch protection) or madreperla's `pr.required_checks`, naming a taken job's old row. Requiring `Verdict / git-cicd:verdict` needs no change.

### Changed
- changed: the shipped job file (`templates/jobs.json`, installed as `.vendored/pkg/git-semver/jobs.json`) names its source, `"source": "git-semver"`, so with git-cicd 0.9.0 the rows of its jobs are `Check Version / git-semver:check-version` and `Release / git-semver:release` in every repository that takes them (README, "The jobs git-semver ships") (gcd-e73d.3)

## [0.7.2] - 2026-12-12

### Removed
- removed: the old names are no longer read: `GIT_DEPS_OVERRIDES` (only `VENDORED_OVERRIDES` refuses a tag or release; `git-semver` and `release` both) and the labels file `git-deps.labels.json` (`label`, `unlabel` and `labels` read and write only `release-labels.json`; a repository with only the old file starts a new `release-labels.json`). README's "Old names still read" is gone. Nothing set or shipped either name since git-dev's unit B11 (gcd-2354.4)

## [0.7.1] - 2026-12-11

### Fixed
- `release` creates the GitHub release page of every version tag of the landed commit that has none, not only of the tags this run made (gcd-f993.7). A run that pushed a tag and then failed before `gh release create` left a tag with no page, and the next run at that commit said `already released` and created nothing; it happened to `git-cicd/v0.7.0`. Now, after the new tags are pushed, `release` asks `gh release view <tag> --repo <repo>` for each tag of the landed commit (new and already there) and runs the same `gh release create <tag> --generate-notes` for those gh reports `release not found` for; the line for such a tag says `tagged, no release page: creating it`, and nothing is tagged or pushed for it. Any other failure of `gh release view` fails the run (exit 1), naming the tag and gh's message. A tag at another commit is handled as before. The fix acts only on tags of the commit a run releases, so the missing page of `git-cicd/v0.7.0` (a tag of an older commit) is not created by it: that is a one-time step for the owner (`gh release create git-cicd/v0.7.0 --title git-cicd/v0.7.0 --generate-notes`).

## [0.7.0] - 2026-12-11

### Changed
- renamed: the README's example job `version-check` -> `check-version` (gcd-56ee.1)
- renamed: git-deps.labels.json -> release-labels.json (old name still read) (gcd-56ee.5)
- renamed: GIT_DEPS_OVERRIDES -> VENDORED_OVERRIDES (old name still read) (gcd-56ee.5); the first of the two with a non-empty value decides, as git-vendored's installer reads them, so an empty VENDORED_OVERRIDES beside a set GIT_DEPS_OVERRIDES refuses, naming GIT_DEPS_OVERRIDES (gcd-56ee.14)

### Added
- added: `templates/jobs.json` shipping the git-cicd jobs `check-version` (Check Version: `check-bump` on pull requests into `main`, with `CICD_WRITE_TOKEN`) and `release` (Release: on merge into `main`), installed as `.vendored/pkg/git-semver/jobs.json` and listed in the manifest; a repository takes them with the include line in the README's "The jobs git-semver ships" instead of writing them (gcd-56ee.6)

### Old names still read
- `git-deps.labels.json` (for `release-labels.json`) and `GIT_DEPS_OVERRIDES` (for `VENDORED_OVERRIDES`), until git-dev's upgrade check moves in its unit B11 (README, "Old names still read").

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

