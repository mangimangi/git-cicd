# The Open workflow starts only for branches a job names (git-cicd); the vendor check matches `**` properly (git-vendored)

Decided with the owner, 2026-12-22.

## 1. No runner job for a pull request no job is for (git-cicd)

Issues: **gcd-4f9f.1** (generate, validate, verify, template comments, tests), **gcd-4f9f.2** (README, what-a-run-costs, Upgrading, CHANGELOG, git-cicd 0.11.0, regenerate this repository's workflows; blocked by gcd-4f9f.1).

Today: the generated `Open` workflow starts on every pull request. In a repository whose `open` jobs all name `main`, a pull request into `plan/x` starts one runner job (`Checks / git-cicd:run`) that finds nothing needed. On a private repository that is a billed runner job per pull request event (the medici planner's note, 2026-12-12, item 10).

Required: `generate` writes a branch filter on the `Open` workflow's pull-request event: the union of `branches` of every job with `open` in `on` (after include lines are applied). A pull request into a branch no such job names starts no workflow: no check run, no verdict status.

- git-cicd's branch patterns and GitHub's `branches` filter patterns are not the same language. State the mapping in the README; where a pattern cannot be expressed exactly, the filter must be wider, never narrower (a workflow that starts and finds nothing needed is correct; one that does not start for a job's branch is a defect). `**` alone means no filter.
- No paths filter: a pull request into a branch a job names always gets a verdict, as today.
- `verify` reports a workflow whose filter does not match the config, like any other difference.
- `decide` and local `check` are unchanged and remain the way to ask, offline, whether anything is needed for a target.
- README: what a consumer sees below its jobs' branches (nothing at all), and that a tool waiting on the verdict must first know whether the target is one a job names (medici: `.medici/local-check.yaml` `host_checks`).
- Look at `merge` too: if the `Merge` workflow starts for pushes to branches no `merge` job names, give it the same filter by the same rule; if it already does not, say so in the pull request.

## 2. The vendor check matches `**` as a path pattern (git-vendored)

Issue: **gcd-4f9f.3** (matcher, tests, README, CHANGELOG, git-vendored 0.7.5, archive both idea docs).

Today: `templates/check` `matches_any_pattern` falls back to comparing the file name when a pattern with `**` did not match, so `a/**/b/**/x.py` matches `a/d/x.py` (`ideas/check-double-star-over-match.md`). Every pattern in use is a trailing `dir/**`, which is unaffected.

Required: one matcher with stated semantics (`*` within a path segment, `**` any number of segments, a trailing `dir/**` everything under `dir`), no basename fallback; tests for the over-match case and for every pattern shape the registries and docs use. If the same matching exists elsewhere in git-vendored or git-cicd (paths in jobs, `protected`, `allowed`), say in the pull request whether it shares the defect; fix it only if it is the same code.

Archive `ideas/check-double-star-over-match.md` (done) and `ideas/install-auto-registered-protected-too-broad.md` (obsolete: every registry's `protected` is `.vendored/**` since 0.7.2).

## Release

git-cicd's release is in gcd-4f9f.2, git-vendored's in gcd-4f9f.3.

git-cicd minor or patch as the change warrants (workflows regenerate on update: say so under "Upgrading"); git-vendored patch. No compatibility code for mixed versions. Regenerate this repository's own workflows with `git-cicd generate` from source if its config is affected, and commit them.

## How to work

About three issues. Build them yourself, one after another: no background agents, no worktrees; nothing under `.claude/` is committed. While working run only the tests of what you change; the full `ci/test.sh` once before pushing. Do not run `.vendored/install` here or edit files under `.vendored/`.

## Refinement decisions

- **Merge needs no change** (gcd-4f9f.1, gcd-4f9f.2): the Merge workflow already starts only on pushes to the branches a merge job names (gcd-13c9, `merge_branches` in `git-cicd/git-cicd`); the pull request says so. Reason: the doc asks to change Merge only if it does not.
- **One per-trigger union function** (gcd-4f9f.1): `merge_branches`/`branches_note` are generalized to Open and Merge, reusing `filter_pattern_ok` and its fall-back-wider rule. Reason: the mapping already exists and is wider-never-narrower; one code path, one documented mapping.
- **`**` or a fallback pattern means no `branches` key on Open** (gcd-4f9f.1): Open's `on:` is then byte-for-byte today's; Merge's fallback stays `['**']`. Reason: the doc says "`**` alone means no filter", and this repository's open jobs all name `**`, so its Open workflow stays unchanged.
- **No open job → no Open workflow** (gcd-4f9f.1): `rendered_triggers` gains open; generate removes a stale file, verify fails while it is there. Reason: the union is empty, so no branch is named and no pull request may start a run; `branches: []` would be an unproved platform behaviour (rule 14); same rule as Merge and Cron.
- **`${{` refused in open jobs' branches** (gcd-4f9f.1): the validation that exists for merge jobs extends to open jobs. Reason: their patterns are now written into the Open workflow.
- **git-cicd minor, 0.11.0** (gcd-4f9f.2): Reason: consumers see a change (no verdict below the jobs' branches; workflows regenerate on update).
- **Pattern mapping stated once in the README for Open and Merge** (gcd-4f9f.2): Reason: rule 6, no second copy.
- **The real-run proof is an owner step after the release** (gcd-4f9f.2): a pull request into a branch no open job names starting no workflow can't be shown here because this repository's open jobs name `**`. It is proved in a consumer whose open jobs name `main` (medici), and the pull request lists it as pending. Reason: rule 14 asks for a named real run, and none is possible in this repository.
- **`*` stops at `/` in the vendor check** (gcd-4f9f.3): unlike `fnmatch`. Reason: it is the semantics the doc states; every shipped pattern means the same under it, and `protected` is read only for a vendor without a manifest.
- **The fix stays in `templates/check`** (gcd-4f9f.3): `install`'s `override_matches`, `lib/vendor-helpers.sh` and `check-vendor-contract` don't match path globs, and git-cicd's `compile_pattern` is separate code without the defect. The approach is copied, not imported. Reason: the doc says fix only the same code; rule 4.
- **The idea docs are archived in gcd-4f9f.3**: there is no separate chore. Reason: archiving them is part of section 2's work.

