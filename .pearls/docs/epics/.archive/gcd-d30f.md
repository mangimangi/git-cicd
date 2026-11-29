# git-cicd: one generated workflow per manual job

> Unit 5 of plan `git-dev-4ed0` (record: `mangimangi/git-dev`, `.pearls/docs/epics/git-dev-4ed0.md`). Agreed with the owner on 2026-11-29. Delivers into `plan/git-dev-4ed0`, on top of units 2 and 2b (#51, #52). Code references were read from `origin/plan/git-dev-4ed0` at `4d5433a` on 2026-11-29: re-check every one against the code before using it.

## Problem

git-cicd generates one Manual workflow for all jobs that allow a manual run (`WORKFLOWS["manual"] = ("Manual", ".github/workflows/git-cicd-manual.yml")`). Its form (`templates/workflows/manual.yml`, the `__FORM__` block written by `manual_form_fields`) is a `job` dropdown of every such job followed by one field per distinct declared input of all of them.

- The form cannot be dynamic: on the runner the workflows are written for, a manual run's inputs are declared statically in the workflow file, a field cannot be shown or hidden by another field's value, and the number of inputs per workflow is capped (`MANUAL_FORM_LIMIT = 25`). One workflow means one form.
- So a person starting `update-vendored` sees `release`'s fields and the reverse, and picks the job from a dropdown inside the form. In the last install round of plan `git-dev-0b7f` a manual run started `Release` where `update-vendored` was meant.
- The owner, 2026-11-28: "is the manual job form not able to be dynamic based on what job is selected? still not a good ux" and "yeah I like one workflow per manual file (if it's enabled)"; 2026-11-29: "need to add the 1-per-file per workflow for manual to up next too" and "can we add one workflow per manual job instead of one total into scope so ux is resolved w form input". Background: `mangimangi/git-dev`, `.pearls/docs/ideas/one-generated-workflow-per-manual-job.md`, `.pearls/docs/headaches/manual-runs-of-a-git-cicd-job-are-awkward-to-start.md`.

## What already was decided (do not reopen)

- **One generated workflow per job that allows a manual run**, instead of one for all. "If it's enabled" means: a job that says `"manual": false` gets none. There is no setting that brings the single workflow back.
- **Each workflow's form carries only its own job's declared inputs**, with their descriptions, defaults and dropdowns. There is no `job` field: the job is picked from the list of workflows.
- **The workflow's name is the job's row name** (`<name> / <repo>:<job>`, as a pull request's checks show it, or the nearest form the runner allows for a workflow name), so the list a person picks from reads like the checks they know.
- **The file is `.github/workflows/git-cicd-manual-<job>.yml`**, `<job>` being the config key (a validated word). It matches the `.github/workflows/git-cicd-*.yml` pattern the vendor check already allows for generated workflows (`install.sh`: generated workflows are the repository's to commit, allowed, never protected, and not in the manifest), so a repository can regenerate them in an ordinary pull request.
- `manual_role` (who may start a manual run) keeps its meaning and applies to every such workflow; `CICD_ACTOR_ROLE` and `CICD_ACTOR` still reach the tool as plain values. A run started from a branch still runs the job on that branch, with the tool refusing what it refuses today (`manual_refusal`).
- The rules units 2 and 2b made stay: a manual job that holds nothing is one runner job; one that declares a secret or a permission runs in the runner job of its group; the verdict is the commit status with the meaning it has for a manual run today.
- **The one-at-a-time rule still holds across kinds:** runs of the Merge workflow and of every manual workflow on one branch go one at a time and are never cancelled (`templates/workflows/merge.yml` selects earlier runs by the paths `git-cicd-merge.yml` and `git-cicd-manual.yml`; that selection must now cover every `git-cicd-manual-*.yml`).
- Built around git, with thin adapters (`mangimangi/git-dev`, `.pearls/docs/principle-built-around-git-with-thin-platform-adapters.md`). The neutral part is "a job that may be run by hand has declared inputs"; how a runner presents them is the runner adapter's, and stays inside the templates and the generation code. A repository's config does not change at all.
- No vendor-protected file is changed by hand except this repository's own generated workflows, which `generate` rewrites. Line coverage stays at 99%. The version is not bumped by this unit (`VERSION` stays 0.4.2 on the integration branch; the integration pull request into `main` bumps once). Run the local check with `--target plan/git-dev-4ed0`.
- First, before changing anything, run `generate` and `verify` in this repository and read `.github/workflows/git-cicd-manual.yml` as generated: it is the real path this changes.

## What ships

- A workflow is generated for each manual job, and only for those — **gcd-d30f.1**
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-cicd` (`WORKFLOWS`, `GENERATED_TRIGGERS`, `NOT_GENERATED`, `has_manual_jobs`, `manual_job_names`, `render_workflow`, `render_workflows`, `generated_paths`, `cmd_generate`), `templates/workflows/manual.yml`, `tests/`
  - shape: `render_workflows` yields, for the manual trigger, one file per job that allows a manual run, in config order, each rendered from the one template `templates/workflows/manual.yml` for that job: its name, its form, its runner job or jobs, and the job it runs written as a fixed, validated word (no form value selects the job). `generated_paths` (and whatever lists the generated files) is computed from the config instead of being a fixed list. `generate` writes every such file, removes every `git-cicd-manual-*.yml` that no job now accounts for, and removes the old single `git-cicd-manual.yml`; it prints each file it wrote and each it removed. A config with no manual job generates none. Rendering stays deterministic byte for byte.
  - acceptance criteria: tests that render for configs with zero, one and three manual jobs, a job with `"manual": false`, a job that gains and a job that loses manual runs between two `generate` runs (files appear and disappear; the old single file is removed); the job name in each file is the config key and nothing from the form reaches a command.

- Each form carries only its own job's inputs — **gcd-d30f.2** (blocked by gcd-d30f.1)
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-cicd` (`manual_form_fields`, `_validate_manual_form`, `MANUAL_FORM_LIMIT`, `MANUAL_FORM_RESERVED`, `MANUAL_FORM_ENV`, `parse_manual_form`, `manual_input_values`, `manual_job_key`, `decide_manual`), `templates/workflows/manual.yml` (the header comment's "Event" paragraph and the `__FORM__` block), `templates/config.schema` where it describes inputs, `tests/`
  - shape: A job's form is its declared inputs in the order declared, each with its description, default, `required` and, for choices, a dropdown; a job with no inputs has a form with no fields. The `job` dropdown and the "used by these jobs" notes in descriptions are gone. The limit on the number of fields applies per job, and validation says which job exceeds it; the reserved name `job` is no longer reserved unless the template still needs it (say which in the pull request). The values reach the tool as they do today (`CICD_MANUAL_FORM` and `manual_input_values`), now for the one job. `decide --trigger manual --job <key>` is what each workflow calls; the row-name form of the job value (`Release / <repo>:release`) that the old dropdown passed stays accepted by `manual_job_key` for scripts that still send it.
  - acceptance criteria: tests for a job with no inputs, with text, default, required and choice inputs; two jobs declaring an input of the same name with different descriptions each get their own; the per-job limit and its message; `${{` in a description, default or option still refused by validate.

- `verify`, the queue and the install agree with the new set of files — **gcd-d30f.3** (blocked by gcd-d30f.1)
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-cicd` (`verify_workflow`, `_workflow_text`, the report lines that name the workflows and the command to run), `templates/workflows/merge.yml` and `manual.yml` (the step that waits for earlier runs on the branch, which selects by workflow path), `install.sh` (the lines about generated workflows, lines 24 to 34 and the regenerate step), `tests/`, `tests/bats/` if `install.sh` has bats tests
  - shape: `verify` compares every expected manual workflow whole and names each file that is missing, stale or left over (including the old single `git-cicd-manual.yml`), with the one command to run; CI fails the verdict the same way. The one-at-a-time wait selects earlier runs of `git-cicd-merge.yml` and of every `git-cicd-manual-*.yml` on the branch (and the old `git-cicd-manual.yml`, for a run still queued across an upgrade). An install or upgrade of git-cicd regenerates the workflows as it does today, so the install pull request of this version arrives with the per-job files and without the single one. This repository's own workflows are regenerated and committed.
  - acceptance criteria: tests of `verify` for a missing per-job file, a stale one, a leftover one and the leftover single file; a test that the wait's selection matches `git-cicd-manual-<job>.yml` and not another repository workflow; an install test that upgrading a scratch repository from 0.4.2 leaves exactly the expected files; on this unit's own pull request `Upgrade Check` passes (it upgrades a scratch repository from each baseline to this commit and runs `verify`).

- The documents say how a manual run is started now — **gcd-d30f.4** (blocked by gcd-d30f.1, .2, .3)
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `README.md` (the sections on manual runs, the generated workflows, `manual_role`, inputs, and upgrading), `AGENTS.md`, `CHANGELOG.md`, `git-host.requires.json` only if what git-cicd requires of its host changes (it should not)
  - shape: The README shows the list of workflows a repository gets (one per trigger, and one per manual job), how to start a job by hand (pick the workflow named for the job, fill in its own fields) and how a script starts one (the workflow file per job; the old way of naming one workflow and passing a `job` value no longer exists, and what to change). The upgrade note says the old `git-cicd-manual.yml` is removed by `generate` and that the install pull request carries the change. The CHANGELOG entry goes under the unreleased section and marks this as a change a script that starts manual runs must follow.
  - acceptance criteria: the README sections exist and no text describes a job dropdown; a test that reads the README (if the repository has such tests) is updated.

## Acceptance criteria

- Each job that allows a manual run has its own generated workflow, named for the job, whose form holds only that job's inputs; a job with `"manual": false` has none; no form has a job dropdown.
- `generate` adds and removes the files as the config changes and removes the old single workflow; `verify` names every file that is missing, stale or left over.
- A repository on git-cicd 0.4.2 upgrades cleanly: the upgrade check passes on the pull request.
- `manual_role`, the row names, the grouping of runner jobs and the one-at-a-time rule keep their meaning.
- `Unit Tests`, `Vendor Check` and `Upgrade Check` are green on the unit's pull request; coverage is at 99%.

## Out of scope

- A setting that keeps the single Manual workflow.
- Changing which jobs allow manual runs in any repository's config, or adding jobs.
- Starting a job in another repository (the plan's roll-out job, in git-dev).
- Moving the runner-specific parts of `git-cicd` behind one named place in the code.

## Refinement decisions

- **The `job` dropdown is removed in the generation issue, the form semantics in the form issue** (gcd-d30f.1, gcd-d30f.2): gcd-d30f.1 renders each per-job file with its job fixed and the form restricted to that job's inputs; gcd-d30f.2 removes cross-job field sharing, the "used by these jobs" notes, makes the limit per job and unreserves `job`. Reason: the first deliverable already says each file carries "its form" and no form value selects the job, so the dropdown cannot survive it.
- **Every issue whose change alters generated output regenerates and commits this repository's workflows** (gcd-d30f.1, gcd-d30f.2, gcd-d30f.3). Reason: the verdict fails while committed workflows disagree with `generate`, so each pull request must stay green on its own.
- **gcd-d30f.1 may carry the minimal wait-selection change if needed** (gcd-d30f.1, gcd-d30f.3): if per-job files land before the queue's path selection is updated, the one-at-a-time rule would silently break; gcd-d30f.3 owns the final selection and its tests. Reason: the one-at-a-time rule "still holds" is not to be reopened.
- **`job` is no longer a reserved input name unless the template still needs it; the per-job limit stays 25** (gcd-d30f.2). Reason: the doc allows unreserving when the template no longer has a `job` field; GitHub's 25-input cap per workflow is the only constraint once no `job` field is counted.
- **The wait matches by exact `git-cicd-merge.yml`/`git-cicd-manual.yml` or prefix `git-cicd-manual-` + suffix `.yml` with no `/`** (gcd-d30f.3). Reason: it must match every per-job file and no other workflow; `<job>` is a validated word.
- **The upgrade-from-0.4.2 test goes in the existing install suites (`tests/test_install.py`, `tests/bats/install.bats`)** (gcd-d30f.3). Reason: following existing test patterns.
- **The changelog entry is written by hand under `[Unreleased]`, no `git-semver bump`** (gcd-d30f.4). Reason: `VERSION` stays 0.4.2 on the integration branch; the integration PR into `main` bumps once.
- **Dependencies: .2 and .3 blocked by .1; .4 blocked by .1, .2, .3** (all). Reason: the form and verify work build on the per-job files; docs describe the finished behaviour.
