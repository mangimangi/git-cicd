# Starting a job

A job without `"manual": false` can be started by hand, at any time, on a branch its `branches` match. What changed
does not matter.

## From the host's page

In the *Actions* tab pick the workflow named for the job, for example **Release / web:release**, choose *Run workflow*,
pick the branch and fill in the job's [inputs](inputs.md).

## From a script

```text
git-cicd start <job> [--repo <url>] [--branch <name>] [--input <name>=<value> ...]
```

- `<job>` is the job's name in the config of the repository it runs in.
- `--repo` is a URL git can fetch; without it, this repository's `origin`.
- `--branch` is the branch to run on; without it, the repository's default branch.
- `--input` may repeat.

It prints what it started, with the run's link when the host gives one, and exits 0:

```text
started update-vendored in github.com/acme/web on main: https://github.com/acme/web/actions/runs/123
```

It exits 1 with the reason when the run could not be started, and 2 for a malformed `--input`. It starts one run and
checks nothing about the target: the target's own run decides, as for a run a person starts.

**The token** is `CICD_WRITE_TOKEN`, and nothing else is read. On GitHub it needs Actions: read and write on the target
repository (a classic token: `repo`). To find the default branch of another private repository without `--branch`, it
also needs Contents: read there. A job's script holds the token only when the job declares it. The target needs nothing
new. No token is printed.

GitHub (`github.com`) is the one host `start` knows; for any other it says `no host adapter for <host>`, with
the file that would be one ([how a host is added](platforms.md#adding-a-runner-or-a-host)).

## Who may start one

`manual_role` in the [config](../templates/config.schema#/properties/manual_role) of the repository the job runs in says
which role a person needs there. The run reads the role of who started it, and is refused when it is lower or cannot be read. A run
started with a token is started by the token's owner.

GitHub already lets only people with write access start a workflow. The default closes what is left: someone who can
write but not administer, starting a job that holds the write token.

**What it does not protect.** A manual run uses the workflow file of the branch it is started on. Someone who can write
can push a branch whose workflow drops the check. The rule binds where the file cannot change without review.

## Example: one job in many repositories

A workspace declares a job that is only started by hand:

```json
"roll-out": {
  "on": [],
  "branches": ["main"],
  "steps": ["ci/roll-out.sh"],
  "inputs": {"vendor": {"description": "the vendor to update", "required": true}},
  "secrets": ["CICD_WRITE_TOKEN"]
}
```

Its step goes over the repositories, goes on past one that fails, and fails at the end:

```bash
#!/bin/bash
set -uo pipefail

failed=0
for url in https://github.com/acme/web https://github.com/acme/api; do
    .vendored/pkg/git-cicd/git-cicd start update-vendored --repo "$url" \
        --input "vendor=$CICD_INPUT_VENDOR" || failed=1
done
exit "$failed"
```

git-vendored ships such a job for its updates, `update-vendored-workspace`
([its page](../../git-vendored/docs/jobs.md#update-vendored-workspace)).
