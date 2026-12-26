# git-cicd

git-cicd is the interface between a repository's checks and the platform that runs them. A repository declares
*jobs* in a config file: a setup script and ordered steps, each a plain script the repository owns. git-cicd decides
which jobs a change needs, runs them and reports every decision, so "nothing ran" is never read as "passed".

It runs jobs when a pull request opens, when a change lands on a branch, on a schedule, by hand, and locally with one
command. A run gives one verdict, the commit status `Verdict / git-cicd:verdict`: the one thing to require and wait on.

It is one Python file that needs Python 3.11 or later and git. It has no dependency: the standard library is enough. It
ships no checks of its own.

## Install

git-cicd is installed and updated by [git-vendored](../git-vendored/README.md), from the address
`mangimangi/git-cicd:git-cicd`. In a repository that has git-vendored
([its README](../git-vendored/README.md#install) has the five lines), from the root:

```bash
git switch -c chore/install-git-cicd
.vendored/install mangimangi/git-cicd:git-cicd
```

This adds the tool under `.vendored/pkg/git-cicd/` and, when there is none, the config
`.vendored/configs/git-cicd.json`. [Installing](docs/installing.md) says what lands where and how updates arrive.

## The smallest config

One job, in `.vendored/configs/git-cicd.json`:

```json
{
  "jobs": {
    "test": {
      "on": ["open"],
      "branches": ["main"],
      "steps": ["ci/test.sh"]
    }
  }
}
```

On a pull request into `main` the job `test` runs `ci/test.sh`, an executable file of the repository; exit 0 passes.

## The first run

```bash
.vendored/pkg/git-cicd/git-cicd validate          # the config, every error on its own line
.vendored/pkg/git-cicd/git-cicd generate          # writes .github/workflows/git-cicd-*.yml
git add .vendored .github ci && git commit -m "install git-cicd"
.vendored/pkg/git-cicd/git-cicd check --setup     # runs the needed jobs here, as CI does
```

Push the branch and open the pull request: its run posts the verdict on the commit. Then require the status
`Verdict / git-cicd:verdict` on `main` in the host's branch protection.

## Reference

| Page | What it says |
|---|---|
| [The config](docs/config.md) | an example, where the reference of its fields is, and files that need no job |
| [Secrets and permissions](docs/secrets-and-permissions.md) | what a job declares, and what its token needs |
| [Inputs](docs/inputs.md) | the values a manual run takes |
| [Taking jobs from a file](docs/include.md) | include lines, their limits, and the job git-cicd ships |
| [Shipping a job](docs/shipping-a-job.md) | the rules for a job other repositories take, each with its reason |
| [When a job runs](docs/when-a-job-runs.md) | how a change decides which jobs are needed |
| [What a script is given](docs/scripts.md) | environment, exit codes, and no injection |
| [The report and the verdict](docs/report.md) | the rows, the report, the status to wait on |
| [The generated workflows](docs/workflows.md) | the files, their events, tokens and queues, and runner jobs |
| [What a run costs](docs/what-a-run-costs.md) | billed minutes, and what to set when a pull request is slow: jobs one after another or side by side |
| [Starting a job](docs/start.md) | by hand, from a script, in another repository, and who may |
| [Checking locally](docs/check-locally.md) | `git-cicd check`, its options, and checking only what changed since a commit that passed |
| [A workspace](docs/workspace.md) | checking the hosts of many repositories |
| [Reading GitHub's settings](docs/host-facts.md) | how each host fact is read, and the token it needs |
| [Where GitHub is assumed](docs/platforms.md) | the runner and the host, and what another one would provide |
| [Installing](docs/installing.md) | what lands where, updates, what the host must provide |
| [Commands](docs/cli.md) | the `--help` of every command |

The config's fields are in one place, [its schema](templates/config.schema). The same pages, with that schema as tables
and the shipped job, are the documentation site on the branch
[`docs`](https://github.com/mangimangi/git-cicd/tree/docs), which [git-docs](../git-docs/README.md) makes. Releases are in [CHANGELOG.md](CHANGELOG.md).
[AGENTS.md](../AGENTS.md) says how to work on git-cicd itself.
