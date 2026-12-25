# gcd-9fc6: git-cicd documents, checking only what changed since a pass

The record of gcd-9fc6. Version: git-cicd 0.21.2. Documents and tests only: no file of the tool changes.

## What was added

- `docs/check-locally.md`, "Checking only what changed since a commit that passed": the command, what decides, both cases,
  the caution, and why git-cicd keeps no record.
- `docs/what-a-run-costs.md`, "When a pull request is slow": `single` against `per-job`, with a link to "Runner jobs". Its
  bullet under "Which to choose" lost the half sentence that said the same.
- `README.md`: the table lines of the two pages name these uses.

The issue says `single` "pays one checkout and setup". The code pays one machine start and one checkout; each job's `setup`
still runs, in `run_job`, also when jobs share a machine. The page says that the start and the checkout are paid once.

## The output quoted

From a scratch repository with the tool of this commit: jobs `test-api` (`paths` `api/**`) and `test-web` (`web/**`), both
on `main`, `needs_nothing` `docs/**`; a branch whose first commit changed `api/` and `web/`, then a commit under `docs/`,
then one under `web/`. The page leaves out lines at `...`.

| Command | Last line |
|---|---|
| `check` at the first commit | `PASSED - 2 of 2 jobs needed, 2 passed` |
| `check` at the second | `PASSED - 2 of 2 jobs needed, 2 passed`: both ran again |
| `check --base <first>` at the second | `PASSED - nothing was run: only needs_nothing files changed (run with --force to run them anyway)` |
| `check --base <second>` at the third | `PASSED - 1 of 2 jobs needed, 1 passed`: `test-web` |

## Seen in the tool's output, not changed

- The base is printed as a commit in the decision's lines (`base 8a1b795..., head 681a6ac...`), but nothing says it was
  given with `--base`. The report and the verdict line do not name it: a `PASSED` read alone does not show that it covers
  an increment only. `--any-target` and `--force` do leave a note in the report.
- `1 changed files` and `1 changed file match paths` are not grammatical.

## "host" and "runner"

All of `git-cicd/docs/` was searched for both words and each use compared with `docs/platforms.md`: the runner runs the
jobs, the host is where the repository lives. Changed:

| Page | Was | Is |
|---|---|---|
| `check-locally.md` | the verdict is not the host's | the verdict is not the runner's |
| `check-locally.md` | gets no verdict from the host | gets no verdict from the runner |
| `check-locally.md` | the host runs it (a job whose secret is not set here) | the runner runs it |
| `check-locally.md` | The host ignores the field (`secrets_optional_locally`) | The runner ignores the field |
| `report.md` | Before the host has created the run | Before the runner has created the run |

No use of "runner" was found where the host is meant. Left as they are: "From the host's page" and "when the host gives
one" in `start.md`, since starting a run is the host adapter's; "What the host must provide" in `installing.md`, which are
settings the host adapter reads; `cli.md`, which is the `--help` text.

## The tests behind each claim

In `git-cicd/tests/`:

| Claim | Test |
|---|---|
| `--base` after a commit that needs nothing runs no job and passes; after one in one job's `paths`, that job and no other | `test_check.py::test_base_checks_only_what_changed_since_that_commit` (new); the second half also `test_explicit_base_and_head` |
| without `--base` the branch's jobs run each time; no record is kept | the same new test |
| a failure from before the base is not seen | `test_check.py::test_base_does_not_see_a_failure_from_before_it` (new) |
| `single` runs the jobs that declare nothing in one runner job, the others in their own | `test_fold.py::test_runner_jobs_of_each_kind_of_config`, `test_groups.py::test_two_jobs_declaring_the_same_secret_share_one_runner_job` |
| `per-job` gives each job a machine and checkout of its own, waiting only for the decision | `test_runner_jobs.py::test_each_job_has_its_own_runner_job`, `test_each_runner_job_waits_only_for_the_decision` |

No existing test ran `check --base` without `--job` after a commit that needs nothing, on a branch with a change before it;
so one was added.
