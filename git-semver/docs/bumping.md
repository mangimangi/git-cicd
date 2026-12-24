# Raising the version

The version is raised in the pull request that changes the release's files, and tagged after the merge.

## git-semver bump

```bash
git-semver bump patch --no-push                       # or minor, or major
git-semver bump minor --no-push --subdir backend      # one component
git-semver bump patch --no-push --description "Reads a config without files"
```

It writes the new version to the version file and to the files in [`updates`](config.md#other-files-that-hold-the-version),
adds a changelog entry, and commits. `git-semver` stands for `.vendored/pkg/git-semver/git-semver` here.

| Option | What is done |
|---|---|
| `--no-push` | files and commit; what a pull request needs |
| `--no-commit` | files only |
| neither | files, commit, tag, and a push of both. Refused off the [default branch](releasing.md#only-the-default-branch) |

`git-semver bump-all --since <commit>` raises every component whose files changed since that commit, in one commit.
`git-semver check --since <commit>` only says whether a bump is needed: exit 0 when it is, 1 when not.

## git-semver check-bump

The check of a pull request, the step of the shipped job [`check-version`](jobs.md). For every component it compares
the files changed since the branch left its target with the component's `files`:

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
- the source branch is the target, `main` or `master`.

| To | Use |
|---|---|
| only check | `--no-fix`, or `"push_bump": false` in the config |
| make the commit even where it cannot be pushed | `--fix` |

## Two pull requests, one version

Two pull requests can raise to the same version without a conflict in git. The second release then fails. Require
branches to be up to date before merging ([What the host must provide](releasing.md#what-the-host-must-provide)), and
the second one is checked again against the first.
