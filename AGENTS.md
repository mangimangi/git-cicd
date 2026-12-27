# Working on this repository

How to develop the packages `git-cicd/`, `git-vendored/`, `git-semver/` and `git-docs/`. What each does is in its `README.md`.

## Where things are

| Path | What |
|---|---|
| `<package>/` | `README.md`, `docs/`, `CHANGELOG.md`, `VERSION`, `install.json`, `tests/`, and where it has them `git-host.requires.json` and `tests/bats/` |
| `git-cicd/git-cicd` | the tool: the core, which names no platform |
| `git-cicd/runners/`, `git-cicd/facts/` | its own adapters: a file for each runner, with its workflow templates, and for each host how its settings are read (`git-cicd/docs/platforms.md`) |
| `git-cicd/templates/` | the schemas and shipped job |
| `git-vendored/templates/` | what it ships: the commands, the schema of `install.json`, the jobs and their scripts |
| `git-semver/git-semver` | the tool |
| `git-docs/git-docs` | the tool: the site's build and publish |
| `git-docs/templates/` | the config's schema, the shipped job with its setup, and the site's fonts |
| `shared/` | what several of the tools have in common, and its tests: `common.py`, the helpers and the loader of adapters; `hosts/`, a file for each host; `runners/`, what a tool needs to know of a run |
| `ci/`, `<package>/ci/` | the job scripts, the upgrade check and its tests, the pytest plugin every suite loads |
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
all four. A tool names what it takes from it at its top, below `load_common`, whose lines are the same in every tool. What
names a host or a platform is not put there, nor in any program: it is in the host's file under `shared/hosts/`, or the
runner's, and each program declares the functions it needs of it. A test in each package fails when a program names one.

## Checking a change

From the root, with the source under change:

```bash
git-cicd/git-cicd check --setup --target <branch>    # once: installs what the suites need, then runs the needed jobs
git-cicd/git-cicd check --target <branch>            # afterwards
ci/test.sh <suite>                                   # one suite: git-cicd, git-vendored, git-semver, git-docs or ci (with shared/)
```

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
  `git-docs/git-docs`, `ci/check-upgrade` and `shared/` (`common.py` with the shared adapters), and also per file
  for git-vendored's and git-semver's scripts. A change adds its tests in the same pull request. A line is excluded
  only when no test can reach it, with the reason beside it.
- **Tests run in parallel** and share nothing: no fixed temporary path, no listing of the shared one. A test that must
  run alone says why beside its mark.
- **A test of an installed tool** reads something under `.vendored/` other than `configs/`. It carries the pytest
  marker `installed_tools`, or it fails. A bats test may not read there.
- **A test sees no token and nothing of the run it is part of** (`GITHUB_*`, `CICD_*` and the like):
  `ci/pytest-plugins/clean_environment.py` removes them in every suite, and `ci/clean-environment.sh` for the bats tests. A
  test that needs one sets it itself.
- **A test does not pin a document's words.** One that runs a documented example is welcome.
- **A config's field is described in its schema only** (`<package>/templates/*.schema`), never in a page: a page links to
  it. `tests/test_config_schema.py` of each package builds its cases from the schema and fails when tool and schema
  differ. A field needs an `examples` or a `default` when its type alone does not give a valid value.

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
- The merge tags `<package>/vX.Y.Z`.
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
- **9.** A release is a merge into `main`, and only the owner merges there.
- **10.** A behaviour is a git question where git can answer it. What only a platform knows lives in git-cicd's
  platform-adapter section, which other packages reach through its commands. **11.** A new one goes to the owner first.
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
