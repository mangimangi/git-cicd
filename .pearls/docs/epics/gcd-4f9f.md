# The Open workflow starts only for branches a job names (git-cicd); the vendor check matches `**` properly (git-vendored)

Decided with the owner, 2026-12-22.

## 1. No runner job for a pull request no job is for (git-cicd)

Today: the generated `Open` workflow starts on every pull request. In a repository whose `open` jobs all name `main`, a pull request into `plan/x` starts one runner job (`Checks / git-cicd:run`) that finds nothing needed. On a private repository that is a billed runner job per pull request event (the medici planner's note, 2026-12-12, item 10).

Required: `generate` writes a branch filter on the `Open` workflow's pull-request event: the union of `branches` of every job with `open` in `on` (after include lines are applied). A pull request into a branch no such job names starts no workflow: no check run, no verdict status.

- git-cicd's branch patterns and GitHub's `branches` filter patterns are not the same language. State the mapping in the README; where a pattern cannot be expressed exactly, the filter must be wider, never narrower (a workflow that starts and finds nothing needed is correct; one that does not start for a job's branch is a defect). `**` alone means no filter.
- No paths filter: a pull request into a branch a job names always gets a verdict, as today.
- `verify` reports a workflow whose filter does not match the config, like any other difference.
- `decide` and local `check` are unchanged and remain the way to ask, offline, whether anything is needed for a target.
- README: what a consumer sees below its jobs' branches (nothing at all), and that a tool waiting on the verdict must first know whether the target is one a job names (medici: `.medici/local-check.yaml` `host_checks`).
- Look at `merge` too: if the `Merge` workflow starts for pushes to branches no `merge` job names, give it the same filter by the same rule; if it already does not, say so in the pull request.

## 2. The vendor check matches `**` as a path pattern (git-vendored)

Today: `templates/check` `matches_any_pattern` falls back to comparing the file name when a pattern with `**` did not match, so `a/**/b/**/x.py` matches `a/d/x.py` (`ideas/check-double-star-over-match.md`). Every pattern in use is a trailing `dir/**`, which is unaffected.

Required: one matcher with stated semantics (`*` within a path segment, `**` any number of segments, a trailing `dir/**` everything under `dir`), no basename fallback; tests for the over-match case and for every pattern shape the registries and docs use. If the same matching exists elsewhere in git-vendored or git-cicd (paths in jobs, `protected`, `allowed`), say in the pull request whether it shares the defect; fix it only if it is the same code.

Archive `ideas/check-double-star-over-match.md` (done) and `ideas/install-auto-registered-protected-too-broad.md` (obsolete: every registry's `protected` is `.vendored/**` since 0.7.2).

## Release

git-cicd minor or patch as the change warrants (workflows regenerate on update: say so under "Upgrading"); git-vendored patch. No compatibility code for mixed versions. Regenerate this repository's own workflows with `git-cicd generate` from source if its config is affected, and commit them.

## How to work

About three issues. Build them yourself, one after another: no background agents, no worktrees; nothing under `.claude/` is committed. While working run only the tests of what you change; the full `ci/test.sh` once before pushing. Do not run `.vendored/install` here or edit files under `.vendored/`.
