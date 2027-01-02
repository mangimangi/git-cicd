# Working on this repository

How to develop the packages `git-cicd/`, `git-vendored/`, `git-semver/` and `git-docs/`. What each does is in its `README.md`.

## The bar

A change is judged by these first.

- **Smaller, or justified.** A unit that makes a program longer says in its record, one sentence each, what every new
  function, option, setting and environment variable is for and what breaks without it. "For safety" and "for the
  future" are not reasons.
- **One way.** Before adding a helper, a check, a reader of a file, or a way to call git or a host, find the one that
  exists and use or extend it. Two ways to do one thing is a defect, also when both are tested.
- **Said once.** A setting is described in its schema, a command in its `--help`, a rule in its docstring. Everything
  else links. A second description is a defect.
- **Nothing for what cannot happen.** Handle what a user, a repository or a host can really produce. No branch, option
  or message for a state the code rules out.
- **No host and no runner by name** outside the adapter files. The scan tests are the check; a new entry on their
  lists is the owner's decision.
- **A removal removes.** See "Old releases".
- **A public name is decided first.** A command, option, setting, file name or file format that a consumer types or
  writes is in the brief, or goes to the owner as a proposal. A unit does not invent one.
- **Plain words.** Messages, `--help` and pages use short common words. A comment or docstring uses the exact
  technical word where there is one, and two plain sentences before one compressed one.

## Old releases

Consumers update all four tools together, so no tool supports an older version of the others. **A released
`install.json`** crosses versions. A field the installer no longer uses is ignored, not refused; a field unknown in a new
manifest is refused. A test asks the installer under change to follow each released manifest. What an old release left in
a repository is removed by the next update without a branch of its own where the update's ordinary clean-up does it.

## Where things are

| Path | What |
|---|---|
| `<package>/` | `README.md`, `docs/`, `CHANGELOG.md`, `VERSION`, `install.json`, `tests/`, and where it has them `git-host.requires.json` and `tests/bats/` |
| `git-cicd/git-cicd` | the tool: the core, which names no platform |
| `git-cicd/runners/`, `git-cicd/facts/` | its own adapters: a file for each runner, with its workflow templates, and for each host how its settings are read (`git-cicd/docs/platforms.md`) |
| `git-cicd/templates/` | the schemas, the views of its state's records and the shipped job |
| `git-vendored/templates/` | what it ships: the commands, the schema of `install.json`, the jobs and their scripts |
| `git-semver/git-semver` | the tool |
| `git-docs/git-docs` | the tool: the site's build and publish |
| `git-docs/templates/` | the schemas of the config and of a view of records, the viewer of records, the shipped job with its setup, and the site's fonts |
| `shared/` | what several of the tools have in common, and its tests: `common.py`, the helpers and the loader of adapters; `hosts/`, a file for each host; `runners/`, what a tool needs to know of a run |
| `ci/`, `<package>/ci/` | the job scripts, the upgrade check and its tests, the pytest plugin every suite loads; `state.sh` with `state/`, what this repository shows of its issues and sessions |
| `.vendored/` | the installed releases; in `configs/`, this repository's jobs (`git-cicd.json`), versions (`git-semver.json`) and site (`git-docs.json`) |
| `.pearls/` | issues (`prl list`, `prl show <id>`), records and planning |

## Where the facts are

Read them where they are defined, not in a page. A page under `docs/` says why and how, never what.

- **A config's fields**: its schema, `<package>/templates/*.schema`.
- **A command**: its `--help`.
- **What git-cicd does** (the rules that decide a job, a report's outcomes and notes, how a host's facts are read): in the
  code, printed by `git-cicd/git-cicd docs <directory>`. `RULES`, `OUTCOMES`, `NOTES` and the docstrings of the rules and
  of an adapter's readers are that text: change it there. The other tools have the same command: `git-semver/git-semver
  docs`, `git-docs/git-docs docs`, `git-vendored/templates/install docs`.
- **A shipped job**: `<package>/templates/jobs.json`, as a document with `git-cicd/git-cicd jobs-doc <file> <directory>`;
  a `git-host.requires.json` with `requires-doc`.
- **What a package installs**: its `install.json`, whose format is `git-vendored/templates/install.schema`; as a document
  with `git-vendored/templates/install install-doc <file> <directory>`.

None of these is committed. `.vendored/configs/git-docs.json` puts them on the site, package by package: a new schema,
command or document is named there.

## What the tools share

A helper two programs need the same of is in `shared/common.py`, once; a test fails when a second program defines it.
Two programs' functions of one name are one helper too: another body is a line with its reason in
`shared/tests/test_loading.py`. Every package's `install.json` copies the file, so a change to it raises the version of
all four. A tool names what it takes from it at its top, below `load_common`, whose lines are the same in every tool.

## Checking a change

From the root, with the source under change:

```bash
git-cicd/git-cicd check --setup --target <branch>    # once: installs what the suites need, then runs the needed jobs
git-cicd/git-cicd check --target <branch>            # afterwards
ci/test.sh <suite>                                   # one suite: git-cicd, git-vendored, git-semver, git-docs or ci (with shared/)
```

- Before you push, run `ci/test.sh <suite>` for every package the diff touches, and `ci` when `shared/` changed. After
  `--setup` it is what the runner runs, with the same gates.
- For a target other than `main`, add `--force` and a `--job` for each suite the change needs, and `check-vendored`.
- After a change to a workflow template this report says `workflows do not match config`; only the installed tool's
  `verify` counts.
- `python3 ci/check-upgrade --local` upgrades scratch repositories to your commit. `bash ci/check-installed-tools.sh`
  runs the tests that use the installed tools with your commit installed. Together they are the job `check-upgrade`.
- `env -u PYTHONUNBUFFERED bash git-vendored/ci/check-install.sh` proves installs on the real path. It fetches the
  commit under test from GitHub, so push first.
- `git-docs/git-docs build` writes the site to `_site/`, which git ignores. It needs `.vendored/configs/git-docs.json`,
  or another config with `--config`, and the Python package `markdown`.

## Writing tests

- **Coverage is at least 99%** of lines, in total, for `git-cicd/git-cicd` with its own adapters,
  `git-semver/git-semver`, `git-docs/git-docs`, git-vendored's scripts, `ci/check-upgrade` and `shared/` (`common.py`
  with the shared adapters), and for each file where the `pyproject.toml` says `per_file`. A change adds its tests in
  the same pull request. A line is excluded only when no test can reach it, with the reason beside it.
- **Tests run in parallel** and share nothing: no fixed temporary path, no listing of the shared one. A test that must
  run alone says why beside its mark.
- **A test of an installed tool** reads something under `.vendored/` other than `configs/`. It carries the pytest
  marker `installed_tools`, or it fails. A bats test may not read there.
- **A test reads nothing of the environment that it did not set**; the shared fixture removes a run's variables and
  tokens. It is `ci/pytest-plugins/clean_environment.py`, and `ci/clean-environment.sh` for the bats tests.
- **What two `conftest.py` need** is in `ci/pytest-plugins/`, once: `suite.py` has what most of them import.
- **A test does not pin a document's words.** One that runs a documented example is welcome.
- **A schema and its tool agree**: each tool reads its schema (`schema_findings` in `shared/common.py`) and has code only
  for what a schema cannot say. `tests/test_config_schema.py` of git-cicd, git-semver and git-docs builds its cases from
  the schema and fails when that code refuses what the schema allows, or has another default. A field needs an `examples` or a `default` when its type alone does not give a valid value.

## Jobs and their paths

- A `test-` job's `paths` name every file its suite reads, also outside its package. A test that starts to read another
  file adds it there in the same pull request, or a change to that file skips the suite.
- What an install writes is the exception: `.vendored/**` and `.github/workflows/**` are in the `paths` of
  `check-vendored` only. Leave them there, since a file in no job's `paths` makes every job needed.
- Each job has a machine of its own here (`"runner_jobs": "per-job"`), so its `setup` installs all it needs.
- After a change to `.vendored/configs/git-cicd.json` run `.vendored/pkg/git-cicd/git-cicd generate` and commit what it
  writes and removes.
- A document or command added to `.vendored/configs/git-docs.json` must match the `paths` of `publish-docs`, which publishes the site on a merge.

## Releasing

- A pull request that changes a package's files, as `.vendored/configs/git-semver.json` lists them, raises its version:
  `.vendored/pkg/git-semver/git-semver bump patch --subdir <package>`, then commit. `check-version` fails without it.
- The changelog entry of a release that needs an edit of a consumer's config says so, with the edit.
- The merge tags `<package>/vX.Y.Z`.
- Units of one plan are released together unless a consumer waits for one. A release found to break an install or an
  update is labelled `defect` in the pull request that fixes it.
- It reaches `.vendored/` by the job `update-vendored`, never by the pull request that changes the package.

## The rules

The owner's, with their numbers; the full text is `rules.md` in the owner's private workspace, `mangimangi/git-dev`.

- **1.** Four packages in one repository, each with its own version, installer, tests and tags.
- **2.** A new need is a feature of the package that owns the concern. A new package, repository or script is the
  owner's decision.
- **3.** A unit names the problem it answers, felt here or by a consumer. Otherwise it is a roadmap entry.
- **4.** Packages meet through a documented file format, a path or command in the config, or an optional call that
  fails loudly. None reads another's internals.
- **5.** A job other repositories run is shipped by the package that owns the concern, and taken with an include line.
- **6.** A package's contract is its data: schemas, `jobs.json`, `--help`, host requirements. Documents never copy it.
- **7.** This repository's automation runs the installed release of each package, never the source under change. The
  source is proved by its tests and by the install and upgrade checks.
- **8.** No repository schedules its own updates; the workspace starts them.
- **9.** A release is a merge into `main`. Who merges, a person or a session, is medici's configuration for the
  workspace; a red or unexpected result always stops.
- **10.** A behaviour is a git question where git can answer it. What only a host or a runner knows is in its adapter
  file: `shared/hosts/`, `shared/runners/`, and git-cicd's own `runners/` and `facts/`. A program names no host and no
  runner, but for what the scan tests list, and calls only the adapter functions it declares.
- **11.** Anything new that only a host or a runner knows goes to the owner first.
- **12.** A name says what the thing does or holds, never a tool that is gone.
- **13.** A test builds the world it describes: the tool, token, Python version or network it depends on is made or
  removed by the test itself.
- **14.** A platform mechanism is proved by a named real run, not by recalled documentation.
- **15.** Read how the code does a thing before proposing to change it, and run a fix on the real path before calling
  it done.

When the rules are silent or a boundary is unclear, stop and ask the owner; do not decide by building.

## Sessions

- Never add, change or delete a vendor-protected file, and never run `.vendored/install` here. Before finishing, run
  `python3 .vendored/check --base origin/<target>` and undo what it reports.
- Installing or removing a vendor is a step for the owner. A task that needs one finishes the rest, then stops:
  `madp stop "<question>"`.
- Wait on the commit status `Verdict / git-cicd:verdict`. Every trigger on a commit shares it, so read it with the run
  that wrote it.
