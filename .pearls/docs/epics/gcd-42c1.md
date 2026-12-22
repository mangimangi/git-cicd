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

## Issues

- **gcd-42c1.1**: items 1-3 (and what item 4 says must not change) in `git-cicd/git-cicd`: the limit's `on`, `cron` and `branches` replace the taken job's; every own-job check applies to the result; tests in `git-cicd/tests/test_include_on.py`.
- **gcd-42c1.2** (blocked by .1): the Docs paragraph and the Release: git-cicd README "Inheriting a job from a file", "The jobs git-cicd ships", "A workspace"; `git-cicd/templates/config.schema`; git-vendored README "Your own schedule or settings" (the weekly example), `update-vendored`, `update-vendored-workspace`; changelogs with "Upgrading"; git-cicd 0.10.0.
- **gcd-42c1.3**: item 5a: a branch in `VENDORED_OVERRIDES` installs a package; an override that cannot be installed exits non-zero.
- **gcd-42c1.4**: item 5b: `.vendored/install --pr` that reuses an open pull request updates its title and body.

## Refinement decisions

- **Four issues: items 1-3 as one, docs and release as one, 5a, 5b** (gcd-42c1.1–.4). Reason: "How to work" asks for about four; items 1-3 are one change to the same function (`_validate_includes`/`_narrow_triggers`), and docs are written against the messages .1 builds, so .2 is blocked by .1.
- **The limit's `on`/`cron`/`branches` are overlaid on the file's raw job before `_validate_job`, replacing `_narrow_triggers`** (gcd-42c1.1). Reason: item 1 requires every own-job check on the resulting job; one rule set applied by construction cannot drift from the own-job checks.
- **A resulting `cron` with no schedule anywhere is refused with a message that says to give `cron` in the include line's limit** (gcd-42c1.1). Reason: the own-job message alone would not say where to fix it; the doc requires messages that name the include line and the job.
- **`_validate_limit` grows `cron` and `branches`, with shape errors in the existing "the limit's ... must be" style** (gcd-42c1.1). Reason: consistency with today's messages.
- **The existing test that a trigger the job does not declare is refused is changed into one that it is taken; no test is removed** (gcd-42c1.1). Reason: the behaviour changes on purpose; the Release section forbids skipping or removing a case.
- **git-vendored is raised one patch (0.7.3 → 0.7.4) for the whole epic, by whichever issue first changes its files; later issues add to that changelog entry** (gcd-42c1.2, .3, .4). Reason: the doc asks for "a patch release"; check-version compares with the base, so one raise suffices. git-cicd is raised minor to 0.10.0 in gcd-42c1.2; git-semver only if .3 changes `git-semver/install.sh`.
- **5a's preferred fix: git-vendored gives the package installer the resolved 40-hex commit (as argument and `VENDOR_REF`) for a non-version override ref, while the manifest records the ref; the cause of the exit 0 is found by reproducing it** (gcd-42c1.3). Reason: the README already says an override is fetched by commit; installers stay strict and older released installers keep working. The doc requires reproducing first, so a different cause found then is fixed where it is.
- **5b is a platform act (rule 11), decided by the owner in this doc; it stays beside git-vendored's existing `gh pr create` as `gh pr edit <branch> --title --body`** (gcd-42c1.4). Reason: moving git-vendored's host acts into git-cicd's platform section is not in this epic.
- **A failing pull-request edit exits non-zero; auto-merge on a reused pull request is unchanged; only `install --pr` is in scope** (gcd-42c1.4). Reason: the defect is a pull request merging under a wrong title, so a silent failure would keep it; the rest is not asked for.
