# Releasing

A release is a version tag on a commit of the default branch, with a GitHub release page. `git-semver release`, the
step of the shipped job [`release`](jobs.md), makes both when a change lands. Nothing else creates or pushes a tag, and
`release` never bumps, commits or pushes to the branch.

## What release does

For each component it reads the version at the landed commit and looks for its tag:

| The version's tag | What happens |
|---|---|
| does not exist | it is created at the landed commit, pushed, and given a release page |
| is at the landed commit, without a page | the page is created |
| is at the landed commit, with a page, or at an earlier commit of the branch | nothing |
| is at another commit, and this merge set the version | the run fails and nothing is tagged: raise the version again in a new pull request |
| is at another commit, and this merge did not touch the version | nothing |

- Every component is checked before the first tag is made. A second run at the same commit changes nothing.
- A merge that raised no version releases nothing.
- Started by hand it does the same for the current commit, for a release whose run did not finish. It takes no inputs.
- It runs on `merge` and by hand only.

It reads what started the run and which commit landed from
[git-cicd's variables](../../git-cicd/docs/scripts.md#the-environment): `CICD_TRIGGER`, `CICD_HEAD` and `CICD_BASE`. In a
shell, `CICD_TRIGGER=manual git-semver release` releases the current commit.

## The release page

Tagging is git and works with any host. What is particular to one is in a file by its name, `hosts/github.com.py` beside
the tool ([how a host is added](../../git-cicd/docs/platforms.md#adding-a-runner-or-a-host)). The page is the host's: it is made once every tag is pushed, with a
request to its API. The tags are pushed and the pages made with `CICD_WRITE_TOKEN`, which the job declares. Where it is not
set, as in a shell, git pushes with its own credentials, and a page needs `GH_TOKEN` or `GITHUB_TOKEN`; without any the
tags are pushed and `release` ends with an error that asks for `CICD_WRITE_TOKEN`.

| When | What happens |
|---|---|
| making a page fails | the run fails (exit 1) and says so; the tag stays. The next run at the same commit makes the page |
| `"release_page": false` in the [config](config.md) | tags only |
| `origin`'s host has no such file | refused before the first tag, naming the file. Turn the page off and leave `CICD_WRITE_TOKEN` unset, whose form nobody knows there, or, for an instance of GitHub, say so in [`host`](../templates/config.schema#/properties/host) |
| `origin` is a path, so it has no host | tags only, and one line says so |

## Tags

- A tag is `vX.Y.Z`, or `<component>/vX.Y.Z`. It is annotated, pushed by name, and never moved, deleted or forced.
- **There is no `latest` tag.** Moving one breaks `git fetch --tags` in every clone that holds the old one. The newest
  version is the highest tag that no [label](labels.md) rules out. A `latest` tag is ignored wherever tags are read.

## Only the default branch

`release` first checks that the commit is on the default branch, as the remote has it. Otherwise it stops: nothing is
tagged, pushed or released. No option turns this off.

When neither the [config](../templates/config.schema#/properties/default_branch) nor the remote says which branch that
is, the command stops and asks for the key. A shallow clone fetches what it needs to answer.

`git-semver releasable [<ref>]` makes the same check for a script that releases by other means: exit 0 when the commit
may be tagged.

## No release under an override

While `VENDORED_OVERRIDES` has a value, nothing is tagged or released. It means that some tool is installed at an
unreleased commit for a test ([git-vendored's overrides](../../git-vendored/docs/overrides.md)). Commands that only
read or change files work as usual.

## What the host must provide

- **Version tags cannot be moved or deleted** (`v*` and `*/v*`); creating them must stay possible. git-semver reads
  tags as the record of what was released.
- **Branches must be up to date before they merge into `main`**, so two pull requests cannot raise the version to the
  same number.

`git-host.requires.json`, installed beside the tool, states both for
[`git-cicd workspace check`](../../git-cicd/docs/workspace.md).
