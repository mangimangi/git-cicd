# Tokens

| Token | What it does | Fine-grained permissions | Classic |
|---|---|---|---|
| `CICD_WRITE_TOKEN` | pushes install and removal branches and opens their pull requests, so their checks run | Contents, Pull requests and Workflows: read and write, on the repository | `repo`, `workflow` |
| `CICD_READ_TOKEN` | reads private vendors | Contents: read, on each private vendor's repository | `repo` |
| `GITHUB_TOKEN` | the workflow's own token: reads public vendors | none to add | |

A git-cicd job receives the first two only when it declares them; [the shipped jobs](jobs.md) do.

## Which token reads a vendor

- A **private** vendor (`"private": true`): `CICD_READ_TOKEN`, else `CICD_WRITE_TOKEN`.
- A **public** one: `GITHUB_TOKEN`, else `GH_TOKEN`, else none.

Everything that reads a vendor keeps this order. `install check-vendor-contract`, which cannot know whether a repository is
private, tries the private order and then the public one. No program of a vendor is given a token.
When a read with the token fails, it is tried once with git's own credentials (a credential helper), which are asked for
nothing before that. A push with `CICD_WRITE_TOKEN` is not tried again: made as anyone else it may start no checks.

## Why the write token

GitHub starts no workflow for a pull request opened with a workflow's own token, so an update opened that way gets no
checks and cannot merge where a status is required. That token may not push workflow files either.

From a shell, set it for `--pr` too: without a token the branch is pushed, and the command ends with an error that asks for
it. An install without `--pr` needs none.

No token is printed, and none is written to a git config file. For a read it reaches git through the environment, never
on a command line.

## Where GitHub is assumed

In two files under `.vendored/pkg/git-vendored/`, which `install`, `remove` and `check` load: `hosts/github.com.py`, the
form a token takes in git, the pull request with its auto-merge and the author of its commits; and
`runners/github-actions.py`, the variables of a run. The pull request is a request to the
host's API; everything else is git.
[How a host is added](../../git-cicd/docs/platforms.md#adding-a-runner-or-a-host) is the same for the four packages.

- **A token goes to its own host.** A public vendor is read with a run's token on the run's host only; anywhere else git
  reads it without one.
- **A private vendor on a host without an adapter** cannot be read: nobody knows the form its token takes there. The
  error names the file that is missing. So does `--pr` in a repository on such a host, before anything changes.
- **A repository on an instance of its own** of a known platform says so in
  [`host`](../templates/config.schema#/properties/host) of `.vendored/configs/git-vendored.json`.
- **A repository without an origin**, or with a path for one, installs, updates and removes; only `--pr` needs a host.

## What the host must provide

`git-host.requires.json`, installed beside the jobs, states it for
[`git-cicd workspace check`](../../git-cicd/docs/workspace.md): the secret `CICD_WRITE_TOKEN` is present, and scheduled
runs are enabled, for the jobs that run on a schedule.
