# Getting started

A first config and a first run, in a repository that has git-cicd ([Installing](installing.md)).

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
git add .vendored ci                              # a run has only what git tracks, and validate asks
.vendored/pkg/git-cicd/git-cicd validate          # the config, every error on its own line
.vendored/pkg/git-cicd/git-cicd generate          # writes .github/workflows/git-cicd-*.yml
git add .vendored .github ci && git commit -m "install git-cicd"
.vendored/pkg/git-cicd/git-cicd check --setup     # runs the needed jobs here, as CI does
```

The last one says what it decides and why, runs the job, and ends with the verdict:

```text
git-cicd check: target main (from neither an upstream nor origin/HEAD is set, so main; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target main, source chore/install-git-cicd
  base 4c1d0e7, head 9f2b6a3
  4 changed files
  test: needed (the config changed)
==> git-cicd: job test: step 1/1 ci/test.sh
12 tests passed

git-cicd report: repo at 9f2b6a3 (the change under test; a version below is its owner's last release)
  Test / repo:test  passed  0.1s
    Test / repo:test:test.sh  passed  0.1s
workflows match config
PASSED - 1 of 1 job needed, 1 passed
```

Push the branch and open the pull request: its run posts the verdict on the commit. Then require the status
`Verdict / git-cicd:verdict` on `main` in the host's branch protection.

Next: [the config](config.md), and [when a job runs](when-a-job-runs.md).
