# gt-77bd: runner_branches; --any-target goes

git-cicd 0.37.0.

## Choices the brief left open

- **The triggers it applies to: `open` and `merge`.** "The runner acts for these targets" is read as: a change goes into
  one of them, by a change request or by a push. A job on `cron` names the branches it runs on and a manual run is
  started on a branch by a person, so neither has a target to narrow. The schema's description says so.
- **The setting is asked before the job's own branches.** For a target outside it every job of the trigger has the one
  reason, which names the setting. A job of another trigger keeps `not an open job`.
- **The filter of a workflow** is the jobs' branches when the setting lists each of them, else the setting's patterns.
  So jobs for `main` with `["main", "plan/*"]` start nothing for `plan/x`, and jobs for `**` with `["main"]` start for
  `main` only. It never leaves out a target a job would run for. It may start for one of the setting's targets that no
  job names: the exact overlap of two patterns would need a matcher in the adapter, and the decision is right all the
  same.
- **A pattern GitHub's filter reads otherwise** (`v?`) makes the workflow start for every branch, as one of a job does,
  and `generate` names it. A pattern with `${{` is refused, as one of a job is.
- **`validate` said nothing of stale workflows; only `verify` and the report did.** It now prints the report's own line,
  for any cause, and still exits 0: the config is valid, and it is changed before `generate` is run. A copy of git-cicd
  that is outside the repository says nothing, since the workflows name the installed one.
- **`check` hands the decision the config without the setting.** No option or parameter tells the two apart.
- A local check for a target the runner does not act for carries no note, as the brief has it for a job's branches.

## What each new part is for

- `runner_branches`: the brief's public name; there is no other.
- `rule_not_the_runners_branch`: the decision for a run that starts all the same. Without it a job for every branch runs
  on the runner for a target outside the setting.
- `named_branches` (adapter): the patterns a trigger's filter is made from. The filter and the check of what can be
  written into it both need them; without it they are collected twice.

Gone: the option `--any-target`, `any_target` of `Run`, `decide` and `check`, its note, and the separate last line for a
check where no job is for the target.

## This repository

It does not set `runner_branches`. Its config rendered by git-cicd as it was and as it is now gives the same 8 workflow
files, byte for byte.

## A real run

A scratch repository with the tool copied in:

```json
{
  "runner_branches": ["main"],
  "jobs": {
    "test": {"on": ["open"], "branches": ["**"], "steps": ["ci/test.sh"]},
    "contract": {"on": ["open"], "branches": ["main"], "steps": ["ci/contract.sh"]}
  }
}
```

The local check against a plan's branch:

```text
$ git-cicd check --target plan/x --result r.json
git-cicd check: target plan/x (from the --target argument; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target plan/x, source unit
  base 9a7a4257974096607a5ca4beb15adb6660ca235f, head 77872c79b62a8001f6fb37d7fc4274203d825298
  1 changed file
  test: needed (src/a is in no job's paths and not in needs_nothing)
  contract: not needed (target plan/x does not match branches (main))
==> git-cicd: job test: step 1/1 ci/test.sh
test ran

git-cicd report: web at 77872c7 (the change under test; a version below is its owner's last release)
  Test / web:test          passed  0.0s
    Test / web:test:test.sh  passed  0.0s
  Contract / web:contract  not needed (target plan/x does not match branches (main))
workflows match config
PASSED - 1 of 2 jobs needed, 1 passed
```

In `r.json`, `notes` is empty and `contract` has `"reason": "target plan/x does not match branches (main)"`.

The trigger of the generated `git-cicd-open.yml`:

```yaml
on:
  pull_request:
    types: [opened, synchronize, reopened]
    branches: ['main']
```

The runner's decision for the same change, were it to start:

```text
$ git-cicd decide --trigger=open --target=plan/x --source=unit --base=main --head=HEAD
  test: not needed (target plan/x does not match runner_branches (main))
  contract: not needed (target plan/x does not match runner_branches (main))
```

`validate` after the setting is added, before `generate`:

```text
config ok: 2 jobs
workflows do not match config: run .vendored/pkg/git-cicd/git-cicd generate
```
