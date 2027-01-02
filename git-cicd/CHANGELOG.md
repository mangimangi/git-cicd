# Changelog

Releases of git-cicd. Each entry is written by `git-semver bump` in the pull request that raises the version; merging it into `main` tags and publishes that version.

## [0.39.0] - 2027-01-02

### Added
- **`git-cicd state <directory>`** hands the state site of git-docs this repository's settings; its jobs, its own and those it takes, each with its include line's limit applied; and, where `git-cicd.workspace.json` is, the statements of the policy and of the requirement files in the same checkout. It asks no host. With git-docs 0.16.0 or newer, list it under `state.tools` to have the section: `{"name": "git-cicd", "command": [".vendored/pkg/git-cicd/git-cicd", "state"]}`. There is nothing else to do (gt-7ba1.2)

## [0.38.0] - 2027-01-02

### Added
- `secrets_optional`, an optional setting of a job: those of its `secrets` that an include line may leave out. A job taken from a file by a line that does not grant such a secret runs as if it did not declare it; every other secret must still be granted, as before. It is for the jobs a package ships: [Taking jobs from a file](docs/include.md#the-limit) has an example. An older git-cicd refuses a file that has it. There is nothing to do (gt-f145)

## [0.37.0] - 2027-01-02

### Removed
- **`check --any-target`. A local check that passes it fails with this version until you make these edits**, in the update's pull request (gt-77bd):
  1. Drop `--any-target` from the command of the local check: `git-cicd check --target plan/x --setup`.
  2. Give the repository's own jobs the branches they are for, in `.vendored/configs/git-cicd.json`. For tests that is every branch: `"branches": ["**"]`. A job that is for `main` only keeps `"branches": ["main"]`, and a check against another branch leaves it out.
  3. Where the runner should act for some targets only, say so at the top of the same file: `"runner_branches": ["main"]`. Without it the runner also starts for the branches of step 2.
  4. Run `.vendored/pkg/git-cicd/git-cicd generate` and commit what it writes.

### Added
- `runner_branches`, an optional setting: the target branches the runner acts for, on `open` and `merge`. The Open and Merge workflows start for them only, and a run that starts all the same finds each job not needed, for that setting. A local `check` does not apply it. Without it nothing changes (gt-77bd)
- `validate` says when the generated workflows do not match the config. Its exit status stays 0 for it; `verify` is the one that fails (gt-77bd)

### Changed
- The reason of a job left out by its branches names them, in the report and in `--result`: `target plan/x does not match branches (main)` (gt-77bd)

## [0.36.1] - 2027-01-01

### Changed
- **The license is installed with the package**, as `.vendored/pkg/git-cicd/LICENSE`: its one condition is that the notice goes with every copy. There is nothing to do (gt-3fa0)

## [0.36.0] - 2027-01-01

### Added
- `workspace check` reads two more facts. `access.write` is the users, teams and deploy keys that can push to the repository or merge, as a list that may say `exactly`; `ci.contributors_requiring_run_approval` is whose change requests from outside run only after a person approves: `external`, `new` or `none`. Nothing changes for a workspace that states neither. `CICD_READ_TOKEN` needs the permissions that `git-cicd docs` lists for a fact that is stated (gcd-c131, gcd-91eb)

## [0.35.4] - 2027-01-01

### Changed
- `install.json` says `{workflows}` for the directory of the runner's workflows; the paths in a registry stay the same. **The installed git-vendored has to be 0.22.0 or newer.** An update of `all` brings it first. An update of git-cicd by its name does not: with an older git-vendored, run `.vendored/install git-vendored` before it (gcd-72c6)

## [0.35.3] - 2026-12-31

### Changed
- **The package no longer says that it moved**: `moved_to` is gone from its `install.json`. A registry keeps the address it has, and the next update is an ordinary one that merges as the registry's `automerge` says. A consumer that has not updated since before git-vendored 0.25.1 still follows the host's redirect from the old name (gcd-3124)

## [0.35.2] - 2026-12-31

### Changed
- **The package has moved to `mangimangi/git-tools`** (`moved_to` in its `install.json`) and is updated from there from now on. The update that records the new address does not merge itself: a person merges it. git-vendored 0.25.0 has to be installed first; an update of `all` does that by itself, an update of this package by its name does not (gcd-fc70)

## [0.35.1] - 2026-12-31

### Changed
- The repository of the four packages was renamed from `mangimangi/git-cicd` to `mangimangi/git-tools`, and the documents name it so. The old name redirects: a consumer has nothing to do (gcd-073e)

## [0.35.0] - 2026-12-27

### Changed
- A job may declare a secret named `GH_TOKEN`, or another name that GitHub's command line reads: no tool runs it any more. Names that start with `GITHUB_` are refused as before (gcd-f3dc)
- What `git-cicd start` says of a token that the host does not accept no longer names its variable, which is always `CICD_WRITE_TOKEN` (gcd-f3dc)

## [0.34.2] - 2026-12-27

### Changed
- **What is said of a wrong config has another wording**, and names the place by its keys: `config: jobs.test.steps[0]: expected ...`. The config is checked against its schema first; what no schema can say, such as a script that is not there or a `cron` without its trigger, is said once the schema allows the config. What is accepted and the exit codes are the same (gcd-1417)
- An install has `templates/config.schema` beside the tool, which reads it (gcd-1417)

## [0.34.1] - 2026-12-27

### Changed
- The program is that of 0.34.0. An install by git-vendored 0.22.0 records what git-cicd generates, and from then on git-vendored writes the workflows again when another vendor changed: this version makes the next `.vendored/install all` do it (gcd-5304)

## [0.34.0] - 2026-12-27

### Removed
- **`permissions`, of a job and of an include line's limit.** A config that has it is refused as one with any unknown field. Store a token with the right as a secret of the repository under a name of your own, such as `PACKAGES_WRITE_TOKEN`, declare it in the job's `secrets` (and in the limit, for a taken job), and use it in the script in place of `GITHUB_TOKEN` (gcd-0c45)

### Changed
- **The run's own token, `GITHUB_TOKEN`, only reads the repository in a job's script.** On `merge`, on `cron` and by hand it could write contents and pull requests. A job that pushed, tagged or released with it, or with the credentials the checkout leaves, declares a secret with that right. git-semver's job `release` is one: with git-semver 0.19.0 its include line needs `"release": {"secrets": ["CICD_WRITE_TOKEN"]}`, which this and every earlier version takes, so write it before the update (gcd-0c45)
- Run `generate` and commit: every workflow changes (gcd-0c45)
- `runner` has no default in the schema: without it the machine is the runner adapter's choice, `ubuntu-latest` as before (gcd-0c45)
- An adapter of your own changes: a runner's has no `check_field` and no `roles` among its `words`, and has `limits`; a host's has `own_names` ([Platforms](docs/platforms.md)) (gcd-0c45)

### Added
- A job, and an include line's limit, may declare a secret under any name in capitals, not only `CICD_WRITE_TOKEN` and `CICD_READ_TOKEN`. All that holds for the two holds for it. A name that the tools, the host, the runner or the machine's programs give a meaning is refused ([config.schema](templates/config.schema#/$defs/secret)) (gcd-0c45)
- `git-cicd docs` writes one document more, `git-cicd-runner-limits.md`: what a config cannot ask on the runner in use (gcd-0c45)

## [0.33.2] - 2026-12-27

### Changed
- `common.py` and `hosts/github.com.py`, which the packages share, have what git-vendored 0.21.0 and git-semver 0.18.3 need. Nothing a repository calls or configures changes (gcd-f19f)

## [0.33.1] - 2026-12-26

### Fixed
- `validate` did not say that the file of a job's step is not tracked by git, only a setup. A run would not have it. After an install, `git add` before `validate` (gcd-a30a)
- A config, or a file of `workspace` or `requires-doc`, that is not UTF-8 is an error that names the file, with exit code 2, and a committed workflow that is not does not match in `verify`. Each but `requires-doc` ended in a Python traceback (gcd-a30a)
- The name of a changed file that is not UTF-8 could end a command in a Python traceback where it was printed. It is printed escaped (gcd-a30a)

## [0.33.0] - 2026-12-26

### Changed
- A workspace's `requirements` match as a job's `paths` do. A repository's workspace file may need an edit:
  - `**` works: `tools/**/x.json` reads `tools/x.json` and `tools/a/b/x.json`; it stood for exactly one directory
  - `[ab]` is no set: `tools/[ab]/x.json` reads the directory named `[ab]` only, not `tools/a/x.json`. Write a pattern for each, or `?`
  - a `/` at the start or the end counts: `/tools/x.json` no longer reads `tools/x.json`. Delete it (gcd-3ae6)
- `workspace check` reads the patterns of a host's rulesets and a statement's `pattern` in the same way: `refs/heads/**/x` takes in `a/b/x`. A ruleset for a set in brackets, such as `release/[0-9]*`, makes the facts of a branch or tag it could take in `unknown`, with the reason, unless another of the ruleset's patterns decides (gcd-3ae6)
- `facts/<host>.py` is given the shared matcher as `matches`, whose patterns have no sets (gcd-3ae6)

### Removed
- `protected` in the package's `install.json` and so in its installed registry, with git-vendored 0.19.0. Nothing to do (gcd-3ae6)

## [0.32.0] - 2026-12-26

### Removed
- `decide --changed-files-out`: no workflow, document or shipped job passed it. `decide --json` has the same list, `changed_files` (gcd-7d3e)

### Fixed
- A name with a newline at its end was accepted: `repository`, `runner`, a job's and an input's name, the `source` of an included file, and who starts a manual run (gcd-7d3e)
- An empty pattern was accepted in a job's `paths` and in `needs_nothing`, where it matches nothing. It is refused, as in `branches` (gcd-7d3e)
- A job that nothing can start, `"manual": false` without a trigger in `on`, was accepted unless an include line's limit made it one. It is refused, whatever its `local`: a local check runs `open` jobs only. Give it a trigger, or delete it (gcd-7d3e)
- `validate` did not say that a job's own `setup` is not tracked by git, only the one an include line adds. A run would not have either. After an install, `git add` before `validate` (gcd-7d3e)
- A version file with a blank line before the version was read as none, and the first of several lines as the version. The version is the text without the white space around it, which must be one line (gcd-7d3e)

## [0.31.0] - 2026-12-26

### Changed
- What is particular to a host is in one file for the four packages, which an install copies to `.vendored/pkg/git-cicd/hosts/github.com.py`; how `workspace check` reads a host's settings is in a file of its own, `facts/github.com.py` ([Platforms](docs/platforms.md)). An adapter of your own needs both, and the function `open_request` of a host is now `has_request` (gcd-7d65)
- No host stands in for another. `report --verdict-out` in a repository whose host has no adapter wrote the verdict in the form of the first host installed; it ends with 2 and names the file that is missing. Where `origin` names no host the verdict is written whole, in plain words (gcd-7d65)

### Added
- `host` in the config: what the repository's own host is an instance of, by the name of an adapter, for a repository on an instance of its own of a known platform ([config.schema](templates/config.schema#/properties/host)) (gcd-7d65)

### Fixed
- `GH_TOKEN` is kept out of what is printed too (gcd-7d65)
- `start` did not know the default branch that the checkout knows when a branch or tag is named `origin/<branch>` (gcd-7d65)

## [0.30.1] - 2026-12-26

### Fixed
Places that could have printed a token, with the form it could have had:
- A token is hidden in one way in every place below: its value, its basic and bearer header, each of these percent-encoded as in an address, and the credentials of any address in the text. A value shorter than three characters is not hidden, since it is in nearly every line (gcd-b400)
- `run-job`, `run-jobs` and `check`: what a setup or a step prints went to the log with a secret in it, in any form. It is written there as the report shows it, and the report and `--result` hide the header and the percent-encoded form too, where they hid the value only (gcd-b400)
- `run-jobs`: why a job could not be started, in the log and in its result, git's message for the checkout of a cron run's branch included, hid nothing (gcd-b400)
- `report --verdict-out` and `post-status`: the errors of a config that is not valid went into the verdict's commit status with nothing hidden, in any form, or the first part of one where the status is cut at 140 characters; `post-status` printed them too (gcd-b400)
- `start`, with a token that has a line break at its end, as a secret is easily stored: it ended in a Python traceback that held the token's value. It says in one line that the token is no header, without it. `post-status`, `wait-turn`, `read-role` and `workspace check` used the same request (gcd-b400)
- An answer of the host that is not JSON is cut at 200 characters: `start` and the commands of a run could show the first part of a token's value. It is hidden before the cut (gcd-b400)
- `start`: a refusal names the address it was given, or origin's, when it names no host or one without an adapter. It could hold a token in any form: one with a `/` in the address's credentials, one before the `@` of `<user>@<host>:<path>`, or one in the path (gcd-b400)
- `start`: git's reason why the default branch cannot be read and the host's message could hold the basic header or the percent-encoded form, the address its credentials, and the line that says what was started the value (gcd-b400)
- `workspace check` hid the value of `CICD_READ_TOKEN` only: its header, its percent-encoded form, another token and the credentials of an address could be in a reason, in the report, with `--json` or without, and in an error; a note hid nothing (gcd-b400)
- `workspace list` could print a token in an address. With `--json`, which other programs read the addresses from, only a token this process holds is hidden (gcd-b400)
- `post-status`, `wait-turn` and `read-role`: an error hid values only (gcd-b400)
- An error in the config or on the command line, git's reason why this is no repository, and git's message when it cannot diff, list the tracked files or check out a branch of a cron run, hid nothing (gcd-b400)
- An argument the command does not take was repeated by Python's argument parser with nothing hidden, such as an address with a token in it; so was the text of an error that ended in a Python traceback. All a command prints now goes through the hiding (gcd-b400)
- `report` and `check`: the summary on the run's page hid a token in a job's output only; a config's errors, a job's detail and a note could hold one in any form (gcd-b400)

### Added
- A host's or runner's adapter is given the function `hide(text)`, for a text it cuts short ([Platforms](docs/platforms.md#adding-a-runner-or-a-host)) (gcd-b400)

## [0.30.0] - 2026-12-26

### Added
- An install brings one file more, `.vendored/pkg/git-cicd/common.py`: helpers that the tool reads, which the tools of this repository had each written out. Nothing a repository calls or configures changes. A program without the file ends in one line and exit code 2; install the package again (gcd-b789)

## [0.29.0] - 2026-12-26

### Upgrading
- Update with git-vendored 0.16.0 or later, as `.vendored/install all` does: an older one does not install this version.
- **A `_vendor` key in the config is refused** as any unknown key. An install by git-vendored has always taken it out; delete one that is left.

### Added
- `install.json`, from which git-vendored installs the package. The workflows are generated as its `generates` (gcd-a4b8)

### Changed
- An install generates the workflows in a copy of the repository. A config `generate` refuses fails the install and leaves the repository as it was, where before the new files stayed (gcd-a4b8)

### Removed
- `install.sh`, and the `_vendor` block of the config template (gcd-a4b8)

## [0.28.0] - 2026-12-26

### Added
- The host facts `site.served` and `site.source_branch`, for a workspace's `policy` and a tool's `git-host.requires.json`: whether the host serves a site from the repository, and the branch it is served from (`none` when no site is served, `other` when it is not served from a branch). On GitHub they take `Pages: read`, which a token for `workspace check` needs only when a statement names them. Without it they are unknown, never "not served" (gcd-64dc)

## [0.27.0] - 2026-12-26

### Upgrading
- `git-cicd pages` is now `git-cicd docs`, and `git-cicd jobs-page` is `git-cicd jobs-doc`. The old names are refused. Change them where you call them, in the `steps` of a git-docs config for example.

### Added
- An include line can add a setup script of your repository to a job it takes: `setup` in [the job's limit](docs/include.md#the-limit). It runs after the job's own setup, in the same environment, and a change to it makes the job needed. No workflow changes with it (gcd-bfb5)
- `git-cicd requires-doc <file> <directory>` writes what a tool's `git-host.requires.json` requires of the host as Markdown, beside `jobs-doc` for a jobs file (gcd-bfb5)

### Changed
- The result file of `run-job` has one more field, `added_setup`, in the form of `setup` (gcd-bfb5)

### Removed
- `contract.json`, which only git-docs read. What it listed is in the schemas, the commands' `--help` and the documents (gcd-bfb5)

## [0.26.0] - 2026-12-26

### Added
- The host fact `repository.license`, for a workspace's `policy` and a tool's `git-host.requires.json`: the license's SPDX identifier as the host reports it (`MIT`), `none` for a repository without a license, `other` for a license the host cannot name. On GitHub it takes `Metadata: read`, as `repository.visibility` does (gcd-be16)

## [0.25.0] - 2026-12-26

### Upgrading
- A host adapter of your own (`hosts/<host>.py`) must provide one more function, `facts`: what `read_fact` reads of each fact and the permission it takes. A file without it is refused; the table `INTERFACE` in `git-cicd` says what it returns.

### Added
- `git-cicd pages <directory>` writes the tool's reference pages as Markdown, from its own source: every command's `--help`, the rules that decide a job in the order they are asked, the outcomes and notes of a report with the fields of `check --result`, and for each host how a fact is read and the permission it takes (gcd-d162)
- `git-cicd jobs-page <jobs file> <directory>` writes one page of the jobs in a jobs file, a package's `jobs.json` for example (gcd-d162)

### Changed
- What decides a job is a list of small rules, `RULES`, that `decide` walks. No decision and no reason has changed (gcd-d162)
- The pages no longer repeat what the tool prints: `docs/cli.md` and `docs/host-facts.md` are gone, and `when-a-job-runs.md`, `report.md`, `check-locally.md`, `workspace.md` and `start.md` keep why and how. A first run with what it prints is in [Getting started](docs/getting-started.md) (gcd-d162)

## [0.24.0] - 2026-12-26

### Upgrading
- Update git-vendored, git-semver and git-docs with it, as `.vendored/install all` does. `.vendored/audit` before git-vendored 0.13.0 does not read the new `.vendored/manifests/git-cicd.schema` and warns of every field.

### Changed
- `templates/config.schema`, the reference of the config, is a JSON Schema and says everything the tool accepts: every field of a job, an input, an include line, its limit and the permissions, each with its type, default, allowed values and meaning, and the pattern syntax once. Nothing the tool accepts or does has changed (gcd-6e6c)
- `templates/workspace.schema` and `templates/requires.schema` have a meaning for every key and fact. They accept what they accepted (gcd-6e6c)
- The pages have no tables of fields any more and link to the schema, which the documentation site shows whole (gcd-6e6c)

## [0.23.0] - 2026-12-25

### Upgrading
- A config or a shipped jobs file that uses `local` needs this release installed: 0.22.0 refuses the field. git-semver 0.11.0 ships such a job; update both together.

### Added
- The job field `local` (default `true`). A job with `"local": false` is the runner's: `git-cicd check` never runs it, whatever the options and the secrets that are set. When needed it is reported as `not run locally (the job is the runner's)`, also in `check --result`, and fails the verdict only when `--job` names it. The generated workflows do not change, and an include line cannot set it ([which jobs it is for](docs/check-locally.md#a-job-that-is-the-runners)) (gcd-1247)

## [0.22.0] - 2026-12-25

### Upgrading
- `validate` refuses a config where a tracked file matches both `needs_nothing` and a job's `paths`. Run it after the update; for each job it names, narrow one of the two patterns. For `"paths": ["**"]` beside any `needs_nothing`, drop `paths` ([how](docs/config.md#files-that-need-no-job)). No other command refuses such a config

### Changed
- A changed file that matches `needs_nothing` and a job's `paths` makes that job needed, on `open` and `merge`, and the reason names both lists. The file was left out before the `paths` were looked at, so the job was silently not run. A job without `paths` decides as before (gcd-e266)

### Added
- `validate` refuses a config where a tracked file matches `needs_nothing` and a job's `paths`, included jobs too: one error per job, with the patterns and the files (gcd-e266)
- `check --result PATH` writes the result as JSON: the verdict and its line, target, base and head, the notes, and each job's outcome, so that a program can tell a full pass from one where a job was not run locally or `--base` narrowed the comparison ([the file](docs/check-locally.md#the-result-for-a-program)) (gcd-e266)

## [0.21.4] - 2026-12-25

### Fixed
- `check --base` with a commit that is not an ancestor of the head names the common ancestor the comparison starts from; with a base or head that cannot be compared it says why and that every job was needed. Both said that the verdict covers only the changes from that commit (gcd-892c)
- `decide` and `check` say `changed files not known: <why>` when the diff cannot be computed, where they printed `0 changed files`; the reason is said there once, and a job it forces says `cannot compute the diff`. `decide --json` gives it as `diff_error`, a field only such a decision has; the jobs' reasons there are the same (gcd-892c)

## [0.21.3] - 2026-12-25

### Fixed
- `check` with a `--base` or `--head` other than the default says in the decision, the report and the job summary that the verdict covers only the changes from that commit and is not the runner's, as it does for `--any-target` and `--force` (gcd-7943)
- Counts agree with their words: `1 changed file`, `1 changed file matches paths`, `1 of 1 job needed`, `config ok: 1 job`. A script that compares one of these lines whole at a count of one has to be adjusted (gcd-7943)

## [0.21.2] - 2026-12-25

### Changed
- Documents only: [Checking locally](docs/check-locally.md) says how `check --base` checks only what changed since a commit that passed, [What a run costs](docs/what-a-run-costs.md) what to set when a pull request is slow, and a few sentences that said "host" for the runner are corrected (gcd-9fc6)

## [0.21.1] - 2026-12-25

### Fixed
- Without a host adapter for an address, `start`, `workspace check`, `post-status`, `wait-turn` and `read-role` say that it is the host's adapter that is missing, which file it would be, and which are installed; `start` called it a runner adapter and could end in an empty list. An address that names no host is said to be that (gcd-b0a4)
- Messages that said "runner" for the host or the reverse: `start` without a link to the run, and the notes of `check --any-target` and `check --force` (gcd-b0a4)
- `--help` says when a missing or broken adapter ends a command with exit code 2. The codes are the same (gcd-b0a4)

## [0.21.0] - 2026-12-24

### Changed
- The runner and the host are files of their own beside the tool: `runners/github-actions.py`, with its workflow templates in `runners/github-actions/`, and `hosts/github.com.py`. The tool loads them by name and checks each against its interface, so another platform is another file ([how](docs/platforms.md)). Nothing changes for a repository: the commands, their exit codes and the generated workflows are the same (gcd-c12d)

## [0.20.0] - 2026-12-24

### Upgrading
- Only a repository with a `docs` section, or that takes the job `publish-docs`, has something to do, and does it **before** the update: 0.20.0 refuses the `docs` key (`config: unknown field docs`), and an update that meets it fails. In this order:
  1. Add the vendor `mangimangi/git-cicd:git-docs` (`.vendored/install mangimangi/git-cicd:git-docs`, or the job `update-vendored` with that address).
  2. Move what is under `docs` in `.vendored/configs/git-cicd.json` to the top level of `.vendored/configs/git-docs.json`, and delete the key `docs`.
  3. In the include line of `publish-docs`, change `path` to `.vendored/pkg/git-docs/jobs.json`, and in its `paths` name `.vendored/configs/git-docs.json` and `.vendored/pkg/git-docs/**`. Run `generate` and commit what it writes.
- `git-cicd docs build` and `docs publish` are `git-docs build` and `git-docs publish`. The row of the job is now `Publish Docs / git-docs:publish-docs`.

### Removed
- The documentation site: the commands `docs build` and `docs publish`, the config section `docs`, the job `publish-docs` with `setup-docs.sh`, the fonts, and the schema of `contract.json`. They are the package git-docs. git-cicd has no dependency left: Python and git are enough (gcd-54f8)

### Added
- The page "Shipping a job" (`docs/shipping-a-job.md`): the rules for a job other repositories take, each with its reason (gcd-54f8)

## [0.19.1] - 2026-12-24

### Changed
- `contract.json` defines `GITHUB_REPOSITORY`, which git-semver 0.9.0 no longer reads and so no longer defines. No behaviour changes (gcd-feb1)

## [0.19.0] - 2026-12-24

### Upgrading
- Nothing to do for a repository that installs through git-vendored. `install.sh` run by hand needs `VENDOR_CHECKOUT`, a checkout of `mangimangi/git-cicd` at the version.

### Removed
- `install.sh` downloads nothing: the fallbacks to `gh api` and `curl`, the tokens and `VENDOR_REPO` they read, and every host address are gone. Without `VENDOR_CHECKOUT` it stops in one line that says how it is run (gcd-e329)

### Changed
- `install.sh` says the version it was given, no longer the one in the checkout's `VERSION`; for an override that is the commit. A `VENDOR_PACKAGE` naming another package is refused (gcd-e329)

## [0.18.0] - 2026-12-24

### Upgrading
- Every generated workflow changes: run `git-cicd generate` and commit what it writes (an update through git-vendored does it). A runner machine no longer needs `gh` or `jq`; Python and git are enough.
- An open pull request whose branch was made before the update needs the updated branch merged into it. GitHub runs the new workflow for it with the git-cicd of its own head, which does not know the new commands: its run fails, and never passes, until then.

### Added
- The commands `post-status`, `wait-turn` and `read-role`, steps of the generated workflows: set the status `Verdict / git-cicd:verdict`, wait for earlier merge and manual runs on the branch, read the role of who started a manual run (gcd-047f)

### Changed
- The generated workflows call git-cicd for everything they ask of the host, where they ran `gh` and `jq`. The status, its states, descriptions and link, the queue and the refusal of a role are as before (gcd-047f)
- The verdict is marked pending just after the checkout, no longer before it. Merge and manual runs check out twice: the tool first, then, after the wait, the full history (gcd-047f)
- When the checkout itself fails, no failing verdict is posted: the run is red and the status stays absent or pending (gcd-047f)
- A starter's role that cannot be read shows as a failed step with the reason; the run is refused as before (gcd-047f)
- The comments of the generated workflows are short; `docs/workflows.md` holds the rest (gcd-047f)

## [0.17.2] - 2026-12-24

### Changed
- Nothing changes for a repository: every command, message, exit code and generated workflow is as before. Inside the tool, everything that assumes GitHub Actions or GitHub is in one of two marked sections, the runner adapter and the host adapter, which the rest calls through a short list of functions. The new page "Where GitHub is assumed" (`docs/platforms.md`) lists it all, and what another runner or host would provide (gcd-2bbe)

## [0.17.1] - 2026-12-24

### Changed
- The README is an introduction (install, the smallest config, the first run); its reference is one page per subject under `docs/`, published on the documentation site. No behaviour changes (gcd-0c92)

## [0.17.0] - 2026-12-24

### Upgrading
- `max_parallel` with `"runner_jobs": "per-job"` no longer bounds an `open` or `merge` run: every needed job starts on the decision. A repository that sets both runs `generate` and commits what it writes.
- A manual run is named by the job's config key: `decide --trigger manual --job` and `run-job --trigger manual` refuse the row name `<name> / <repo>:<job>` as an unknown job. The generated workflows pass the key.
- `generate` no longer removes, and `verify` no longer fails on, `.github/workflows/git-cicd.yml` (git-cicd 0.0.2 and earlier) and `.github/workflows/git-cicd-manual.yml` (0.4.2 and earlier). A repository that still has one deletes it by hand.
- `report` reads the result files of this version's `run-job` only: every step has its `file`.
- Nothing to do under git-vendored 0.4.0 or later. `install.sh` given another package's tag (`git-vendored/v0.5.0`) fails, where it installed git-cicd at that commit with a warning. Run by hand without `VENDOR_CHECKOUT`, it hands `gh` `GITHUB_TOKEN` when it is set, before `GH_TOKEN`.

### Removed
- Lanes: `max_parallel` means how many branches of one runner job of a `cron` run go at once, and nothing else. The workflows of a config that does not set it, and of every `single` config, are byte-identical to 0.16.0's (gcd-530f)
- What was read under an old name or layout: the two single workflow files, a manual job's row name, the `job` field of the old Manual form (now noted like any field the job does not declare), and a step result without `file` (gcd-530f)
- Functions and parameters that only tests used (gcd-530f)
- `install.sh`: the version form of git-vendored before 0.4.0, and the clean-up of the old `templates/workflow.yml` (gcd-a00c)

### Fixed
- `start`'s message for a repository without the job's manual workflow no longer guesses at a git-cicd of 0.4.2 or earlier (gcd-530f)
- The header of the platform adapter section says what is true of it and lists where else GitHub is assumed; the tool's docstring lists every command (gcd-530f)
- `install.sh` reads a bare version `X.Y.Z` or `vX.Y.Z` from the tag `git-cicd/vX.Y.Z`; it asked for the root tag `vX.Y.Z`, which no release has (gcd-a00c)
- `install.sh` refuses another package's tag, and takes the token for a download as git-vendored does, `GITHUB_TOKEN` then `GH_TOKEN` (gcd-a00c)

## [0.16.0] - 2026-12-24

### Upgrading
- A caller that names a job with `git-cicd check --job NAME` now gets a failing verdict (exit 1) when that job is needed and a secret it declares is not set, where 0.15.0 left the job out and said PASSED. Set the secret, or, when the job does its work locally without it, list it in the job's `secrets_optional_locally`; or do not name the job.
- A config or a shipped jobs file that uses `secrets_optional_locally` needs this release installed first: 0.15.0 refuses the field.

### Added
- The job field `secrets_optional_locally`: the names of the declared secrets a job can do without in a local check. `git-cicd check` runs a needed job whose only unset secrets are among them, without those variables, and its row and a line of the report say which secrets it ran without; another unset secret still leaves the job not run locally. It is valid in a config's own job and in an included file, comes along through an include line (whose limit still bounds the job's `secrets`), and a name the job does not declare in `secrets` is a config error. Nothing on the host reads it: the generated workflows and `run-job` are the same with and without it (gcd-711a)

### Changed
- `git-cicd check --job NAME` fails when a job named so, blocking or not, is not run because a declared secret is not set: the last line names the job and the secret. A job that was not named is reported and does not fail the verdict, as in 0.15.0 (gcd-711a)

## [0.15.0] - 2026-12-23

### Added
- `git-cicd check --any-target` does not apply the jobs' `branches` and decides everything else as the host does: the trigger, `paths`, `needs_nothing` and what forces a job. The decision and the report say on a line of their own that branches were not applied and the verdict is not the host's for this target. `check --target plan/x --any-target --setup` checks a pull request below the default branch without naming jobs. `--force` and `--job` keep their meaning; `check --help` says how the three combine (gcd-1396)

### Changed
- `git-cicd check`, with or without the switches, no longer runs a needed job that declares a secret which is unset or empty in the environment. Before, it ran the job without the secret. The job's row says `not run locally` with the names of the missing secrets, a summary line lists every such job, and the verdict does not fail for it. With its secrets set the job runs as before; `run-job` and the host's runs do not change (gcd-1396)
- When `check` runs nothing because no job is for the target, its last line names `--any-target` beside `--force` (gcd-1396)

## [0.14.0] - 2026-12-23

### Upgrading
- An install pull request no longer runs every job. A changed job script or included file makes needed only the jobs that use it; every other job is decided by `paths` and `needs_nothing`. To get that, a repository covers what an install changes with a job's `paths` (a cheap check) or with `needs_nothing`: `.vendored/**`, and the regenerated `.github/workflows/git-cicd-*.yml`. It also gives `paths` to the jobs that should not run: a job without them is needed by any change outside `needs_nothing`. An uncovered file still makes every job needed. README, "Example: installing or updating a tool".
- Without `runner_jobs` in the config the generated workflows do not change: they are byte-identical to 0.13.2's.
- A config that uses `runner_jobs`, `docs.branch` or `paths` in an include line's limit needs this release installed first: 0.13.2 refuses them.

### Added
- `git-cicd docs publish [--config PATH]` builds the documentation site as `docs build` does and pushes it to a branch of `origin` (the new optional `docs` field `branch`, default `gh-pages`): exactly the built site and a `.nojekyll`, as one commit on the branch's history, never forced; an unchanged site pushes nothing. It pushes with `CICD_WRITE_TOKEN`, through git's environment and to an `https://` URL only, leaves the checkout as it was (its refs too, on every git version: gcd-2203.15), and refuses the default branch, the branch it runs on, and an unreadable default branch. Proved against a local repository only, not against a live host (gcd-2203.2)
- An include line's limit may hold `paths`, which replaces the taken job's `paths` (gcd-2203.3)
- The shipped job `publish-docs`: on `merge` to `main` and by hand, holding `CICD_WRITE_TOKEN`, it runs `docs publish`. Its setup, `setup-docs.sh`, installs a pinned version of the Python package markdown when `python3` lacks it. The README says which `paths` to give on the include line, the host's one-time setting, and that a site published from a private repository is public on the host's free plans (gcd-2203.4)
- The setting `runner_jobs`: `single` (the default, as before) or `per-job`, where the first runner job only decides and every job has a runner job of its own (`run-<job>`, named by its row) that starts on the decision and is skipped when not needed; still one report and one `Verdict / git-cicd:verdict`. The jobs share no checkout and have no order. Proved over the generated workflows, not against a live host (gcd-2203.5)
- With `runner_jobs` `per-job`, `max_parallel`, when set, bounds how many jobs of an `open` or `merge` run go at once: the jobs are dealt into that many lanes when the workflow is generated. On `cron` it means what it did, and its default of 3 applies there only (gcd-2203.6)

### Changed
- `decide` forces per job: a changed setup or step file forces only the jobs that name it, a changed included file only the jobs taken from it, a change to the config every job; the trigger and `branches` bind as before. The reasons read `the config changed`, `its script changed: <file>` and `taken from <included file>, which changed` in place of `config or job script changed: <file>`; the keys of `decide --json` are unchanged (gcd-2203.1)

## [0.13.2] - 2026-12-23

### Fixed
- `workspace check` reads `merge.methods`, `merge.delete_source_branch` and `merge.auto_merge_allowed` with a read-only token: GitHub leaves these settings out of its REST answer unless the token may push to or administer the repository, so what the REST answer lacks is asked of GraphQL, in one query per repository. It replaces the second read without the token, which did not show them either. Before, the facts stayed unknown. Proved by tests with recorded answers only: the live host was not reached, and the first `check-host` run after the release is the proof (gcd-a16e)
- When neither answer carries a merge setting, the line says what was tried and what the host answered, no longer "it needs Administration: read", which the token may have. The three facts need Metadata: read, and the README's table says so (gcd-a16e)

## [0.13.1] - 2026-12-23

### Fixed
- `git-cicd start <job> --repo <url>` without `--branch` finds the default branch of another private repository `CICD_WRITE_TOKEN` can read: the token is offered to `git ls-remote` for that one read, to an `https://` URL only, as an `http.<url>.extraHeader` in git's environment (never argv, a URL, a config file or the output) that replaces the header a CI checkout leaves for its own repository. Before, git used the checkout's credential and the repository read as "not found", so `update-vendored-workspace` could not start the update there. If the host refuses the token, the read is tried once more with git's own credentials (gcd-7573)
- A repository neither can read fails with one line naming it (without credentials), saying the token in `CICD_WRITE_TOKEN` cannot read it or it does not exist, and to pass `--branch`; when `CICD_READ_TOKEN` is set the line says start does not use it (gcd-7573)
- Checked for the same fault and free of it: git-vendored's `update-vendored-workspace` script's own reads (each repository's default branch, each vendor source's tags and labels). They go through the installer's `_hv_read_git`, which already drops the checkout's header and offers `CICD_READ_TOKEN` to the URL read, so git-vendored is unchanged; only the `git-cicd start` it calls had the fault (gcd-7573)

### Changed
- README, "Starting a job from a script or another repository": what the token reads and needs without `--branch` ("Contents: Read" on a private repository); `start --help` says so in short (gcd-7573)

## [0.13.0] - 2026-12-22

### Upgrading
- Nothing to do: existing configs need no change, an existing `docs` section builds as it is and its pages keep their paths. A config that adds `docs.intro` or `docs.flow` needs this release installed first: 0.12.1 refuses the fields (`config: docs: unknown field intro`).

### Added
- The fonts of the documentation site ship with git-cicd: Bricolage Grotesque, IBM Plex Sans and IBM Plex Mono (Latin subset, six woff2 files, about 170 KB), with their licenses (SIL OFL 1.1) and `SOURCES.md` (npm package, version and sha256 of each) in `templates/fonts/`, installed under `.vendored/pkg/git-cicd/templates/fonts/`. `docs build` writes them and the licenses to `fonts/` of the site and refers to them by relative path; one missing beside the tool ends the build with one line and exit 2, before the output is emptied (gcd-8199.1)
- `docs.intro` (one line of Markdown) and `docs.flow` (a strip of steps, each a `label` and a `text`, the last drawn inverted), both optional: the front page's own text (gcd-8199.4)
- The front page shows each package as a large row with its version, read from the `VERSION` file beside its `contract.json` (none is shown without the file), and its numbers of config files, jobs and commands, counted from its contract; the package's page shows the same (gcd-8199.4)
- A package's commands are a table: each subcommand with its description, taken from the program's own `--help` in `docs/cli.md`; a test compares the rows of the three packages with what the programs print (gcd-8199.3)

### Changed
- The look of every page: ink on paper, light and dark, one heavy rule over hairlines, mono labels; a top bar with a link to each package; a package's page with its facts and a column *on this page* with counts; config keys as two-column rows, with a `default X` pill where the schema has a `default`; jobs as cards; a footer. Rows and columns stack at phone width (gcd-8199.2)
- The full `--help` of a command with subcommands, and of each subcommand, is closed by default under the table (gcd-8199.3)
- Sections are titled Jobs, Commands, Files, Environment, Host requirements and Documents, with the path they come from at the right; a config section stays headed by its file (gcd-8199.2)

## [0.12.1] - 2026-12-22

### Changed
- `git-cicd.workspace.json`: `requirements` and `policy` are optional, absent meaning an empty list, so `{"format": 1, "repositories": {...}}` is a valid file for `workspace list` and `workspace check`; a present value is validated as before (gcd-4898)
- `workspace check` with no requirement globs and no policy statements (absent or `[]`) prints one line, `nothing to check: no requirement files named, no policy`, fetches nothing and exits 0; with only one of them it first says which is absent and checks the other. `--json` carries the line in a top-level `notes`, there only in these cases (gcd-4898)
- `templates/workspace.schema`, the README ("A workspace", with the smallest file) and the `workspace` commands' `--help` say so (gcd-4898)

## [0.12.0] - 2026-12-22

### Upgrading
- Nothing to do: a config without `docs` means what it meant, and no command but the new `docs build` needs anything beyond the standard library and git. A config that adds a `docs` section needs this release installed first: 0.11.0 refuses it (`config: unknown field docs`).

### Added
- `git-cicd docs build [--out DIR] [--config PATH]` writes a static documentation site from the config's new `docs` section (`title`, `contracts`, `out`, default `_site`, and `steps`, in `templates/config.schema` and checked by `validate`): a front page, a page per package contract, a page of the files and variables several packages share, a page per document a contract names and a page per Markdown file a build step writes (`<slug>.md` with `name`/`description` front matter; a step runs like a job's, with the build directory appended). Static HTML and one CSS file, relative links only, nothing fetched from another host; the same inputs give byte-identical output. A broken contract fails with one line per problem (exit 2), a failing step exits 1. Markdown is rendered with the Python package markdown, imported by `docs build` only; without it, one line and exit 2 (gcd-03f3.3)
- The page form: black, white and greys, light and dark (`prefers-color-scheme`), readable at phone width; each section headed by the file it comes from; a config key or a job is its name with pills (type; trigger, branch, secret; each with an inline icon) and one short line, a job's steps a numbered list, no column labels; commands are their `--help` verbatim; files are a directory tree with access and `optional` at the right and the format as a comment (gcd-03f3.4)
- `templates/contract.schema` (JSON Schema 2020-12): what a package reads, writes and offers, in a `contract.json` at its root; a shared file or variable is defined by the package that owns it and referenced with `owner`. `contract.json` for git-cicd (gcd-03f3.1)
- Every command's `--help` (the top level, each subcommand, `workspace` and `docs`) ends in `FILES` and `EXIT STATUS`; `docs/cli.md` holds each `--help`, generated and kept current by `tests/test_cli_md.py` (gcd-03f3.2)

### Changed
- `workspace check --help` and `workspace list --help` wrap their description to the terminal instead of printing it on one line (gcd-03f3.2)
- README: "A documentation site" (the `docs` section, steps, output, markdown; "The pages"; "Looking at it locally"), the `docs` row of the config's fields and the `docs build` row of "Commands" (gcd-03f3.3, gcd-03f3.4)

## [0.11.0] - 2026-12-22

### Upgrading
- The workflows regenerate on update: run `git-cicd generate` and commit what it writes, the Open workflow (and its removal when no job has `open` in `on`). A config whose open jobs name `**` (or a pattern a GitHub branch filter reads differently) gets the Open workflow it had, byte for byte.
- What a consumer sees: a pull request into a branch no `open` job names starts no workflow: no `Checks / git-cicd:run` check and no `Verdict / git-cicd:verdict` status. Branch protection that requires the verdict on such a branch must be changed, or a job must name the branch; a tool waiting on the verdict (medici's `.medici/local-check.yaml` `host_checks`) must first know whether the target is one a job names. `git-cicd decide` and a local `git-cicd check --target <branch>` are unchanged and answer that offline.

### Changed
- The Open workflow starts only on a pull request into a branch an open job names (gcd-4f9f): its pull_request branches are the union, in config order without duplicates, of the branches of every job with open in on, after the include lines are applied (['main'] when every open job is on main), so a pull request into another branch (a plan or integration branch) starts no runner job. The union holding `**`, or a pattern a GitHub branch filter reads differently (?, +, [, ], !, \, a **/ segment, ***), writes no branches filter at all and generate says so for such a pattern; without an open job the Open workflow is not generated (generate removes it, verify fails while it is there). validate refuses `${{` or a control character in an open job's branches, as for a merge job's. No paths filter: a pull request into a branch a job names always gets a verdict. The Merge workflow already started only for its jobs' branches (gcd-13c9, 0.3.0) and is unchanged; one function now computes both filters (gcd-4f9f.1)
- The documents state which of git-cicd's branch patterns GitHub reads the same, once, for Open and Merge ([Branch filters](docs/workflows.md#branch-filters)) (gcd-4f9f.2)

## [0.10.0] - 2026-12-22

### Upgrading
- Nothing to do: existing include lines mean what they meant (a limit's `on` of `[]` or a subset of the job's triggers runs the job on exactly those, as before; absent, the job keeps the file's triggers). Update git-cicd, git-vendored and git-semver together as before (one `.vendored/install all`).
- Newly possible: an include line's limit may state a taken job's triggers, schedule and branches. Its `on` may add a trigger the file's job does not declare, `cron` sets the schedule and `branches` the branches, so a repository can run git-vendored's `update-vendored` weekly (and still by hand) without declaring a job of its own: `"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"], "on": ["cron"], "cron": "17 6 * * 1"}`, then `generate` and commit the cron workflow.

### Changed
- changed: an include line's limit states when a taken job runs: its `on` replaces the job's triggers (any distinct ones of `open`, `merge`, `cron`, or none) instead of narrowing them, a new `cron` (five fields) replaces the schedule (allowed only when the resulting `on` has `cron`; required then when the file's job has none; absent, the file's stays) and a new `branches` (non-empty array of patterns) replaces the branches. The limit is laid over the file's job before it is validated, so every check of a repository's own job (no `write` on `open`, literal branch names for `cron`, no `${{` in `merge` branches, no empty pattern) applies to the resulting job, each error naming the config, the include line and the job; a resulting `cron` with no schedule says to give `cron` in the include line's limit. `"on": []` on a job with `"manual": false` is still refused; secrets, permissions, steps, setup, inputs, paths and name are as before. The refusal `trigger X is not in the job's on (...); an include line can only narrow a job's triggers` is gone (gcd-42c1.1)
- README ("Inheriting a job from a file": "A limit states when the job runs", the failures; "The jobs git-cicd ships"; "A workspace") and `templates/config.schema`'s `include` describe what a limit can state, with the weekly `update-vendored` line (gcd-42c1.2)

## [0.9.0] - 2026-12-13

### Upgrading
- Update git-cicd, git-vendored and git-semver together: one `.vendored/install all` (as `update-vendored` with vendor `all` runs it) takes git-cicd 0.9.0, git-vendored 0.7.3 and git-semver 0.7.3. A new job file (with `source`) beside an older git-cicd is not supported: git-cicd 0.8.2 refuses `source` as an unknown field of an included file. Whatever order the installer takes the three in, the config ends valid and `verify` passes (proved by `ci/check-upgrade`, whose scratch config takes jobs from all three job files, and `ci/tests/test_install_together.py`, which installs them in every order).
- What a consumer sees: the check runs and manual workflows of taken jobs are renamed to name the package they come from: `Check Version / medici:check-version` becomes `Check Version / git-semver:check-version`, `Update Vendored / <repo>:update-vendored` becomes `Update Vendored / git-vendored:update-vendored` (and `Remove Vendored / git-vendored:remove-vendored`, `Update Vendored Workspace / git-vendored:update-vendored-workspace`, `Release / git-semver:release`), `Check Host / <repo>:check-host` becomes `Check Host / git-cicd:check-host`. The manual workflow files' `name:` lines change with them, so `update-vendored`'s `generate` rewrites `.github/workflows/` in the install pull request. `Verdict / git-cicd:verdict` and `Report / git-cicd:report` do not change.
- What to look at: anything that matches a check run by name, such as a required check on the host (branch protection) or madreperla's `pr.required_checks`, naming a taken job's old row. Requiring `Verdict / git-cicd:verdict` needs no change.

### Added
- added: an include line's limit may carry `on`, the taken job's triggers it keeps: an array of distinct triggers, a subset of the job's own `on`, possibly empty. Absent, the job keeps its triggers as now. Present, the job runs only on those (in its own order) and its cron schedule goes with `cron`, so `decide`, `generate`, `verify`, `check` and the report all see the narrowed job and `generate` writes no cron workflow when no job is left with `cron` (removing one it wrote before). `"on": []` keeps the job as a manual job only, e.g. medici-dev's `"update-vendored-workspace": {"secrets": ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"], "on": []}`. A trigger the job does not declare is refused (exit 2) in one line naming the job, the trigger and the include line (`... include <path>: job <job>: trigger cron is not in the job's on (it declares: open); an include line can only narrow a job's triggers`), so neither an update to the file nor the limit can add a trigger; `"on": []` on a job with `"manual": false` is refused too (a job that could never run). Schema and README ("Inheriting a job from a file", "The jobs git-cicd ships", "A workspace") (gcd-e73d.1)
- added: an included file may name its `source` at its top level, `{"source": "<name>", "jobs": {...}}` (the characters of `repository`; anything else is refused naming the include line). The rows of the jobs taken from it are `<name> / <source>:<job>` everywhere a row is written: the runner job names in the open, merge and cron workflows, the manual workflow's `name:`, the report, the job summary, the cron report, `check`'s output and the log groups; `manual_job_key` takes the new row. A file without `source`, and the repository's own jobs, keep `<repo>`. Job keys, `--job`, runner job ids, artifact names, result paths and step lines (`<name> / <owner>@<version>:<job>:<step>`) do not change. A group of jobs sharing a runner job shows the members' common source when they all have the same one (a job without a source counts as `<repo>`), else `<repo>`, where the mixed group runs: a row never claims a job comes from a package it does not (README, "One runner job where it can be"). The only status, `Verdict / git-cicd:verdict`, is unchanged (gcd-e73d.2)
- added: git-cicd's job file (`templates/jobs.json`, installed as `.vendored/pkg/git-cicd/jobs.json`) names its source, `"source": "git-cicd"`: the row of `check-host` is `Check Host / git-cicd:check-host` in every repository that takes it (gcd-e73d.3)
- `ci/check-upgrade`'s scratch config also takes git-cicd's `check-host` and git-vendored's `update-vendored-workspace`, so every upgrade takes jobs from all three packages' job files; `ci/tests/test_install_together.py` installs git-cicd 0.8.2, git-vendored 0.7.2 and git-semver 0.7.2 (as tagged) then this commit, in every order, and proves `validate` and `verify` (gcd-e73d.4)

## [0.8.2] - 2026-12-13

### Fixed
- fixed: a failed non-blocking job (`"blocking": false`) no longer turns its runner job (`run-<job>`, or its group's `run-<job>-<job>`, and that check run) red while `Verdict / git-cicd:verdict` is PASSED: `git-cicd run-job` now exits 0 when the job is non-blocking and failed or could not run, 1 only for a blocking job that failed or could not run, 0 for a passed one. The result file, the result line (`==> git-cicd: job <job>: failed (step ..., exit n)`), the log groups and the report are unchanged: the report still lists the job as `failed (non-blocking)` and the verdict still does not count it. Seen in medici-dev, where the non-blocking `test-latest` shares a group with `test` and a pull request with a green verdict showed a red check run. A manually started non-blocking job exits 0 too: its failure still shows in the `Report / git-cicd:report` job summary (`failed (non-blocking)`) and in the log's result line. The generated workflows do not change (the fix is in the tool); a local `git-cicd check` is unaffected (it exits by the verdict) (gcd-f2f6.1)

## [0.8.1] - 2026-12-12

### Fixed
- fixed: a job that fails while a secret it declares is not set says so at the failure: `run-job` prints `job <job>: step <i>/<n> <step> failed; declared secret <NAME> is not set (not set in the repository, or not passed to this run)` (or `setup <script> failed; ...`), and the report's row for the job ends its failure with `; declared secret <NAME> is not set` (in the log and in the summary). Before, the only mention was the note before the steps, and medici-dev's `test` job, without `CICD_READ_TOKEN`, failed seconds later at a clone with only "could not read Username". Decision (gcd-2354.3's rule): the job still goes on rather than stopping before its step, because going on is documented (README: a declared secret that is not set reaches the script unset) and tested (`test_declared_secret_empty_or_unset_reaches_the_script_unset` runs the step and passes), and jobs rely on it: a fork's pull request is given no secret, `check-install` runs anonymously without `CICD_WRITE_TOKEN`, and `check-version`'s `CICD_WRITE_TOKEN` is optional. A local `git-cicd check` keeps the same behaviour. git-cicd's own run logic; the secret is still read only from the environment (gcd-2354.3)

### Changed
- git-cicd's README uses `pearls`, not a removed tool, as the example vendor of `remove-vendored` (gcd-2354.4)

## [0.8.0] - 2026-12-11

### Changed
- renamed: this repository's jobs, as the README's jobs table lists them (rule 12, verb first): `vendor-check` -> `check-vendored` (script `ci/vendor-check.sh` -> `ci/check-vendored.sh`, row Check Vendored), `version-check` -> `check-version` (Check Version), git-vendored's `real-install` -> `check-install` (Check Install) and `validate` -> `check-vendor-contract` (Check Vendor Contract, manual workflow `git-cicd-manual-check-vendor-contract.yml`); no alias for an old name (gcd-56ee.1, gcd-56ee.2)

### Removed
- removed: `VENDOR_PAT` as a declarable secret: a job or an include line's limit that declares it is refused as an unknown secret (exit 2), naming the allowed `CICD_WRITE_TOKEN` and `CICD_READ_TOKEN`; the workflow templates, the config schema and the README name only those two, and a documented-secret guard no longer covers it. `GIT_HOST_TOKEN` is not read (since 0.7.0). This repository's tests that compare its committed workflows render them with the installed git-cicd, as `verify` does (rule 7), so a template change reaches `.github/workflows/` with the release's `update-vendored` (gcd-56ee.4)

### Old names still read
- None: `VENDOR_PAT` is no longer declarable, and `GIT_HOST_TOKEN` was never read by git-cicd.

## [0.7.0] - 2026-12-11

### Added
- `git-cicd workspace check [--file PATH] [--json]` and `git-cicd workspace list [--file PATH] [--json]` (gcd-36c3.1): git-host 0.1.2's `git-host check`, moved into git-cicd with its tests. The workspace file is `git-cicd.workspace.json` at the root of the workspace's checkout (format 1 of `git-host.json`, unchanged in meaning); the requirement files keep their name `git-host.requires.json`; the host and private repositories are read with `CICD_READ_TOKEN` (`GIT_HOST_TOKEN` is not read). Same report, exit codes (0, 1, 2, 3) and `--json` object as git-host 0.1.2, with its 0.1.1 fix (a public repository's merge settings are read without the token when the token's answer lacks them). git-host's `--repository` and `--version` are not carried. The formats' JSON Schemas are `templates/requires.schema` and `templates/workspace.schema`; the README's new section "A workspace" documents both commands.
- A shipped job, `check-host` (gcd-36c3.3): `templates/jobs.json`, installed as `.vendored/pkg/git-cicd/jobs.json` and listed in the manifest, runs `.vendored/pkg/git-cicd/git-cicd workspace check` weekly (`0 6 * * 1`) on `main` and by hand, with `CICD_READ_TOKEN`. A workspace takes it with the include line `{"path": ".vendored/pkg/git-cicd/jobs.json", "jobs": {"check-host": {"secrets": ["CICD_READ_TOKEN"]}}}`; a repository that includes nothing never sees it.
- The README's section "A workspace" (gcd-36c3.4) holds the file, both commands, the `check-host` job and its include line, and what `CICD_READ_TOKEN` must be allowed to read (its "Token permissions" table); the `CICD_READ_TOKEN` row of the secrets table says it reads the host for `workspace check`. The requirement files are read by `git-cicd workspace check`; every mention of git-host as the checking tool in the three packages' documents now names it.

### For a git-host user
git-host is retired; `git-cicd workspace check` does what `git-host check` did. In the workspace that ran git-host:
1. Rename `git-host.json` to `git-cicd.workspace.json` (same content, format 1; it is read at the root of the workspace's checkout).
2. Include `check-host` in `.vendored/configs/git-cicd.json`: `"include": [{"path": ".vendored/pkg/git-cicd/jobs.json", "jobs": {"check-host": {"secrets": ["CICD_READ_TOKEN"]}}}]`, then run `git-cicd generate` and commit the workflows.
3. Give the job `CICD_READ_TOKEN`: a secret holding a token with the permissions of the README's "Token permissions" table (what `GIT_HOST_TOKEN` held; `GIT_HOST_TOKEN` is no longer read).
4. Remove git-host (the `remove-vendored` job with the vendor `git-host`), and any job that ran `git-host check`.

### Changed
- One platform section in `git-cicd` (gcd-36c3.2): starting a manual run and reading host facts sit in one delimited section, `platform adapter: GitHub`, with one client (`http_send`, the only request; the reader's `github_transport` is a GET through it), one token reader (`platform_token`) and one failure type (`PlatformError`, carrying the HTTP status and the host's message, from which `start` makes its messages and `workspace check` its unknown reasons). Messages of `start` and of `workspace check` are unchanged.

## [0.6.1] - 2026-12-10

### Changed
- Both installers take whatever tag of the repository an installer hands them (gcd-23dd): 0.6.0 failed every update by a git-vendored older than 0.4.0 (0.0.31 asked for the ref vgit-cicd/v0.6.0), so such repositories installed nothing.
- A version, the package's tag or a commit id installs that commit, another package's tag installs git-cicd at that commit with a warning, anything else fails naming it; the version reported is git-cicd/VERSION at the commit.

## [0.6.0] - 2026-12-10

### Changed
- git-cicd is the package `git-cicd/` of mangimangi/git-cicd, with its own tags `git-cicd/vX.Y.Z` (gcd-3617). For an adopter there is nothing to do: the next update of an install of mangimangi/git-cicd installs 0.6.0, the files installed are the same (`.vendored/pkg/git-cicd/`, the schema, the generated workflows), and from then on the vendor follows the package's tags `git-cicd/vX.Y.Z` (its registry names `"package": "git-cicd"`; a new install is `mangimangi/git-cicd:git-cicd`). A repository whose git-vendored is older than 0.4.0 (which cannot install a package) stays on 0.6.0 until it updates git-vendored.

## [0.5.2] - 2026-11-30

### Upgrading
- The first runner job of every workflow, `Decide / git-cicd:decide` until now, is `Checks / git-cicd:run`. Run `generate` and commit what it writes. A branch rule or a script that required the old check requires the status `Verdict / git-cicd:verdict` instead.

### Changed
- Runner jobs named for what they do; the repository takes git-vendored's jobs; its tests survive a vendor's removal (gcd-0297) (#63)
- chore: install git-vendored v0.3.2 (#62)

## [0.5.1] - 2026-11-29

### Changed
- gcd-1f7f: git-cicd check --force runs the jobs locally whatever their branches and paths say (#60)
- gcd-c52e: owner's tools merge on green; manual remove-vendored job; update-vendored started, not scheduled (#58)
- chore: install git-dev v0.2.0, git-vendored v0.3.1 (#57)
- chore: install git-semver v0.5.1, git-vendored v0.3.0 (#56)

## [0.5.0] - 2026-11-29

### Upgrading
- The one workflow `git-cicd-manual.yml` with its `job` dropdown is replaced by one per job that allows manual runs, `git-cicd-manual-<job>.yml`, named by the job's row, whose form has that job's inputs only. Run `generate`, commit what it writes, and delete `git-cicd-manual.yml`.
- A script that starts a manual run names the job's own file and drops the `job` field: `gh workflow run git-cicd-manual-release.yml --ref main -f bump_type=minor`.
- Two jobs may declare an input of one name differently, `job` is an ordinary input name, and the limit of 25 inputs is per job.
- A job that holds nothing has no check run of its own: its row is in the report. Branch protection that required one requires `Verdict / git-cicd:verdict` instead.

### Changed
- gcd-e135: git-cicd start — start a job's manual run in this repository or another (#54)
- One generated workflow per manual job (gcd-d30f) (#53)
- gcd-2a70: jobs that declare the same secrets and permissions share one runner job; check reads the target it is given (#52)
- A run is one runner job where it can be (gcd-c316, plan git-dev-4ed0) (#51)
- chore: install git-dev v0.1.1 (#50)
- chore: install git-vendored v0.2.3 (#49)
- Revert "git-dev is a private vendor: say so in its config" (#48)
- git-dev is a private vendor: say so in its config (#47)
- gcd-8925: every pull request runs the upgrade check (#45) (#46)
- chore: install git-dev v0.1.0 (#44)
- chore: install git-vendored v0.2.1 (#43)
- chore: install git-semver v0.5.0, git-vendored v0.1.0 (#41)
- chore: install git-deps v0.2.0 (#42)

## [Unreleased]

### Changed
- `git-cicd check --force` runs the jobs of the local check whatever their `branches` and `paths` say (gcd-1f7f); it no longer needs `--job`. With `--job NAME --force` the job now runs even when its `branches` do not match the target, where before it lifted only `paths` and ran nothing for such a target. The report says on a line of its own that `branches` and `paths` were not applied. `--job` may be given more than once, and then exactly those jobs are considered (`--force --job test --job vendor-check` leaves out a `main`-only version check). A local check that runs no job says so on its last line, naming `--force` when the jobs were left out by their `branches` or `paths` (`PASSED - nothing was run: no job is for target plan/x (run with --force to run them anyway)`). `branches` keeps its one meaning; the config, the workflows and the host's verdict do not change.
- A run is one runner job where it can be (GitHub bills every runner job rounded up to a whole minute; docs/what-a-run-costs.md measures it). The first job, `Decide / git-cicd:decide`, posts the pending verdict, decides, runs every needed job that declares no secret and no permission beyond its trigger's default one after another (new command `git-cicd run-jobs`, each job with its own setup and result; a failing job does not stop the next), and reports and posts the final verdict itself. A run whose jobs all hold nothing, and a run that needs nothing, is that one runner job; the `Nothing needed / <repo>:(nothing)` placeholder is gone. A job that declares a secret or a permission runs alone in a runner job of its own, `run-<job>` (no longer one per permission set, `run-<scope>-<level>`), with only its own secrets, and a last `Report / git-cicd:report` job reports over every result; it exists only in runs that have such a job. decide's outputs are now `own` and `own_any` (on cron also `own_branches`, `heads`, `max_parallel`); `max_parallel` now limits only the branches of one such cron job. Merge and manual runs keep their one-at-a-time queue.
- The report carries the rows of the jobs that share the runner job: the job summary lists every job with its result, time and the runner job it ran in, and for a failed job the last lines of its output (secrets redacted); the `Verdict / git-cicd:verdict` description names the failed jobs first, within 140 characters; each job's log output is a collapsible group named by its row (`--log-groups`, passed by the workflows); `git-cicd check` prints the same lines. The verdict is still the commit status `Verdict / git-cicd:verdict`; branch protection that required a job's own check run requires the verdict instead.

### Added
- `git-cicd start <job> [--repo <url>] [--branch <name>] [--input <name>=<value> ...]` starts one manual run of a job, in this repository (its `origin`) or another, with the token in `CICD_WRITE_TOKEN` (no other secret is read), and prints one line naming the repository, the job, the branch and the run's link; it exits non-zero with the reason in plain words when the run could not be started (no token, the token may not start runs there, no manual workflow for the job, an input or branch the runner refused, a host without a runner adapter), and never prints the token. It decides nothing about the target: the target's own run checks `manual_role` (for the token's owner) and the inputs. Starting a run is a new act of the runner adapter, kept in one delimited section of `git-cicd` (GitHub: the job's `git-cicd-manual-<job>.yml` is dispatched; the token needs "Actions: Read and write" on the target). README: "Starting a job from a script or another repository", with a workspace roll-out example. A repository that only receives such runs needs nothing new.
- `runner` (top level of the config): the label, or an array of labels, written as `runs-on` of every generated runner job (default `ubuntu-latest`), so a self-hosted or smaller runner is a config change. A setting of the runner adapter; validated as plain labels.

### Upgrading
- **A script that starts manual runs must change.** The single `Manual` workflow, `.github/workflows/git-cicd-manual.yml`, and its `job` dropdown are gone: each job that allows manual runs has a generated workflow of its own, `.github/workflows/git-cicd-manual-<job>.yml`, named by the job's row (`<name> / <repo>:<job>`), whose form is only that job's inputs; a job with `"manual": false` has none. Replace `gh workflow run git-cicd-manual.yml` with a `job` value by the job's own file without one (`gh workflow run git-cicd-manual-release.yml --ref main -f bump_type=minor`); a person picks the workflow named for the job in the Actions tab. `generate` writes the per-job files and removes the old one (the install pull request carries both), `verify` names every manual workflow that is missing, stale or left over, and the one-at-a-time queue of Merge and manual runs covers every `git-cicd-manual-*.yml` (and the old file, for a run queued across the upgrade). The config does not change; two jobs may now declare an input of one name differently, `job` is no longer a reserved input name, and the 25-input limit applies per job.
- The install pull request regenerates the workflows (`generate`): a repository whose jobs hold nothing sees one runner job per run instead of 2 + one per job; a job with a secret or a permission keeps its own check run. Nothing else is to be done unless branch protection named a job's check run.

## [0.4.2] - 2026-11-28

### Added
- git-host.requires.json (format 1 of mangimangi/git-host) states what git-cicd requires of its host: main requires the Verdict / git-cicd:verdict status, and scheduled CI runs are enabled. install.sh installs it next to the tool (.vendored/pkg/git-cicd/git-host.requires.json) and lists it in the manifest; install.sh now copies every file from VENDOR_CHECKOUT when git-vendored gives one. No behaviour of git-cicd changes.

## [0.4.1] - 2026-11-28

### Changed
- A config can take named jobs from a file in the repository with include, each with the most secrets and permissions it may ask for; a config without include is unchanged.

## [0.4.0] - 2026-11-28

### Changed
- Only an admin starts a manual run by default: the new top-level config key manual_role (admin, the default, or write) is the lowest role of whoever starts one, and the Manual workflow reads the role of the person who started the run and passes it to decide (CICD_ACTOR_ROLE), which refuses anyone below it and an unreadable role. Breaking default: adopters whose non-admin writers start manual runs set "manual_role": "write"; run generate and commit git-cicd-manual.yml.

## [0.3.0] - 2026-11-28

### Changed
- The Manual workflow's job dropdown lists each job by its row name, <name> / <repo>:<job>, as a pull request's checks show it, and input descriptions name their jobs the same way (gcd-cffa). Adopters run generate after upgrading and commit the Manual workflow: the form's job values changed (the bare config key is still accepted from the command line). <repo> no longer comes from GITHUB_REPOSITORY: it is the new config key repository, else the origin remote's last path segment, else the directory name.
- The Merge workflow starts only on a push to a branch a merge job names (gcd-13c9): its push branches are the union of the merge jobs' branches (['main'] for a release on main), so pushes to other branches, unit and integration branches included, no longer start a Merge run. A pattern a GitHub branch filter reads differently (?, +, [, ], !, \, a **/ segment, ***) falls back to ['**'] and generate says so; without a merge job the Merge workflow is not generated. Adopters run generate after upgrading and commit the Merge workflow (and the removal of it when no job is on merge).

## [0.2.0] - 2026-11-28

### Changed
- Breaking: a job gets only the secrets and permissions it declares (gcd-cf98.1, gcd-cf98.2, gcd-cf98.3). A job on merge, cron or a manual run that used VENDOR_PAT without declaring it no longer receives it: declare "secrets": ["VENDOR_PAT"], or rename the secret to CICD_WRITE_TOKEN and declare that, then run generate and commit the config and the workflows. Every documented secret (CICD_WRITE_TOKEN, CICD_READ_TOKEN, VENDOR_PAT) is removed from the environment of a job that does not declare it, on every trigger and in a local check. New: declared secrets CICD_READ_TOKEN (reads private repositories) and CICD_WRITE_TOKEN (proposes changes), VENDOR_PAT deprecated; declared permissions of the workflow token (contents, pull-requests, issues, packages; read or write; no write on open), each distinct set in a generated run job of its own; absent declared secrets named in the report.

## [0.1.0] - 2026-11-28

### Changed
- A manual run is started from a form that lists the manual jobs (a `job` dropdown) and their declared inputs; the free-text `inputs` field and `CICD_MANUAL_INPUTS` are removed (breaking: run `generate` and commit the Manual workflow, start runs with one `-f <name>=<value>` per input, and read `CICD_INPUT_<NAME>` in scripts) (gcd-8f83)
- The `Open` workflow no longer passes `VENDOR_PAT` to the job that runs a pull request's scripts, and `run-job --trigger open` (so `check`) removes an inherited one; `Merge`, `Cron` and `Manual` still pass it (breaking for an `open` job that read a private vendor with `VENDOR_PAT`: run `generate`, and move that step to a job on `merge`, `cron` or a manual run) (gcd-9e80)
- `install.sh` no longer lists the generated workflows in the install manifest: they are the repository's to commit and are never protected (every install still regenerates them on disk; commit them yourself) (gcd-364e)
- A run that needs no job shows a `Nothing needed / <repo>:(nothing)` placeholder row instead of a skipped row named with raw `${{ }}` text (run `generate` and commit the workflows) (gcd-69df)
- Line coverage of `git-cicd`, including the runs tests start as subprocesses, is measured and enforced at 99%, and `install.sh` and the `ci/` scripts have bats tests (no change for adopters) (gcd-1ee1)
- This repository raises its version in the pull request and tags the merged commit on `main` (its own release; no change for adopters) (gcd-c8e1)

## [0.0.4] - 2026-11-28

### Changed
- Every trigger executes; git-cicd runs its own release, vendor check and update (plan git-dev-883c) (#14)
- chore: ignore medici-written modes/ and .medici/ (#11)

## [0.0.3] - 2026-11-27

### Changed
- gcd-2809: moments are called triggers (CICD_TRIGGER, --trigger, docs) (#10)

## [0.0.2] - 2026-11-27

### Changed
- gcd-d9eb: pending git-cicd verdict no longer waits for a superseded run (#6) (#7)

## [0.0.1] - 2026-11-27

### Changed
- gcd-e74c: git-cicd reads a config, decides, runs and reports on open (#2)
- Bootstrap git-vendored 0.0.28 and install git-semver 0.0.15
- Scaffold the medici project files with medici init
- Initial commit

