# gcd-047f: the workflow templates call the tool for every host act

The record of gcd-047f. Version 0.18.0. `git-cicd/git-cicd`: 7,737 lines before, 8,066 after.

## The commands added

Three. Like `decide`, `run-jobs` and `report` they are the generated workflows' own steps, and `--help` and
`docs/cli.md` say so.

| Command | Act | Adapter functions |
|---|---|---|
| `post-status --trigger T (--head SHA or --decisions FILE) (--pending or --verdict FILE)` | marks the verdict pending, or posts what `report --verdict-out` wrote; holds the rule "an open pull request with this head owns the status", once | host: `status`, `open_request`, `set_status` |
| `wait-turn --branch NAME` | waits for earlier merge and manual runs on the branch, asking every 20 seconds | runner: `earlier_runs`, through the host's `read` |
| `read-role` | reads the role of `CICD_ACTOR` and hands it to the next step | host: `role`; runner: `output` |

All three learn which run they are in from the runner's `this_run`, and read no config, so an invalid config still
gets a status. A failed request is exit 1 and one line, with the token's value taken out.

- Pending and final are one command because they differ in the text only; the commit, the rule and the request are
  the same. On `cron` it takes the heads from the decisions file.
- `earlier_runs` is the runner's because the runs and their workflow files are. It sends no request itself: the core
  hands it the host's `read`, so there is still one HTTP client.
- `status`, which gave the words for a verdict, now also gives them for one still to come.

## Lines of each template

| Template | Before | After |
|---|---|---|
| `open.yml` | 402 | 200 |
| `merge.yml` | 417 | 194 |
| `cron.yml` | 410 | 182 |
| `manual.yml` | 453 | 205 |
| Together | 1,682 | 781 |

About 170 lines of each header are gone; most narrated the tool. What a reader of the file needs stayed; the reasons that were only
there are now beside their step or in `docs/workflows.md`.

## What moved: the pending mark, and a failed checkout

- **Pending** is set just after the checkout, no longer before it (on `cron` after the decision, as before).
- **Merge and manual runs check out twice.** The wait needs the tool, so a checkout must come before it. But the jobs
  must see what earlier runs of the queue pushed: a release reads the tags. So the first checkout is a shallow one that
  only brings the tool, and the full one stays where it was, after the wait. `actions/checkout@v4` deepens an existing
  shallow checkout (`--unshallow` in its `git-command-manager.ts`, read on 2026-12-24); a real run is still to prove it.
- **When the checkout failed** there is no tool. The step "Post the verdict" still runs (`if: always()`), Python does
  not find the file, and the step fails. Nothing was added for this. The job is red, and the status is:
  - absent, when the first checkout failed (`open`, `merge`, manual, `cron`);
  - pending, or failed when the tool of the first checkout is still there, when the second one of a merge or manual
    run failed;
  - pending, when the checkout of the report job failed.

  None of these is a pass, and `docs/report.md` already says to read an absent status as a pending one.

**The role.** `read-role` fails when the role cannot be read, and its step has `continue-on-error`. The next step then
gets no role and refuses the run with the same reason as before.

**An older pull request.** On `open` GitHub takes the workflow from the merge of head and target, and the checkout is
the head. A branch made before the update therefore meets the new workflow with the old tool. Its run is red and its
status absent until the target is merged into it. It fails closed; the changelog says it under "Upgrading".

## Which step gets which token

Always the run's own `github.token`, as `GITHUB_TOKEN` in the `env` of that step (it was `GH_TOKEN`). No secret of the
repository goes to any of these steps, and no step that had no token has one now. The jobs' steps ("Run the config's
jobs", "Run <job>") had it and keep it.

| Trigger | Steps given it for a host act | What the token may do there |
|---|---|---|
| `open` | pending, post (in `decide`, or in the report job) | read contents, write statuses; read only for a fork |
| `merge` | pending, wait, post | `decide`: write contents, pull requests and statuses, read actions. Report job: write statuses, read contents and pull requests |
| manual | pending, wait, role, post | as `merge` |
| `cron` | pending, post | as `merge`, without actions |

Why handing it to the tool, code of the checked-out commit, gives nothing new:

- **`merge` and manual:** the workflow file and the tool are of the same commit, `github.sha`. Who can change the tool
  there can change the file, and with it every step and the job's `permissions`.
- **`cron`:** both are of the default branch's head. The steps run the tool of the first checkout, never the one of
  another branch.
- **`open`:** the tool is the head's, the file is the merge of head and target. A pull request's change of the file is
  in that merge. A fork's token can only read, whoever holds it. The event is `pull_request`, never
  `pull_request_target`, so no code of a pull request meets a token of the target.
- **On every trigger**, also for someone who may push code but not workflow files: the job already ran the tool of
  that commit (`decide`, `verify`, `report`) after `actions/checkout`, which by default leaves the same token in the
  checkout's git config. The tool could always read it.

So there is no trigger for which the condition fails.

## How it is proved

- `tests/test_run_commands.py`: every state, the pull-request rule, the wait, each role and each failure, with the
  requests answered at `http_send`. It also runs each generated step's own line, with only the `env` it is given.
- `tests/conftest.py` checks what every `generate` of the suite writes, for any config, for `gh` and `jq`.
- `tests/test_runner_jobs.py` compared the workflows with those of 0.13.2 and 0.17.1 byte for byte. It now compares them
  as YAML without how these steps are written: events, permissions, runner jobs, conditions and all other steps are
  equal.
- `tests/test_adapters.py` has no new allowlist entry.

Not proved here: a run on GitHub. The planning session takes it on this unit's pull request and on the one into `main`.
This repository's own workflows change when the release is installed.
