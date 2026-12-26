# Secrets and permissions

A job gets what it declares: the secrets its scripts see and the permissions of its workflow token are the job's own
declaration, on every trigger.

```json
"release": {
  "on": ["merge"], "branches": ["main"],
  "steps": [[".vendored/pkg/git-semver/git-semver", "release"], "ci/publish-image.sh"],
  "permissions": {"packages": "write"}
},
"contract": {
  "on": ["open"], "branches": ["**"], "steps": ["ci/check-contract.sh"],
  "secrets": ["CICD_READ_TOKEN"]
},
"update-deps": {
  "on": ["cron"], "cron": "0 9 * * 1", "branches": ["main"], "steps": ["ci/update-deps.sh"],
  "secrets": ["CICD_WRITE_TOKEN"]
}
```

`release` publishes a container image with the workflow's own token, `contract` reads a private repository on a pull
request, and `update-deps` pushes a branch and opens a pull request. None of them gets what another declares.

## Secrets

[The schema](../templates/config.schema#/$defs/secret) says which secrets a job can declare, and what each is for. Add
each in the repository's settings (on GitHub: *Settings*, *Secrets and variables*, *Actions*) under exactly that name.

| Secret | Fine-grained token permissions |
|---|---|
| `CICD_READ_TOKEN` | Contents: read, on the private repositories it reads; for [`workspace check`](workspace.md), [those of each fact](host-facts.md#token-permissions) |
| `CICD_WRITE_TOKEN` | Contents, Pull requests and Workflows: read and write, on the repositories it changes |

GitHub adds Metadata: read to both.

- **Undeclared secrets are removed**, also in a local `check`.
- **A declared secret that is not set** (absent or empty) is unset for the script, and the report says so by name. The
  job goes on, because a fork's pull request is given no secret and a job may do its work without. When a step then
  fails, its report row names the missing secret. A local check [does not run such a
  job](check-locally.md#a-secret-that-is-not-set).
- `GITHUB_TOKEN`, the workflow's own token, reaches every job.
- No secret's value is printed, in a log, the report or an error.

## Permissions

`permissions` raises the workflow's own token above the trigger's default. The scopes and levels are in
[the schema](../templates/config.schema#/$defs/permissions).

| Trigger | Default |
|---|---|
| `open` | `contents: read` |
| `merge`, `cron`, by hand | `contents: write`, `pull-requests: write` |

- **Why `open` allows no `write`**: that trigger runs a pull request's own code. A pull request job that must write
  declares `CICD_WRITE_TOKEN` instead.
- A job that declares a secret, or a permission above the default, never shares a machine with a job that declares
  less ([Runner jobs](workflows.md#runner-jobs)).
