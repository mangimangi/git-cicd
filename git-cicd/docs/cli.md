# git-cicd commands

Generated from each command's `--help` by `tests/test_cli_md.py`; do not edit. Regenerate from the package directory on Python 3.11: `CLI_MD_WRITE=1 python3 -m pytest tests/test_cli_md.py`.

## git-cicd

```text
usage: git-cicd [-h] COMMAND ...

Decide which jobs a change needs, run them, report.

positional arguments:
  COMMAND
    validate   load and validate the config
    decide     decide which jobs a change needs
    run-job    run one job: setup when asked, then its steps, without a shell;
               exits 0 when it passed or is non-blocking (the report gives the
               verdict), 1 when a blocking job failed or could not run
    run-jobs   run every needed job that declares no secret and no permission
               beyond its trigger's default, one after another, each with its
               own result; none when the config's runner_jobs is per-job,
               where each job runs in a runner job of its own
    generate   write .github/workflows/git-cicd-<trigger>.yml (open, merge,
               cron) and git-cicd-manual-<job>.yml for each job that allows
               manual runs from the config, and remove every git-cicd workflow
               it does not generate
    verify     check that .github/workflows/git-cicd-<trigger>.yml (open,
               merge, cron) and git-cicd-manual-<job>.yml for each job that
               allows manual runs match what the config generates and no other
               git-cicd workflow is there
    report     one line per job with times, and one verdict
    post-status
               set the commit status Verdict / git-cicd:verdict, unless the
               trigger is not open and an open pull request has the commit as
               its head (its Open run sets it) (a step of the generated
               workflows)
    wait-turn  wait until no earlier merge or manual run on the branch is
               queued or running (a step of the generated workflows)
    read-role  read the role of the person who started a manual run
               ($CICD_ACTOR), for decide (a step of the generated workflows)
    check      decide, run the needed jobs one after another and report,
               locally (no GitHub needed)
    start      start a job's manual run in this repository or another
    workspace  check or list the repositories a workspace manages (git-
               cicd.workspace.json)
    docs       build or publish the documentation site of the config's docs
               section

options:
  -h, --help   show this help message and exit

FILES
  .vendored/configs/git-cicd.json
      the config, read and validated as a whole (--config names another)
  <include path>
      each file an include line of the config names, read from the working
      tree
  .github/workflows/git-cicd-*.yml
      the generated workflows, one per trigger and git-cicd-manual-<job>.yml
      per job with manual runs
  git-cicd.workspace.json
      the workspace file of workspace check and workspace list

EXIT STATUS
  0  the command did what it was asked
  1  what it checked failed: a blocking job, the verdict, verify, a start,
     what a run asked of the host, or a workspace difference
  2  the config is invalid (one error per line) or the command line is wrong
  3  workspace check: facts were unknown and nothing else was found
```

## git-cicd validate

```text
usage: git-cicd validate [-h] [--config CONFIG]

load and validate the config

options:
  -h, --help       show this help message and exit
  --config CONFIG  config file (default: .vendored/configs/git-cicd.json at
                   the repository root)

FILES
  .vendored/configs/git-cicd.json
      the config, read and validated as a whole (--config names another)
  <include path>
      each file an include line of the config names, read from the working
      tree

EXIT STATUS
  0  the config is valid
  2  the config is invalid (one error per line) or the command line is wrong
```

## git-cicd decide

```text
usage: git-cicd decide [-h] [--config CONFIG] --trigger
                       {open,merge,cron,manual} [--target TARGET]
                       [--source SOURCE] [--base BASE] [--head HEAD]
                       [--cron EXPR] [--job NAME] [--json]
                       [--changed-files-out PATH]

decide which jobs a change needs

options:
  -h, --help            show this help message and exit
  --config CONFIG       config file (default: .vendored/configs/git-cicd.json
                        at the repository root)
  --trigger {open,merge,cron,manual}
  --target TARGET       target branch
  --source SOURCE       source branch
  --base BASE           base commit
  --head HEAD           head commit
  --cron EXPR           with --trigger cron (and only then): the schedule that
                        fired (github.event.schedule)
  --job NAME            with --trigger manual (and only then): the job the
                        manual run is for
  --json                print the decisions as JSON
  --changed-files-out PATH
                        write the changed files, one per line, to PATH

FILES
  .vendored/configs/git-cicd.json
      the config, read and validated as a whole (--config names another)
  <include path>
      each file an include line of the config names, read from the working
      tree
  --changed-files-out PATH
      written: the changed files, one per line
  $GITHUB_OUTPUT
      appended to when set: the decision as step outputs

EXIT STATUS
  0  decided
  2  the config is invalid (one error per line) or the command line is wrong
```

## git-cicd run-job

```text
usage: git-cicd run-job [-h] [--config CONFIG] --trigger
                        {open,merge,cron,manual} --target TARGET --source
                        SOURCE --base BASE --head HEAD [--setup]
                        [--result PATH] [--log-groups]
                        JOB

run one job: setup when asked, then its steps, without a shell; exits 0 when
it passed or is non-blocking (the report gives the verdict), 1 when a blocking
job failed or could not run

positional arguments:
  JOB

options:
  -h, --help            show this help message and exit
  --config CONFIG       config file (default: .vendored/configs/git-cicd.json
                        at the repository root)
  --trigger {open,merge,cron,manual}
  --target TARGET       target branch
  --source SOURCE       source branch
  --base BASE           base commit
  --head HEAD           head commit
  --setup               run the job's setup script first
  --result PATH         write the job's result JSON to PATH
  --log-groups          put the job's output in a collapsible log group named
                        by its row (::group:: ... ::endgroup::), closed by the
                        job's result line, which is printed again after the
                        group

FILES
  .vendored/configs/git-cicd.json
      the config, read and validated as a whole (--config names another)
  <include path>
      each file an include line of the config names, read from the working
      tree
  <setup and step files>
      the files a job runs (its setup only with --setup), each without a
      shell, from the repository's root
  <version files>
      read for the version a row shows: the repository's version file
      (version_file of .vendored/configs/git-semver.json, default VERSION)
      or .vendored/manifests/<vendor>.version for a vendor's step
  --result PATH
      written: the job's result as JSON

EXIT STATUS
  0  the job passed, or failed and is not blocking
  1  a blocking job failed or could not run
  2  the config is invalid (one error per line) or the command line is wrong
```

## git-cicd run-jobs

```text
usage: git-cicd run-jobs [-h] [--config CONFIG] --decisions FILE --results DIR
                         [--setup] [--log-groups]

run every needed job that declares no secret and no permission beyond its
trigger's default, one after another, each with its own result; none when the
config's runner_jobs is per-job, where each job runs in a runner job of its
own

options:
  -h, --help        show this help message and exit
  --config CONFIG   config file (default: .vendored/configs/git-cicd.json at
                    the repository root)
  --decisions FILE  the JSON written by decide --json
  --results DIR     write each job's result JSON to DIR/git-cicd-
                    result-<key>/result.json
  --setup           run each job's setup script first
  --log-groups      put each job's output in a collapsible log group named by
                    its row (::group:: ... ::endgroup::), closed by the job's
                    result line, which is printed again after the group

FILES
  .vendored/configs/git-cicd.json
      the config, read and validated as a whole (--config names another)
  <include path>
      each file an include line of the config names, read from the working
      tree
  <setup and step files>
      the files a job runs (its setup only with --setup), each without a
      shell, from the repository's root
  <version files>
      read for the version a row shows: the repository's version file
      (version_file of .vendored/configs/git-semver.json, default VERSION)
      or .vendored/manifests/<vendor>.version for a vendor's step
  --decisions FILE
      the JSON decide --json wrote
  --results DIR
      written: DIR/git-cicd-result-<key>/result.json per job

EXIT STATUS
  0  the jobs ran, whatever their results (the report gives the verdict)
  2  the decisions cannot be read, the config is invalid or the command line
     is wrong
```

## git-cicd generate

```text
usage: git-cicd generate [-h] [--config CONFIG]

write .github/workflows/git-cicd-<trigger>.yml (open, merge, cron) and git-
cicd-manual-<job>.yml for each job that allows manual runs from the config,
and remove every git-cicd workflow it does not generate

options:
  -h, --help       show this help message and exit
  --config CONFIG  config file (default: .vendored/configs/git-cicd.json at
                   the repository root)

FILES
  .vendored/configs/git-cicd.json
      the config, read and validated as a whole (--config names another)
  <include path>
      each file an include line of the config names, read from the working
      tree
  templates/workflows/*.yml
      the workflow templates beside the tool
  .github/workflows/git-cicd-*.yml
      written; a git-cicd workflow the config does not generate is removed

EXIT STATUS
  0  the workflows were written
  2  the config is invalid (one error per line) or the command line is wrong
```

## git-cicd verify

```text
usage: git-cicd verify [-h] [--config CONFIG]

check that .github/workflows/git-cicd-<trigger>.yml (open, merge, cron) and
git-cicd-manual-<job>.yml for each job that allows manual runs match what the
config generates and no other git-cicd workflow is there

options:
  -h, --help       show this help message and exit
  --config CONFIG  config file (default: .vendored/configs/git-cicd.json at
                   the repository root)

FILES
  .vendored/configs/git-cicd.json
      the config, read and validated as a whole (--config names another)
  <include path>
      each file an include line of the config names, read from the working
      tree
  templates/workflows/*.yml
      the workflow templates beside the tool
  .github/workflows/git-cicd-*.yml
      compared with what the config generates

EXIT STATUS
  0  the workflows match the config
  1  a workflow differs, is missing or is not generated by the config
  2  the config is invalid (one error per line) or the command line is wrong
```

## git-cicd report

```text
usage: git-cicd report [-h] [--config CONFIG] --decisions FILE --results DIR
                       [--trigger {open,merge,cron,manual}]
                       [--verdict-out PATH]

one line per job with times, and one verdict

options:
  -h, --help            show this help message and exit
  --config CONFIG       config file (default: .vendored/configs/git-cicd.json
                        at the repository root)
  --decisions FILE      the JSON written by decide --json
  --results DIR         directory holding run-job --result files (any nesting)
  --trigger {open,merge,cron,manual}
  --verdict-out PATH    write the commit status state (success or failure) and
                        description, one per line, to PATH

FILES
  .vendored/configs/git-cicd.json
      the config, read and validated as a whole (--config names another)
  <include path>
      each file an include line of the config names, read from the working
      tree
  .github/workflows/git-cicd-*.yml
      the generated workflows, one per trigger and git-cicd-manual-<job>.yml
      per job with manual runs
  <version files>
      read for the version a row shows: the repository's version file
      (version_file of .vendored/configs/git-semver.json, default VERSION)
      or .vendored/manifests/<vendor>.version for a vendor's step
  --decisions FILE
      the JSON decide --json wrote
  --results DIR
      the result files run-job and run-jobs wrote (any nesting)
  --verdict-out PATH
      written: the commit status state and description
  $GITHUB_STEP_SUMMARY
      appended to when set: the report

EXIT STATUS
  0  the verdict passed
  1  the verdict failed
  2  the config is invalid (a failed verdict is written first) or the
     command line is wrong
```

## git-cicd post-status

```text
usage: git-cicd post-status [-h] --trigger {open,merge,cron,manual}
                            [--head SHA] [--decisions FILE]
                            (--pending | --verdict FILE)

A step of the generated workflows: set the commit status Verdict / git-
cicd:verdict, unless the trigger is not open and an open pull request has the
commit as its head (its Open run sets it). Which run it is part of is read
from GITHUB_SERVER_URL, GITHUB_REPOSITORY, GITHUB_RUN_ID and GITHUB_JOB; the
host is asked with the run's own token, GITHUB_TOKEN.

options:
  -h, --help            show this help message and exit
  --trigger {open,merge,cron,manual}
  --head SHA            the commit
  --decisions FILE      instead of --head, on cron: the JSON written by decide
                        --json, for the head of each branch
  --pending             the verdict is still to come
  --verdict FILE        the verdict report --verdict-out wrote; a failure when
                        it did not run to the end

FILES
  --decisions FILE
      the JSON decide --json wrote
  --verdict FILE
      what report --verdict-out wrote

EXIT STATUS
  0  the status was set, or an open pull request owns it
  1  a status could not be set (the reason is printed)
  2  the command line is wrong
```

## git-cicd wait-turn

```text
usage: git-cicd wait-turn [-h] --branch NAME

A step of the generated workflows: wait until no earlier merge or manual run
on the branch is queued or running. Which run it is part of is read from
GITHUB_SERVER_URL, GITHUB_REPOSITORY, GITHUB_RUN_ID and GITHUB_JOB; the host
is asked with the run's own token, GITHUB_TOKEN.

options:
  -h, --help     show this help message and exit
  --branch NAME

FILES
  (none)
      reads no file

EXIT STATUS
  0  no earlier run is unfinished
  1  the runs could not be read (the reason is printed)
  2  the command line is wrong
```

## git-cicd read-role

```text
usage: git-cicd read-role [-h]

A step of the generated workflows: read the role of the person who started a
manual run ($CICD_ACTOR), for decide. Which run it is part of is read from
GITHUB_SERVER_URL, GITHUB_REPOSITORY, GITHUB_RUN_ID and GITHUB_JOB; the host
is asked with the run's own token, GITHUB_TOKEN.

options:
  -h, --help  show this help message and exit

FILES
  $GITHUB_OUTPUT
      appended to when set: the role, as the step output role

EXIT STATUS
  0  the role was read (empty: one git-cicd does not know)
  1  it could not be read (the reason is printed)
  2  the command line is wrong
```

## git-cicd check

```text
usage: git-cicd check [-h] [--config CONFIG] [--target TARGET]
                      [--source SOURCE] [--base BASE] [--head HEAD]
                      [--job NAME] [--any-target] [--force] [--setup]

decide, run the needed jobs one after another and report, locally (no GitHub
needed)

options:
  -h, --help       show this help message and exit
  --config CONFIG  config file (default: .vendored/configs/git-cicd.json at
                   the repository root)
  --target TARGET  target branch (default: $CICD_TARGET_BRANCH when it is set
                   and not empty, else the upstream's branch, else
                   origin/HEAD, else main)
  --source SOURCE  source branch (default: the current branch)
  --base BASE      base revision (default: origin/<target> if it exists, else
                   <target>)
  --head HEAD      head revision (default: HEAD)
  --job NAME       consider only this job; give it more than once for several
                   (each is still bound by its branches and paths, unless
                   --any-target or --force says otherwise). A job named here
                   that is needed and not run because a declared secret is not
                   set fails the verdict
  --any-target     do not apply the jobs' branches, and decide the rest as the
                   host does (trigger, paths, needs_nothing, what forces a
                   job); the report says so. With --job: only those jobs,
                   decided so. With --force: --force decides, it sets paths
                   aside too
  --force          run the jobs (with --job: those jobs) whatever their
                   branches and paths say; the report says they were not
                   applied. No flag runs a job with a declared secret that is
                   not set, unless the job lists the secret in
                   secrets_optional_locally (it then runs without it, and the
                   report says so): it is reported as not run locally, which
                   fails the verdict only for a job named with --job
  --setup          run setup scripts (they install things for real)

FILES
  .vendored/configs/git-cicd.json
      the config, read and validated as a whole (--config names another)
  <include path>
      each file an include line of the config names, read from the working
      tree
  .github/workflows/git-cicd-*.yml
      the generated workflows, one per trigger and git-cicd-manual-<job>.yml
      per job with manual runs
  <setup and step files>
      the files a job runs (its setup only with --setup), each without a
      shell, from the repository's root
  <version files>
      read for the version a row shows: the repository's version file
      (version_file of .vendored/configs/git-semver.json, default VERSION)
      or .vendored/manifests/<vendor>.version for a vendor's step

EXIT STATUS
  0  the verdict passed
  1  the verdict failed
  2  the config is invalid (one error per line) or the command line is wrong
```

## git-cicd start

```text
usage: git-cicd start [-h] [--repo URL] [--branch NAME] [--input NAME=VALUE]
                      JOB

Start one manual run of JOB (its config key in the target repository) as the
owner of the token in $CICD_WRITE_TOKEN. Decides nothing: the target's own run
checks who may start it and its inputs.

positional arguments:
  JOB

options:
  -h, --help          show this help message and exit
  --repo URL          a URL git can fetch (default: this repository's origin)
  --branch NAME       the branch to run on (default: the target's default
                      branch)
  --input NAME=VALUE  an input of the job (may repeat)

FILES
  (none)
      reads no file of the repository: the target and its default branch are
      asked of git (another repository's with the token); the token is
      $CICD_WRITE_TOKEN

EXIT STATUS
  0  the run was started
  1  it could not be started (the reason is printed)
  2  the command line is wrong
```

## git-cicd workspace

```text
usage: git-cicd workspace [-h] COMMAND ...

The repositories an owner manages (git-cicd.workspace.json) and what must be
true of them where they are hosted.

positional arguments:
  COMMAND
    check     report where each repository's host differs from what its tools
              require and the policy says (a step of the generated workflows)
    list      list the repositories the workspace file names (a step of the
              generated workflows)

options:
  -h, --help  show this help message and exit

FILES
  git-cicd.workspace.json
      the workspace file (format 1): "repositories" (name: {"url": ...}),
      and, both optional (absent means an empty list), "requirements" (path
      globs where installed tools' requirement files are found) and "policy"
      (the owner's statements); read at the root of the checkout this runs
      in unless --file names another
  git-host.requires.json
      what an installed tool requires of the host, read from each
      repository's default branch through git where "requirements" says

EXIT STATUS
  0  everything met or nothing to check (check), or the repositories were
     listed (list)
  1  check: a difference or a conflict (also with some facts unknown)
  2  a file or the command line is wrong
  3  check: facts were unknown and nothing else was found
```

## git-cicd workspace check

```text
usage: git-cicd workspace check [-h] [--file PATH] [--json]

For each repository the workspace file names: gather its installed tools'
requirement files through git, join them with the policy's statements, read
the host's facts and report each statement as met, differs, unknown or
conflict. The file's "requirements" and "policy" are optional: with neither,
one line says there is nothing to check; with one, a line says which is absent
and the other is checked. Reads only; writes nothing to any repository or
host. CICD_READ_TOKEN, when set, is used to read private repositories and the
host.

options:
  -h, --help   show this help message and exit
  --file PATH  the workspace file (default: git-cicd.workspace.json at the
               root of the checkout)
  --json       print one JSON object ("format": 1)

FILES
  git-cicd.workspace.json
      the workspace file (format 1): "repositories" (name: {"url": ...}),
      and, both optional (absent means an empty list), "requirements" (path
      globs where installed tools' requirement files are found) and "policy"
      (the owner's statements); read at the root of the checkout this runs
      in unless --file names another
  git-host.requires.json
      what an installed tool requires of the host, read from each
      repository's default branch through git where "requirements" says

EXIT STATUS
  0  everything met, or nothing to check
  1  a difference or a conflict (also with some facts unknown)
  2  a file or the command line is wrong
  3  facts were unknown and nothing else was found
```

## git-cicd workspace list

```text
usage: git-cicd workspace list [-h] [--file PATH] [--json]

Print the repositories the workspace file names, one per line (name, then
URL), or with --json as the file writes them.

options:
  -h, --help   show this help message and exit
  --file PATH  the workspace file (default: git-cicd.workspace.json at the
               root of the checkout)
  --json       print the repositories as one JSON object, as the file writes
               them

FILES
  git-cicd.workspace.json
      the workspace file (format 1): "repositories" (name: {"url": ...}),
      and, both optional (absent means an empty list), "requirements" (path
      globs where installed tools' requirement files are found) and "policy"
      (the owner's statements); read at the root of the checkout this runs
      in unless --file names another
  git-host.requires.json
      what an installed tool requires of the host, read from each
      repository's default branch through git where "requirements" says

EXIT STATUS
  0  the repositories were listed
  2  a file or the command line is wrong
```

## git-cicd docs

```text
usage: git-cicd docs [-h] COMMAND ...

The documentation site of the config's docs section: the packages' contracts
and the pages build steps write.

positional arguments:
  COMMAND
    build     write the site
    publish   build the site and push it to a branch of origin

options:
  -h, --help  show this help message and exit

FILES
  .vendored/configs/git-cicd.json
      the config, read and validated as a whole (--config names another)
  <contract.json>
      each contract the docs section names, and what it points at: config
      schemas, jobs file, docs/cli.md, git-host.requires.json, documents
  VERSION
      beside each contract, when there: the package's version, one line
  <steps>
      run in order before rendering, each with a temporary build directory
      as its last argument, into which it writes <slug>.md pages
  templates/fonts/
      the fonts and their licences beside the tool, copied to fonts/ of the
      site
  <out>
      docs build: emptied and rewritten (default: out of the docs section,
      _site); a non-empty directory without .git-cicd-docs is refused
  <branch> of origin
      docs publish: replaced by the site and an empty .nojekyll, in one
      commit on its history (branch of the docs section, default gh-pages);
      the checkout is left as it is

EXIT STATUS
  0  the site was written, or published (or nothing had changed)
  1  a step failed, or the site could not be published
  2  the config or a contract is invalid, a branch is refused, markdown is
     not installed, or the command line is wrong
```

## git-cicd docs build

```text
usage: git-cicd docs build [-h] [--out DIR] [--config CONFIG]

Run the docs section's steps, then write the site of its contracts and the
steps' pages: static HTML and one CSS file, relative links only, nothing
fetched from another host; the same inputs give the same bytes. Needs the
Python package markdown.

options:
  -h, --help       show this help message and exit
  --out DIR        the output directory (default: out of the docs section,
                   _site, at the repository root)
  --config CONFIG  config file (default: .vendored/configs/git-cicd.json at
                   the repository root)

FILES
  .vendored/configs/git-cicd.json
      the config, read and validated as a whole (--config names another)
  <contract.json>
      each contract the docs section names, and what it points at: config
      schemas, jobs file, docs/cli.md, git-host.requires.json, documents
  VERSION
      beside each contract, when there: the package's version, one line
  <steps>
      run in order before rendering, each with a temporary build directory
      as its last argument, into which it writes <slug>.md pages
  templates/fonts/
      the fonts and their licences beside the tool, copied to fonts/ of the
      site
  <out>
      docs build: emptied and rewritten (default: out of the docs section,
      _site); a non-empty directory without .git-cicd-docs is refused

EXIT STATUS
  0  the site was written
  1  a step failed, or wrote a page that is not <slug>.md with front matter
  2  the config or a contract is invalid (one error per line), markdown is
     not installed, or the command line is wrong
```

## git-cicd docs publish

```text
usage: git-cicd docs publish [-h] [--config CONFIG]

Build the site as docs build does, in a temporary directory, and push it to
the docs section's branch of origin as one commit on top of its history, never
forced; when the branch already holds the site nothing is pushed. Pushes with
the token in $CICD_WRITE_TOKEN, offered to an https:// origin only. Needs the
Python package markdown.

options:
  -h, --help       show this help message and exit
  --config CONFIG  config file (default: .vendored/configs/git-cicd.json at
                   the repository root)

FILES
  .vendored/configs/git-cicd.json
      the config, read and validated as a whole (--config names another)
  <contract.json>
      each contract the docs section names, and what it points at: config
      schemas, jobs file, docs/cli.md, git-host.requires.json, documents
  VERSION
      beside each contract, when there: the package's version, one line
  <steps>
      run in order before rendering, each with a temporary build directory
      as its last argument, into which it writes <slug>.md pages
  templates/fonts/
      the fonts and their licences beside the tool, copied to fonts/ of the
      site
  <branch> of origin
      docs publish: replaced by the site and an empty .nojekyll, in one
      commit on its history (branch of the docs section, default gh-pages);
      the checkout is left as it is

EXIT STATUS
  0  the site was published, or the branch already holds it
  1  a step failed or wrote a page that is not <slug>.md with front matter,
     CICD_WRITE_TOKEN is not set, or git could not read or push to origin
  2  the branch is refused (the default branch, the branch this runs on, or
     the default branch cannot be read), the config or a contract is invalid
     (one error per line), markdown is not installed, or the command line is
     wrong
```
