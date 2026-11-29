# git-cicd — Agent Context

git-cicd is a vendored tool that decides which of a repository's jobs a change
needs, runs them and reports one verdict. It is a single Python 3 file,
`git-cicd`, at the repository root (standard library and git only), plus
`install.sh` and `templates/` for installing it through git-vendored. The
interface it implements is described in `README.md`.

## Running the checks

The checks run with the tool itself, the same way CI runs them:

```bash
./git-cicd check --setup   # the first time: ci/setup.sh installs pytest and coverage for the Python floor (3.11), and bats
./git-cicd check           # afterwards
```

`check` compares the current branch against its target (upstream, else
`origin/HEAD`, else `main`), runs the needed jobs one after another and exits
non-zero on a failed verdict. Run a single job with `--job test` (repeat
`--job` to name several). `--force` runs the named jobs (or every job)
whatever their `branches` and `paths` say, and the report says they were
not applied: for example `./git-cicd check --target plan/x --force --job test
--job vendor-check` checks a unit going into an integration branch without
the `main`-only version check. A local check that ran nothing says so on its
last line (`PASSED - nothing was run: ...`).
The `test` job measures line coverage of `git-cicd`, including the runs tests
start as subprocesses (`pyproject.toml` `[tool.coverage]`), and prints one
`git-cicd` row with the missing lines. It fails below 99% line coverage of
`git-cicd` (`fail_under` in `pyproject.toml`): a change that lowers coverage
below 99% fails the verdict and adds its tests in the same pull request. A
line is excluded (`# pragma: no cover`) only when no test can reach it, with a
comment on that line saying why. In CI the step fails when pytest-cov is
missing; locally without `--setup` it runs and says coverage was not checked.
After pytest the job runs the bats tests of `install.sh` and the `ci/`
scripts (`tests/bats/`); either failing fails the step. Setup installs
bats-core (pinned, into `${XDG_CACHE_HOME:-~/.cache}/git-cicd/bats`) when
`bats` is not on PATH; without it the step fails in CI and, locally, says how
to install it.

After changing `.vendored/configs/git-cicd.json` or a template under
`templates/workflows/`, run `./git-cicd generate` and commit the generated
workflows (`.github/workflows/git-cicd-<trigger>.yml`, one per trigger:
`git-cicd-open.yml`, `git-cicd-merge.yml`, `git-cicd-cron.yml`; the merge
file exists only while a job has `merge` in `on` and its push `branches` are
those jobs' branches, the cron file only while a job has `cron` in `on`; and
`.github/workflows/git-cicd-manual-<job>.yml`, one per job that allows manual
runs, named by the job's row and whose form is only that job's inputs;
`generate` removes the manual file of a job that no longer allows manual
runs, and the single `git-cicd-manual.yml` of earlier versions); the verdict fails while they disagree.

## This repository's jobs

`.vendored/configs/git-cicd.json` declares four jobs and includes three
(below): `test` (`open`; the pytest suite), `version-check` (`open`, pull
requests into `main`; `.vendored/pkg/git-semver/git-semver check-bump`),
`vendor-check` (`open`; `ci/vendor-check.sh` runs `.vendored/check`) and
`release` (`merge` on `main`; `.vendored/pkg/git-semver/release` with no
subcommand). `update-vendored` (**Update Vendored /
git-cicd:update-vendored**; `"on": []`, started, never scheduled, on
`main`; git-vendored's `.vendored/pkg/git-vendored/update-vendored.sh` runs
`.vendored/install`) and `remove-vendored` (`"on": []`, on `main`, one
required input `vendor`; git-vendored's
`.vendored/pkg/git-vendored/remove-vendored.sh` runs `.vendored/remove
<vendor> --pr`) come from git-vendored: the config's `include` takes them
from `.vendored/pkg/git-vendored/jobs.json`, each with the limit
`{"secrets": ["CICD_WRITE_TOKEN"]}`; this repository has no update or
removal script of its own. A job gets only the secrets and permissions it
declares: `update-vendored`, `remove-vendored` and `version-check` declare
the secret `CICD_WRITE_TOKEN` (`version-check` so `check-bump` can push a
missing bump; no job declares `VENDOR_PAT`); the other four declare
nothing.

Every pull request also runs the upgrade check: an included job, `upgrade-check`
(`open`, every branch), taken from `.vendored/pkg/git-dev/jobs.json` by the
config's `include` line with an empty limit (no secret, no permission). It is
vendored from `mangimangi/git-dev` and updated by the `update-vendored` job.
In a scratch repository it installs baselines of the tools, upgrades them with
`.vendored/install all` as the update job does, then upgrades git-cicd to the
commit under test, and after each step proves the versions, the vendor check,
`generate`/`verify`, `decide`, git-semver and that a second update changes
nothing; it pushes nothing. Run it by hand from the repository's root:
`.vendored/pkg/git-dev/upgrade-check`.

## Releasing

The version is raised in the pull request (`"bump_on": "pull_request"` in
`.vendored/configs/git-semver.json`). A change to a file in git-semver's
`files` (`git-cicd`, `install.sh`, the templates) raises the version in the
same pull request: run `.vendored/pkg/git-semver/git-semver bump patch
--no-push` (`minor` or `major` for a change that breaks an adopter;
`--description "..."` sets the changelog entry), which updates `VERSION` and
`CHANGELOG.md` and commits them. `version-check` fails a pull request into
`main` that changes those files without raising the version above `main`'s.
Merging into `main` runs `release`, which tags the merged commit with the
version it carries and creates its GitHub release; nothing is pushed to
`main`.

Only CI runs `release`, `update-vendored` and `remove-vendored`. The owner starts any of them by hand
from the Actions tab: each job that allows manual runs has a workflow of its
own, named by its row; pick it, *Run workflow* on `main`, and fill its own
fields (left alone, each is its default). **Release / git-cicd:release**
(`git-cicd-manual-release.yml`) takes no fields (it tags the current
commit's version if it is not tagged yet); **Update Vendored /
git-cicd:update-vendored** (`git-cicd-manual-update-vendored.yml`) takes
`vendor` (default all, for example `mangimangi/git-semver`), `version`
(default latest) and `private` (false, true; default false);
**Remove Vendored / git-cicd:remove-vendored**
(`git-cicd-manual-remove-vendored.yml`) takes `vendor` (required, for example
`git-deps`) and opens the removal pull request from `chore/remove-<vendor>`,
which the owner merges. `test`,
`version-check` and `vendor-check` say `"manual": false` and have no manual
workflow. `upgrade-check` has one too (**Upgrade Check /
git-cicd:upgrade-check**, `git-cicd-manual-upgrade-check.yml`, no fields),
since its included file does not say `"manual": false`. From the command
line: `gh workflow run git-cicd-manual-<job>.yml --ref main -f <name>=<value>`
(no `job` field). The manual workflows are generated from the config: a
change to a job's inputs or its `manual` means `./git-cicd generate` and
committing what it writes and removes under
`.github/workflows/git-cicd-manual-*.yml` in the same pull request.

The old vendor workflows (`version-bump.yml`, `check-vendor.yml`,
`install-vendored.yml`) are removed from this repository; these jobs replace
them.

## Vendored tools

This repository's own vendored tools (git-vendored and git-semver, under
`.vendored/`) are updated only by the `update-vendored` job: the owner runs it
from the Actions tab (the workflow **Update Vendored /
git-cicd:update-vendored**, its `vendor` field naming one vendor or `all`), or
the workspace's roll-out starts it (git-dev's, which looks daily for newer
releases; the job has no schedule of its own); each update arrives as a pull
request from `chore/install-<vendor>`. Updates of the owner's tools merge on
green: the registries of git-vendored, git-semver and git-dev say
`"automerge": true` (a repository-owned field every install keeps), so an
update that changes only those requests auto-merge. A vendor is removed only
by the `remove-vendored` job. git-vendored itself came once from its documented
bootstrap. Adopting repositories install and upgrade git-cicd the same way
(`README.md`, "Installing").

A session never adds, changes, copies or deletes a vendor-protected file
(anything under `.vendored/` that a vendor protects, and the workflows the
vendors install), and never runs `.vendored/install` by hand: the Check Vendor
Files job rejects such changes from any branch but the vendor's install
branch. When a task needs a vendored tool installed or upgraded, the session
finishes everything else, then stops and says so (`madp stop "<question>"`),
leaving the workflow run to the owner. The editable vendor configs under
`.vendored/configs/` (each vendor's `_vendor.allowed`) may be changed.
Before finishing, run `python3 .vendored/check --base origin/<pr-target>` and
undo anything it reports.

## Layout

- `git-cicd` — the tool (validate, decide, run-job, run-jobs, generate, verify, report, check, start); `start <job> [--repo <url>] [--branch <name>] [--input <name>=<value>]` starts one manual run of a job in this repository or another with `CICD_WRITE_TOKEN` (README, "Starting a job from a script or another repository"); everything specific to the runner it uses is in the delimited runner-adapter section of `git-cicd`
- `templates/workflows/<trigger>.yml` — the workflow templates, one per generated trigger (`open.yml`); `templates/config.json`, `templates/config.schema` — installed config and schema
- `install.sh` — the git-vendored installer
- `git-host.requires.json` — what git-cicd requires of its host (read by `git-host check`, installed next to the tool)
- `ci/` — this repository's own job scripts (`setup.sh`, `test.sh`, `vendor-check.sh`); `.vendored/configs/git-cicd.json` — its own config (`update-vendored` and `remove-vendored` are git-vendored's, taken through its `include`)
- `tests/` — pytest suite; `tests/bats/` — bats tests of `install.sh` and the `ci/` scripts (shared `helper.bash`)

## Planning and issues

Planning lives in `.pearls/docs/` (`epics/`, `ideas/`, `headaches/`,
`overview.md`). Issues live in `.pearls/issues.jsonl`; use the `prl` CLI
(`prl list`, `prl show <id>`).
