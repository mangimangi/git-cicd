# An include line can drop a trigger, and a taken job's row names where the job comes from

Plan `git-dev-f30c`, from the owner (2026-12-13). Repository: `mangimangi/git-cicd`. Base: `plan/git-dev-f30c`. Build only what is below.

## How to work

- Build the issues yourself, in this session, one after another. Do not start background agents and do not use worktrees.
- Before the session ends, `git status` shows nothing under `.claude/`; never commit anything under `.claude/`.
- Refine to at most four issues.

## Why

1. A private workspace pays for runner minutes. medici-dev wants `update-vendored-workspace` (git-vendored's job, `"on": ["cron"]`, daily) to start by hand only. Today an include line limits only `secrets` and `permissions`; taking the job means taking its schedule. `check-host` (weekly) is the same.
2. A row is `<name> / <repo>:<job>`, `<repo>` being the repository the job runs in. On a pull request that says nothing new. The owner wants a taken job's row to name where the job comes from: `Check Version / git-semver:check-version`, `Update Vendored / git-vendored:update-vendored`. git-cicd's own rows already do: `Verdict / git-cicd:verdict` and `Report / git-cicd:report` are the same in every repository.

## What to build

1. **git-cicd: an include line's limit may narrow the triggers.** A job's limit gains an optional `on`: an array that is a subset of the taken job's own `on` (possibly empty). Absent, the job keeps its triggers as now. Present, the job runs only on those; a trigger in the limit that the job does not declare is refused with one line naming the job, the trigger and the include line (so an update to the file still cannot add a trigger). With `"on": []` the job exists only as a manual job, and is refused if it does not allow manual runs (a job that can never run). `decide`, `generate`, `verify`, `check` and the report all see the narrowed job; `generate` writes no cron workflow when no job is left with `cron`. Schema, README ("Inheriting a job from a file") and the workspace sections of both READMEs say it, with medici-dev's line as the example: `"update-vendored-workspace": {"secrets": ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"], "on": []}`.
2. **git-cicd: a taken job's row names its source.** An included file may name its source at the top level, `"source": "<name>"` (the same characters as `repository`). The rows of the jobs taken from it are then `<name> / <source>:<job>` everywhere a row is written: check runs, group rows (`<name> + <name> / <source>:<job>+<job>`; a group whose jobs have different sources needs a rule: decide it, say it in the README, test it), manual workflow names, the report, the summary, `check`'s output, statuses. A file without `source`, and the repository's own jobs, keep `<repo>` as now. Job keys, `--job` arguments, artifact names and result paths do not change: only the shown row.
3. **The three shipped job files name their source**: `git-cicd/jobs.json` (`git-cicd`), `git-vendored/jobs.json` (`git-vendored`), git-semver's (`git-semver`). This repository's own committed workflows are generated again.
4. **The three packages are updated together.** The owner updates all three in every consumer at once (`install all`), so a new job file beside an older git-cicd is not supported and needs no compatibility code. Say so in each changelog's "Upgrading": update git-cicd, git-vendored and git-semver together. Check only that one `install all` from the released versions (0.8.2, 0.7.2, 0.7.2) to this branch ends with a valid config and a passing `verify`, whatever order the installer takes them in (`ci/check-upgrade` or a test built like it).

## What a consumer sees

Check runs and manual workflows of taken jobs are renamed (`... / medici:check-version` becomes `... / git-semver:check-version`), and the manual workflow files' `name:` lines change, so `update-vendored`'s `generate` rewrites them in the install pull request. `Verdict / git-cicd:verdict` and `Report / git-cicd:report` do not change. The changelog says this first, under "Upgrading", and names what to look at: anything that matches a check run by name (a required check on the host, madreperla's `pr.required_checks`).

## Proof

- Tests for each item; for item 2 one test per place a row is written.
- The packages' tests pass in both states (the branch as it is, and a scratch copy with the packages built from this branch installed).
- While working run only the tests for what you change; the full `ci/test.sh` once before pushing.

## Release

git-cicd 0.9.0; git-vendored and git-semver each a patch release for their job file. No change to any other repository.
