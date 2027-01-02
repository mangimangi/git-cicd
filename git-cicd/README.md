# git-cicd

git-cicd is the interface between a repository's checks and the platform that runs them. A repository declares
*jobs* in a config file: a setup script and ordered steps, each a plain script the repository owns. git-cicd decides
which jobs a change needs, runs them and reports every decision, so "nothing ran" is never read as "passed".

It runs jobs when a pull request opens, when a change lands on a branch, on a schedule, by hand, and locally with one
command. A run gives one verdict, the commit status `Verdict / git-cicd:verdict`: the one thing to require and wait on.

It is one Python file and needs [Python and git](https://github.com/mangimangi/git-tools#requirements). It has no
dependency: the standard library is enough. It ships no checks of its own.

## Install

git-cicd is installed and updated by [git-vendored](../git-vendored/README.md), from the address
`mangimangi/git-tools:git-cicd`. In a repository that has git-vendored
([its README](../git-vendored/README.md#install) has the five lines), from the root:

```bash
git switch -c chore/install-git-cicd
.vendored/install mangimangi/git-tools:git-cicd
```

This adds the tool under `.vendored/pkg/git-cicd/` and, when there is none, the config
`.vendored/configs/git-cicd.json`. [Installing](docs/installing.md) says what lands where and how updates arrive.

## Getting started

[Getting started](docs/getting-started.md) has the smallest config, one job, and a first run with what it prints. Then
push the branch, open the pull request, and require the status `Verdict / git-cicd:verdict` on `main` in the host's
branch protection.

## Reference

| Page | What it says |
|---|---|
| [Getting started](docs/getting-started.md) | the smallest config and a first run |
| [The config](docs/config.md) | an example, where the reference of its fields is, and files that need no job |
| [Secrets](docs/secrets.md) | what a job declares, and what its token needs |
| [Inputs](docs/inputs.md) | the values a manual run takes |
| [Taking jobs from a file](docs/include.md) | include lines, their limits, and the job git-cicd ships |
| [Shipping a job](docs/shipping-a-job.md) | the rules for a job other repositories take, each with its reason |
| [When a job runs](docs/when-a-job-runs.md) | why a change needs the jobs it does |
| [What a script is given](docs/scripts.md) | environment, exit codes, and no injection |
| [The report and the verdict](docs/report.md) | the rows, the report, the status to wait on |
| [The generated workflows](docs/workflows.md) | the files, their events, tokens and queues, and runner jobs |
| [What a run costs](docs/what-a-run-costs.md) | billed minutes, and what to set when a pull request is slow: jobs one after another or side by side |
| [Starting a job](docs/start.md) | by hand, from a script, in another repository, and who may |
| [Checking locally](docs/check-locally.md) | `git-cicd check`, and checking only what changed since a commit that passed |
| [A workspace](docs/workspace.md) | checking the hosts of many repositories |
| [Where GitHub is assumed](docs/platforms.md) | the runner and the host, and what another one would provide |
| [Installing](docs/installing.md) | what lands where, updates, what the host must provide |

The config's fields are in one place, [its schema](templates/config.schema). What the tool does is in the tool: `--help`
for a command, and `git-cicd docs <directory>` for documents of its commands, the rules that decide a job, a report's
outcomes and notes, and how each host fact is read. `git-cicd state <directory>` writes this repository's settings, jobs
and policy for [the state site](../git-docs/docs/state.md). All of it is on the
[documentation site](https://github.com/mangimangi/git-tools#documentation), which [git-docs](../git-docs/README.md) makes. Releases are in [CHANGELOG.md](CHANGELOG.md).
[AGENTS.md](../AGENTS.md) says how to work on git-cicd itself.
