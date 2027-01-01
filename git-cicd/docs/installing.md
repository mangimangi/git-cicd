# Installing

git-cicd is the package `git-cicd` of `mangimangi/git-tools`, released as the tags `git-cicd/vX.Y.Z`.
[git-vendored](../../git-vendored/README.md) installs and updates it.

## The first install

From the root of a repository that has git-vendored:

```bash
git switch -c chore/install-git-cicd
.vendored/install mangimangi/git-tools:git-cicd
```

Keep the branch name: `.vendored/check` lets a vendor's files change only on its own install branch
([Protection](../../git-vendored/docs/protection.md)). Declare your jobs, run `generate`, commit, and open the pull
request. A fresh config has no jobs, so it is valid and needs nothing.

## Updates

Take git-vendored's job `update-vendored` ([how to take it](../../git-vendored/docs/jobs.md)) and start it:
`git-cicd start update-vendored`, or its workflow in the *Actions* tab. It opens a pull request with the new release
and the regenerated workflows. Merge it like any other.

A pull request pushed with a token that may not write workflow files leaves them out and says so. Then run `generate`
on its branch and commit the result.

Do not update by hand on an ordinary branch: the vendor check rejects the changed files.

## What lands where

| Path | What | On an update |
|---|---|---|
| `.vendored/pkg/git-cicd/git-cicd` | the tool | replaced |
| `.vendored/pkg/git-cicd/templates/config.schema` | the schema the config is checked against | replaced |
| `.vendored/pkg/git-cicd/common.py` | helpers it has in common with the other tools of its repository: its own copy | replaced |
| `.vendored/pkg/git-cicd/runners/`, `hosts/`, `facts/` | [the adapters](platforms.md), with the workflow templates | replaced |
| `.vendored/pkg/git-cicd/jobs.json` | [the job it ships](include.md#the-job-git-cicd-ships); used only when taken | replaced |
| `.vendored/pkg/git-cicd/LICENSE` | its license | replaced |
| `.vendored/pkg/git-cicd/git-host.requires.json` | what it requires of the host | replaced |
| `.vendored/configs/git-cicd.json` | your config | kept |
| `.github/workflows/git-cicd-*.yml` | the generated workflows | regenerated |

The last two are the repository's to edit or regenerate, on any branch. The others are protected: git-vendored's check
fails a pull request that changes them.

[`install.json`](../install.json) is what says so. An install writes the workflows with `git-cicd generate`; when that
refuses the config, nothing is installed, or with `--pr` [the update is proposed for you to
finish](../../git-vendored/docs/updating.md#config-edit).

## What the host must provide

- **`main` requires the status `Verdict / git-cicd:verdict`.** Without it a failed verdict holds nothing back.
- **Scheduled runs are enabled**, when a job has `cron` in `on`. Without them such a job silently never runs.

`git-host.requires.json` states the same for [`git-cicd workspace check`](workspace.md), which compares hosts with it.
