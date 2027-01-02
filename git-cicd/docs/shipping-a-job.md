# Shipping a job

A package can ship jobs that other repositories [take with an include line](include.md). These are the rules for writing
one, each with its reason.

## Whose job it is

- **The package that owns the concern ships the job.** The job then changes in the same release as the tool it runs. It
  is a file `jobs.json`, installed as `.vendored/pkg/<package>/jobs.json`; its steps are files installed beside it.
- **`source` names the package's repository**, or the package where a repository holds several. The rows then read
  `<name> / <source>:<job>` in every repository, so a reader of a failed row knows whose job it is.

## What it asks for

- **Ask for the least.** A job that asks for more than an include line allows makes the config invalid. So a release that
  adds a secret breaks every consumer until each widens its line: it is a breaking change, and its
  changelog says so.
- **A secret that only some repositories need is in `secrets_optional`**
  ([what a line then does](include.md#the-limit)). The step says which one is missing when it needs it after all.
- **A secret the job can do without locally is in `secrets_optional_locally`.** Otherwise
  [a local check](check-locally.md#a-secret-that-is-not-set) does not run the job where the secret is not set.
- **A job whose question is about the pull request itself has `"local": false`**, such as whether the version was raised
  against the branch that releases. A local check has no pull request and may compare with another base or target, so it
  leaves such a job [to the runner](check-locally.md#a-job-that-is-the-runners). Say in your documents how to ask by
  hand. An include line cannot set the field, and git-cicd before 0.23.0 refuses it.

## Defaults, not policy

- **Triggers, schedule, branches and paths are defaults.** They depend on the consumer's branches and files, and the
  include line overrides each. Say in your documents which `paths` to give.
- **Ship no schedule**, unless the job is for a [workspace](workspace.md). A schedule costs every consumer runner time it
  did not choose; a workspace is one repository, set up to do such work.
- **Put nothing of one consumer in `steps`, `setup`, `inputs`, `name` or `local`.** An include line cannot change these;
  it can add a setup script of the consumer's, run after yours.

## What a step may use

- **A step reads the run from `CICD_*` only** ([What a script is given](scripts.md)), never from a runner's own
  variables. It then runs the same on another runner and in a local check.
- **It calls no host's command line.** That tool is not on every machine and knows one host. Git reaches any host.
- **A token goes to git as a header, for the host of the address being read** (`http.<url>.extraHeader`, through git's
  environment). In a URL or an argument it would show in logs and process lists, and a header for all hosts would send
  it to the wrong one.
- **`setup` reaches the step through the disk only.** They are two processes, so a variable `setup` exports is lost.
- **The step works without `setup`** where the machine has what `setup` installs, and otherwise says in one line what is
  missing. A local check runs the same job, by default without its setup.

## Installing it

- **`install.json` names each file** ([Writing a vendor](../../git-vendored/docs/writing-a-vendor.md)): `jobs.json`,
  each step file and `setup`, the last two with `executable`. What it does not name is not installed.
- **The files are protected**, being under `.vendored/pkg/<tool>/`: they change only by an update.

## Proving it

1. `.vendored/install check-vendor-contract <repo>[:<package>]` checks `install.json` and what it names
   ([Checking it](../../git-vendored/docs/writing-a-vendor.md#3-check-it)).
2. A test installs the package into an empty repository and writes a config whose include line takes the job. There,
   after `git add`, `git-cicd validate`, `generate` and `verify` pass. git-docs's
   [test_install.py](../../git-docs/tests/test_install.py) does this.
