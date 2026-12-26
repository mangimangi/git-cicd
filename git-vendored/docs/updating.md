# Updating

```bash
python3 .vendored/install all                       # every vendor, to its newest version
python3 .vendored/install my-tool                   # one
python3 .vendored/install my-tool --version 2.0.0   # one, to a version
```

With `--pr` the result is committed on a branch and proposed as a pull request. In CI, run it as the job
[`update-vendored`](jobs.md), which does this.

## What an update does

- **git-vendored first.** When the run covers git-vendored and it has another version to go to, that version is fetched
  and does the rest of the run with its own code. A defect in the installed version so never blocks its repair. When it
  cannot be fetched, the run fails; it does not go on with the installed code.
- **Never down.** The newest version is not installed when it is lower than the installed one; a warning says so. A
  version named with `--version` is installed as asked.
- **Files no longer shipped are deleted**, if they are under `.vendored/` and no other vendor lists them. Configs are
  kept.
- **git-cicd's workflows are regenerated** with the git-cicd installed now, when a vendor changed. If that fails, for
  example because a job asks for a secret its include line does not allow, the vendors stay updated, the pull request
  says what to do, and the run fails.
- **Other vendors go on** when one is refused or cannot be read. The run then fails at the end, naming each.

## The pull request

- It comes from the vendor's install branch, `chore/install-<vendor>` as a rule, or from `chore/install-vendors` when
  several changed. It goes into the branch the run started from.
- One that is open already gets the new commit, title and description.
- Its checks run only when it is opened with `CICD_WRITE_TOKEN`, so in CI `--pr` stops before changing anything when
  that is not set. `--allow-workflow-token` opens it anyway, without checks.
- Workflow files the token may not push are left out, and the description says how to add them.
- When the branch was pushed and the pull request cannot be opened, the run names the branch and fails.

<a id="auto-merge"></a>**Auto-merge** (squash, once the checks pass) is requested when every vendor the pull request
changes has `"automerge": true` in [its registry](registry.md). One that has not is enough to leave it to a person. The
description says which. Where the host does not allow auto-merge, the pull request stays open.

## Values from the environment

A job can pass its inputs without building a command line. Arguments win over these:

| Variable | Stands for |
|---|---|
| `VENDORED_VENDOR` | the vendor, address or `all` |
| `VENDORED_VERSION` | `--version`; empty means the newest |
| `VENDORED_PRIVATE` | `--private`, for `true`, `1` or `yes` |

`GIT_VENDORED_HANDOVER` is not one to set: git-vendored sets it for the version that does the rest of the run.
