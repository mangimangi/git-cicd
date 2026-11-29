# git-cicd: a run is one runner job where it can be, on a runner the config names

> Unit 2 of plan `git-dev-4ed0` (record: `mangimangi/git-dev`, `.pearls/docs/epics/git-dev-4ed0.md`). Agreed with the owner on 2026-11-29. Delivers into `plan/git-dev-4ed0`. Code references were read from `origin/main` at git-cicd 0.4.2 on 2026-11-29: re-check every one against the code before using it.

## Problem

Every generated workflow has three kinds of runner job: `decide`, one `run` matrix entry per needed job (plus one `run-<scope>-<level>` job per distinct permission set, `group_jobs_block`), and the report job (`verdict` in `templates/workflows/open.yml`; `Report / git-cicd:report` in `merge.yml`), each `runs-on: ubuntu-latest`, written as fixed text (`open.yml` lines 100, 165, 213; `merge.yml` 110, 187, 234; `cron.yml` 99, 158, 205; `manual.yml` 133, 230, 277). The platform bills each runner job rounded up to a whole minute, so:

- a push that needs no job bills 2 minutes for a few seconds of work (`decide` and the placeholder `(nothing)` entry or the report);
- a push needing three jobs bills 5 or more;
- a manual run bills 3.

The account's 3,000 minutes a month for private repositories ran out on 2026-11-28, about 2,000 of them in one day. Every consumer of the suite is private. The owner agreed to make a run cost one runner job where it can (`mangimangi/git-dev`, `.pearls/docs/ideas/when-checks-run-and-what-a-run-costs.md`, "option 2"), and to add a runner setting while the templates are open, so a self-hosted or smaller runner is a config change later.

One thing is to be measured before the design is fixed. In the owner's usage export, Merge minutes are as large as Open minutes in every repository (git-cicd itself: 375 against 243 on 2026-11-28), which the number of merges does not explain. First suspect: `merge.yml`'s `decide` job, after posting pending, waits as a billed step until no earlier run of `git-cicd-merge.yml` or `git-cicd-manual.yml` on the branch is queued or in progress (the template's "Overlap rule for `merge`").

## What already was decided (do not reopen)

- **The rule of the fold** (the planning session's, stated to the owner in the unit list, 2026-11-29): the needed jobs that declare no secret and no permission beyond the default (`contents: read`) run in the same runner job as the decision and the report, one after another. A job that declares a secret (`secrets`) or a permission (`permissions`) keeps a runner job of its own, as today, so the code of a job that holds nothing never shares a machine with a token. It is a rule, not a switch: there is no setting that turns the fold off.
- **What a reader sees does not change in meaning.** The verdict is still the commit status `Verdict / git-cicd:verdict` (`VERDICT_STATUS`), pending from the first step of the run and success or failure from its last, and never green for a run that was cancelled or died. Every job still has a row a reader can find by `<name> / <repo>:<job>`; when jobs share a runner job the rows are in the report (the job summary and the status description), and the README says where to look.
- **A job still receives only the secrets it declares**, and `open` jobs still may declare read permissions only.
- **The overlap rules keep their effect:** for `open` a newer push supersedes an older run; for `merge` and `manual`, runs on one branch go one at a time and are never cancelled. How that is achieved may change if the measurement shows the wait is what bills.
- **Built around git, with thin adapters** (`mangimangi/git-dev`, `.pearls/docs/principle-built-around-git-with-thin-platform-adapters.md`). The generated workflows are the runner adapter: they fetch facts and hand them to the tool; the tool decides. No platform environment variable decides behaviour in `git-cicd` proper. The runner setting is a setting of that adapter and is flagged as such in the README.
- **The setting is a top-level `runner`** in `.vendored/configs/git-cicd.json` (not `runs_on`: `runs_on(job, trigger)` is already a function meaning something else, line 627). Its value is the label the runner adapter writes for every generated job; default `ubuntu-latest`. It is validated as a plain label (letters, digits, `.`, `_`, `-`) or a list of them, so that no expression or YAML can be written into a workflow from the config; anything else is a config error naming the key.
- `git-cicd check` (the local run: decide, run the needed jobs, report, no host) gives the same verdict as the host run for the same change.
- No vendor-protected file is added, changed or deleted by hand, except the repository's own generated workflows, which `generate` rewrites. Line coverage stays at 99%.
- The version is not bumped by this unit (the integration pull request into `main` bumps once).
- A later unit of the plan (unit 5, "one generated workflow per manual job") changes `templates/workflows/manual.yml` and the generation functions after this one is merged. Leave the manual form as it is.

## What ships

- What a run bills today, measured — **gcd-c316.1**
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: a new `docs/what-a-run-costs.md`; `.vendored/configs/git-semver.json` (`files`) and `.vendored/configs/git-cicd.json` (`needs_nothing`) only if `docs/**` must be named there
  - shape: Before any template changes, the session reads this repository's own recent runs through the host's read API (public; `gh` with the session's token): for each of the last 30 or more runs of each generated workflow, each runner job's start and end and the duration of each step. The document gives, per workflow: runs counted, runner jobs per run, the billed minutes that implies (each job rounded up to a minute), and the share of it that is `decide`, the placeholder entry and the report. It answers, with the step timings as evidence, why Merge minutes match Open minutes: whether the `decide` wait for earlier runs is what is billed, or something else. It ends with what the fold is expected to save per kind of run. No code changes in this issue.
  - acceptance criteria: the document exists with a table per workflow, names the runs it read (ids and dates) and states the cause of the Merge minutes or says plainly that the data does not show one.

- The decision, the jobs that hold nothing and the report share one runner job — **gcd-c316.2**
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `templates/workflows/open.yml`, `merge.yml`, `cron.yml`, `manual.yml` (the `decide`, `run` and `verdict`/report jobs and the header comments that state the rules); `git-cicd` (`group_jobs_block`, `permission_groups`, `RUN_JOB_RE`, `PERMISSIONS_RE`, `NOTHING_JOB`, `group_placeholder`, `render_workflow`, `render_workflows`, `verify_workflow`, the `decide` outputs `jobs`, `names`, `secrets`, `groups`, `any`, `max_parallel`, the `run-job` and `report` commands, `report_cron`); `tests/`
  - shape: In each generated workflow the first runner job posts the pending status, decides, runs each needed job that declares no secret and no permission beyond the default, one after another with each job's own setup and result, and, when no job needs a runner job of its own, reports and posts the final status itself: one runner job for the run. A run that needs nothing is that one job and posts its verdict there; the placeholder `(nothing)` matrix entry is gone for that case. A job that declares a secret or a permission runs as today in a runner job of its own (the permission groups keep their ids), and then a last runner job reports over every result, the shared job's included; that last job exists only in runs that have such a job, decided at run time from `decide`'s outputs with no job row showing a raw expression. A job that fails does not stop the jobs after it in the shared runner job; each result is recorded and the report covers all. If the measurement showed the `merge` wait is billed, the one-at-a-time rule for `merge` and `manual` is kept by a means that does not bill a waiting runner, and the template's comment states the rule and the means. The header comments of each template are rewritten to state the rules as they now are.
  - acceptance criteria: for each trigger, tests that render the workflow for a config with (a) only jobs that hold nothing, (b) one job with a secret, (c) one job with a permission, (d) nothing needed, and assert the runner jobs present and which config jobs each runs; `generate` then `verify` agree byte for byte; this repository's own workflows are regenerated and committed; on this unit's own pull request the Open run for a change needing only `test` and `vendor-check` shows one runner job, and the verdict status goes pending then success.

- The report still names every job, and a failed job is findable — **gcd-c316.3**
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-cicd` (`verdict_line`, `format_report`, `format_markdown`, `_workflow_text`, `report`, `report_cron`, `STATUS_DESCRIPTION_MAX`), `README.md` (the sections on rows, the verdict and reading a run), `tests/`
  - shape: With jobs sharing a runner job there is no check row per job, so the report carries it: the job summary lists every needed job with its name, `<repo>:<job>`, its result and how long it took, and for a failed job the lines of its output that show the failure; the status description names the failed jobs within its length limit. Each job's output in the log is in its own named, collapsible group. `git-cicd check` prints the same table locally. The README says what changed for someone who watched per-job rows, and that a tool reading the verdict reads the commit status as before.
  - acceptance criteria: tests of the summary and the status description for all-passed, one failed among several, nothing needed, and a mix of shared and own-runner jobs; the README section exists.

- The runner is a setting — **gcd-c316.4**
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-cicd` (`TOP_LEVEL_FIELDS`, the config validation near line 850 to 900, `render_workflow`), `templates/config.schema`, all four templates (`runs-on`), `tests/`, `README.md`, `CHANGELOG.md`
  - shape: A top-level `runner` in the config (a label, or a list of labels) is written as `runs-on` of every generated runner job; absent, it is `ubuntu-latest`. An invalid value is a config error that names the key and says what is allowed; nothing from the config is written into a workflow unvalidated. `verify` fails, with the command to run, when the workflows do not match the setting. The README documents it under the runner adapter, says it is the one setting that names something of the runner, and what a self-hosted or smaller runner would take. The CHANGELOG entry covers this epic: one runner job per run where no job declares a secret or permission, the report carrying the rows, the `runner` setting, and what an upgrading repository sees (its workflows are regenerated by the install pull request).
  - acceptance criteria: tests for the default, a label, a list, and each kind of invalid value (an expression `${{ }}`, a newline, an empty string, a non-string); the schema accepts and rejects the same values; `generate` with a `runner` writes it in every job of all four workflows.

- What a run bills after, measured — **gcd-c316.5**
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `docs/what-a-run-costs.md`
  - shape: The same measurement is repeated on the runs this unit's own pull request produced with the new workflows, and added to the document beside the first: runner jobs and implied billed minutes per kind of run, before and after, and the wall-clock time of a run before and after (jobs now run one after another in the shared runner job; say what that costs in time).
  - acceptance criteria: the document has both sets of numbers and a one-paragraph conclusion a consumer's planner can quote.

## Acceptance criteria

- A push whose needed jobs declare no secret and no permission is one runner job, including a push that needs nothing.
- A job that declares a secret or a permission still runs alone, and the verdict covers it.
- The `Verdict / git-cicd:verdict` status behaves as before for a reader; `git-cicd check` gives the same verdict locally.
- `runner` names the runner for every generated job.
- `docs/what-a-run-costs.md` holds the numbers before and after and the cause of the Merge minutes.
- `Unit Tests`, `Vendor Check` and `Upgrade Check` are green on the unit's pull request; coverage is at 99%.

## Out of scope

- One generated workflow per manual job (unit 5 of the plan).
- Changing which branches any repository's jobs run for; a policy for when checks run.
- Posting a verdict from a local run; a setting that turns the fold off; a per-job runner.
- A self-hosted runner, or any runner other than as a value of `runner`.
- Moving the runner-specific parts of `git-cicd` behind one named place in the code.

## Issues

| Issue | Scope | Blocked by |
|---|---|---|
| gcd-c316.1 | "before" measurement in `docs/what-a-run-costs.md`; no code | — |
| gcd-c316.2 | the fold in all four templates and `git-cicd`; merge/manual queue by a non-billing means if .1 shows the wait bills; regenerate own workflows | .1 |
| gcd-c316.3 | report rows (summary, status description, log groups, `check` table) and the README section | .2 |
| gcd-c316.4 | top-level `runner` setting, schema, README, the epic's CHANGELOG entry | .2 |
| gcd-c316.5 | "after" measurement and conclusion in `docs/what-a-run-costs.md` | .1–.4 |

## Refinement decisions

- **No change to `git-semver.json` `files` or `git-cicd.json` `needs_nothing`** (gcd-c316.1, gcd-c316.5): `docs/**` is already in `needs_nothing` and git-semver's `files` does not name `docs/`, so the doc needs neither edit the planning doc made conditional.
- **Code references re-validated** (all issues): every line number and name in this doc matches `git-cicd` 0.4.2 on this branch; the config validation the doc places "near line 850 to 900" is `validate_config`, lines 825–984 (the `max_parallel` check at 856), and the issues say so.
- **The fold issue chooses the merge/manual queue means from .1's finding** (gcd-c316.2): the measurement decides whether the wait bills; if it does, a workflow-level concurrency group with `cancel-in-progress: false` is the suggested non-billing means, otherwise today's means stays. Reason: the doc makes this conditional on the measurement and fixes only the effect.
- **Only the runner-job structure of `manual.yml` changes; the form stays** (gcd-c316.2, gcd-c316.4): unit 5 rewrites the form later.
- **The runner setting comes after the fold** (gcd-c316.4 blocked by .2): both rewrite every template's runner jobs; ordering avoids conflicting edits.
- **The report issue follows the fold** (gcd-c316.3 blocked by .2): its rows describe shared-runner jobs that exist only after the fold.
- **The CHANGELOG entry is written in gcd-c316.4 without bumping `VERSION`** (gcd-c316.4): the doc assigns the epic's entry to that issue and forbids the bump; the entry sits under an unreleased heading for the integration PR's bump to use. Version-check does not apply because the unit's PR targets `plan/git-dev-4ed0`, not `main`.
- **Log groups are written without the tool branching on a platform variable** (gcd-c316.3): the thin-adapter principle forbids platform environment variables deciding behaviour in `git-cicd` proper.
- **The "after" measurement may report kinds with no runs yet** (gcd-c316.5): merge/cron/manual runs with the new workflows may not exist on the unit's PR; the issue says which and why rather than inventing numbers.
