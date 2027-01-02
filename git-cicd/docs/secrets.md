# Secrets

A job gets what it declares, on every trigger. What it may do elsewhere is the right of the tokens among its secrets, set
where each token is made, and that is the same on every runner.

```json
"publish-image": {
  "on": ["merge"], "branches": ["main"], "steps": ["ci/publish-image.sh"],
  "secrets": ["PACKAGES_WRITE_TOKEN"]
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

`publish-image` pushes a container image, `contract` reads a private repository on a pull request, and `update-deps`
pushes a branch and opens a pull request. None of them gets what another declares.

[The schema](../templates/config.schema#/$defs/secret) says what a secret's name may be. Add each in the repository's
settings (on GitHub: *Settings*, *Secrets and variables*, *Actions*) under exactly that name.

- **Undeclared secrets are removed**, also in a local `check`: every name that a job or an include line of the config
  declares, but for the job's own. So is an [optional secret](include.md#the-limit) that the include line does not grant.
- **A declared secret that is not set** (absent or empty) is unset for the script, and the report says so by name. The
  job goes on, because a fork's pull request is given no secret and a job may do its work without. When a step then
  fails, its report row names the missing secret. A local check [does not run such a
  job](check-locally.md#a-secret-that-is-not-set).
- No secret's value is printed, in a log, the report or an error.
- A job that declares a secret never shares a machine with a job that declares
  less ([Runner jobs](workflows.md#runner-jobs)).

## The tools' two tokens

`CICD_READ_TOKEN` and `CICD_WRITE_TOKEN` are what the four packages' own commands and jobs use. A job of yours may declare
them too.

| Secret | Fine-grained token permissions |
|---|---|
| `CICD_READ_TOKEN` | Contents: read, on the private repositories it reads; for [`workspace check`](workspace.md#the-token), those of each fact |
| `CICD_WRITE_TOKEN` | Contents, Pull requests and Workflows: read and write, on the repositories it changes |

GitHub adds Metadata: read to both.

## A token of your own

Give a job that needs another right a token with that right and nothing else, under a name of your own, rather than add the
right to a token that other jobs hold.

## The run's own token

`GITHUB_TOKEN` reaches every job. A script can read the repository with it and should count on no more: its rights are what
the generated workflows' own steps need. The table `TOKEN_RIGHTS` in `runners/github-actions.py` has each with its reason.
