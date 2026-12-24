# Where GitHub is assumed

git-cicd decides, runs and reports the same way anywhere. Two things around it differ from place to place, and each is
behind one adapter, a marked section of the file `git-cicd`:

- the **runner** runs the jobs. Today: GitHub Actions;
- the **host** is where the repository lives. Today: GitHub.

Everything else is the core. It names neither and calls an adapter only through the functions below; a test fails when
GitHub is named outside the two sections.

## What each adapter owns

| Runner adapter | Host adapter |
|---|---|
| the generated files: where they are, their language, their templates | the API: starting a run, reading settings |
| the limits its syntax puts on a config | the commit status: its states, and 140 characters of text |
| which jobs share a machine | what a run asks: open pull requests of a commit, a person's role; the user name a token goes with in git over https |
| a step's outputs, the run's summary page, log groups, which run this is and which runs are before it | the form of a repository's address |
| the name of its own token, kept out of reports | the permissions a token needs ([per fact](host-facts.md)) |

## What a new one provides

A mapping from these names to plain functions, registered in the table `RUNNERS` or `HOSTS`. An adapter is given all it
needs as arguments and reads nothing else of git-cicd.

**A runner:**

| Function | What it does |
|---|---|
| `check_field` | checks a config field whose words are the runner's, and gives its default |
| `check_jobs` | the errors of jobs that cannot be written into its files |
| `job_groups` | the jobs that do not run on the machine that decides, by the machine they share |
| `files` | the files to generate: path, text and a note |
| `stale_files` | the files in the checkout that the config no longer calls for |
| `manual_file` | the file a job's manual run starts from |
| `row_in` | the row name written in one of its files |
| `hand_over` | hands the decision to the jobs on other machines |
| `summary` | adds the report to the run's page |
| `log_group` | the lines that open and close a group in the log |
| `words` | the names that help, messages and reports show |
| `this_run` | the run a step is part of: repository, id, link, runner job |
| `earlier_runs` | the unfinished runs before it in the branch's queue |
| `output` | hands one value to the later steps |

Its generated files run the tool's commands: `decide`, `run-jobs`, `run-job`, `verify` and `report`, and three that ask
the host with the run's own token: `post-status` (the verdict's status), `wait-turn` (the queue) and `read-role` (who
started a manual run). They also pass a manual run's form (`CICD_MANUAL_FORM`) and who started it (`CICD_ACTOR`,
`CICD_ACTOR_ROLE`).

**A host:**

| Function | What it does |
|---|---|
| `start` | starts a job's manual run |
| `read_fact` | reads one [fact](workspace.md) of a repository, or says why it is unknown |
| `status` | a verdict as a commit status: state and description |
| `credentials` | a token as the `user:password` git sends |
| `read` | one answer of its API about a repository, for the runner's `earlier_runs` |
| `set_status` | sets a commit status |
| `open_request` | whether an open pull request has a commit as its head |
| `role` | a person's role in a repository |

The host is chosen by the repository's address. `start`, `workspace check` and the three commands above refuse an
address no adapter knows. A status's text and git's credentials take GitHub's form there. One runner is registered, and
it is the one in use.

## Config words that are the runner's

| Field | What GitHub Actions decides about it |
|---|---|
| [`permissions`](secrets-and-permissions.md) | the scopes, the levels, and each trigger's default |
| [`runner`](workflows.md#the-runner) | the machine labels, and the default `ubuntu-latest` |
| [`manual_role`](start.md#who-may-start-one) | the roles |
| [`runner_jobs`](workflows.md#runner-jobs) | how jobs are spread over runner jobs |
| [`branches`](workflows.md#branch-filters) | the patterns its branch filter cannot take |
| [`inputs`](inputs.md) | at most 25, and no `${{` in what its form shows |

## What the generated workflows depend on

A runner's machine needs Python 3.11 or later and git. The rest is in the workflow templates, not in the tool:

| Dependency | Used for |
|---|---|
| `actions/checkout` | the checkout |
| `actions/upload-artifact`, `actions/download-artifact` | carrying results to the runner job that reports |
| GitHub's contexts, `GITHUB_TOKEN`, `RUNNER_TEMP` | the facts of the event, the token, temporary files |

## Outside the tool

- git-vendored, which git-cicd is installed by and so cannot be called from it, has a host adapter of its own, in the
  same form: a marked section of `.vendored/install`, registered in a table `HOSTS`, with its functions listed above
  it. It holds what `owner/repo` stands for, the form of a token, the change request and its auto-merge, the author of
  the commits, the variables of a run, and the form an error takes in its log. `.vendored/check` and `.vendored/remove`
  use the same section, and a test fails when GitHub is named outside it.
- git-semver has one too, in the same form, in the file `git-semver`: the form of a token and the git config key it goes
  under, the name its commits and tags are made in, the release page of a tag, and the form an error takes in a run's
  log. What a run is for it reads from git-cicd's `CICD_*` variables. A host without release pages leaves those two
  functions out, and gets tags only.
- `gh`, GitHub's command line, is still needed for two things in the four packages:
  - git-vendored's `.vendored/install --pr` and `.vendored/remove --pr` open and update their pull request with it, in that section only, and
    so do the jobs `update-vendored` and `remove-vendored` that run them;
  - `git-semver release` makes the release page of a tag with it, in that section only. The tag itself needs git alone.
- Installing a package takes git and a checkout: its `install.sh` copies its files from the checkout git-vendored hands
  it.
- git-docs has the smallest one, in the same form, in the file `git-docs`: the form of a token, and the empty file GitHub
  wants on a branch it serves as pages ([its page](../../git-docs/docs/publishing.md#what-is-particular-to-a-host)).
