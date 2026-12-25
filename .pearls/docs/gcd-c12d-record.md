# gcd-c12d: git-cicd, the runner and the host are files of their own

The record of gcd-c12d. Version: git-cicd 0.21.0. Requirement 4 was met far inside its bound, so the adapters moved.

## The layout, and why

| File | What |
|---|---|
| `git-cicd/git-cicd` | the core, which names no platform |
| `git-cicd/runners/github-actions.py` | the runner's adapter |
| `git-cicd/runners/github-actions/{open,merge,cron,manual}.yml` | its workflow templates, moved from `git-cicd/templates/workflows/` unchanged |
| `git-cicd/hosts/github.com.py` | the host's adapter |

- An install has the same paths under `.vendored/pkg/git-cicd/`, so one rule finds an adapter everywhere.
- A file's name is the adapter's name, the same two names the tables `RUNNERS` and `HOSTS` had. A host's is the host in a
  repository's address, so the address alone finds the file and no list or field in the file has to say it.
- `-` and `.` cannot be in a Python module's name. That is no loss: the loader runs a file by its path, and `import` of
  an adapter is what must not happen.
- The templates are in the directory named like the runner's file, so another runner brings its own beside its file.

## Line counts

| File | Before | After |
|---|---|---|
| `git-cicd/git-cicd` | 6,285 | 4,674 |
| `runners/github-actions.py` | 889 (a section) | 895 |
| `hosts/github.com.py` | 815 (a section) | 823 |

The core lost both sections and gained the loader. The interface was a comment block and is now a table.

## Requirement 4: what crossed the line

| Helper of the core | Count |
|---|---|
| that had to be passed in as a new argument | none |
| that had to move into an adapter | none |
| that had to be duplicated | none (0 lines) |

The sections already used no name of the core; a test held that. What an adapter needs it was given before, and is given
the same way now: `files` gets the function that names a row, `earlier_runs` the function that reads the host, `read_fact`
the function that matches a glob, and each host function its token.

The moved code is the text it was, but for these:

| Where | Change |
|---|---|
| both | the section's comment is the file's docstring; the imports of the standard library it uses (runner 4, host 7) |
| both | `RUNNERS["github-actions"] = {` and `HOSTS[GITHUB_HOST] = {` are `ADAPTER = {` |
| runner | `TEMPLATE_DIR` is the directory named like the file; `template_text` joins to it; two comments name the new place |
| runner | `words()["templates"]` is `runners/github-actions/*.yml` |

## How an adapter is found and loaded

- **Found**: `adapter_directory(kind)` is `runners/` or `hosts/` in the directory of the running `git-cicd` file, links
  resolved. From an install that is `.vendored/pkg/git-cicd/`; from a source checkout `git-cicd/`. Nothing tells the two
  apart, and a checkout needs no step first.
- **Chosen**, as before: the runner is the one that is there; the host is the one in the repository's address. An address
  without a host, or with an unknown one, gets the first host for the form of a status and of git's credentials, and is
  refused by what needs the host itself. "First" was the order of registration and is now the order of names; with one host
  it is the same one.
- **Loaded**: `load_adapter(kind, name)`, once per process. It reads the file, runs it, takes its `ADAPTER` and compares
  that with `INTERFACE`. The text is run directly and not imported, because an import writes `__pycache__/` into the
  directory the repository commits.
- The runner that was loaded stays the one in use for the process: a job such as `update-vendored` replaces the installed
  files while git-cicd runs it. When everything was one file that was so by itself.
- **Refused**, one line and exit 2: a name without a file (with the adapters installed), a file that cannot be run, one
  without `ADAPTER`, and one that lacks a function, has one the interface does not name, or has something there that is
  no function.

One decision the issue leaves open: **two runners side by side are refused.** Nothing in a repository says which one it
uses, and taking the first by name would let a new file change every repository's runner. When git-cicd ships a second
runner, how a repository chooses is a decision for the owner.

## What a reader can see change

One line of `generate --help` and `verify --help` (and `docs/cli.md`): the templates are at `runners/github-actions/*.yml`,
where they now are; the same path is in the error for a missing template. The `--help` of the other commands is the same
text as before, compared command by command. The generated workflows are byte for byte the same: the
fixtures `workflows-0.13.2.json` and `workflows-0.17.1.json` pass unedited.

## Requirement 5: a new platform is a new file

`git-cicd/tests/stand_ins/runners/stand-in.py` and `git-cicd/tests/stand_ins/hosts/forge.example.py` are the two stand-ins.
`tests/test_adapters.py` installs git-cicd into a scratch repository, puts the runner in place of the one there and the host
beside the other, checks that `git-cicd` is byte for byte the package's, and runs the tool as a command:

- `test_a_stand_in_carries_a_run`: `validate`, `generate`, `verify`, `decide`, `run-jobs`, `run-job`, `report`,
  `post-status`, `check`;
- `test_a_stand_ins_failure_and_its_secret`: a failed job, and the runner's secret kept out of the result;
- `test_a_stand_in_is_asked_what_a_run_asks`: `post-status --pending`, `wait-turn`, `read-role`;
- `test_a_stand_in_starts_a_run_and_reads_a_fact`: `start`, and a fact of `workspace check`.

`docs/platforms.md`, "Adding a runner or a host", is those two steps.

## Requirement 6: names in the core

`test_the_core_names_neither` scans every line of `git-cicd/git-cicd`. It has no allowlist.

## The interface, as written in the core

**`runner`**

| Function | |
|---|---|
| `check_field` | given a config field whose words are the runner's (branches, manual_role, permissions, runner, runner_jobs), the object that holds it, the words an error starts with and the job's triggers, returns (errors, the field's value or default) |
| `check_jobs` | given the config, returns the errors of what cannot be written into the runner's files |
| `job_groups` | given the config and a trigger, returns the jobs that do not run on the machine that decides: [(id, [jobs sharing one])] |
| `files` | given the config, the tool's path, the repository's name and a function from a list of jobs to their row's name, returns the runner's files, [(path, text, note or None)]; raises ValueError with the reason for a name it cannot write |
| `stale_files` | given the config and the checkout, returns the runner's files there that the config does not call for: [(path, why)] |
| `manual_file` | given a job, returns the path of the file its manual run starts from |
| `row_in` | given the text of one of the runner's files, returns the row name written in it, or None |
| `hand_over` | given the config, the decision and the needed jobs that do not run on the machine that decides, hands them to the runner, when it asks |
| `summary` | given a report as Markdown, adds it to the run's page, when there is one |
| `log_group` | given a row's name, returns the line that opens its group in the log; given None, the line that closes it |
| `words` | given nothing, returns what the core's help, messages and reports need to name, by key: platform, files (path, what they are), generated, templates, outputs, summary, schedule, log_group, run, secrets (the variables kept out of reports), token (the variable that holds the run's own token) and roles |
| `this_run` | given nothing, returns the run this process is part of: the repository's address, the run's id and link, and the row of the machine it is on (repository, id, link, job); None outside a run |
| `earlier_runs` | given a run, a branch and a function that reads the host (the host's read for this repository), returns (the ids of the unfinished runs before it in the branch's queue, None), or (None, why they are unknown) |
| `output` | given a name and a value, hands it to the machine's later steps, when the runner asks |

**`host`**

| Function | |
|---|---|
| `start` | given the repository's path on the host, a job, the job's manual_file, a branch, the inputs and a token (its variable's name, its value), starts a manual run; returns (the address to watch or None, None), or (None, why it did not start) |
| `read_fact` | given a repository's address, a fact of the workspace vocabulary, its scope, a token (name, value) and a function (pattern, name) -> bool, returns (the fact's value, None), or (None, why it is unknown) |
| `status` | given whether the verdict passed (None: it is still to come), its line and the failed jobs, returns (state, description) as the host takes them |
| `credentials` | given a token's value, returns the user:password git sends |
| `read` | given the repository's path on the host, what to read of it and a token (name, value), returns (the answer, None), or (None, why there is none) |
| `set_status` | given the repository's path, a commit, the status's name, state, description and link, and a token, sets it; returns None, or why it was not set |
| `open_request` | given the repository's path, a commit and a token, returns (whether an open pull request has the commit as its head, None), or (None, why that is unknown) |
| `role` | given the repository's path, a person and a token, returns (their role there, None), or (None, why it is unknown) |

## The rest

- The small host sections of git-vendored, git-semver and git-docs are not touched; `docs/platforms.md` says where each is
  and why it stays.
- `.vendored/configs/`: the `paths` of three test jobs and git-semver's list of git-cicd's files name `runners/**` and
  `hosts/**`. The installed tool wrote the same workflows from it.
- `.vendored/manifests/git-docs.registry` has `"automerge": true`, by the owner's decision of 2026-12-24.
- `install.sh` copies every file it finds in `runners/` and `hosts/`, and names none; a package without a host's file is
  refused. So shipping a host is adding its file.
- `ci/check-upgrade --local` passed from both baselines (git-cicd 0.20.0 and the release before it) to 0.21.0, and
  `ci/check-installed-tools.sh` with the commit installed.
- `ci/check-upgrade` and `git-vendored/ci/check-install.sh` needed no change: both read the installed files from the
  manifest, not from a list of their own.
