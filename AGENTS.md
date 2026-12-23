# git-cicd — Agent Context

git-cicd decides which of a repository's jobs a change needs, runs them and reports one verdict
(`git-cicd/README.md` describes its interface). It is one Python 3 file, `git-cicd/git-cicd`
(standard library and git only), installed through git-vendored as the package
`mangimangi/git-cicd:git-cicd` with `git-cicd/install.sh` and `git-cicd/templates/`. It is the
package `git-cicd/` of this repository. git-vendored, which installs, updates, removes and protects
the vendors under `.vendored/`, is the package `git-vendored/` beside it (brought from
`mangimangi/git-vendored`, now retired, with its history; released from here as the tags `git-vendored/vX.Y.Z`
since `git-vendored/v0.5.0`); git-semver, which tells versions and releases, is the package
`git-semver/` (brought from `mangimangi/git-semver`, now retired, with its history; released from here as the
tags `git-semver/vX.Y.Z` since `git-semver/v0.6.0`). This repository runs its own released
packages: `.vendored/` holds git-vendored, git-semver and git-cicd installed from the packages of
`mangimangi/git-cicd` (their registries name it and the package), beside git-dev and git-host; a
change to a package reaches `.vendored/` only by a release (the version raised in the pull
request, the merge into `main` tags it) and then the `update-vendored` job. `README.md` at the root lists
the packages.

## Where things are

- `git-cicd/` — the package: `VERSION`, `CHANGELOG.md`, `README.md`, `docs/`, `pyproject.toml`.
- `git-cicd/git-cicd` — the tool; everything only the platform knows (starting a run, reading host facts for `workspace check`) is in its one delimited platform-adapter section, with one client, one token reader and one failure type.
- `git-cicd/templates/workflows/*.yml`, `git-cicd/templates/config.json`, `git-cicd/templates/config.schema` — what an adopter gets installed; `git-cicd/templates/jobs.json` — the jobs git-cicd ships (`check-host`, `publish-docs`), installed as `.vendored/pkg/git-cicd/jobs.json` and run only where a repository's `include` line takes them; `git-cicd/templates/setup-docs.sh` — the setup script of `publish-docs` (the Python package markdown, pinned), installed as `.vendored/pkg/git-cicd/setup-docs.sh`; `git-cicd/templates/fonts/` — the fonts `docs build` writes into a site (woff2, their `OFL-*.txt` licences, `SOURCES.md` with each file's npm package, version and sha256), installed under the same path beside the tool.
- `git-cicd workspace check` / `workspace list` (in `git-cicd/git-cicd`) — the repositories an owner manages, read from `git-cicd.workspace.json` at a workspace's root, and what their hosts must provide (the `git-host.requires.json` files, read through git; the host read with `CICD_READ_TOKEN`); moved from git-host 0.1.2, documented in `git-cicd/README.md` "A workspace"; the formats' schemas are `git-cicd/templates/requires.schema` and `workspace.schema`; tests `git-cicd/tests/test_workspace_*.py` (byte-for-byte against git-host's recorded output in `git-cicd/tests/fixtures/workspace/`).
- `git-cicd/install.sh` — the package's git-vendored installer (`mangimangi/git-cicd` is installed only by package: the root `install.sh` and root `VERSION` are gone, the root tag `v0.6.1` keeps the last ones); `git-cicd/git-host.requires.json` — what git-cicd requires of the place a repository is hosted.
- `.vendored/configs/git-cicd.json` — this repository's jobs (git-vendored's own `check-install` and `check-vendor-contract` among them; `update-vendored` and `remove-vendored` taken from git-vendored's installed `jobs.json`, `check-version` and `release` from git-semver's, `publish-docs` from git-cicd's own, by include lines; `"runner_jobs": "per-job"`); `ci/` — their scripts (`setup.sh`, `test.sh`, `check-vendored.sh`, `check-upgrade`: the upgrade check, this repository's own job `check-upgrade`, baselines `ci/check-upgrade.baselines.json`, tests `ci/tests/`; `setup.sh [suite]` and `test.sh [suite]`, all suites or one, hand a package with its own `<package>/ci/setup.sh`/`test.sh` to it; `setup-<suite>.sh` is the setup of the job `test-<suite>`; `check-installed-tools.sh`: the second step of the job `check-upgrade`, `setup-check-upgrade.sh` its setup; `pytest-plugins/installed_tools.py`: the marker `installed_tools` and its guard, loaded by every suite's `conftest.py`); `.vendored/configs/git-semver.json` — the versions (the components `git-cicd`, `git-vendored` and `git-semver`; the root has none, only the top-level `bump_on`).
- `git-cicd/tests/` — the pytest suite; `git-cicd/tests/bats/` — bats tests of `git-cicd/install.sh` and `ci/`.
- `git-vendored/` — the package git-vendored: `templates/` (`install`, `check`, `remove`, `audit`, `feedback`, `lib/`, `config.json`, `jobs.json`, `github/`, `update-vendored.sh`, `remove-vendored.sh`, `update-vendored-workspace`) is the source `git-vendored/install.sh` ships; `git-vendored/check-vendor-contract` checks a vendor repository's contract; `git-vendored/ci/` holds its own job scripts (`setup.sh`, `test.sh`, `check-install.sh`, `check-vendor-contract.sh`); `git-vendored/ci/check-install.sh` lists its cases at its top.
- `git-vendored/tests/` — pytest, each test in an empty directory of its own (`git-vendored/tests/conftest.py`); bats under `git-vendored/tests/bats/` (stubs, no network). Its gate is 99% line coverage of `templates/install`, `check`, `remove`, `audit`, `feedback`, `update-vendored-workspace` and `check-vendor-contract`, in total and per file (`git-vendored/pyproject.toml`).
- `git-semver/` — the package git-semver: `git-semver` and `release` (the tools), `install.sh` (the package's git-vendored installer, address `mangimangi/git-cicd:git-semver`), `templates/` (`config.json`: the default config and the registry it ships; `config.schema`, `labels.schema`; `jobs.json`: the jobs it ships, `check-version` and `release`, installed as `.vendored/pkg/git-semver/jobs.json`; this repository takes both from there by an include line), `ci/` (its own `setup.sh`, `test.sh`), `tests/` (pytest, `tests/test_package_install.py` installing it through this checkout's git-vendored; bats under `tests/bats/`). Its gate is 99% line coverage of `git-semver` and `release`, in total and per file (`git-semver/ci/test.sh`). This repository's `check-version` and `release` jobs run the installed `.vendored/pkg/git-semver/`, not this source (rule 7).
- `check-install` fetches the commit under test from GitHub, so run locally it passes only once the branch is pushed; the upgrade check `ci/check-upgrade` passes before a push as `python3 ci/check-upgrade --local`, which reads the commit under test from the checkout; the session sets `PYTHONUNBUFFERED=1`, so run `env -u PYTHONUNBUFFERED bash git-vendored/ci/check-install.sh` to see output-buffering bugs CI hits.
- The agreed renames are made (git-vendored 0.6.0, git-semver 0.7.0, git-cicd 0.8.0): jobs `check-install`, `check-vendored`, `check-version`, `check-vendor-contract`; `VENDOR_PAT` is read and declarable nowhere (use `CICD_READ_TOKEN` and `CICD_WRITE_TOKEN`). The last two old names are no longer read (git-vendored 0.7.2, git-semver 0.7.2): only `VENDORED_OVERRIDES` and `release-labels.json` are; the installed `.vendored/` reads the old ones until the release reaches it through `update-vendored`.
- `.pearls/docs/` — planning, ideas, headaches; `.pearls/issues.jsonl` — issues (`prl list`, `prl show <id>`).

Run the checks the way CI does, from the repository's root, so the suite runs once: the first
time `git-cicd/git-cicd check --setup` (it runs the setup scripts, `ci/setup.sh` installing pytest,
coverage, pytest-xdist and bats, and each package's `ci/setup.sh` pytest-xdist too, and then every needed job: setup and the checks, once); afterwards
`git-cicd/git-cicd check`, or one job with `git-cicd/git-cicd check --job test-git-cicd`, without
`--setup`. Do not run `check --setup` and then `check --job test-git-cicd`: that runs that suite
twice. Into a branch other than `main`,
`git-cicd/git-cicd check --target <branch> --force --job test-git-cicd --job check-vendored`
(the `test-` jobs of the suites the change needs).

There is one test job per suite: `test-git-cicd`, `test-git-vendored`, `test-git-semver` (a
package's pytest and bats) and `test-ci` (`ci/tests/` and the documentation site's build). Each
runs `ci/test.sh <suite>` (`ci/test.sh git-cicd`, `git-vendored`, `git-semver` or `ci`) after
`ci/setup-<suite>.sh`, which installs what that suite uses (`ci/setup.sh <suite>`). `ci/test.sh`
without an argument runs every suite and `ci/setup.sh` without one installs for all. A job's
`paths` name every file its suite reads, also outside its own directory: a test that starts to
read another package's file, one of `ci/`, `.vendored/configs/` or the root adds it to that job's `paths`
in the same pull request, else a change to that file skips the suite. The exception is what an
install writes: the installed tools (`.vendored/install`, `check`, `lib/`, `pkg/`, ...), their
manifests and the generated `.github/workflows/git-cicd-*.yml` are in the `paths` of
`check-vendored` only, though some tests read them, so an install pull request needs
`check-vendored` and `check-version` and no suite. What an install would break is found before the
release instead, by the second step of `check-upgrade` (below). Never put `.vendored/**` or
`.github/workflows/**` back into a `test-` job's `paths`, and keep them in `check-vendored`'s: a
file in no job's `paths` makes every job needed.

On the host every job has a runner job of its own (`"runner_jobs": "per-job"`, without
`max_parallel`): `Checks / git-cicd:run` only decides, the needed jobs start together on machines
and checkouts of their own, `Report / git-cicd:report` posts the one verdict. A job finds nothing
an earlier job left behind: what it needs, its own `setup` installs. A merge into `main` that
changes what the documentation site is built from (the `paths` of `publish-docs` in its include
line) publishes the site to the branch `docs`; a document or schema newly named in a
`contract.json` outside those `paths` is added there in the same pull request. From source,
`verify` (inside `check`) reports `workflows do not match config` after a change to a template
under `git-cicd/templates/workflows/`, until the next `update-vendored`: the source differs from
the committed `.github/workflows/` by the tool path and by the new template text, which reaches
them only through a release and `update-vendored` (rule 7). The installed
`.vendored/pkg/git-cicd/git-cicd verify` is the one that counts. `ci/test.sh`
runs each package's tests from that package's directory (the list `PACKAGES` in it), pytest in
parallel (pytest-xdist, `-n auto`) when pytest-xdist is installed, serially with one line saying
so when it is not; a test shares nothing with another (no fixed temp path, no listing of the
shared system temp dir), and one marked serial says why beside the mark. Each package's bats
runs in parallel (`bats --jobs`) when GNU parallel is on PATH (setup does not install it), git-cicd's
and git-vendored's tests within their files too, git-semver's files only; one line says when it
does not. `git-vendored/ci/check-install.sh` prints each case's seconds in each run and leaves
the cases that read nothing the token changes (`ANONYMOUS_ONLY`) out of the token run. The job
`test-git-cicd` fails below 99% line coverage of `git-cicd/git-cicd` (`fail_under` in
`git-cicd/pyproject.toml`), `test-git-vendored` below 99% of git-vendored's seven scripts, in
total and per file (`git-vendored/ci/test.sh`); a change adds its tests in the same pull request. After changing
`.vendored/configs/git-cicd.json`, regenerate with the installed tool,
`.vendored/pkg/git-cicd/git-cicd generate`, never from source, and commit what it writes and
removes under `.github/workflows/`; a change to a template under `git-cicd/templates/workflows/`
reaches `.github/workflows/` only after its release and `update-vendored`.
The config's `docs` section names the three packages' `contract.json`; `git-cicd/git-cicd docs build`
(it needs the Python package markdown, which `ci/setup.sh` installs) writes their site to `_site/`,
which git ignores and nobody commits; the job `publish-docs` builds it with the installed release and pushes it to `docs` on merge. The suite `ci` (`ci/test.sh ci`) builds it last, from source
into a temporary directory, so a contract that does not build fails the job `test-ci`.
The job `check-upgrade` proves two things of the commit under test: scratch repositories upgrade to it
from the released packages (`ci/check-upgrade`), and this repository's own tests that use the tools
installed under `.vendored/` pass with it installed (`ci/check-installed-tools.sh`, in a scratch copy
of this repository; `bash ci/check-installed-tools.sh` runs it by hand on the committed HEAD, pushed or not).
Those tests carry the pytest marker `installed_tools`: a test that reads anything under `.vendored/`
but `.vendored/configs/` is marked (`@pytest.mark.installed_tools`, or `pytestmark` for a module that
reads it at import), and fails in its own suite while it is not; a bats test may not read it.
`python3 ci/check-upgrade` runs the upgrade check by hand (`ci/test.sh ci` runs its tests,
`ci/tests/`, at 99% line coverage of `ci/check-upgrade`).

The agreed renames are built (rule 12), the last `upgrade-check` → `check-upgrade` (unit B8:
the check moved from git-dev into `ci/check-upgrade`; nothing here reads `.vendored/pkg/git-dev/`).

## The rules

The full text, with its evidence, is the owner's `rules.md` in the planning workspace (`mangimangi/git-dev`).

1. Three packages (`git-cicd`, `git-vendored`, `git-semver`) in one tool repository, `mangimangi/git-cicd`, each with its own version, installer, tests and tags; `mangimangi/git-dev` is the private workspace.
2. A new need is a feature of the package that already owns the concern; a new package, repository or script is the owner's decision.
3. A unit names the problem felt in this workspace or a consumer that it answers; otherwise it is a roadmap entry.
4. Packages meet only through a documented file format, the repository's config naming a path or command, or an optional call that fails loudly; none reads another's internals.
5. A job other repositories run is shipped by the package that owns the concern, in git-cicd's job format, and taken with an `include` line that limits its secrets and permissions.
6. A package's contract is its data (config schema, `jobs.json`, `--help`, host requirements); docs are generated from it and `README.md`/`docs/`, never a second copy.
7. A tool repository's automation runs the installed release of each package, never the source under change; the source is proved by its tests and the install and upgrade checks.
8. No repository schedules its own updates; the workspace starts them, and the owner's packages merge on green where the registry says `"automerge": true`.
9. A release is a merge: the version is raised in the pull request and merging into `main` tags it; only the owner merges into `main`.
10. A behaviour is a git question where git can answer it; what only a host or CI platform knows sits in one delimited section of `git-cicd`, which other packages reach through its commands.
11. A brief says for each new behaviour whether it is git or platform; a platform one goes to the owner.
12. A name says what the thing does or holds, never a tool that is gone; jobs are verb first; a renamed file or variable is read under its old name for one release, loudly.
13. Tests build the world they describe: a test that depends on a tool, token, Python version or the network creates or removes that condition itself.
14. A platform mechanism is proved by a named real run, not by recalled documentation.
15. Read how the code does a thing before proposing to change it, and run a fix on the real path before calling it done.

When the rules are silent, or a boundary is unclear, stop and ask the owner; do not decide by building.

## Process

- A session never adds, changes or deletes a vendor-protected file (under `.vendored/`, and the workflows vendors install) and never runs `.vendored/install` by hand; the editable configs under `.vendored/configs/` may change. Before finishing, run `python3 .vendored/check --base origin/<pr-target>` and undo what it reports.
- Vendors are updated only by the `update-vendored` job (removed only by `remove-vendored`), started by the owner or the workspace; a task that needs one installed finishes the rest, then stops and says so (`madp stop "<question>"`).
- A release is made by raising the version in the pull request: a change to a file in `files` of the component `git-cicd` (or `git-vendored`, `git-semver`) of `.vendored/configs/git-semver.json` runs `.vendored/pkg/git-semver/git-semver bump patch --subdir git-cicd --no-push` (`--subdir git-vendored`, `--subdir git-semver`); `check-version` fails a pull request into `main` without it. The merge into `main` tags the raised version (`<package>/vX.Y.Z`); the installed release reaches `.vendored/` by the `update-vendored` job, never by the pull request that changes the package (rule 7).
- The thing to wait on is the `Verdict / git-cicd:verdict` commit status.

## From incidents

- The upgrade check fetches the commit under test from GitHub, so before a push run it as `python3 ci/check-upgrade --local`: [headache, answered](.pearls/archive/docs/upgrade-check-fails-locally-before-push.md).
- `Verdict / git-cicd:verdict` is shared by every trigger on a commit; read it with the run that wrote it: [headache](.pearls/docs/headaches/verdict-status-shared-across-triggers.md).
- Installing a vendor is never an implement task; plan it as an owner step: [headache](.pearls/docs/headaches/vendor-bootstrap-planned-as-implement-task.md).
