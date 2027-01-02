# Changelog

## [0.26.0] - 2027-01-02

### Added
- **`.vendored/install state <directory>`** hands the state site of git-docs this repository's settings of git-vendored and a list of what is installed: each vendor with its version, where it is from and what it may write. With git-docs 0.16.0 or newer, list it under `state.tools` to have the section: `{"name": "git-vendored", "command": [".vendored/install", "state"]}`. There is nothing else to do (gt-7ba1.3)
- `config.schema`, the schema of git-vendored's own config, is installed in `.vendored/pkg/git-vendored/` (gt-7ba1.3)

## [0.25.3] - 2027-01-01

### Changed
- **The license is installed with the package**, as `.vendored/pkg/git-vendored/LICENSE`: its one condition is that the notice goes with every copy. There is nothing to do (gt-3fa0)

## [0.25.2] - 2026-12-31

### Changed
- **The package no longer says that it moved**: `moved_to` is gone from its `install.json`. A registry keeps the address it has, and the next update is an ordinary one that merges as the registry's `automerge` says. A consumer that has not updated since before git-vendored 0.25.1 still follows the host's redirect from the old name (gcd-3124)

## [0.25.1] - 2026-12-31

### Changed
- **The package has moved to `mangimangi/git-tools`** (`moved_to` in its `install.json`) and is updated from there from now on. The update that records the new address does not merge itself: a person merges it. It takes git-vendored 0.25.0 or later to read the field; an update of `all`, or of git-vendored, hands over to this version by itself, so there is no step before it (gcd-fc70)

## [0.25.0] - 2026-12-31

### Added
- **`moved_to` in an `install.json`**: the address a vendor that has moved is updated from, from that version on. An install or update that finds the version there records the address as the registry's `repo` and says so; one that does not find it refuses the vendor and changes nothing. With `--pr` the description names the move, and auto-merge is never requested for it ([When the vendor moves](docs/writing-a-vendor.md#when-the-vendor-moves)). Without the field nothing changes (gcd-1a84)

### For vendors
- **Consumers need git-vendored 0.25.0 before a vendor's `install.json` carries `moved_to`.** 0.16.0 to 0.24.1 refuse the vendor, and older ones ignore the field and keep the old address. An update of `all` takes git-vendored first, so it needs no step of its own; an update of the one vendor by its name does (gcd-1a84)

## [0.24.1] - 2026-12-31

### Changed
- The repository of the four packages was renamed from `mangimangi/git-cicd` to `mangimangi/git-tools`, and the documents name it so. The old name redirects: a consumer has nothing to do (gcd-073e)

## [0.24.0] - 2026-12-28

### Changed
- **An update that needs a config edit gets its pull request.** With `--pr`, as in the job `update-vendored`, a vendor whose own generating command fails was refused and left out. Its files are now proposed, with what it generates left as it was; the pull request gives the reason and the commands to run after the edit, and the run fails as before ([Updating](docs/updating.md#config-edit)). Without `--pr` the vendor is refused as before (gcd-7b3b)
- Auto-merge is not requested for a pull request whose generated files could not be written again, whichever vendor's they are (gcd-7b3b)
- `--pr` started on the install branch itself, which failed before, commits to that branch and updates its pull request (gcd-7b3b)

## [0.23.0] - 2026-12-27

### Changed
- **`--pr` of `.vendored/install` and `.vendored/remove` needs no `gh`**: the pull request, its update and its auto-merge are requests to the host's API. From a shell, set `CICD_WRITE_TOKEN`: the login that `gh auth login` stored is no longer used. Without any token the branch is pushed and the command says what to set. An install without `--pr` is the same as before (gcd-f3dc)
- What is said when a pull request could not be opened or updated names the branches and the title, and no command to type (gcd-f3dc)
- `update-vendored.sh` and `remove-vendored.sh` no longer copy `CICD_WRITE_TOKEN` to `GH_TOKEN` (gcd-f3dc)

## [0.22.1] - 2026-12-27

### Changed
- What is said of an `install.json` that its schema does not allow has another wording: `install.json: files[0].to: expected at least 1 character, got ""`. What is allowed is the same (gcd-1417)

## [0.22.0] - 2026-12-27

### Changed
- **A vendor never replaces a file of the repository, where it did.** Outside `.vendored/` an install or update writes only a path where nothing is, or one the vendor's previous install copied or generated, whatever its `allowed` says. Any other file is named, and nothing is changed: remove or rename it, or ask the vendor to put its own elsewhere. A first install into a repository that has a file of that name, such as a workflow written by hand or one left of the vendor's removal, is refused until the file is gone. One exception, once: at the first update of a vendor that 0.21.2 or older installed, a file the vendor **generates** and its `allowed` matched counts as its own, since nothing recorded what it generated ([Protection](docs/protection.md#what-allowed-is-for)) (gcd-5304)
- What **every** installed vendor generates is written again when another vendor was installed, updated or removed. It was git-cicd's workflows alone; for them only the wording of the lines and of the pull request's section changes. A vendor's `.registry` has the field `generates` for it, which its next install writes. Until then the vendor's files are not written again: run `.vendored/install all`, which updates git-cicd to 0.34.1, and not git-vendored alone, or run `.vendored/install git-cicd --force` (gcd-5304)
- `.vendored/remove` deletes every `.vendored/manifests/<vendor>.*` (gcd-5304)

### Added
- `{workflows}` in an `install.json` stands for the directory the runner keeps its workflows in ([install.schema](templates/install.schema)). An installer before this version takes it for text, so a vendor uses it once its consumers have this one (gcd-5304)
- What installing a vendor means for the machine is said in [Writing a vendor](docs/writing-a-vendor.md#what-installing-a-vendor-means) (gcd-5304)

### Removed
- The refusal of `VENDORED_VENDOR`, `VENDORED_VERSION` and `VENDORED_PRIVATE`, which are read by nothing since 0.19.0 (gcd-5304)

## [0.21.2] - 2026-12-27

### Changed
- `hosts/github.com.py`, which the packages share, has what git-cicd 0.34.0 needs. Nothing a repository calls or configures changes (gcd-0c45)

## [0.21.1] - 2026-12-27

### Changed
- The README links the one place that says which Python and git the tools need (gcd-9b26)

## [0.21.0] - 2026-12-27

### Changed
- **A vendor's name that is not safe as a directory's and a file's is refused, where it was accepted**: letters, digits, `.`, `_`, `-`, starting with a letter or digit. `--name a/b` ended with exit code 0 and a vendor that was in no list and no update. The run ends with exit code 2, the rule, and nothing changed. It is asked of `--name`, of the name in an address (a repository named `.github` needs `--name`), and of each vendor that is registered, whichever the run is for: remove one that does not fit with `.vendored/remove '<name>'`, which takes it, and add it again with `--name` (gcd-f19f)
- With a token, git asks no credential helper and no askpass program in the same command:
  - a read whose token the host does not know (401) is tried again with git's own credentials, as one it refuses (403) was already, and a line says so. Git asked the helper by itself, and nothing said that the token did not work
  - `--pr` with a `CICD_WRITE_TOKEN` the host does not know fails, where a helper could push in its place. Renew the token, or unset it to push with git's own credentials (gcd-f19f)
- A pull request is opened, and its text updated, in the repository of `origin`'s address, where GitHub's command line chose one from the directory's remotes. In a fork whose checkout has a remote for the original too, that could be the original (gcd-f19f)

## [0.20.1] - 2026-12-26

### Changed
- A vendor whose `install.json` holds `registry.protected` is installed, and the field is ignored: nothing reads it, and the installed registry does not have it. 0.19.0 and 0.20.0 refuse such a manifest, and with it every release of git-cicd before 0.33.0, git-semver before 0.18.0 and git-docs before 0.7.2; this version goes back to those that have an `install.json`, with `--version`. Any other unknown field is refused as before, and a new `install.json` leaves this one out: `install.schema` does not have it (gcd-73fa)

### Fixed
- `.vendored/check` did not see a change to a protected file whose name git quotes, such as one with a letter outside ASCII, a quote or a tab. **It refuses a branch, or with `--staged` a commit, that it passed until now**, where that was wrong. Its note on files it does not check counts them, and a vendor of such a name is found (gcd-a30a)
- `--pr` of `.vendored/install` and `.vendored/remove`, and the job `update-vendored-workspace`, read such names as they are too: a workflow file in the pull request's text, a vendor's name (gcd-a30a)
- A file under `.vendored/manifests/` that is not UTF-8 ended `.vendored/check` and `.vendored/install` in a Python traceback (gcd-a30a)

## [0.20.0] - 2026-12-26

### Added
- `.vendored/install check-vendor-contract <address> [--version <version>]`: checks whether a vendor can be installed, without installing it. It was the program `git-vendored/check-vendor-contract` of git-vendored's repository, with the same checks and exit codes ([Writing a vendor](docs/writing-a-vendor.md#3-check-it)) (gcd-32ff)

### Changed
- `.vendored/audit docs <directory>` is `.vendored/install docs <directory>`, and `.vendored/audit install-doc <install.json> <directory>` is `.vendored/install install-doc <install.json> <directory>`. The documents are the same; change the command where you call it, such as in `.vendored/configs/git-docs.json` (gcd-32ff)
- `.vendored/check` and `.vendored/remove` without `.vendored/install` beside them, or with one that cannot be read, end with exit code 2, where it was 1, and one line that begins as every such line does: `error: check cannot read the installer`. 1 is left for what `check` finds. The job `update-vendored-workspace` says it in the same words (gcd-32ff)

### Removed
- `.vendored/audit`, with its check of the top level of each config. Each tool checks its own config, and in full: delete a call of `.vendored/audit` (gcd-32ff)
- `.vendored/manifests/<vendor>.schema`, the installed copy of a config's schema, which only `.vendored/audit` read. There is nothing to do:
  - the update to this version deletes `.vendored/audit`, and the copy of every vendor the run names, also of one that is at its newest version already. After an update of git-vendored alone, the next run for `all` deletes the others
  - `config.schema` in a vendor's `install.json` stays, and is checked to be a JSON Schema
- An installer of this version, run from a checkout, does not install git-vendored 0.19.0 or older: that ships `.vendored/audit`, which a vendor may no longer write. An installed one still goes back with `--version`, since the older version then does the run (gcd-32ff)

## [0.19.0] - 2026-12-26

### Changed
- A version is `X.Y.Z` without leading zeros, as Semantic Versioning says. A vendor's tag `v1.2`, `v1.2.3.4` or `v01.2.3` was one, and is skipped as any other text is: `latest` and `all` do not install it. A vendor with such tags only has no version; its publisher tags `v1.2.0` (gcd-3ae6)

### Removed
- `VENDORED_VENDOR`, `VENDORED_VERSION` and `VENDORED_PRIVATE`. While one has a value `.vendored/install` ends with exit code 2 and names it. Give the vendor, `--version` and `--private` as arguments. The shipped job always did (gcd-3ae6)
- The registry field `protected`. `.vendored/check` protects the files a vendor's manifest lists, as it did, and read the field only of a vendor without a manifest, which no install leaves.
  - In a repository there is nothing to do: the field in an installed `.vendored/manifests/<vendor>.registry` is not read, and the next install of the vendor writes the registry without it
  - **A vendor deletes `registry.protected` from its `install.json`**: with the key it is refused, by name, and what is installed stays. An older version of a vendor that has it, such as git-semver 0.17.1, cannot be installed any more (gcd-3ae6)

## [0.18.1] - 2026-12-26

### Fixed
- `.vendored/install` ended in a Python traceback when a vendor had a tag such as `v1.².0`, whose digit is no number to Python. The tag is no version and is skipped (gcd-7d3e)
- `.vendored/install` and `.vendored/remove` ended in a Python traceback when a `.vendored/manifests/<vendor>.registry` was not a JSON object. They say which file it is, with exit code 1 (gcd-7d3e)
- `.vendored/check`, on a removal's branch: a file whose name git quotes, such as one with a newline or a letter outside ASCII, was not found when the removal had left it, and a git that could not list the files was read as an empty repository. The second is an error (exit code 1) (gcd-7d3e)
- `.vendored/audit install-doc`: a bar in a table's cell, a line break or two backticks in a value of `install.json` broke the page (gcd-7d3e)

## [0.18.0] - 2026-12-26

### Changed
- What is particular to a host and to a runner is in files of their own, `hosts/github.com.py` and `runners/github-actions.py` under `.vendored/pkg/git-vendored/`, which `install`, `remove`, `check` and the job `update-vendored-workspace` load. A command that misses one ends with one line that names it and exit code 2; an installer from a checkout of its repository repairs it. An update from 0.17.1 brings them in one run (gcd-7d65)
- No host stands in for another. `install --pr` and `remove --pr` in a repository whose host has no adapter, or whose `origin` names no host, are refused before anything changes (exit code 2), and a private vendor on such a host is not read, since the form of a token there is not known; each names the file that is missing (gcd-7d65)
- `install --pr` commits as whoever git has configured in the repository, as `remove --pr` does. It wrote the host's bot into the repository's config whoever was there (gcd-7d65)

### Added
- `host` in the config: what the repository's own host is an instance of, by the name of an adapter, for a repository on an instance of its own of a known platform ([config.schema](templates/config.schema#/properties/host)) (gcd-7d65)

### Fixed
- The run's own token, or `GH_TOKEN`, was sent to the host of every public vendor, whichever it was. It goes to its own host only (gcd-7d65)
- Without `gh` on the machine, `install --pr` ended in a Python traceback after it had pushed its branch. It says so, and how to open the pull request by hand (gcd-7d65)

## [0.17.1] - 2026-12-26

### Fixed
Places that could have printed a token, with the form it could have had:
- A token is hidden in one way in every place below: its value, its basic and bearer header, each of these percent-encoded as in an address, and the credentials of any address in the text. A value shorter than three characters is not hidden, since it is in nearly every line (gcd-b400)
- `.vendored/install`: git's reason why a source, its labels or an override cannot be read, a label, a push that failed and the host's reason for a pull request that is not opened, updated or merged could hold the percent-encoded form of the token used, the credentials of an address, and any form of another one the run holds (gcd-b400)
- `.vendored/install`: a vendor's address with credentials in it was printed with them: when it is added, updated by its address, cannot be read or has only packages, and in the "Skipped" list of a pull request. So was one in `VENDORED_OVERRIDES` that no vendor of the run uses (gcd-b400)
- `.vendored/install`: the lines that say what is wrong with a refused vendor's `install.json` hid nothing: a value or a name in it could be a token in any form, also the first part of one, where a value is cut at 60 characters (gcd-b400)
- `.vendored/install` and `.vendored/remove`: the address of the pull request, in "Created PR", "Auto-merge requested" and "could not be requested", hid nothing, nor did the pull request's text (gcd-b400)
- `.vendored/install`: the lines of a handover that failed could hold the percent-encoded form of the token, and the credentials of an address (gcd-b400)
- `.vendored/install` and `.vendored/remove`: what a vendor's `generates` command or `git-cicd generate` prints, its reason in the pull request, every error, warning and notice, and an argument that is not known hid nothing (gcd-b400)
- `.vendored/install` and `.vendored/remove`: git's message when the repository's files cannot be listed for such a command hid nothing (gcd-b400)
- `.vendored/remove --pr`: a push that failed and the host's reason for a pull request that is not opened could hold the percent-encoded form of the token, the credentials of an address, and any form of another token the run holds (gcd-b400)
- `.vendored/remove --pr`: git's message when the working tree cannot be read or the removal cannot be committed hid nothing (gcd-b400)
- `.vendored/check`: git's message when it cannot list the changed or staged files hid nothing (gcd-b400)
- `check-vendor-contract`: the address it checks and what it says of the vendor hid nothing but the token used (gcd-b400)
- The job `update-vendored-workspace`: what git and git-cicd say could hold the percent-encoded form of a token or the credentials of an address (gcd-b400)
- `.vendored/remove`, `.vendored/check` and `check-vendor-contract`: an argument the command does not take was repeated by Python's argument parser with nothing hidden, such as an address with a token in it; so was, in every program of the package, the text of an error that ended in a Python traceback. All a program prints now goes through the hiding (gcd-b400)
- `.vendored/audit`: a path it cannot read or write, and the name of a config's field, hid nothing (gcd-b400)

## [0.17.0] - 2026-12-26

### Added
- An install brings one file more, `.vendored/pkg/git-vendored/common.py`: helpers that `install` and `update-vendored-workspace` read, and `remove` through `install`, which the tools of this repository had each written out. Nothing a repository calls or configures changes. A program without the file ends in one line and exit code 2; install the package again (gcd-b789)

## [0.16.0] - 2026-12-26

### Upgrading
- **`.vendored/install all` from 0.15.0 is enough** for a repository whose vendors all ship an `install.json`: update git-vendored alone or everything, not another vendor first. git-cicd 0.29.0, git-semver 0.15.0 and git-docs 0.5.0 are the first of their packages that this version installs, and the ones before them the last that 0.15.0 installs.
- **Breaking for a vendor: `install.sh` is no longer run.** A vendor without an `install.json` is refused; the version installed stays, and `all` goes on with the others and fails at the end. Its publisher:
  - writes `install.json` in the place of `install.sh` ([Writing a vendor](docs/writing-a-vendor.md)): each `fetch_file` and `fetch_dir` is an entry of `files`, with `executable` for `+x`; the config it made is `config.template`, and `templates/config.schema`, which was found by its name, is named as `config.schema`;
  - takes the `_vendor` block out of the config template: its `install_branch`, `protected` and `allowed` are `registry` in `install.json`, its `repo` and `package` go;
  - names what a script generated in `generates`. Nothing else a script did has a replacement;
  - then tags a version.
- A file a vendor installs outside `.vendored/` has to match its `allowed`, so the repository may edit it.
- The first install is another command ([Install](README.md#install)).
- An install from before the packages is no longer recognised: its `_vendor` blocks and `.vendored/config.json` are not read. Move it with 0.15.0 first.

### Added
- `install.json`, and its schema `templates/install.schema`: what a vendor's install copies, its config, its registry and what it generates. No program of a vendor is run to install it, and none is handed a token (gcd-a4b8)
- `generates`: a vendor's own program writes files, in a copy of the repository, without a token in its environment. When it fails, or changes a file it did not name, nothing is installed. `git-cicd generate` runs the same way after another vendor's install or a removal (gcd-a4b8)
- `.vendored/audit install-doc <install.json> <directory>` writes what one `install.json` installs as Markdown (gcd-a4b8)

### Changed
- An install changes all it has to or nothing (gcd-a4b8)
- An update makes the vendor's whole registry that of the new version, git-vendored's own included; `private` and `automerge` are kept (gcd-a4b8)
- `check-vendor-contract` checks a vendor's `install.json` against its schema, that each file is there and each destination is permitted. It runs nothing (gcd-a4b8)

### Removed
- `install.sh`, the helper library `.vendored/lib/vendor-helpers.sh` and the `VENDOR_*` variables (gcd-a4b8)
- The refusals of installs from before the packages and of the retired repositories, with their page (gcd-a4b8)
- What `check`, `remove` and `audit` read of older registries: `_vendor` blocks and `.vendored/config.json` (gcd-a4b8)

## [0.15.0] - 2026-12-26

### Upgrading
- `.vendored/audit pages` is now `.vendored/audit docs`. The old name is refused, as is any other argument, which `audit` ignored. Change it where you call it, in the `steps` of a git-docs config for example.

### Changed
- `audit pages <directory>` is `audit docs <directory>`; what it writes is the same but for the name (gcd-bfb5)

### Removed
- `contract.json`, which only git-docs read (gcd-bfb5)

## [0.14.0] - 2026-12-26

### Added
- `.vendored/audit pages <directory>` writes a page of git-vendored's commands as Markdown, from the `--help` of each, in the form the `steps` of git-docs take. `audit` without `pages` does what it did (gcd-d162)

### Removed
- `docs/cli.md`, and the tables of `docs/jobs.md` that repeated `jobs.json` (gcd-d162)

## [0.13.0] - 2026-12-26

### Upgrading
- **Breaking for a vendor whose `templates/config.schema` is in the format `{"fields": {...}}`**: it is no longer read. Installing such a vendor works, with a warning that its schema was not installed, and `.vendored/audit` fails for a schema of that format an earlier install left. Its publisher writes the schema as a JSON Schema ([the format](docs/writing-a-vendor.md#the-configs-schema)): each field under `properties`, the required ones in the list `required`, and `$schema`.
- Update git-cicd, git-semver and git-docs with it, as `.vendored/install all` does: their schemas have changed to the new format.

### Changed
- `.vendored/audit` and the installer read a config's schema as a JSON Schema. The checks are the same: required fields, unknown and misplaced ones, and types, of the top level (gcd-6e6c)

### Added
- `.vendored/audit` knows the types `integer` and `null` and a list of types, on which it ended with a traceback, and does not warn of a key that the schema's `additionalProperties` allows, such as a component of git-semver (gcd-6e6c)

## [0.12.2] - 2026-12-24

### Changed
- Documents only: "Writing a vendor" links the rules for shipping a git-cicd job, and the README names git-docs, which makes the documentation site (gcd-54f8)

## [0.12.1] - 2026-12-24

### Changed
- Nothing changes for a repository: the same commands, options and exit codes, and an update hands over as before (gcd-7dec)
- The handover of `.vendored/install` uses the installer's own functions for the command line, the registry, the token, git and the choice of a version, instead of a second copy of each. What two releases rely on when one hands over to the other is stated in one place, above the handover (gcd-7dec)
- `.vendored/install` reads top to bottom, in the order of a run, and is about 180 lines shorter (gcd-7dec)
- A wrong command line, and `--version git-vendored/vX.Y.Z` (not a form `--version` takes), now fail before the handover instead of after it, with the same exit code (gcd-7dec)

## [0.12.0] - 2026-12-24

### Upgrading
- A repository that has `.github/workflows/install-vendored.yml` or `check-vendor.yml` keeps the files; nothing updates them any more. Delete them and use the shipped job `update-vendored` and a `check-vendored` job (README, `docs/protection.md`). The update takes them out of git-vendored's manifest and out of its registry's `protected`, which one line says.
- A script that looks for `::error::`, `::warning::` or `::notice::` in the output of `.vendored/install`, `check` or `remove` outside GitHub Actions finds `error: `, `warning: ` or `notice: ` on stderr instead.

### Removed
- The two hand-written workflows `install-vendored.yml` and `check-vendor.yml`, and all of `install.sh` that installed and upgraded them. A first install writes nothing outside `.vendored/` (gcd-bdaf)

### Changed
- What `.vendored/install` knows of GitHub is in one marked section, a host adapter registered in `HOSTS`; `check` and `remove` use the same one, and a test fails when GitHub is named outside it (gcd-bdaf)
- `.vendored/remove` imports the installer beside it, as `check` does, instead of holding copies of its functions. Neither leaves a `__pycache__` in `.vendored/` (gcd-bdaf)
- An error, a warning or a notice is printed in GitHub's annotation form in a run of GitHub Actions only, and plainly on stderr anywhere else (gcd-bdaf)
- `.vendored/check` points to the job `update-vendored` and to `.vendored/install`, no longer to the removed workflow (gcd-bdaf)

## [0.11.0] - 2026-12-24

### Upgrading
- Nothing to do for a repository that installs through git-vendored. The bootstrap in the README is unchanged.
- A vendor's `install.sh` that calls `fetch_file` or `fetch_dir` works as before under `.vendored/install`, which always hands it a checkout. Run by hand it needs `VENDOR_CHECKOUT`, a clone of the vendor at the version.

### Removed
- `install.sh` downloads nothing: the fallbacks to `gh api` and `curl`, their tokens, and every host address are gone. Without `VENDOR_CHECKOUT` it stops in one line that says how it is run. `VENDOR_REPO` (or the second argument) only names the repository a first install registers (gcd-e329)
- The helper library's downloads: `fetch_file` and `fetch_dir` copy from the checkout, or fail in one line (gcd-e329)
- `install.sh` no longer asks the remote for a tag's commit: `.commit` is the checkout's HEAD, else a commit id given as the version, else it is not recorded, which one line says (gcd-e329)

### Changed
- `install.sh` fails when the checkout lacks a workflow template it is to install, as for every other file; before, it left the workflow out silently (gcd-e329)
- `install.sh` refuses a retired repository by its name on any host, no longer on GitHub only (gcd-e329)

## [0.10.1] - 2026-12-24

### Changed
- The README is an introduction; its reference is one page per subject under `docs/`, with the vendor contract in `docs/writing-a-vendor.md` in place of `docs/adoption.md` and `docs/vendor-install-dir-guide.md`. No behaviour changes (gcd-0c92)

## [0.10.0] - 2026-12-24

### Upgrading
- Nothing changes for a repository that used none of the removed features. The update deletes `.vendored/feedback` and takes `--deps=install`, which has no meaning any more, out of an installed `.github/workflows/install-vendored.yml`.
- A script or workflow of your own that calls `.vendored/install` with `--deps` drops the option: after the update it is refused (`unrecognized arguments`). The update itself still works from such a call: an option the target version does not have is ignored in the run handed over to it, with one `::warning::`.
- The registry fields `dogfood`, `support` and `dependency_mode`, and a vendor's `deps.json` and `hooks/post-install.sh`, are ignored. The next update of a vendor that ships its registry drops the fields; until then `.vendored/check` treats them as any unknown field, protected.
- A vendor another one needs is installed by its own address, `.vendored/install <address>`.
- The bootstrap (`install.sh`) run by hand over an earlier install does not delete `.vendored/feedback`; delete it, or run `.vendored/install all`.

### Removed
- The registry field `dogfood`: every vendor is given `VENDOR_INSTALL_DIR`, `.vendored/pkg/<vendor>` (gcd-1342)
- The registry field `support` and the command `.vendored/feedback` (gcd-1342)
- Post-install hooks (`hooks/post-install.sh`) and the stamp `.vendored/manifests/<vendor>.post-installed` (gcd-1342)
- Dependencies between vendors: `deps.json`, `.vendored/install --deps`, the registry field `dependency_mode`, `.vendored/manifests/<vendor>.deps`, and the warning of `.vendored/remove` that another vendor depends on the one removed (gcd-1342)

### Changed
- `.vendored/install all` installs git-vendored first, then the other vendors by name; `--list` prints that order. Before, it was by name, after each vendor's dependencies (gcd-1342)
- An update deletes the files under `.vendored/` that the vendor's previous manifest listed and the installed version does not ship, naming them in one line; before, they stayed, listed nowhere. Files another vendor lists, `.vendored/configs/`, `.vendored/manifests/` and files outside `.vendored/` are kept (gcd-1342)

## [0.9.0] - 2026-12-24

### Upgrading
- Nothing to do where every vendor has its `.vendored/manifests/<vendor>.registry`, as 0.8.0 leaves it. An empty `.vendored/config.json` (`{}` or `{"vendors": {}}`) is ignored; it may be deleted.
- A `.vendored/config.json` that lists vendors stops every run in one line, before anything is written: `::error::.vendored/config.json lists vendors (tool), a registry no longer read. Nothing was changed. Remove the registration, if there is one, and bootstrap from mangimangi/git-cicd (git-vendored's README, "An install that is refused")`. The bootstrap (`install.sh`) refuses it too.
- A vendor whose registry is only in `.vendored/configs/<vendor>.json` (a `_vendor` block, or a `repo` at its top level) is no longer registered: add it again by its address.
- `.vendored/install --pr` opens its pull request into the branch the run started from, no longer always into `main`, and is refused with HEAD detached. A job that checks out a commit instead of a branch checks out the branch.

### Removed
- `.vendored/config.json` as a registry: the split into per-vendor files, every fallback that read it, and its creation by `install.sh` (gcd-a00c)
- The merge of `.<vendor>/config.json` into `.vendored/configs/<vendor>.json`, and the guess of a vendor's installed version from its `allowed` and `protected` patterns (gcd-a00c)
- `_vendor` and a top-level `repo` in `.vendored/configs/<vendor>.json` as places a registry is read from. A `_vendor` block stays the way a package's `install.sh` hands its registry over (gcd-a00c)
- `--post-install-only` and the re-exec of a newly installed `.vendored/install`: the handover already runs the target version's installer (gcd-a00c)
- The test-only variable `GIT_VENDORED_NO_REGENERATE` (gcd-a00c)
- `install.sh`: the version form of git-vendored before 0.4.0, and the clean-up of `.vendored/add`, `.vendored/update` and `.vendored/.version` (gcd-a00c)

### Fixed
- `.vendored/install --pr` opened its pull request into a fixed `main`; it goes into the branch the run started from, as `.vendored/remove --pr`'s does (gcd-a00c)
- `check-vendor-contract` runs the vendor's installer in a git repository, as every real install does, so it passes for `mangimangi/git-cicd:git-cicd` (gcd-a00c)

## [0.8.0] - 2026-12-23

### Removed
- removed: support for installs from before the packages of `mangimangi/git-cicd`; no path registers or reads `mangimangi/git-vendored`, `mangimangi/git-semver` or `mangimangi/git-host`. `install.sh` no longer moves an old registration to the package, nor reads a checkout with git-vendored's files at its root; `.vendored/install` no longer registers an unregistered git-vendored to the retired repository, and `.vendored/install <repo>:<package>` no longer moves a root vendor to a package (gcd-4051)

### Changed
- changed: such an install stops the run (exit 1) in one line, before anything is read or written; so does a retired repository, or `mangimangi/git-cicd` without a package, given as the source, and a missing dependency naming one (README, "An install that is refused") (gcd-4051)
- changed: a failed handover names the package's bootstrap as the repair for every registration (gcd-4051)
- README and `docs/adoption.md` describe one way in, the bootstrap from `mangimangi/git-cicd` (gcd-4051)

### Upgrading
- Nothing to do for a repository whose vendors are registered to the packages of `mangimangi/git-cicd`: `.vendored/install` behaves as before.
- Any other install is refused; README, "An install that is refused", has the remedy. The lines, from `.vendored/install`:
  - `::error::git-vendored is registered to the retired repository mangimangi/git-vendored. Nothing was changed. Remove the registration, if there is one, and bootstrap from mangimangi/git-cicd (git-vendored's README, "An install that is refused")` (likewise `git-semver`, `git-host`)
  - `::error::git-cicd is registered to the root of mangimangi/git-cicd, which is installed only by package. Nothing was changed. Remove the registration, if there is one, and bootstrap from mangimangi/git-cicd (git-vendored's README, "An install that is refused")`
  - `::error::git-vendored is installed but not registered. Nothing was changed. Remove the registration, if there is one, and bootstrap from mangimangi/git-cicd (git-vendored's README, "An install that is refused")`
  - `::error::mangimangi/git-semver is the retired repository mangimangi/git-semver. Nothing was changed. Remove the registration, ...` (the source given)
  - `::error::Dependency 'git-semver' names the retired repository mangimangi/git-semver; it was not installed. Remove the registration, ...`
- And from the bootstrap, `install.sh`:
  - `Error: git-vendored is registered to the retired repository mangimangi/git-vendored. Nothing was changed. Remove the registration and bootstrap from mangimangi/git-cicd (git-vendored's README, "An install that is refused")`
  - `Error: install.sh was given the retired repository mangimangi/git-vendored to install from. Nothing was changed. Bootstrap from mangimangi/git-cicd (git-vendored's README, "An install that is refused")`

## [0.7.7] - 2026-12-23

### Changed
- `mangimangi/git-vendored` and `mangimangi/git-semver` are retired (archived and private): README and `docs/adoption.md` name them nowhere as a source, the repair of a version before 0.1.0 is the package's bootstrap, and an install still registered to `mangimangi/git-vendored` is said to need the bootstrap to update. No installed file changes behaviour (gcd-90b0)
- `ci/check-install.sh` reads no retired repository: its real vendor is `mangimangi/git-cicd:git-semver` and its released git-vendored the tags `git-vendored/vX.Y.Z`; the cases `first`, `move` and `move-config-registry` are gone, `root` (a root vendor built locally) and `current` (`all` with everything up to date) are new (gcd-90b0)

## [0.7.6] - 2026-12-22

### Added
- `contract.json` at the package's root: its config file, jobs file, commands, the files and variables it reads and writes in a repository (`.vendored/config.json`, `.vendored/configs/<vendor>.json`, `.vendored/manifests/<vendor>.*`, `VENDORED_OVERRIDES` defined here; git-cicd's and git-semver's referenced with `owner`), its host requirements and documents, in the format of git-cicd's `templates/contract.schema`; rendered by `git-cicd docs build` (gcd-03f3.1)
- Every command's `--help` ends in `FILES` and `EXIT STATUS`: `install`, `check`, `remove` and `check-vendor-contract` (argparse epilogs); `audit` and `feedback` gain `-h`/`--help` (any other use is as before); `update-vendored-workspace`'s help ends in the two sections in place of its exit status paragraph. `docs/cli.md` holds each `--help`, generated and kept current by `tests/test_cli_md.py` (gcd-03f3.2)

## [0.7.5] - 2026-12-22

### Fixed
- fixed: `.vendored/check` matches `protected` and `allowed` patterns (and a manifest's or registry's paths) with one path matcher, stated in its docstring and in its documentation ([path patterns](docs/protection.md#path-patterns)): `*` matches any characters within one path segment (never `/`), `?` one character other than `/`, `**` any number of segments (a trailing `dir/**` everything under `dir`; a `**/` segment may also match no directory, so `docs/**/*.md` matches `docs/a.md`), everything else literal, the pattern matching the whole path. There is no fallback to the file's name: before, a pattern with `**` that did not match was tried again on the file's basename, so `a/**/b/**/x.py` matched `a/d/x.py` (idea check-double-star-over-match). `fnmatch` is no longer used (gcd-4f9f.3)

### Changed
- changed: `*` no longer crosses `/`: `.vendored/*` does not match `.vendored/a/b`, and `.github/workflows/git-cicd-*.yml` matches `.github/workflows/git-cicd-open.yml` but not `.github/workflows/git-cicd-x/y.yml`; a pattern ending in `/` (`tools/**/`) names directories, so it matches no file (use `tools/**`). Every shipped registry pattern (`.vendored/**`, `.vendored/pkg/<package>/**`, `.vendored/configs/<file>.json`, `.github/workflows/git-cicd-*.yml`, `.pearls/**`) means the same as before; a registry whose `protected` relied on `dir/*` reaching nested files matters only for a vendor without a manifest, the only case `protected` is read (gcd-4f9f.3)

## [0.7.4] - 2026-12-22

### Fixed
- fixed: `VENDORED_OVERRIDES` naming a branch (or any ref that is no version) for a package vendor installs it: the package's `install.sh` is given the ref's commit (40-hex) as its argument and `VENDOR_REF`, which git-cicd's, git-semver's and git-vendored's installers accept, instead of the branch name, which they refuse ("neither a version ... nor a commit id"); the manifest still records the ref in `.version` and the sha in `.commit`, and a branch that moved is installed again. A version tag override (`<package>/vX.Y.Z`) and root vendors are handed the ref as before. An override whose installer fails exits 1 with the installer's error shown, for `all`, one vendor and through the handover; reproduced in tests, today's source already exits 1 in each of these, so the reported exit 0 was not reproduced and the tests now hold the non-zero status. The installers themselves are unchanged. README, "Installing at an override" (gcd-42c1.3)
- fixed: `.vendored/install --pr` that finds a pull request already open on its branch updates its title and description (`gh pr edit <branch> --title --body`) to exactly what this run would have opened it with, notes included, and prints `Updated PR for <branch>: title and description`; before, the pull request kept the title and body of the earlier install and could merge under a title naming versions it no longer installs. An update that fails prints gh's output (the token scrubbed), names the branch and exits 1. Auto-merge on a reused pull request is unchanged; `.vendored/remove --pr` does not share this path. README, "--pr" (gcd-42c1.4)

### Changed
- README, "The jobs git-vendored ships": "Your own schedule or settings" takes `update-vendored` weekly with an include line whose limit states `on` and `cron` (git-cicd 0.10.0 and later), `"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"], "on": ["cron"], "cron": "17 6 * * 1"}`, and declares a job of its own only for what a limit cannot state (steps, inputs, another secret); `update-vendored` says an include line may schedule it, and `update-vendored-workspace` that a limit may change its schedule or drop it (gcd-42c1.2)

## [0.7.3] - 2026-12-13

### Upgrading
- Update git-cicd, git-vendored and git-semver together: one `.vendored/install all` (as `update-vendored` with vendor `all` runs it) takes git-cicd 0.9.0, git-vendored 0.7.3 and git-semver 0.7.3. A new job file (with `source`) beside an older git-cicd is not supported: git-cicd 0.8.2 refuses `source` as an unknown field of an included file. Whatever order the installer takes the three in, the config ends valid and `verify` passes (proved by `ci/check-upgrade`, whose scratch config takes jobs from all three job files, and `ci/tests/test_install_together.py`, which installs them in every order).
- What a consumer sees: the check runs and manual workflows of taken jobs are renamed to name the package they come from: `Check Version / medici:check-version` becomes `Check Version / git-semver:check-version`, `Update Vendored / <repo>:update-vendored` becomes `Update Vendored / git-vendored:update-vendored` (and `Remove Vendored / git-vendored:remove-vendored`, `Update Vendored Workspace / git-vendored:update-vendored-workspace`, `Release / git-semver:release`), `Check Host / <repo>:check-host` becomes `Check Host / git-cicd:check-host`. The manual workflow files' `name:` lines change with them, so `update-vendored`'s `generate` rewrites `.github/workflows/` in the install pull request. `Verdict / git-cicd:verdict` and `Report / git-cicd:report` do not change.
- What to look at: anything that matches a check run by name, such as a required check on the host (branch protection) or madreperla's `pr.required_checks`, naming a taken job's old row. Requiring `Verdict / git-cicd:verdict` needs no change.

### Changed
- changed: the shipped job file (`templates/jobs.json`, installed as `.vendored/pkg/git-vendored/jobs.json`) names its source, `"source": "git-vendored"`, so with git-cicd 0.9.0 the rows of its jobs are `Update Vendored / git-vendored:update-vendored`, `Remove Vendored / git-vendored:remove-vendored` and `Update Vendored Workspace / git-vendored:update-vendored-workspace` in every repository that takes them (README, "The jobs git-vendored ships") (gcd-e73d.3)
- README, "update-vendored-workspace": a workspace that pays for runner minutes can drop the daily schedule with git-cicd 0.9.0's limit `on`, medici-dev's line `"update-vendored-workspace": {"secrets": ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"], "on": []}` (gcd-e73d.1)

## [0.7.2] - 2026-12-12

### Removed
- removed: the old names are no longer read: `GIT_DEPS_OVERRIDES` (use `VENDORED_OVERRIDES`) and the labels file `git-deps.labels.json` (publish `release-labels.json`). `.vendored/install` and `.vendored/remove` read only `VENDORED_OVERRIDES` (`--pr` is refused while it is set, the message naming it alone), and a source's labels are read only from `release-labels.json` (a source with only the old file has no labels); the handover no longer passes `VENDORED_OVERRIDES` on under the old name, and nothing is said on stderr about an old name. README's "Old names still read" is gone. Nothing set or shipped either name since git-dev's unit B11. `ci/check-install.sh`'s cases `package-old-labels` and `package-old-override` are gone, and its case `labelled`, which read `mangimangi/git-vendored`'s labels (published there only under the old name), now builds a copy of that repository whose default branch has those labels as `release-labels.json` and reads it through `url.<copy>.insteadOf` (gcd-2354.4)

### Fixed
- fixed: a session whose `GH_TOKEN`/`GITHUB_TOKEN` (or `CICD_READ_TOKEN`) holds a placeholder, with the real credential supplied by a git proxy through git's own credential handling, can install and update: when a read of a vendor's repository with the installer's own `Authorization` header fails, the same read is tried once without the header (every inherited header still reset, `GIT_TERMINAL_PROMPT=0` kept, so git's credential helper or proxy answers, as a plain `git ls-remote` does). When that works the repository is read that way for the rest of the run, said once on stderr: `::notice::<url>: the token's Authorization header was refused and git's own credentials worked; reading it without the header for the rest of this run` (never the token). Every vendor read goes through it: the tag listing, the clone, the fetch of an override's commit, the labels and override reads, the handover, and `update-vendored-workspace`'s read of each repository. When both reads fail, the message is as before (`::error::Cannot access repo: ...`, git's message from the read with the header, the `CICD_READ_TOKEN` hint); with no token, one anonymous read as before. Before, `.vendored/install mangimangi/git-cicd:git-semver` failed in a medici-launched cloud session with "could not read Username" although `git ls-remote` worked. `vendor-helpers.sh`'s gh/curl reads are unchanged: they run only for an older framework that gives no `VENDOR_CHECKOUT`, and curl does not use git's credentials (gcd-2354.1)
- fixed: the manifest lists only files that are there after any install, not only a forced one: when an install leaves `.vendored/manifests/<vendor>.files` as it was (the vendor already at the version, `latest` not installed because it would go down a version, or an `install.sh` that wrote no manifest), the files it lists that the repository no longer has are dropped from it, in one line: `git-vendored: dropped from .vendored/manifests/git-vendored.files (not there): .github/workflows/install-vendored.yml, .github/workflows/check-vendor.yml`. Nothing is installed again. Before, madreperla and medici, which deleted git-vendored's two workflows, kept them listed until a `--force` reinstall: a plain `.vendored/install git-vendored` said "already at ..., skipping" and left the manifest as it was (gcd-2354.2)
- `ci/check-install.sh` has the case `manifest-drop`: the candidate bootstrapped, both workflows deleted and committed, then a plain `.vendored/install git-vendored` against the real `mangimangi/git-cicd` installs neither again, drops both from the manifest and says so; `.vendored/check` passes on the commit as on `chore/install-git-vendored` (gcd-2354.2)
- fixed: git-vendored's registry `protected` is git-vendored's after every install and update, not only after a first registration: `install.sh` sets `.vendored/manifests/git-vendored.registry`'s `protected` to what git-vendored declares for the repository, `.vendored/**` and only those of its two workflows (`install-vendored.yml`, `check-vendor.yml`) the install installed or kept, its other fields kept, and says so in one line when the value changes: `git-vendored's registry: protected was [".github/**", ".vendored/**"], is [".vendored/**", ".github/workflows/install-vendored.yml", ".github/workflows/check-vendor.yml"] (what git-vendored declares for this repository; .vendored/manifests/git-vendored.registry)`. A first registration names only the workflows installed too. Why medici's `.github/**` survived: `install.sh` wrote the registry only when none was installed, so the bootstrap's move kept the old registration's fields and every later update shipped no registry, which the installer keeps as it is (`refresh_registry`); that rule (a vendor that ships no registry keeps its registry) is unchanged. Not changed: a registry installed from the old repository `mangimangi/git-vendored` (or a checkout laid out as it), one of another package, or one that is not a JSON object. `.vendored/check` reads `protected` only for a vendor without a manifest (it protects a manifest's paths otherwise), so with git-vendored's manifest in place the old value had not made a generated workflow a violation (gcd-2354.5)
- `ci/check-install.sh` has the case `registry-protected`: the candidate bootstrapped, its registry rewritten to medici's verbatim (`.github/**`, no `allowed`), then `.vendored/install git-vendored --force` from a local stand-in of `mangimangi/git-cicd` as released: the one line is printed, `protected` is git-vendored's declared value and every other field medici's, a change to a generated `.github/workflows/git-cicd-*.yml` on an ordinary branch passes `.vendored/check`, and a second run prints nothing (gcd-2354.5)
- `ci/check-install.sh` has the case `refused-header`: the scratch vendor repository served over loopback HTTP by a stand-in for a session's git proxy (refuses the installer's header, takes the credential git's credential helper gives), and `.vendored/install <url>:a` with every token variable set to a placeholder installs `a` and says it fell back (gcd-2354.1)

## [0.7.1] - 2026-12-12

### Fixed
- fixed: the bootstrap (`git-vendored/install.sh`) moves every old registration of git-vendored to the package, not only a registry file: a registration naming `mangimangi/git-vendored` (as owner/repo or its github.com URL) and no package is moved in every form the installer reads: the registry file `.vendored/manifests/git-vendored.registry` (as since 0.5.1); a `_vendor` block in `.vendored/configs/git-vendored.json` (with no registry file, the registry file is written from it; the block is removed from the config, its other keys kept, so madreperla's config becomes `{}`; beside a registry file, the block is removed); the pre-`_vendor` top-level registry fields of that config (moved into the registry file, every other key kept); and an entry in `.vendored/config.json`'s `vendors` (rewritten in place while `.vendored/configs/` holds no `.json` file, so the other vendors of `config.json` are still read; otherwise removed and moved into the registry file). Its `repo` becomes the repository installed from and its `package` `git-vendored`, its other fields kept, one line for each move; a rerun changes nothing. A form naming another repository or a package, an install from the old repository or a checkout laid out as it, and a run without `python3` are left as they are. Before, madreperla's `_vendor` block was not moved, and the next `.vendored/install all` installed git-vendored 0.4.1 from the old repository over 0.7.0 (gcd-dd2d.1)
- fixed: an update to `latest` never installs a lower version than the one installed, in the handover and in the installer proper: when `latest` resolves (not at an override) lower than the installed version, nothing is installed for that vendor, one `::warning::` line names the installed version, the resolved one and the source (`<vendor>: installed 0.7.0, latest of <url> is <tag> (0.4.1); not installed: an update to latest never goes down a version (name it with --version to install it)`), and `all` goes on with the other vendors, its exit code unchanged. The handover does not hand over to such a release (an older release's installer has no such rule: this is the path madreperla's downgrade took). `--force` does not lift the rule; a version named with `--version` (or `VENDORED_VERSION`) is installed as asked; an override, an installed commit id and a move to a package are not compared (gcd-dd2d.2)
- fixed: the bootstrap records `.vendored/manifests/git-vendored.commit`, the commit installed: `VENDOR_CHECKOUT`'s `HEAD` when it is a git work tree of its own, else a commit id given as the version, else the tag's commit by `git ls-remote` (the peeled line preferred); when none can be read, an earlier `.commit` is removed and one line says so. Before, a repository moved from an older install kept that install's `.commit`, and the next install warned that the tag "now points at" another commit (gcd-dd2d.3)
- fixed: a failed vendor install leaves `.vendored/configs/<vendor>.json`, `.vendored/manifests/<vendor>.registry` and `.vendored/config.json` byte for byte as they were (one that did not exist is removed), on the update path (not only when moving) and the add path. Before, a failed `git-cicd/install.sh` (seen: the include line's secret limit refused at `generate`) left `.vendored/configs/git-cicd.json` with the `_vendor` block it writes (gcd-dd2d.4)
- `ci/check-install.sh` has the case `move-config-registry`: from madreperla's layout (git-vendored 0.4.1, git-semver 0.5.1 and git-cicd 0.6.1 as in `move`, then git-vendored registered by madreperla's `_vendor` block verbatim, no registry file, no `.commit`), the three documented commands, then `.vendored/install all` against the real `mangimangi/git-cicd`: git-vendored registered at the package, still at the candidate, its config naming the old repository no more, nothing changed by `all`, and while the newest release is older than the candidate the line that latest never goes down. `expect_moved` also checks that git-vendored's `.commit` is the checkout's `HEAD` (gcd-dd2d.5)
- `ci/check-install.sh`'s case `labelled` follows the rule that latest never goes down: `latest` from the candidate (above every release of `mangimangi/git-vendored`) installs nothing, prints the never-goes-down line naming the candidate, the version tags and labels give and the source, and leaves the tree as it was; then, from an install recorded at 0.0.31 (below the labelled history, the candidate's installer kept), `latest` installs the version tags and labels give, never 0.0.32 or 0.0.33. Before, the case expected `latest` to take the candidate down to 0.4.1 and failed (gcd-dd2d.6)

### Upgrading
- Consumers move to the packages with the three commands of README, "Moving an install to the packages", from 0.7.1 on (`git clone --depth 1 --branch git-vendored/v0.7.1 ...`, then `VENDOR_CHECKOUT=<tmpdir> bash <tmpdir>/git-vendored/install.sh 0.7.1`): with 0.7.0 a registration by a `_vendor` block (madreperla's) was not moved, and the first update went back to `mangimangi/git-vendored`'s 0.4.1.

## [0.7.0] - 2026-12-11

### Added
- added: the shipped job `update-vendored-workspace` (Update Vendored Workspace) in `jobs.json`, with its step `.vendored/pkg/git-vendored/update-vendored-workspace` (Python, from `templates/update-vendored-workspace`), installed by `install.sh` (executable, in the manifest). It is git-dev's `roll-out` (`ci/roll-out.sh`, job `roll-out`, git-dev main 2fdb76e), renamed and moved here: it starts `update-vendored` (`git-cicd start update-vendored [--repo <url>] --input vendor=<vendor>`) in every repository of a workspace that has a vendor behind, and in the workspace itself without `--repo`. What changed from `roll-out`: the repositories come from `git-cicd workspace list --json` (no file of git-cicd's is read; git-cicd gains nothing); it knows packages, comparing a vendor installed from `<repo>:<package>` within the `<package>/vX.Y.Z` series; and it reads labels, so the newest release is the newest no `defect` or `eol` label in the source's `release-labels.json` rules out, asked of the installed `.vendored/install` (loaded as a module: `ls_remote`, `read_labels`, `package_prefix`, `choose_version`), never a second rule. A labels file that cannot be read counts as an unreadable source (named and started). Reads use `CICD_READ_TOKEN`, starts `CICD_WRITE_TOKEN`; the job declares both. Inputs `vendor` (default `all`) and `mode` (`outdated`, default and the schedule's, or `everywhere`); schedule `23 7 * * *`, as `roll-out`'s; exit 1 when a start failed, 2 for a usage error (README, "update-vendored-workspace") (gcd-f993.1, gcd-f993.2)
- `ci/check-install.sh` has the case `workspace`: the candidate's installed step run through git against scratch repositories (a source whose newest release is labelled `defect`, one repository behind, one up to date), `workspace list` answered by this checkout's `git-cicd/git-cicd`, `start` recorded: only the behind repository is started, with `vendor=all`, never to the labelled release; mode `everywhere` starts both (gcd-f993.2)
- the line coverage gate (99%, in total and per file) covers `templates/update-vendored-workspace` too (gcd-f993.1)

### Upgrading
- Nothing to do for a repository. A workspace that ran git-dev's `roll-out` takes the job with the include line in README, "update-vendored-workspace" (limited to `CICD_READ_TOKEN` and `CICD_WRITE_TOKEN`), and has git-cicd installed with a `git-cicd.workspace.json` at its root.

## [0.6.0] - 2026-12-11

### Changed
- renamed: job `real-install` -> `check-install`, its script `git-vendored/ci/real-install.sh` -> `git-vendored/ci/check-install.sh` (scratch directories `.real-install.*` -> `.check-install.*`) (gcd-56ee.1)
- renamed: `validate` -> `check-vendor-contract` (the command `git-vendored/check-vendor-contract`, the ci script `git-vendored/ci/check-vendor-contract.sh`, the job `check-vendor-contract` (Check Vendor Contract), its manual workflow `git-cicd-manual-check-vendor-contract.yml`); no alias: mangimangi/git-dev at main uses neither the command nor the job (gcd-56ee.2)
- renamed: `GIT_DEPS_OVERRIDES` -> `VENDORED_OVERRIDES` (old name still read when the new one has no value, until git-dev's upgrade check moves in its unit B11; README "Old names still read") (gcd-56ee.3)
- renamed: `git-deps.labels.json` -> `release-labels.json` (old name still read when a source has no `release-labels.json`; README "Old names still read"). Each fallback is one name in one tuple of `templates/install` (`OLD_OVERRIDES_ENVS`, `OLD_LABELS_FILES`; `templates/remove` holds the same `OLD_OVERRIDES_ENVS`). `ci/check-install.sh` gains the cases `package-old-labels` and `package-old-override` and lists at its top the case proving each name (gcd-56ee.3)

### Removed
- removed: `VENDOR_PAT` is no longer read, for reading or for writing, by `.vendored/install`, `.vendored/remove`, `update-vendored.sh`, `remove-vendored.sh`, `vendor-helpers.sh`, `install-vendored.yml` or `check-vendor-contract`: set `CICD_READ_TOKEN` (reads private vendors) and `CICD_WRITE_TOKEN` (proposes; also reads when `CICD_READ_TOKEN` is unset). mangimangi/git-dev at main reads it nowhere of its own (gcd-56ee.3)

### Fixed
- fixed: a first install (`.vendored/install <repo>`) writes only the vendor-owned registry fields: a `private`, `automerge` or `dependency_mode` the vendor's `install.sh` writes (in `.vendored/configs/<vendor>.json` or the legacy `.vendored/config.json`) is dropped, as an update already did, and one line names the dropped fields; `--private` still sets `"private": true` (gcd-56ee.8)
- fixed: every reader of a public vendor uses the installer's order, `GITHUB_TOKEN` then `GH_TOKEN`: `vendor-helpers.sh` and the bootstrap `install.sh` hand `gh` the chosen token as `GH_TOKEN` (`gh` alone prefers `GH_TOKEN`), and `install.sh` now takes the `gh` path with `GITHUB_TOKEN` alone (before, it went to curl unauthenticated) (gcd-56ee.9)
- fixed: the shipped `update-vendored` job declares `CICD_READ_TOKEN` beside `CICD_WRITE_TOKEN`, so under git-cicd a private vendor and a private vendor's dependencies are read with the read token; before, the job never saw it and read them with the write token, and a repository giving only a read token to its private vendors could not update them. The include line takes `{"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]}}` (gcd-56ee.7)

### Upgrading
- An include line that limits `update-vendored` to `["CICD_WRITE_TOKEN"]` must be widened to `{"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]}}` (in `.vendored/configs/git-cicd.json`, then `git-cicd generate`), before the update or on its pull request. A limit wider than the job asks for is allowed, so it can be widened while 0.5.x is installed. Without it the update still installs 0.6.0 and opens its pull request, but `git-cicd generate` refuses (`secret CICD_READ_TOKEN is not in the include line's limit`), the pull request carries a "Workflows not regenerated" section quoting that, and the run exits non-zero until the line is widened. git-vendored does not edit git-cicd's config or read the jobs files it ships; declaring the secret needs no `CICD_READ_TOKEN` to be set (gcd-56ee.12)

- `ci/check-install.sh`: the regenerate cases' scratch include line limits `update-vendored` to `["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]`, the line the README gives; the new case `regenerate-old-limit` updates a scratch with the old limit `["CICD_WRITE_TOKEN"]` and proves what such an adopter sees: 0.6.0 installed, the run non-zero with git-cicd's refusal naming `CICD_READ_TOKEN` and the installer's "could not be regenerated", then the line widened, `generate`, `git-cicd verify` and `.vendored/check` passing (gcd-56ee.11)

### Old names still read
- `GIT_DEPS_OVERRIDES` (for `VENDORED_OVERRIDES`) and `git-deps.labels.json` (for `release-labels.json`), each only when its new name is absent, until git-dev's upgrade check moves in its unit B11 (README, "Old names still read"). No other old name is read.

## [0.5.2] - 2026-12-11

### Changed
- README: the requirement file is read by git-cicd workspace check, not git-host (gcd-36c3.4)

## [0.5.1] - 2026-12-10

### Changed
- gcd-478d.1: **Moving an install to the packages.** A repository with git-vendored, git-semver and git-cicd installed before the packages (git-vendored 0.4.1 from `mangimangi/git-vendored`, git-semver 0.5.1 from `mangimangi/git-semver`, git-cicd as the root vendor of `mangimangi/git-cicd`) is moved to the packages of `mangimangi/git-cicd` by three commands: the bootstrap (`VENDOR_CHECKOUT=<tmpdir> bash <tmpdir>/git-vendored/install.sh <X.Y.Z>`), `.vendored/install mangimangi/git-cicd:git-semver` and `.vendored/install mangimangi/git-cicd:git-cicd` (README, "Moving an install to the packages"). With 0.5.0 they did not: the bootstrap left git-vendored's registry naming `mangimangi/git-vendored`, so the next `.vendored/install all` handed over to its 0.4.1 and went back to it, and `.vendored/install mangimangi/git-cicd:git-semver` was refused (`Vendor 'git-semver' is already registered for mangimangi/git-semver`).
- The bootstrap (`git-vendored/install.sh`) moves a registry file naming `mangimangi/git-vendored` and no package to the package: its `repo` becomes the repository installed from and its `package` `git-vendored`, its other fields kept, and it says so. Any other existing registry is still never overwritten.
- `.vendored/install <repo>:<package>`, for a vendor registered under the package's name (or `--name`) as the root vendor of a repository named after the package, moves that vendor to the package instead of refusing: the package's latest (or `--version`) is installed in its place, always; its config is set aside while the package's installer runs, so the installer ships its registry as on a first install, and is then put back byte for byte; the registry becomes the package's, the repository's own fields kept; each file the old manifest listed and the new one does not is removed and named; when the vendor is git-cicd, its workflows are generated again from the repository's config. Any other vendor of that name is refused as before.
- `ci/real-install.sh` has the case `move`: from the old repositories' releases, the three commands, then each registry names `mangimangi/git-cicd` and its package, the versions come from the packages' tag series, no old file is left unlisted, `.vendored/check` passes as on `chore/install-vendors`, and a second `.vendored/install all` changes nothing.

## [0.5.0] - 2026-12-10

### Changed
- gcd-ab12: **git-vendored now lives in [`mangimangi/git-cicd`](https://github.com/mangimangi/git-cicd) as its package `git-vendored/`**, released as the tags `git-vendored/vX.Y.Z` of that repository (vendor address `mangimangi/git-cicd:git-vendored`). Its history up to 0.4.1 was brought across from `mangimangi/git-vendored` `main` at `cbafc35`.
- **An adopter has nothing to do**: the files installed are the same, in the same places (`.vendored/install`, `check`, `remove`, `feedback`, `audit`, `lib/`, `pkg/git-vendored/`, the manifests), and no command, job, file or variable is renamed. A repository that installed git-vendored from `mangimangi/git-vendored` keeps updating from there (its registry names that repository) until that repository's last release hands it over to the package.
- `git-vendored/install.sh` is the package's installer: run from a checkout of `mangimangi/git-cicd` it copies the files from its `git-vendored/` (a download reads the tag `git-vendored/vX.Y.Z`); it takes the version as `X.Y.Z`, `vX.Y.Z`, `git-vendored/vX.Y.Z` or a commit id and refuses anything else, naming what it was given. A bootstrap with no registry installed registers git-vendored as the package of the repository it came from (`.vendored/manifests/git-vendored.registry` with `"package": "git-vendored"`, and a `{}` `.vendored/configs/git-vendored.json`); an existing registry is never overwritten.
- The update's handover follows a registry that names a package: the newest version (or the one named, its labels and an override) is resolved in that package's tag series, and `git-vendored/templates/install` of the repository at that tag runs. A registry with no package works as before.

## [0.4.1] - 2026-12-10

### Fixed
- gv-5bd7: **An install, update or removal regenerates git-cicd's workflows when git-cicd is installed.** After the run's installs (or a removal), and before the commit `--pr` makes, `.vendored/install` and `.vendored/remove` run `.vendored/pkg/git-cicd/git-cicd generate` from the repository's root when `.vendored/pkg/git-cicd/git-cicd` and `.vendored/configs/git-cicd.json` exist, so a vendor's changed jobs file no longer leaves the pull request with stale `.github/workflows/git-cicd-*.yml` and a failing verdict (git-vendored 0.4.0's install pull requests did). One line says which workflows changed, or that none did; it is not run again when git-cicd's own installer was the last to run; without git-cicd nothing is run or said. A failing generate is printed with its reason on stderr, the pull request is still opened with a section saying why, and the run exits non-zero. An update from an older git-vendored ends regenerated too, since it hands over to this installer (proved by the new `real-install` cases `regenerate`, from 0.3.3, and `regenerate-control`).
- gv-8c5a: **The vendor check allows a change to a registry's repository-owned fields again.** Since 0.4.0 `.vendored/check` rejected any change to `.vendored/manifests/<vendor>.registry` outside the vendor's install branch, so an owner's pull request setting `"automerge": true` (the documented way) failed. Now such a change is a violation only when a vendor-owned field differs from the base (`repo`, `package`, `install_branch`, `protected`, `allowed`, `dogfood`, `support`, read from the installer's own definition; a field in neither set counts as vendor-owned), or when the registry is not valid JSON or is deleted; the message names the file and the fields. `private`, `automerge` and `dependency_mode` may change; `allowed` and `install_branch` are still read from the base, and `.deps` and `.post-installed` stay protected (proved by the new `real-install` case `registry`).

## [0.4.0] - 2026-12-01

### Changed
- gv-38d8: git-vendored installs a package of a repository by name; two protection defects closed (the entries under [Unreleased], "For vendor authors" and "For repository owners")

## [0.3.3] - 2026-11-30

### Changed
- gv-7078: take update-vendored and remove-vendored from the installed git-vendored (#186)
- chore: install git-cicd v0.5.1, git-vendored v0.3.2 (#185)
- chore: remove git-deps (#184)

## [0.3.2] - 2026-11-29

### Changed
- gv-e1e6: owner's tools merge on green; manual remove-vendored job; update-vendored started, not scheduled (#181)
- chore: install git-dev v0.2.0, git-vendored v0.3.1 (#180)

### Added
- gv-2792: **git-vendored ships its `update-vendored` and `remove-vendored` jobs.** `install.sh` installs `.vendored/pkg/git-vendored/jobs.json` (two jobs written as in a git-cicd config, both started, never scheduled, on `main`, each asking for `CICD_WRITE_TOKEN` only) and their step scripts `update-vendored.sh` and `remove-vendored.sh`, lists them in the manifest and so protects them. A repository that uses git-cicd takes the jobs with one include line instead of writing and keeping its own `ci/` scripts in step (README, "The jobs git-vendored ships"); one that wants its own schedule declares its own job with the shipped script as its step. Nothing in `.vendored/install` or `.vendored/remove` reads them, and a repository without git-cicd ignores them. A test validates `jobs.json` with git-cicd's own validation as an included file. This repository keeps its own `ci/update-vendored.sh`, `ci/remove-vendored.sh` and jobs until a release that ships them is installed here.

## [0.3.1] - 2026-11-29

### Changed
- gv-f46b: a multi-vendor update PR requests auto-merge when every changed vendor allows it (#178)
- chore: install git-cicd v0.5.0, git-semver v0.5.1, git-vendored v0.3.0 (#177)

## [Unreleased]

### For vendor authors

- gv-38d8.1: **A vendor can be a package of a repository.** A registry carries a new vendor-owned field `package` beside `repo` (absent for a repository's root vendor). A `_vendor` block that ships `package` (or another `repo`) is taken on update like any vendor-owned field, so a vendor can move to being a package of another repository through an ordinary update; a block that names the same `repo` and no `package` keeps the one registered.

- gv-38d8.2: **A package is released by its own tags, `<name>/vX.Y.Z`, and labelled by them.** For a package vendor every version question uses its series: `latest` is the highest `<name>/vX.Y.Z` no label rules out, `--version X` (or `vX`) is the tag `<name>/vX`, `.vendored/manifests/<vendor>.version` records the bare `X.Y.Z`, and messages print the full tag. The root series still leaves out tags that contain `/`. A label keyed `<name>/vX.Y.Z` rules out that package's version only; a root key (`vX.Y.Z`) never applies to a package, nor a package's key to the root.

- gv-38d8.3: **A package is installed by `<name>/install.sh`.** For package `<name>` the installer is `<name>/install.sh`, run with `VENDOR_CHECKOUT` the repository's root, the new `VENDOR_PACKAGE=<name>` and `VENDOR_REF` the full tag `<name>/vX.Y.Z`; a root vendor's installer runs with `VENDOR_PACKAGE` removed from its environment. `fetch_file` and `fetch_dir` of the helper library resolve a relative path under `<name>/` when `VENDOR_PACKAGE` is set (in the checkout and in the API fallback, which passes the full tag as the ref), so a package's installer is written as a root one is. `<name>/deps.json` and `<name>/templates/config.schema` are read before the root ones. A `deps.json` entry may name a package (`"package"`, or `repo` typed as `owner/repo:package`); `--deps=install` installs it under the entry's name. README "Vendor Contract" describes packages and no longer says a component's tags are ignored.

- gv-38d8.4: **Publish labels as `release-labels.json`.** The installer reads a vendor's labels from `release-labels.json` at the root of its default branch. For one release the old name `git-deps.labels.json` (what git-semver writes today) is still read when `release-labels.json` is not there, and the install says once on stderr that it is the old name; when both are there only `release-labels.json` is read. Messages about labels name the file read.

- gv-38d8.5: **Check a package with `validate owner/repo:package`** before releasing it: it resolves the package's own series, finds `<name>/install.sh` and dry-runs it with `VENDOR_PACKAGE=<name>` and `VENDOR_REF=<name>/vX.Y.Z`, as an install does.

### For repository owners

- gv-38d8.1: **A vendor is addressed as `owner/repo:package`.** `owner/repo:package` (or `<url>:package`) names one package of a repository; `owner/repo` (or a URL) still names the repository's root vendor. The package is what follows a colon after the last `/`, so `git@github.com:owner/repo:package` and `https://host/owner/repo.git:package` parse and `git@github.com:owner/repo` has no package. A package name is `[A-Za-z0-9][A-Za-z0-9._-]*`; anything else after that colon is refused. The address form is only how a vendor is typed (the command line, the `vendor` input of `update-vendored`); the registry stores `repo` and `package`. A package vendor's default name is the package's. Two packages of one repository, or a package and the root vendor, are separate vendors; the same package added again under another `--name` is refused, naming both. `.vendored/feedback` shows a vendor's package.

- gv-38d8.2: **An override keyed by a repository covers every package installed from it.** A `VENDORED_OVERRIDES` (or `GIT_DEPS_OVERRIDES`) key naming a repository's URL (or owner/repo) installs its root vendor and each of its package vendors at the one ref; a key naming a vendor, or `<repo>:<package>`, covers only that vendor. An override ref that is a package's tag (`<name>/vX.Y.Z`) records the bare `X.Y.Z`.

- gv-38d8.3: **`owner/repo` on a repository that releases only packages lists them.** Naming a repository with no root `install.sh` whose tags hold package series (`<name>/vX.Y.Z`, read with git) installs nothing and prints each package as `.vendored/install owner/repo:<name>`. A package vendor is updated and removed (`.vendored/remove <name>`, `--pr`) by its vendor name like any vendor.

- gv-38d8.4: **New names `VENDORED_OVERRIDES` and `CICD_READ_TOKEN`; the old names still read, with a notice.** The override variable is `VENDORED_OVERRIDES`; `GIT_DEPS_OVERRIDES` is still read when it has no value, and `--pr` is refused while either is set (the message names each one set). The token that reads private vendors is `CICD_READ_TOKEN` (then `CICD_WRITE_TOKEN`); `VENDOR_PAT` is still read after them. Whenever an old name is the one used, one line on stderr (once per run) names the new one; when both are set the new one wins. **One token order everywhere** (README, "Which token does what"): a private vendor is read with `CICD_READ_TOKEN`, `CICD_WRITE_TOKEN`, `VENDOR_PAT`, a public one with `GITHUB_TOKEN`, then `GH_TOKEN`. The handover now picks `GITHUB_TOKEN` before `GH_TOKEN` as the installer does, `validate` reads the private names before the public ones (it read only `GH_TOKEN` and `GITHUB_TOKEN`), and `vendor-helpers.sh` reads `GITHUB_TOKEN` before `GH_TOKEN`. The handover passes `VENDORED_OVERRIDES` on under the old name too, for a target released before the rename; the `update-vendored` step passes a `VENDOR_PAT` on as `CICD_WRITE_TOKEN`.

- gv-38d8.6: **A pull request can no longer widen its own exemptions.** `.vendored/check` now protects each vendor's `.vendored/manifests/<vendor>.registry`, `.deps` and `.post-installed` like its `.files`, `.version` and `.commit`, and reads the vendor's `allowed` and `install_branch` from its registry at the base branch, not from the branch under test (a vendor new on the branch uses the branch's registry; with `--staged` the base is `HEAD`). A branch that adds a file to `allowed`, or sets `install_branch` to its own name, and edits a protected file in the same change gets both reported. `.vendored/install --pr` names an update's branch from the registry as it was before the update, so an update whose new version ships a different `install_branch` still lands on a branch the base accepts. `.vendored/remove` also deletes `.vendored/manifests/<vendor>.post-installed`, so a removal on `chore/remove-<vendor>` leaves nothing the check reports as not removed.

- gv-38d8.7: **`install-vendored.yml` no longer runs input text as shell.** The workflow's `vendor`, `version` and `private` inputs reach the `Run vendored install` step through `env:` (`INPUT_VENDOR`, `INPUT_VERSION`, `INPUT_PRIVATE`) and are used as quoted shell variables, so a value such as `x"; echo INJECTED; "` reaches `.vendored/install` as one argument instead of being run. Unset inputs still mean `all` and `latest`; `private: true` still adds `--private`. A test fails if any shipped workflow template puts a `${{ inputs.… }}` expression inside a `run:` script. A repository that installed the old template gets the fixed one with its next git-vendored update.

- gv-38d8.5: **`validate` checks a package.** `validate owner/repo:package` (and the `validate` job's `repo` input) checks the package's installer (`<name>/install.sh`), its tag series (`<name>/vX.Y.Z`) and the manifest of a dry run given `VENDOR_PACKAGE` and the full tag, as it checks a root vendor; a package without `install.sh` fails naming `<name>/install.sh`. The `real-install` job gains four cases (`package`, `package-labelled`, `package-override`, `package-bare`) that prove package vendors through the real command path against a scratch vendor repository.

- **A pull request that updates several vendors requests auto-merge when every one of them allows it.** Before, only a run that updated one vendor read `automerge`; the pull request of a run that updated several (`all` on `chore/install-vendors`, the normal weekly update whenever more than one tool was released) never requested auto-merge, whatever the configs said. Now one rule decides for one vendor and for several: auto-merge is requested when every vendor the pull request changes has `"automerge": true`, and not when any one has it `false` or unset; a vendor the run skipped or found current does not count. The description says which in one line (`**Auto-merge:** requested: ...` or `**Auto-merge:** not requested: <vendors> do(es) not allow it ...`). A refused request (the host does not allow auto-merge) leaves the pull request open and the run successful, and is now printed instead of ignored silently. A removal (`.vendored/remove --pr`) still never requests it. Branch names, titles, the rest of the body and the token rules are unchanged.

## [0.3.0] - 2026-11-29

**git-vendored reads labels and overrides itself; git-deps is retired.** On 2026-11-29 the owner decided to fold labels and install-at-a-ref into git-vendored and retire git-deps (`mangimangi/git-dev`, decision "fold labels and install-at-a-ref into git-vendored, retire git-deps"). What 0.2.0 to 0.2.3 did only in a repository with git-deps installed is now unconditional, and nothing needs to be installed for it.

- **Labels, always.** Every install reads the vendor's `git-deps.labels.json` (format 1, written by git-semver) from the root of its default branch, through git. `latest` is the newest version no `defect` or `eol` label rules out, each newer one named with its labels; a labelled version named with `--version` is refused unless `--allow-labelled`; `all` goes on past a refused vendor and exits non-zero. A labels file that cannot be read (not JSON, a format other than 1, the source unreadable) means the vendor is not installed; no file means no labels. A component's prefixed tags are labelled under their full tag name, so the "labels are not consulted for prefixed tags" warning is gone, as is the "git-deps not found ... labels were not consulted" line.
- **Overrides, read by git-vendored.** `GIT_DEPS_OVERRIDES` (same name, same forms as git-deps 0.2.0: `<name-or-source>=<ref>` pairs, or a JSON file) is parsed by the installer. A key matches a vendor by name or source URL, with or without `git:`; a 40-hex ref is a commit, anything else a tag then a branch. A malformed value or a ref the source lacks stops the run before anything changes; a key naming no vendor of the run is said once. The manifest records the ref (the bare `X.Y.Z` for a `vX.Y.Z` tag) and the sha. `--pr` is refused while the variable is non-empty.
- **git-deps is never run.** Neither an installed `.vendored/pkg/git-deps/git-deps` nor a `git-deps` on `PATH` is called, by the installer or the handover. A repository with git-deps installed as a vendor keeps it as an ordinary vendor (listed, updated by `all`, removable with `.vendored/remove git-deps`).
- **A vendor is removed through a pull request.** `.vendored/check` reads the vendors registered at the base: a vendor there and not on the branch is a removal, accepted only on `chore/remove-<vendor>` (or `chore/remove-<vendor>/...`) and only when complete, as `.vendored/remove` leaves it; anywhere else, or when partial, it is a violation. `.vendored/remove` prints that branch name, keeps a file another vendor's manifest lists, and says the change goes in a pull request the repository's owner merges.
- **`.vendored/remove <vendor> --pr` opens the removal's pull request itself.** From the current commit it creates `chore/remove-<vendor>`, makes one commit holding exactly the removal, pushes it to `origin` and opens a pull request into the branch it started from, prints the URL and checks that branch out again. It implies `--force`. The token rules, the push and the pull request call are `.vendored/install --pr`'s (the write token `CICD_WRITE_TOKEN`, else the deprecated `VENDOR_PAT`, sent as a header and never printed or written to `.git/config`; workflow files left out and listed when the token may not write them); the helpers are copies of install's, kept identical by a test, since each script is copied into `.vendored/` on its own. Auto-merge is never requested, whatever `automerge` says: the owner merges a removal. It refuses, with nothing changed, without a write token, with a working tree that is not clean, a detached `HEAD`, a removal branch that exists (here or on `origin`) or `GIT_DEPS_OVERRIDES` set; a failed push or pull request call checks the starting branch out again as it was. Without `--pr` nothing changes. The README shows a manual git-cicd job (`vendor` input, `CICD_WRITE_TOKEN` secret) that runs it, and the `real-install` job's `remove` case runs it against a scratch origin with `gh` stubbed.

## [0.2.3] - 2026-11-29

**A private vendor stays private, and one vendor that cannot be read no longer stops the update for every vendor.**

- **The private flag is kept.** Adding a vendor with the private flag (`--private`, `VENDORED_PRIVATE=true`, or the `update-vendored` job's `private` input) now writes `"private": true` into that vendor's registry (`.vendored/manifests/<vendor>.registry`). Before, the flag was used for that one run and then forgotten, so the next update read the vendor without the read token and the host answered "not found". Updating one existing vendor by name (or by its repo) with the private flag now sets it too, also when the vendor is already current. A repository whose private vendor lost the flag is repaired by one run of the update for that vendor with the flag: `.vendored/install <vendor> --private`, or the `update-vendored` job with `vendor=<vendor>` and `private=true`. Without the flag an existing value is kept, and an absent one stays absent. `"private": true` in `.vendored/configs/<vendor>.json` has no effect: the key belongs in the registry.
- **`install all` goes on past a vendor it cannot read.** When a vendor's version cannot be resolved (git-deps cannot read it, the tags cannot be listed, the version has no tag), the vendor cannot be fetched, or a private vendor has no read token, `all` prints the error as before plus one line saying that a "not found" answer usually means a private repository and how to mark it. It then installs every other vendor that has an update (git-vendored included), opens their pull request with `--pr`, and exits non-zero at the end, naming each vendor it could not read. The pull request body lists the skipped vendors and why (this includes a version a label refused). An update for one named vendor that cannot be read fails as before.
- The `real-install` job gains a case: the newest release, with git-semver at an older version and one vendor whose URL cannot be read. `all` to the commit under test must update git-semver and git-vendored and fail, naming the other vendor.

## 0.2.1

**0.2.0 could not be reached by the update job from a registered 0.1.0. This version can.**

In a repository where git-vendored 0.1.0 is installed and registered (it has `.vendored/manifests/git-vendored.registry`, as every tool repository does), `.vendored/install all` (the `update-vendored` job) handed over to 0.2.0, which updated the first vendor in the order and then re-executed the old `.vendored/install` still on disk: git-vendored itself stayed at 0.1.0, the vendors after the first were not updated, and git-vendored was reported as changed, at 0.1.0. An update to 0.2.1 works from an installed 0.1.0 and from an installed 0.2.0, registered or not, whatever the order of the other vendors: git-vendored ends at 0.2.1, every other vendor is installed by 0.2.1's code, and the version reported for git-vendored is the one in its manifest.

- The installer re-executes `.vendored/install` only when the install it just ran wrote that file (git-vendored updating itself), and never in a handover, where the running installer is already the target version's.
- A push to an install branch is made with `CICD_WRITE_TOKEN` (else the deprecated `VENDOR_PAT`) whenever it is set, not only when the push carries workflow files. Before, a run that found the install branch's pull request already open updated it as `github-actions[bot]`, so the pull request's checks did not run on the new head.
- The tests no longer depend on git-deps being absent: every test starts with no git-deps (none installed in the checkout, none on `PATH`) unless it asks for one it controls, and a test runs the resolution tests under a planted git-deps that fails if any test reaches it.
- The `real-install` job gains two cases: the newest release, installed and registered, updated with `all` to the commit under test; and a registered 0.1.0 updated with `all` to the newest release. Until a release with this fix exists, the second case asserts and prints the known 0.2.0 result (git-vendored left at 0.1.0).

## 0.2.0

The installer asks git-deps which version to install.

**In a repository with git-deps** (installed as the vendor `git-deps`, `.vendored/pkg/git-deps/git-deps`, or on `PATH`):

- `latest` is the newest version no publisher's label (`defect`, `eol`) rules out. Each newer version it passed over is named, with its label's reason.
- A version named with `--version` that a label rules out is refused, with the label's reason and fixing version, and nothing is changed. `--allow-labelled` installs it anyway, with a warning. It never applies to `latest`.
- `install all` goes on past a refused vendor, updates the others (and opens their pull request with `--pr`), then fails, naming each refused vendor. The `update-vendored` job never passes `--allow-labelled`.
- The handover to the target git-vendored resolves the same way, so the update never hands over to a labelled git-vendored.
- If git-deps cannot read a vendor or its labels, the install fails with git-deps's message; it does not fall back to the tags alone.
- `GIT_DEPS_OVERRIDES` installs a vendor at an unreleased branch, tag or commit, for a test. The manifest records the ref and the commit, and a warning says so. `--pr` is refused while the variable is set, in CI or not and with a write token or without (the override is the reason given, ahead of a missing `CICD_WRITE_TOKEN`).

**In a repository without git-deps**, nothing changes: versions resolve from the tags exactly as before. One warning a run says that labels were not consulted.

**What git-vendored requires of its host.** git-vendored states what it requires of its host in `git-host.requires.json` (format 1 of git-host): the `CICD_WRITE_TOKEN` secret present, and scheduled CI runs enabled, each with its reason. `install.sh` (on a bootstrap and on an upgrade) installs it at `.vendored/pkg/git-vendored/git-host.requires.json` and lists it in git-vendored's manifest, so `git-host check` finds it with `.vendored/pkg/*/git-host.requires.json`. Nothing else about git-vendored changes, and it does not depend on git-host.

## [0.2.2] - 2026-11-29

### Changed
- Every pull request runs the upgrade check (`upgrade-check`, vendored from `mangimangi/git-dev`), taken into `.vendored/configs/git-cicd.json` with an `include` line that grants it no secret and no permission. `README.md` and `AGENTS.md` describe what it proves and how to run it by hand (`.vendored/pkg/git-dev/upgrade-check`).
