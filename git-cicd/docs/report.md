# The report and the verdict

## The status to wait on

**`Verdict / git-cicd:verdict` is a commit status on the change's head commit.** Require it in branch protection, and
wait on it from a script (`GET /repos/{owner}/{repo}/commits/{ref}/status`). No name in it changes with a version, and
no job's own check is a thing to require: a job that is not needed, or that shares a machine, may have none.

- A run sets it to **pending** once it has checked out, and its last step to **success** or **failure**, with the
  verdict line as its description, failed jobs first.
- It is never green for a run that was cancelled, replaced or died. It stays pending, or fails.
- Before the runner has created the run there is no status yet: treat an absent one like a pending one.
- **A pull request into a branch the [Open workflow does not start for](workflows.md#branch-filters) gets no run and no
  status.** A tool that waits must first know whether it does; `git-cicd decide` answers that offline.

On `merge`, `cron` and manual runs the status is on the commit the run is for; on `cron`, on the head of each branch.
One exception: when that commit is the head of an open pull request, the pull request's own run owns the status, and
the other run's verdict is the check of the runner job that reported.

## Rows

Every job has a row, `<name> / <owner>:<job>`, for example `Unit Tests / web:unit-tests`. `<owner>` is the
repository's name, or the `source` of the [file the job is taken from](include.md#the-file). git-cicd has three rows of
its own:

| Row | What it is |
|---|---|
| `Checks / git-cicd:run` | the first runner job: it decides, and runs the jobs that can share it |
| `Report / git-cicd:report` | the last runner job, when others ran: it collects the results and gives the verdict |
| `Verdict / git-cicd:verdict` | the commit status |

GitHub puts the workflow's name in front of a check: `Open / Checks / git-cicd:run`. Which jobs are a check of their
own, and which are rows of the report only, depends on [how they are spread over runner jobs](workflows.md#runner-jobs).

The repository's name is the config's `repository`, else the last part of `origin`'s URL, else the directory's name.
Set `repository` where a checkout's `origin` ends in another name.

## The report

It is in the job summary of the runner job that reported (open the run, then the job, then *Summary*), and `git-cicd
check` prints the same table locally. It has a line per job, a line per setup and step that ran with its time, the notes,
whether the generated workflows match the config, and the verdict. What a job's outcomes mean and every note there is are
the tool's to say: `git-cicd docs <directory>` writes them to `git-cicd-report.md`, a page of the
[documentation site](https://github.com/mangimangi/git-tools#documentation).

- **The version in a step's row**, as in `Unit Tests / web@1.4.0:unit-tests:test.sh`, is the last release of whoever owns
  the file: a vendor's recorded version, else the repository's version file. It is left out when there is none.
- **For a failed job** the report has the lines of its output that carry the failure (as pytest and bats print them) and
  the last 20. Secrets are replaced by `***`.
- **From `git-cicd check`** the notes say why a verdict is not the runner's.

The log of a runner job has one collapsible group per job, named by its row.

## The verdict

It fails when a blocking job failed or could not run, or the workflows do not match the config.

A change that needs nothing passes and says why: `PASSED - 0 of 3 jobs needed: only needs_nothing files changed`. On
`cron` there is a section and a verdict for each branch, then the run's.
