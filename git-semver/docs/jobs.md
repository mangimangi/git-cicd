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

- **`CICD_WRITE_TOKEN` need not be set.** Without it `check-version` only checks, also in a local `git-cicd check`.
- **For another branch than `main`** give both `"branches"` in the line
  ([The limit](../../git-cicd/docs/include.md#the-limit)).
- `release` needs no added permission: on a merge the workflow's own token may already write tags and releases.
- Their rows are `Check Version / git-semver:check-version` and `Release / git-semver:release` in every repository.
