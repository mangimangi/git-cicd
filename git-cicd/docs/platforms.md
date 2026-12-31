# Where GitHub is assumed

git-cicd decides, runs and reports the same way anywhere. Two things around it differ from place to place, and each is
behind an adapter, a file by its name:

- the **runner** runs the jobs. Today: GitHub Actions, `runners/github-actions.py`, with its workflow templates in
  `runners/github-actions/`;
- the **host** is where the repository lives. Today: GitHub, `hosts/github.com.py`. git-semver, git-docs and
  git-vendored take the same file: its source is `shared/hosts/` of git-cicd's repository, and each package installs a
  copy. How the host's settings are read, which git-cicd alone does, is in a file of its own, `facts/github.com.py`.

Everything else is the core, the file `git-cicd`. It names neither and calls an adapter only through the functions of its
interface; a test of each package fails when a host or a runner is named in one of its programs.

## What each adapter owns

The **runner adapter** owns

- the generated files: where they are, their language, their templates;
- the limits its syntax puts on a config, and their description;
- which jobs share a machine;
- a step's outputs, the run's summary page, log groups, which run this is and which runs are before it;
- its own token: the name, kept out of reports, and what it may do.

The **host adapter** owns the host's API, the form of an address and of a token, and the host's words. What it does is
its functions, each described in its docstring: [`shared/hosts/github.com.py`](../../shared/hosts/github.com.py). Its
**facts file** says how each fact of the host is read, and the permission a token needs for it: the docstrings of its
readers and one table, which `git-cicd docs` prints. It has no client of its own, and asks through the host's adapter.

## How one is found

The tool looks in `runners/`, `hosts/` and `facts/` beside itself in an install (`.vendored/pkg/git-cicd/`). In a source
checkout the hosts are in `shared/hosts/`. An adapter's name is its file's name without `.py`.

- **The runner** is the one that is installed. Nothing in a repository chooses between two, so a second one is refused.
- **The host** is the one named in the repository's address: `https://github.com/o/r` needs `hosts/github.com.py`. There
  is no default: an address whose host has no adapter is an error that names the host and the file that would be its
  adapter.
- **A repository on an instance of its own** of a known platform says so in
  [`host`](../templates/config.schema#/properties/host) of its config. That adapter then serves the addresses on
  origin's host, under the host's own name: its API is asked there, and no token goes to the platform's public host. The
  other three packages have the same field in their configs.
- **An address without a host**, such as a path, needs none: `report --verdict-out` writes the verdict in plain words.
  `start` and the commands of a run are for a host only, and refuse it.

The functions a kind must have are named in `INTERFACE` of the file `git-cicd`; what a runner's are given and return is
said there too. A file that lacks one is refused when it is loaded: one line that names it, and exit code 2. A host's
file may have more, for the other tools; a runner's and a facts file may not. A runner that is missing, or not the only one,
ends every command so. A host without an adapter is no error of the tool: `start` and `post-status`, `wait-turn` and
`read-role` end with 1, and `workspace check` reports the facts as unknown (3), as for a host without a facts file.
`report --verdict-out` ends with 2.

## Adding a runner or a host

**A host for all four tools is one file, `shared/hosts/<host>.py`**, with the host's name as it is in an address. Two more
are git-cicd's: `git-cicd/facts/<host>.py`, when `workspace check` is to read its settings, and a runner's file with its
templates, when it runs jobs in its own way. No program and no `install.json` changes.

1. Write the file. It defines `ADAPTER`, a mapping from names to functions. For a host they are those of `ADAPTER` in
   `shared/hosts/github.com.py`, and the docstring of each says what it is given and returns. A function that acts on a
   repository takes the repository's address first and a token's value last. The file uses the standard library and what
   the loader gives it: `host`, the host's name in the addresses it is asked about, and `hide(text)`, which returns a text
   without any token. What an adapter returns, the tool hides itself, so a file needs it only for a text it cuts short,
   before the cut: a part of a token would not be found. A facts file is also given `access`, the functions of its host's
   adapter.
2. Put it beside the others: a runner in place of the one there.

`shared/runners/<name>.py` is the little that git-semver and git-vendored need to know of a run: whether this is one, how a
problem is shown on its page, its outputs, and where its workflow files are. A runner of its own way of running jobs has a
file there too.

[`shared/tests/stand_ins/`](../../shared/tests/stand_ins) holds a small host and runner, which the tests of all four
packages use. With [`tests/stand_ins/`](../tests/stand_ins), `tests/test_adapters.py` does these two steps in a scratch
install and carries a run through them.

A runner's generated files run the tool's commands: `decide`, `run-jobs`, `run-job`, `verify` and `report`, and three
that ask the host with the run's own token: `post-status` (the verdict's status), `wait-turn` (the queue) and `read-role`
(who started a manual run). They also pass a manual run's form (`CICD_MANUAL_FORM`) and who started it (`CICD_ACTOR`,
`CICD_ACTOR_ROLE`).

## What a config says of a runner

The schema says what a job needs, in words that hold on any runner; the adapter owns what its runner cannot express. So the
tool checks a config's form, and asks the adapter (`check_jobs`) for the errors of what it cannot write or run. The
adapter describes these limits itself (`limits`), and `git-cicd docs` prints them. Two settings reach it as they are:

- [`runner`](workflows.md#the-runner): a label, whose default is the adapter's own.
- [`runner_jobs`](workflows.md#runner-jobs): the adapter says which jobs share a machine.

## What the generated workflows depend on

A runner's machine needs [Python and git](https://github.com/mangimangi/git-tools#requirements). The rest is in the workflow templates:

| Dependency | Used for |
|---|---|
| `actions/checkout` | the checkout |
| `actions/upload-artifact`, `actions/download-artifact` | carrying results to the runner job that reports |
| GitHub's contexts, `GITHUB_TOKEN`, `RUNNER_TEMP` | the facts of the event, the token, temporary files |

## The other three packages

Each installs the host's file, and names in its program the functions it needs (`HOST_NEEDS`):

| Package | Without an adapter for the host |
|---|---|
| git-vendored | `--pr` and a private vendor are refused; a public vendor is read by git without a token |
| git-semver | `release` with a release page, and a bump that `check-bump` would push, are refused |
| git-docs | `publish` is refused |

- `owner/repo` is short for a repository on github.com, whatever host the repository is on: installed registries hold
  it, and it must not name another source in a repository that moves.
- No tool runs a host's command line: pull requests and release pages are requests to its API, with a token. A tag needs
  git alone.
- Installing a package takes git: git-vendored reads it at a tag and copies the files its `install.json` names.
