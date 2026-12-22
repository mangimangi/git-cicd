# An include line states a taken job's triggers, schedule and branches (git-cicd 0.10.0); two small git-vendored fixes

Decided with the owner, 2026-12-20/22. Consumers (pearls, madreperla, medici, medici-dev) want git-vendored's `update-vendored` on a weekly schedule, each from its own include line. Today (git-cicd 0.9.0) an include line's limit can only narrow a taken job's `on`.

## 1. The limit's `on` overwrites (git-cicd)

Today: `on` in a limit must be a subset of the taken job's own `on`; a trigger the job does not declare is refused ("an include line can only narrow a job's triggers").

Required: a limit's `on` **replaces** the taken job's triggers: any distinct ones of `open`, `merge`, `cron`, or none. Absent, the job keeps the triggers the file declares, as today. The include line is the repository's own config, so it states when the job runs; the file still cannot give a job anything the include line did not state (secrets, permissions: unchanged).

- `"on": []` on a job that allows no manual run is still refused.
- Every check that applies to a repository's own job applies to the resulting job (for example no `write` permission on `open`, `cron` needs literal branch names), with a message that names the include line and the job.

## 2. The limit's `cron` overwrites the schedule

A limit may carry `cron` (five-field expression). Allowed when the resulting `on` contains `cron`; refused otherwise, as for an own job. Required when the resulting `on` contains `cron` and the file's job has no schedule of its own. Absent while the file's job has one, the file's schedule stays.

The example the docs must carry (weekly, plus by hand):

```json
"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"], "on": ["cron"], "cron": "17 6 * * 1"}
```

## 3. The limit's `branches` overwrites the branches

A limit may carry `branches` (non-empty array of patterns): it replaces the taken job's `branches`, for whatever triggers the job ends up with (a job has one list for all its triggers). The own-job rules apply to the result.

## 4. What does not change

- A limit still cannot change steps, setup, inputs, paths, name, or raise secrets or permissions beyond what it states today.
- The shipped job files are not changed: `update-vendored` and `remove-vendored` stay manual only, `update-vendored-workspace` keeps its daily schedule. A repository that wants a schedule states it.
- A repository's existing include lines (with `"on": []` or a subset) mean what they meant.
- `decide`, `generate`, `verify`, `check`, `run-job`, the report and `workspace` commands all see the resulting job; a schedule set by a limit appears in the cron workflow like any other.
- Row names, `--job` names and artifacts are unchanged.

Docs: git-cicd's README section on inheriting a job ("A limit can drop a trigger" becomes what a limit can state), git-vendored's README where it describes taking `update-vendored` (the weekly example) and the workspace job; the config schema if one lists the limit's fields; changelog with "Upgrading" (nothing to do; what is newly possible).

## 5. Two small git-vendored fixes (patch release)

a. **An override that names a branch fails for a package.** `VENDORED_OVERRIDES='mangimangi/git-cicd=<branch>' python3 .vendored/install all` stops in the package installer ("neither a version ... nor a commit id") though the README allows a branch as the ref, and the run exits 0. Required: a branch name works for a package as the README says, and an override that cannot be installed makes the run exit non-zero. Reproduce first; if the cause is in git-cicd's or git-semver's `install.sh`, fix it there too.

b. **An update that reuses an open install pull request updates its title and description.** Today, when `.vendored/install --pr` finds a pull request already open on its branch, it pushes the new install and leaves the old title and body, so the pull request merges under a title naming versions it no longer installs. Required: the title and body are updated to what the branch now installs.

## Release

git-cicd 0.10.0; git-vendored a patch release; git-semver only if it changed. The packages are updated together by consumers; no compatibility code for mixed versions. If a `check-install` or `check-upgrade` case states a combination this changes, change the case with it (as `gcd-d356` did), never skip or remove one.

## How to work

- Keep the issue count small (about four: items 1-3 together or as two, docs with them, 5a, 5b). Build the issues yourself, one after another: no background agents, no worktrees; nothing under `.claude/` is committed.
- While working run only the tests of what you change; run the full `ci/test.sh` once before pushing.
- Do not run `.vendored/install` in this repository and do not edit files under `.vendored/`; where a check needs an installed state, use a scratch copy.
