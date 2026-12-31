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
- **A file of yours is never replaced.** A vendor that would is refused ([what `allowed` is
  for](protection.md#what-allowed-is-for)).
- **What vendors generate is written again**, such as git-cicd's workflows, when a vendor changed, with the version
  installed now. If that fails, for example because a job asks for a secret its include line does not allow, the vendors
  stay updated, the pull request [says what to do](#config-edit), and the run fails.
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
description says which. An update that changes where a vendor is updated from ([it
moved](writing-a-vendor.md#when-the-vendor-moves)) is always left to a person. Auto-merge is asked of the host, which
merges once the required checks of the branch the pull request goes into have passed, so that branch needs a required
check. Without one, or where the host does not allow auto-merge, the host refuses the request and the pull request stays
open.

`GIT_VENDORED_HANDOVER` is not one to set: git-vendored sets it for the version that does the rest of the run.

<a id="config-edit"></a>
## An update that needs a config edit

A release can need a config that the installed release refuses. The command that generates the vendor's files then fails
on the config as it is. The job `update-vendored`, or `--pr`, proposes the update all the same: the pull request has the
vendor's new files and the generated files as they were, and its section "Files not generated again" gives the reason and
the commands to run. Auto-merge is not requested, and the run fails.

On the pull request's branch:

1. edit the config as the reason and the vendor's changelog say;
2. run the commands the pull request names;
3. commit what changed, and push.

Instead of the last two, start the same update on that branch with `--force`, such as `.vendored/install all --force
--pr`: it commits, pushes and writes the description anew. Do not start the update again from the base branch before the
merge: it replaces the branch, and your edit with it.

By hand, without a failed run first: make the branch `chore/install-vendors`, edit the config, run `.vendored/install
all`, and propose the result. Without `--pr`, an install whose command fails changes nothing.
