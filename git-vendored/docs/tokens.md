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

Everything that reads a vendor keeps this order. `check-vendor-contract`, which cannot know whether a repository is
private, tries the private order and then the public one. An `install.sh` needs no token: it copies from the checkout
that was read. When the host refuses the token, the read is tried once with git's own credentials.

## Why the write token

GitHub starts no workflow for a pull request opened with a workflow's own token, so an update opened that way gets no
checks and cannot merge where a status is required. That token may not push workflow files either.

No token is printed, and none is written to a git config file. For a read it reaches git through the environment, never
on a command line.

## Where GitHub is assumed

In one marked section of `.vendored/install`, the host adapter, which `check` and `remove` use too: what `owner/repo`
stands for, the form a token takes in git, opening and updating the pull request and asking for auto-merge, the author
of its commits, and the variables of a run. Only the pull request needs `gh`; everything else is git. The section begins
with the functions another host would provide.

## What the host must provide

`git-host.requires.json`, installed beside the jobs, states it for
[`git-cicd workspace check`](../../git-cicd/docs/workspace.md): the secret `CICD_WRITE_TOKEN` is present, and scheduled
runs are enabled, for the jobs that run on a schedule.
