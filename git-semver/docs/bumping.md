# Raising the version

The version is raised in the pull request that changes the release's files, and tagged after the merge.

## git-semver bump

```bash
git-semver bump patch                       # or minor, or major
git-semver bump minor --subdir backend      # one component
git-semver bump patch --description "Reads a config without files"
```

It writes the new version to the version file and to the files in [`updates`](config.md#other-files-that-hold-the-version),
and adds a [changelog entry](config.md#the-changelog). It edits files and nothing else: commit them in the pull request,
and [`release`](releasing.md) tags the version after the merge. `git-semver` stands for
`.vendored/pkg/git-semver/git-semver` here.

To write the entries yourself, keep a `## Unreleased` section in the changelog: a bump
[moves it into the new version](../templates/config.schema#/$defs/changelog). A `--description` is then one more entry,
placed first and under no subheading, and the written ones stay.

A version is `X.Y.Z`, three numbers without leading zeros, as [Semantic Versioning](https://semver.org/#spec-item-2)
says: `01.2.3` is refused.

## git-semver check-bump

The check of a pull request, the step of the shipped job [`check-version`](jobs.md), which only the runner runs. By
hand: `git-semver check-bump --base origin/main --no-fix`. For every component it compares the files changed since the
branch left its target with the component's `files`:

| What changed | Result |
|---|---|
| none of its files | passes |
| one of its files, and the version is higher than the target's | passes, whether patch, minor or major |
| one of its files, and the version is the same, lower, missing or malformed | fails, and prints the command that fixes it |
| only the version | passes when it is higher |

A component without `files` is skipped. `--base` and `--head` name the commits to compare; they default to
[what git-cicd gives a script](../../git-cicd/docs/scripts.md#the-environment). The comparison needs no token or network.

## The bump it pushes itself

When the only thing wrong is a version that did not change, `check-bump` raises it by a patch, commits on top of the
commit under test and pushes to the pull request's branch, never forced. The run still fails, since the commit it
checked lacked the bump; the pushed commit starts its own run, which passes.

It needs `CICD_WRITE_TOKEN`, with Contents: read and write on the repository. The workflow's own token would not do:
a push made with it starts no run. The token reaches git through the environment only, and is never printed.

A minor or major bump that is already there is left alone. A version that is lower, missing or malformed is never
fixed. By default nothing is written when the bump could not be pushed; the reason is printed:

- `CICD_WRITE_TOKEN` is not set, as in a local run or a fork's pull request;
- the source branch is unknown, not on `origin`, or has moved on;
- the source branch is the target or the default branch;
- nobody says which branch is the default one: neither the config's
  [`default_branch`](../templates/config.schema#/properties/default_branch) nor `origin`. The source branch may then be
  it, so nothing is pushed.

`"push_bump": false` in the config turns it off for every run; `git-semver check-bump --help` has the options for one.

## Two pull requests, one version

Two pull requests can raise to the same version without a conflict in git. The second release then fails. Require
branches to be up to date before merging ([What the host must provide](releasing.md#what-the-host-must-provide)), and
the second one is checked again against the first.
