# The jobs it ships

`.vendored/pkg/git-semver/jobs.json` holds two [git-cicd](../../git-cicd/README.md) jobs:

| Job | When | Secret | What it runs |
|---|---|---|---|
| `check-version` | a pull request into `main`; not by hand | `CICD_WRITE_TOKEN` | [`git-semver check-bump`](bumping.md#git-semver-check-bump) |
| `release` | a change lands on `main`; by hand | none | [`git-semver release`](releasing.md) |

Take them with an include line in `.vendored/configs/git-cicd.json`:

```json
"include": [{
  "path": ".vendored/pkg/git-semver/jobs.json",
  "jobs": {"check-version": {"secrets": ["CICD_WRITE_TOKEN"]}, "release": {}}
}]
```

and [regenerate the workflows](../../git-cicd/docs/config.md#regenerate).

- **The runner answers `check-version`, for the pull request.** The job has
  [`"local": false`](../../git-cicd/docs/check-locally.md#a-job-that-is-the-runners), so a local `git-cicd check` never
  runs it, and says so. It would answer wrongly in two cases: on a branch that goes into another one below `main`, whose
  version is raised later, and with `--base <commit that passed>` after the raise, where the version is no higher than
  that commit's.
- **To ask by hand**, name the target's commit: `git-semver check-bump --base origin/main --no-fix`.
- `CICD_WRITE_TOKEN` need not be set on the runner: without it the job only checks.
- **For another branch than `main`** give both `"branches"` in the line
  ([The limit](../../git-cicd/docs/include.md#the-limit)).
- `release` needs no added permission: on a merge the workflow's own token may already write tags and releases.
- Their rows are `Check Version / git-semver:check-version` and `Release / git-semver:release` in every repository.
