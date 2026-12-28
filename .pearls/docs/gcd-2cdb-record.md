# gcd-2cdb: check-version is the runner's question

The record of gcd-2cdb. Version: git-semver 0.10.1. The shipped job `check-version` no longer has
`secrets_optional_locally`; git-cicd's code is unchanged.

## How the output was made

One script built a new scratch repository for each run: this checkout's `git-cicd` and `git-semver` and the shipped
`jobs.json` copied to where the installers put them, the include line of `git-semver/docs/jobs.md`, a job `test`
without `branches` limits, `"files": ["src/**"]`, version 0.1.0 on `main`. `CICD_WRITE_TOKEN` was not set. "Before" ran
at 7ac391c, "after" with this change. The output is whole; the commits differ because each run makes its repository.

- **Case 1:** the branch `unit`, from `plan/x`, changes `src/a` and leaves the raise to the pull request into `main`.
- **Case 2:** the branch `raised` changes `src/a` with a raise to 0.1.1; a fix follows, checked from the commit before it.

## Case 1, before

```text
$ .vendored/pkg/git-cicd/git-cicd check --target plan/x --any-target
git-cicd check: target plan/x (from the --target argument; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target plan/x, source unit
  base 2067e62482134d73ccbcbd0afe469da2a9393761, head ef3e89e8f78ba39a039ad13ba405e98540c17cd8
  1 changed file
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
  run without a secret that is optional locally: check-version (CICD_WRITE_TOKEN)
  test: needed (src/a is in no job's paths and not in needs_nothing)
  check-version: needed (src/a is in no job's paths and not in needs_nothing)
  release: not needed (not an open job)
==> git-cicd: job test: step 1/1 ci/test.sh
tests pass
==> git-cicd: job check-version: declared secret CICD_WRITE_TOKEN is not set
==> git-cicd: job check-version: step 1/1 .vendored/pkg/git-semver/git-semver check-bump
root: FAIL: configured files changed (src/a), but the version was not raised: VERSION is still 0.1.0 (base 2067e62482134d73ccbcbd0afe469da2a9393761 has 0.1.0)
  fix: run `git-semver bump patch` on the branch, commit and push (minor or major instead of patch are accepted too)
Not making the bump: it could not be pushed: no CICD_WRITE_TOKEN: declare it on the version check job
  (pass --fix to make the commit here anyway)
  fix: run `git-semver bump patch` on the branch, commit and push
==> git-cicd: job check-version: step 1/1 .vendored/pkg/git-semver/git-semver check-bump failed; declared secret CICD_WRITE_TOKEN is not set (not set in the repository, or not passed to this run)

git-cicd report: tmp.tlQYiZUY8z at ef3e89e (the change under test; a version below is its owner's last release)
  Test / tmp.tlQYiZUY8z:test                passed  0.0s
    Test / tmp.tlQYiZUY8z@0.1.0:test:test.sh  passed  0.0s
  Check Version / git-semver:check-version  failed (step .vendored/pkg/git-semver/git-semver check-bump, exit 1; run without CICD_WRITE_TOKEN, optional locally)  0.1s
    Check Version / git-semver:check-version:git-semver  failed (exit 1)  0.1s
    the lines of its output that carry the failure, and its last lines:
    | root: FAIL: configured files changed (src/a), but the version was not raised: VERSION is still 0.1.0 (base 2067e62482134d73ccbcbd0afe469da2a9393761 has 0.1.0)
    |   fix: run `git-semver bump patch` on the branch, commit and push (minor or major instead of patch are accepted too)
    | Not making the bump: it could not be pushed: no CICD_WRITE_TOKEN: declare it on the version check job
    |   (pass --fix to make the commit here anyway)
    |   fix: run `git-semver bump patch` on the branch, commit and push
  Release / git-semver:release              not needed (not an open job)
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
  run without a secret that is optional locally: check-version (CICD_WRITE_TOKEN)
workflows match config
FAILED - 2 of 3 jobs needed, 1 passed, 1 failed
exit 1
```

## Case 1, after

```text
$ .vendored/pkg/git-cicd/git-cicd check --target plan/x --any-target
git-cicd check: target plan/x (from the --target argument; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target plan/x, source unit
  base 6fbd4bce5db88ddf43f27e1e5e14ce8cb08dc7b4, head c32ee208cebab4510f57dda07ca0cd52565e31b7
  1 changed file
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
  not run locally, a declared secret is not set: check-version (CICD_WRITE_TOKEN)
  test: needed (src/a is in no job's paths and not in needs_nothing)
  check-version: needed (src/a is in no job's paths and not in needs_nothing)
  release: not needed (not an open job)
==> git-cicd: job test: step 1/1 ci/test.sh
tests pass

git-cicd report: tmp.pYwVXmAZnY at c32ee20 (the change under test; a version below is its owner's last release)
  Test / tmp.pYwVXmAZnY:test                passed  0.0s
    Test / tmp.pYwVXmAZnY@0.1.0:test:test.sh  passed  0.0s
  Check Version / git-semver:check-version  not run locally (declared secret CICD_WRITE_TOKEN is not set)
  Release / git-semver:release              not needed (not an open job)
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
  not run locally, a declared secret is not set: check-version (CICD_WRITE_TOKEN)
workflows match config
PASSED - 2 of 3 jobs needed, 1 passed, 1 not run locally
exit 0
```

## Case 2, before

```text
$ .vendored/pkg/git-cicd/git-cicd check --target main --base 94acf5e
git-cicd check: target main (from the --target argument; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target main, source raised
  base 94acf5e184f1f61e912cbb1699f2c047f1de5d44, head 956f48f9676fec3470ba0f00818233e0ed23fae4
  1 changed file
  --base: this verdict covers only the changes from 94acf5e, so it is not the runner's for target main
  run without a secret that is optional locally: check-version (CICD_WRITE_TOKEN)
  test: needed (src/a is in no job's paths and not in needs_nothing)
  check-version: needed (src/a is in no job's paths and not in needs_nothing)
  release: not needed (not an open job)
==> git-cicd: job test: step 1/1 ci/test.sh
tests pass
==> git-cicd: job check-version: declared secret CICD_WRITE_TOKEN is not set
==> git-cicd: job check-version: step 1/1 .vendored/pkg/git-semver/git-semver check-bump
root: FAIL: configured files changed (src/a), but the version was not raised: VERSION is still 0.1.1 (base 94acf5e184f1f61e912cbb1699f2c047f1de5d44 has 0.1.1)
  fix: run `git-semver bump patch` on the branch, commit and push (minor or major instead of patch are accepted too)
Not making the bump: it could not be pushed: no CICD_WRITE_TOKEN: declare it on the version check job
  (pass --fix to make the commit here anyway)
  fix: run `git-semver bump patch` on the branch, commit and push
==> git-cicd: job check-version: step 1/1 .vendored/pkg/git-semver/git-semver check-bump failed; declared secret CICD_WRITE_TOKEN is not set (not set in the repository, or not passed to this run)

git-cicd report: tmp.tlQYiZUY8z at 956f48f (the change under test; a version below is its owner's last release)
  Test / tmp.tlQYiZUY8z:test                passed  0.0s
    Test / tmp.tlQYiZUY8z@0.1.1:test:test.sh  passed  0.0s
  Check Version / git-semver:check-version  failed (step .vendored/pkg/git-semver/git-semver check-bump, exit 1; run without CICD_WRITE_TOKEN, optional locally)  0.1s
    Check Version / git-semver:check-version:git-semver  failed (exit 1)  0.1s
    the lines of its output that carry the failure, and its last lines:
    | root: FAIL: configured files changed (src/a), but the version was not raised: VERSION is still 0.1.1 (base 94acf5e184f1f61e912cbb1699f2c047f1de5d44 has 0.1.1)
    |   fix: run `git-semver bump patch` on the branch, commit and push (minor or major instead of patch are accepted too)
    | Not making the bump: it could not be pushed: no CICD_WRITE_TOKEN: declare it on the version check job
    |   (pass --fix to make the commit here anyway)
    |   fix: run `git-semver bump patch` on the branch, commit and push
  Release / git-semver:release              not needed (not an open job)
  --base: this verdict covers only the changes from 94acf5e, so it is not the runner's for target main
  run without a secret that is optional locally: check-version (CICD_WRITE_TOKEN)
workflows match config
FAILED - 2 of 3 jobs needed, 1 passed, 1 failed
exit 1
```

## Case 2, after

```text
$ .vendored/pkg/git-cicd/git-cicd check --target main --base d896ff1
git-cicd check: target main (from the --target argument; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target main, source raised
  base d896ff18bb42f59b628d07440586d6d493f2abe5, head 22b765d3430ec5401a54dfc430b940155111ebdf
  1 changed file
  --base: this verdict covers only the changes from d896ff1, so it is not the runner's for target main
  not run locally, a declared secret is not set: check-version (CICD_WRITE_TOKEN)
  test: needed (src/a is in no job's paths and not in needs_nothing)
  check-version: needed (src/a is in no job's paths and not in needs_nothing)
  release: not needed (not an open job)
==> git-cicd: job test: step 1/1 ci/test.sh
tests pass

git-cicd report: tmp.pYwVXmAZnY at 22b765d (the change under test; a version below is its owner's last release)
  Test / tmp.pYwVXmAZnY:test                passed  0.0s
    Test / tmp.pYwVXmAZnY@0.1.1:test:test.sh  passed  0.0s
  Check Version / git-semver:check-version  not run locally (declared secret CICD_WRITE_TOKEN is not set)
  Release / git-semver:release              not needed (not an open job)
  --base: this verdict covers only the changes from d896ff1, so it is not the runner's for target main
  not run locally, a declared secret is not set: check-version (CICD_WRITE_TOKEN)
workflows match config
PASSED - 2 of 3 jobs needed, 1 passed, 1 not run locally
exit 0
```

## By hand

With this change, first on `raised` (the target by name, then by commit), last on `unit`, which did not raise. It
changed no file. The documents say `origin/main`, the target's commit in a clone.

```text
$ .vendored/pkg/git-semver/git-semver check-bump --base main
root: version raised 0.1.0 -> 0.1.1 (VERSION)
exit 0

$ .vendored/pkg/git-semver/git-semver check-bump --base 6fbd4bc
root: version raised 0.1.0 -> 0.1.1 (VERSION)
exit 0

$ .vendored/pkg/git-semver/git-semver check-bump --base main
root: FAIL: configured files changed (src/a), but the version was not raised: VERSION is still 0.1.0 (base main has 0.1.0)
  fix: run `git-semver bump patch` on the branch, commit and push (minor or major instead of patch are accepted too)
Not making the bump: it could not be pushed: no CICD_WRITE_TOKEN: declare it on the version check job
  (pass --fix to make the commit here anyway)
  fix: run `git-semver bump patch` on the branch, commit and push
exit 1
```

## git-cicd's documents

- No document of git-cicd named `check-version` as the example of `secrets_optional_locally`. The search was
  `git grep -n secrets_optional_locally` and `git grep -n check-version` over `git-cicd/`: `docs/include.md`,
  `docs/when-a-job-runs.md` and `docs/workflows.md` use the job for include lines, decisions and rows, which stay true.
- `docs/check-locally.md` has the example `contract`. It now says why that job can do its work without the secret: it
  clones a private repository, for which the machine has its own access to git. That is the job gcd-711a was made for.
- `docs/shipping-a-job.md` now says when to leave the field out.
- **No version of git-cicd.** `.vendored/configs/git-semver.json` lists the files that need one; of git-cicd's documents
  only `docs/cli.md` is among them, and it did not change.

## Consequences

- A check that names the job, `--job check-version`, without the token now fails, by git-cicd's rule for a job that was
  asked for and not run. The changelog says so.
- With the token set, a local check still runs the job, with the same wrong answers in the two cases. The issue leaves
  `branches` under `--any-target` and the meaning of `--base` out.
- This repository's own local check changes when 0.10.1 is installed under `.vendored/`.
