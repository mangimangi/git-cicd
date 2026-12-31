# The jobs it ships

`.vendored/pkg/git-semver/jobs.json` holds two [git-cicd](../../git-cicd/README.md) jobs: `check-version`, which runs
[`git-semver check-bump`](bumping.md#git-semver-check-bump) on a pull request, and `release`, which runs
[`git-semver release`](releasing.md) when a change lands. The file is what says when each runs and with what; the
[documentation site](https://github.com/mangimangi/git-tools#documentation) shows it as a page, which `git-cicd jobs-doc` writes.

Take them with an include line in `.vendored/configs/git-cicd.json`:

```json
"include": [{
  "path": ".vendored/pkg/git-semver/jobs.json",
  "jobs": {"check-version": {"secrets": ["CICD_WRITE_TOKEN"]}, "release": {"secrets": ["CICD_WRITE_TOKEN"]}}
}]
```

and [regenerate the workflows](../../git-cicd/docs/config.md#regenerate).

- **The runner answers `check-version`, for the pull request.** The job has
  [`"local": false`](../../git-cicd/docs/check-locally.md#a-job-that-is-the-runners), so a local `git-cicd check` never
  runs it, and says so. It would answer wrongly in two cases: on a branch that goes into another one below `main`, whose
  version is raised later, and with `--base <commit that passed>` after the raise, where the version is no higher than
  that commit's.
- **To ask by hand**, name the target's commit: `git-semver check-bump --base origin/main --no-fix`.
- `CICD_WRITE_TOKEN` need not be set on the runner for `check-version`: without it the job only checks.
- **For another branch than `main`** give both `"branches"` in the line
  ([The limit](../../git-cicd/docs/include.md#the-limit)).
- `release` needs it, with Contents: read and write, to push the tags and make their pages: the run's own token [only
  reads](../../git-cicd/docs/secrets.md#the-runs-own-token).
- Their rows are `Check Version / git-semver:check-version` and `Release / git-semver:release` in every repository.
