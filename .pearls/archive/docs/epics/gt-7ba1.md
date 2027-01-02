# Each package says its state; this repository publishes its own

## Problem

`git-docs build-state` (0.16.0) builds the "Repository state" site from what each listed tool's command puts into a directory: Markdown pages, `config.json` with `config.schema` (a settings page), and records with a schema and a view (`<kind>.records/`, `<kind>.schema`, `<kind>.view.json`). `git-docs/docs/state.md` is the contract. Today only a script of this repository hands anything over (`ci/state.sh`: its issues and sessions). The four packages know more about a repository than anyone (its settings, the jobs it runs, what is installed, its versions) and none has a state command. And this repository does not publish its state: an attempt at the config alone (pull request #314, closed) failed three checks, one brittle and two valid.

For the owner and for every consumer of the packages. Decided with the owner on 2027-01-02. **Every public name below is decided; no entry adds another.** Where an entry leaves a choice it says so, and the choice is written in that issue's record.

Common to every entry:

- The command is `<tool> state <directory>`, beside `<tool> docs <directory>`, whose manners it follows (help, exit codes, what it says). It reads files of the repository only: no network, no token, no call to the host. It writes nothing outside the directory.
- A kind's schema and view are files of the package, installed with it (its `install.json`), and described like every other schema. Each kind needs an `id` of fields that exist; where one had to be made, the record says how.
- A view's `links` are used where the data holds another record's id, and not built toward where it does not.
- The bar in `AGENTS.md` applies: what the four commands do the same way is in `shared/common.py` once, and no more than that. Run the tests of what is changed; the full `ci/test.sh` once before pushing, and again after any fix that follows a judgement. Installed copies under `.vendored/pkg/` are not edited by hand and `.vendored/install` is not run in this repository. Nothing under `.claude/` is committed. No background agents and no worktrees.
- Each changed package gets a version and a changelog entry by its rules.
- Each issue writes `.pearls/docs/<its id>-record.md` (the judge reads git, not the pull request): the choices it made, and what a real run in a scratch repository handed over.

## What ships

### 1. git-docs state, and what the four commands share

- **Issue:** gt-7ba1.1
- **Title:** git-docs has the command state; what every package's state command shares is in one place
- **Affected surface:** `git-docs/git-docs` (a new command `state`), `shared/common.py`, git-docs's documents, tests, version and changelog.
- **Shape:** `git-docs state <directory>` hands over git-docs's config as `config.json` and its schema as `config.schema`, and nothing else. What every package's command needs in the same way (checking the directory, writing the config pair, writing a kind's three files from a list of records) is written once in `shared/common.py`, with tests, so that entries 2 to 4 use it and do not write their own. `state.md` says how a package's command is written with it.
- **Acceptance criteria:**
  - `git-docs state <directory>` writes `config.json` and `config.schema` and nothing else, reads files of the repository only, and a test builds the result through `build-state`.
  - The shared part is in `shared/common.py` once, tested there, and writes a kind's three files so that `build-state` accepts them.
  - git-docs has a version and a changelog entry, and the record shows what a real run handed over.
- **Judgment:** The shared part is small enough to read in one sitting and has no option nobody uses; git-docs's command is a few lines on top of it.
- **Order:** first.

### 2. git-cicd state

- **Issue:** gt-7ba1.2
- **Title:** git-cicd says its state: its settings, the jobs the repository runs, and the workspace's policy
- **Affected surface:** `git-cicd/git-cicd` (a new command `state`), new schema and view files under `git-cicd/templates/`, `git-cicd/install.json`, documents, tests, version and changelog.
- **Shape:** The config pair, and two kinds. **`jobs`**: the jobs this repository runs, the config's own and those its include lines take, as limited, one record each: what a reader needs to see when and for what a job runs (name, where it is from, triggers, branches, paths, secrets as granted, whether manual, blocking, local). **`policy`**: only where `git-cicd.workspace.json` exists: its statements with the requirements that stand behind them, one record each; what is asked, not whether the host meets it. Where the file is absent the kind is not handed over, and that is no error.
- **Acceptance criteria:**
  - `git-cicd state <directory>` writes the config pair and the kind `jobs` with a schema and a view the package installs; a taken job's record shows its limit applied; tests show it in a scratch repository with an include line.
  - The kind `policy` is handed over where `git-cicd.workspace.json` exists and not otherwise; tests show both.
  - The command makes no call to the host and needs no token; `build-state` accepts what it writes.
  - git-cicd has a version and a changelog entry, and the record shows the number of records of each kind from a real run.
- **Judgment:** A reader of the jobs list can tell, without the config, why a job would or would not run for a change. The records are made from the resolved config the tool already has, not from a second reading of it.
- **Order:** after 1.

### 3. git-vendored state

- **Issue:** gt-7ba1.3
- **Title:** git-vendored says its state: its settings and what is installed
- **Affected surface:** `git-vendored/templates/install` or where its commands live (a new command `state`), new schema and view files, `git-vendored/install.json`, documents, tests, version and changelog.
- **Shape:** The config pair (its config and schema), and the kind **`vendors`**: what is installed, one record each: name, version, where it is from, what it may write. Where the command belongs among git-vendored's programs is the issue's to find from how `install-doc` and its other commands are placed; the record says.
- **Acceptance criteria:**
  - git-vendored's `state <directory>` writes the config pair and the kind `vendors` with a schema and a view the package installs; tests show a scratch repository with two vendors installed.
  - The command reads the repository's files only; `build-state` accepts what it writes.
  - git-vendored has a version and a changelog entry, and the record shows a real run.
- **Judgment:** The list answers "what is installed here, at which version, from where" at a glance, from the files the installer already keeps.
- **Order:** after 1.

### 4. git-semver state

- **Issue:** gt-7ba1.4
- **Title:** git-semver says its state: its settings and each component's version
- **Affected surface:** `git-semver/git-semver` (a new command `state`), new schema and view files, `git-semver/install.json`, documents, tests, version and changelog.
- **Shape:** The config pair, and the kind **`components`**: the root where it has a version, and each component, one record each: its name, its current version, where that is read from. No list of releases: the host has that.
- **Acceptance criteria:**
  - `git-semver state <directory>` writes the config pair and the kind `components` with a schema and a view the package installs; tests show a repository with components and one with a root version only.
  - The command reads the repository's files only; `build-state` accepts what it writes.
  - git-semver has a version and a changelog entry, and the record shows a real run.
- **Judgment:** The versions shown are the ones `git-semver version` gives, by the same code.
- **Order:** after 1.

### 5. This repository publishes its state

- **Issue:** gt-7ba1.5
- **Title:** This repository lists the four packages' state and publishes the site; three checks are settled by a rule each
- **Affected surface:** `.vendored/configs/git-docs.json`, `.vendored/configs/git-cicd.json`, the generated workflows, `git-cicd/tests/test_own_jobs.py` and its kind, `git-docs/tests/test_build.py`, `ci/check-upgrade`, git-docs's documents; versions and changelogs where a package's file changes.
- **Shape:** `.vendored/configs/git-docs.json`: `state.tools` lists the four packages' commands (run from the source, as the packages' `docs` commands are) beside the `tracker` entry; `state.branch` is `docs`, `state.directory` is `state`; `links` at the top level has an entry to `state/` labelled "Repository state", and inside `state` one back, `../`, labelled "Reference". `.vendored/configs/git-cicd.json`: the include line of git-docs's jobs takes `publish-state` with the write token; the workflows are generated again. The three checks that refused this before, each settled properly and not silenced:
  1. `test_this_repository_declares_its_own_jobs` and its kind hold the config's list of jobs a second time. Keep what such a test protects (a property that must hold) and drop what only repeats the config, so that taking a shipped job is an edit of the config alone.
  2. `test_every_link_of_the_real_site_resolves` refused the footer's link `state/`, which leads to the other site. The test is right for every link git-docs makes itself; an entry of `links` is the author's and may lead anywhere. The rule (leaning: the build does not check where an entry of `links` leads, the test says so by name, and the document says that such a link is the author's to keep right) is decided, and document and test agree.
  3. `ci/check-upgrade` starts a scratch repository at a baseline release with this repository's config; a baseline that does not ship a job the config takes cannot generate. It leaves `publish-state` out today: its hand-kept table `SHIPPED_JOBS` does not list the job. One rule for a job a baseline does not ship, not a list that grows with each job.
- **Acceptance criteria:**
  - This repository's git-docs config lists the four commands and the tracker under `state.tools` with the branch `docs`, the directory `state` and a link each way; its git-cicd config takes `publish-state`; `verify` says the generated workflows match.
  - A test builds this repository's state through `build-state` with all five tools and the real data.
  - The tests of the repository's own jobs no longer repeat the config's list of jobs, and the record says what each kept test protects.
  - A link given in `links` is not held to lead inside the site, the link test says so, and the document says whose it is to keep right.
  - `ci/check-upgrade` has one rule for a job a baseline does not ship, with no job named for it.
  - The record shows, from a real build, the tools, the kinds and the number of records of each, and says whether anything is red between the merge and the update of the installed tools.
- **Judgment:** After this, taking a job a package ships is one edit of one config, and nothing else in the repository has to be told.
- **Order:** last, after 2, 3 and 4.

## Acceptance criteria

- Each of git-cicd, git-vendored, git-semver and git-docs has `state <directory>`, reading the repository's files only, and `build-state` accepts what each writes.
- The kinds `jobs`, `policy` (only with a workspace file), `vendors` and `components` each have a schema and a view their package installs.
- What the four commands share is in `shared/common.py` once.
- This repository's state site is built from the four packages and its tracker, is published to the branch `docs` under `state`, and the two sites link to each other.
- The three checks are each settled by a rule written in a record.
- Every changed package has a version and a changelog entry.

## Out of scope

- The state commands of pearls, madreperla and medici, and where a workspace builds the state of its repositories.
- Changes to the viewer or to the view's format (a path into a nested field, a record's title shown once): a later unit.
- Whether the host meets the policy: `workspace check` says that.
- Publishing to a bucket here: this repository publishes to its branch.

## Refinement decisions

- **Five issues, one for each entry of "What ships", in this epic** (gt-7ba1.1 to gt-7ba1.5): each entry is one package or one concern. gt-7ba1.1 blocks 2, 3 and 4, and those block 5, as the entries' order says.
- **All four packages get a version and a changelog entry with the shared part** (gt-7ba1.1): each installs `shared/common.py`, so `check-version` asks for it.
- **git-docs hands its config over as the file has it, not validated** (gt-7ba1.1): `build-state` compares it with its schema and shows what is wrong.
- **`build-state`'s acceptance of each package's output is tested in `ci/tests/test_package_states.py`** (gt-7ba1.1 to gt-7ba1.4): the `ci` suite reads all four packages already, so no package's suite starts to read git-docs and no job's `paths` change.
- **The files of a kind are `templates/<kind>.schema` and `templates/<kind>.view.json`** (gt-7ba1.2 to gt-7ba1.4): the names the contract gives them, where each package's schemas are. Each new schema is also named in `.vendored/configs/git-docs.json`, which a test holds against `templates/`.
- **`policy` holds the workspace file's statements and those of the requirement files in the same checkout** (gt-7ba1.2): the other repositories' files are read by fetching them, which a state command may not do. Each record names its file.
- **The view of `jobs` links `source` to `vendors`; no other new view has a link** (gt-7ba1.2): a vendor is registered under its package's name unless `--name` gave another, and the viewer says so when there is no such record.
- **The id of a job is its name; a policy statement's is made, and the record says how** (gt-7ba1.2): a job name is taken once, but two statements may be about one fact and scope.
- **A config that git-cicd or git-semver refuses fails its state command** (gt-7ba1.2, gt-7ba1.4): without a resolved config there are no records to make.
- **git-vendored's command is `.vendored/install state`, beside `docs` and `install-doc`** (gt-7ba1.3): that is where its commands that install nothing are.
- **git-vendored installs its `config.schema` too, flat beside `install.schema`** (gt-7ba1.3): it was not installed, so an installed `state` could not hand it over.
- **A missing `git-vendored.json` is handed over as `{}`, and addresses are shown without credentials** (gt-7ba1.3): the first is what an install makes of it; the second because values are published as they are.
- **The root is a component when its `version_file` is configured or `VERSION` is there, with the id `_root`** (gt-7ba1.4): this repository's root has no version, and the config's schema refuses a component whose name starts with `_`.
- **The build does not check where an entry of `links` leads** (gt-7ba1.5): the plan's leaning, and what the code does. The test leaves out those entries alone.
- **`ci/check-upgrade` makes its include lines from the installed jobs files, and the table `SHIPPED_JOBS` goes** (gt-7ba1.5): a baseline then takes what it ships, and no job is named.
- **The test with all five tools carries the marker `installed_tools`** (gt-7ba1.5): the jobs and the vendors are read from the installed files under `.vendored/`.
