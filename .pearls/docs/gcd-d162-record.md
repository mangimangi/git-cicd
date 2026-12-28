# gcd-d162: a tool writes its own reference pages

The record of gcd-d162. Versions: git-cicd 0.25.0, git-vendored 0.14.0, git-semver 0.13.0, git-docs 0.3.0. "Before" is
the target branch, 631ea13.

## The command

`<tool> pages <directory>`, in all four. The name says what comes out, in the word git-docs uses for what a step writes,
and it collides with no command, vendor or option there was.

| Tool | Command |
|---|---|
| git-cicd | `git-cicd pages <directory>`, and `git-cicd jobs-page <jobs file> <directory>` |
| git-semver | `git-semver pages <directory>` |
| git-docs | `git-docs pages <directory>` |
| git-vendored | `.vendored/audit pages <directory>` (`git-vendored/templates/audit` in the source) |

git-vendored has no one program, and a new script is the owner's decision (rule 2), so the command went into one of the
six there are. `install` and `remove` take a vendor's name, which `pages` could be; `check` is what guards a pull
request; `audit` took no argument. **The owner may prefer another home**: a program `git-vendored` would make the four
read the same.

The help is laid out for 80 columns without colours whatever the terminal is. The same input gives the same bytes on one
version of Python; argparse words its layout differently between minor versions, as it did for the committed `cli.md`.

## The pages

Written from this commit. "First line" is the first under the heading.

| Page | Lines | Name | First line |
|---|---|---|---|
| `git-cicd-commands.md` | 722 | git-cicd commands | usage: git-cicd [-h] COMMAND ... |
| `git-cicd-facts-github-com.md` | 37 | The facts read from github.com | Each fact is read with requests to the REST API, and one fixed GraphQL query for |
| `git-cicd-jobs.md` | 22 | The jobs of git-cicd | What each job asks for, as its file declares it. An include line of a repository's config takes a job and may  |
| `git-cicd-report.md` | 65 | Outcomes and notes of a report | / Outcome / Meaning / |
| `git-cicd-rules.md` | 35 | The rules that decide a job | On each trigger the rules below are asked in this order, for every job. The first that holds decides the job,  |
| `git-docs-commands.md` | 162 | git-docs commands | usage: git-docs [-h] COMMAND ... |
| `git-docs-jobs.md` | 23 | The jobs of git-docs | What each job asks for, as its file declares it. An include line of a repository's config takes a job and may  |
| `git-semver-commands.md` | 400 | git-semver commands | usage: git-semver [-h] [--config CONFIG] |
| `git-semver-jobs.md` | 37 | The jobs of git-semver | What each job asks for, as its file declares it. An include line of a repository's config takes a job and may  |
| `git-vendored-commands.md` | 251 | git-vendored commands | usage: install [-h] [--version VERSION] [--force] [--pr] [--name NAME] |
| `git-vendored-jobs.md` | 58 | The jobs of git-vendored | What each job asks for, as its file declares it. An include line of a repository's config takes a job and may  |

Where each comes from in git-cicd:

- **Rules**: the docstrings of the functions in `RULES`, which `decide` walks (`decide_jobs`). `test_decide.py` is
  unchanged and passes. `test_pages.py` has a case per rule in the order of the list, and swaps each two neighbours to see
  that `decide` then answers otherwise. Rule 6 (the change is not known) shares no run with its neighbours, so there only
  the comparison with the order of the cases fails.
- **Outcomes and notes**: the tables `OUTCOMES` and `NOTES`, which the report is made from. The fields of
  `check --result` are described beside `check_result`, and a test compares them with a result.
- **Host facts**: the docstring of each reader in `hosts/github.com.py` and the table `GITHUB_NEEDS`, handed over by a new
  function of the interface, `facts`. An adapter without it is refused, as for any function of `INTERFACE`.

No piece of 2 was left hand-written for a change of behaviour.

## The rules as printed

    # The rules that decide a job

    On each trigger the rules below are asked in this order, for every job. The first that holds decides the job, and its reason is in the report.

    The changed files are `git diff --name-only --no-renames BASE...HEAD`: what the branch changed since it left its base. Both paths of a rename count.

    ## On `open` and `merge`

    1. **Not needed** when its `on` does not name the trigger.
    2. **Not needed** when none of its `branches` matches the branch the change goes into. `check --any-target` leaves this rule out.
    3. **Needed** when the config changed.
    4. **Needed** when its `setup` or the file of one of its `steps` changed.
    5. **Needed** when an `include` line takes it from a file, and that file changed.
    6. **Needed** when what changed is not known: the diff cannot be computed (a push that created the branch, a base that is not a commit here), or it is empty.
    7. **Needed** when a changed file is in no job's `paths` and not in `needs_nothing`: nothing says that the file does not matter, so every job is needed.
    8. **Needed** when a changed file matches its `paths`, also a file that `needs_nothing` matches: the job's `paths` win, and the reason says so.
    9. **Not needed** when `needs_nothing` matches every changed file.
    10. **Needed** when it has no `paths`: any other change affects it.
    11. **Not needed** otherwise: it has `paths`, and no changed file matches them.

    ## On `cron`

    1. **Not needed** when its `on` does not name `cron`.
    2. **Not needed** when its `cron` is another schedule than the one that fired.
    3. **Needed** otherwise, on the head of each of its `branches`; what changed does not matter. A branch that does not exist fails the run.

    ## On `manual`

    1. **Not needed** when another job was started.
    2. **Not needed** when the run is refused, which also fails the verdict: the role of the person who started it is below the config's `manual_role` or cannot be read, the job has `"manual": false`, none of its `branches` matches the branch, or an input is missing or is not one of its `choices`.
    3. **Needed** otherwise; what changed does not matter.

## The documents removed and cut

| Document | Before | After | What went |
|---|---|---|---|
| `git-cicd/docs/cli.md` | 661 | 0 | removed: `git-cicd pages` |
| `git-vendored/docs/cli.md` | 240 | 0 | removed: `.vendored/audit pages` |
| `git-semver/docs/cli.md` | 372 | 0 | removed: `git-semver pages` |
| `git-docs/docs/cli.md` | 135 | 0 | removed: `git-docs pages` |
| `git-cicd/docs/host-facts.md` | 60 | 0 | removed: the tables are the facts page; what "unknown" means is in `workspace.md` |
| `git-cicd/docs/when-a-job-runs.md` | 80 | 30 | the triggers, the list of rules, the worked example; why the rules are so stays |
| `git-cicd/docs/report.md` | 79 | 59 | the outcomes, the notes, the verdict's table |
| `git-cicd/docs/check-locally.md` | 249 | 90 | the options, the exit status, the fields of the result, five worked outputs |
| `git-cicd/docs/workspace.md` | 157 | 142 | the usage of `check` and `list`, the exit codes |
| `git-cicd/docs/start.md` | 80 | 69 | the options and exit status of `start` |
| `git-cicd/docs/config.md` | 60 | 56 | the worked error of `validate` |
| `git-cicd/docs/include.md` | 98 | 99 | the table of the shipped job; new is a section on `jobs-page` |
| `git-cicd/README.md` | 82 | 58 | the smallest config and the first run, moved to `docs/getting-started.md` |
| `git-cicd/docs/getting-started.md` | 0 | 53 | new, moved from the README, with the one generated output |
| `git-semver/docs/jobs.md` | 31 | 29 | the table of the jobs |
| `git-vendored/docs/jobs.md` | 62 | 56 | the table of the jobs, the inputs and exit status of `update-vendored-workspace` |
| `git-docs/docs/publishing.md` | 58 | 55 | the table of the job |
| `git-vendored/docs/protection.md` | 53 | 50 | the table of `check`'s options |
| `git-semver/docs/bumping.md` | 61 | 58 | the table of `check-bump`'s options |
| `git-docs/docs/site.md` | 91 | 102 | nothing; new is how a tool writes its own pages |
| `AGENTS.md` | 107 | 121 | nothing; new is "Where the facts are" |

The four tests `test_cli_md.py` are gone with the files they kept current; `test_pages.py` of each package has their
check of FILES and EXIT STATUS.

The worked examples of `when-a-job-runs.md`, `check-locally.md`, `report.md` and `config.md` are gone. The one that stays is
the first run in `git-cicd/docs/getting-started.md`: `tests/test_first_run.py` runs the page's commands in a scratch
repository with the page's config, and fails when the output differs (`FIRST_RUN_WRITE=1` writes it). The commit's id and
the times, which differ on every run, are fixed there.

## The site

`steps` as it is runs a command with arguments, so `build` has not changed: the config lists the four `pages` and
`jobs-page` for each package's `templates/jobs.json`. The installed git-docs 0.2.0 and the source gave the same bytes for
this repository.

| A reader finds | Where |
|---|---|
| a package's schemas, jobs, files, variables, host requirements, documents | `<package>/index.html`, as before |
| the commands of a package, once | `pages/<package>-commands.html` |
| the jobs of a package | `pages/<package>-jobs.html`, and still on the package's page |
| the rules, the report, the facts | `pages/git-cicd-rules.html`, `git-cicd-report.html`, `git-cicd-facts-github-com.html` |

The eleven pages are linked from the front page, under "Shared", where `steps` puts them. A package's page does not link to
them, and a document names them in words, since a link from a document to a step's page is not possible yet. The front
page's counts no longer count commands.

`publish-docs` runs on a change of the tools too now: its `paths` name the programs, the adapters and `templates/**`.

## Left hand-written, and why

- **READMEs, getting started, the guides, `platforms.md`**: why and how.
- **`when-a-job-runs.md`**: why a job runs that did not seem concerned, and how to keep an update quiet.
- **`report.md`**: which status to wait on, the rows' names, where the report is.
- **`workspace.md`**: the outcomes of a statement (`met`, `differs`, `unknown`, `conflict`) and the JSON of `--json`. No
  table in the code says what they mean, and the issue names the outcomes of a job.
- **`workflows.md`, `scripts.md`, `secrets-and-permissions.md`, `what-a-run-costs.md`**: what each workflow does, a
  script's variables, a trigger's default permissions. The code has them, in the runner's adapter and templates, but
  no text a page could be made of. They are the next candidates.
- **git-semver's `releasing.md` and `bumping.md`**: what `release` and `check-bump` do in each case.
- **The include lines in the `jobs.md` pages**: what to copy, not what the file says.

## Redundant in the contract files

- **`commands` is gone from all four.** It named `docs/cli.md`. The field is optional, so nothing else had to change. In
  git-docs `commands` of `contract.schema`, `read_cli_md`, `read_commands`, `render_commands` and
  `subcommand_descriptions` now serve no contract of this repository.
- **`jobs`**: the renderer writes the same from the same file. The package's page still shows it, so the jobs are there
  twice until the next unit; `read_jobs_file`, `job_pills` and `render_jobs` go with it.
- **`requires`**: the format is git-cicd's, and git-docs reads it with code of its own (`read_requires`,
  `render_requires`).
- **`files` and `env`** repeat in part what each command's FILES section says.
