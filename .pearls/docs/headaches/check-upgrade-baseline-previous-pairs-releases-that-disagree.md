# check-upgrade baseline previous pairs releases that disagree

## What happened

`ci/check-upgrade --local --baseline previous` is red on `main` (576b08a), since git-docs 0.16.0 was released. The baseline starts a scratch repository with git-docs 0.15.0 and git-cicd 0.37.0, each one release behind its newest. The jobs file of git-docs 0.15.0 has the field `secrets_optional`, which needs git-cicd 0.38.0, so the step `start` fails:

```
FAILED: baseline previous, step "start", tool git-cicd: git-cicd generate failed
  job publish-docs: unknown field secrets_optional
```

## Where

`ci/check-upgrade`, which resolves `previous` for each package by itself, and the baseline `previous` in `ci/check-upgrade.baselines.json`. Job `check-upgrade`.

## Impact

Every pull request that needs the job `check-upgrade` fails it, whatever it changes, until git-docs and git-cicd have both had a next release.

## Possible fix

For now, `"git-docs": "none"` in the baseline `previous`: the package is then added on the way.
