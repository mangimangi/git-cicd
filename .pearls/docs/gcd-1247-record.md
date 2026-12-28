# gcd-1247: a job can say it is the runner's

The record of gcd-1247. Versions: git-cicd 0.23.0, git-semver 0.11.0.

## Decisions

- **The name is `local`.** It says where the job runs, in the words the tool already prints (`not run locally`), and as
  a boolean that defaults to `true` it reads like `manual` and `blocking`; `runner_only` was not taken, since `runner`
  is already the config's field for the machine a job runs on.
- **An include line may not set it.** The existing rule is `INCLUDE_LIMIT_FIELDS`: `secrets`, `permissions`, `on`,
  `cron`, `branches` and `paths`; any other field in the limit is refused as unknown. `local` is not added there, so it
  is the author's statement, like `steps`. The rule needed no change.
- **One mechanism.** `left_out_locally` gives the reason a needed job is left out, the runner's or its unset secrets.
  The row, the note, the verdict and the JSON take it from there. A job that is the runner's never names a secret.
- **The workflows do not change.** No generator reads the field:
  `test_a_field_of_the_local_check_leaves_every_workflow_byte_identical` generates every trigger's workflows with and
  without it, for an own and an included job, in both `runner_jobs` modes. No workflow fixture changed.
- **By hand, the command has `--no-fix`.** Without it, `check-bump` with the token set may commit and push a raise.

## How the output was made

One script built a new scratch repository with a bare `origin` for each run: the tools and the shipped `jobs.json`
copied to where the installers put them, the include line of `git-semver/docs/jobs.md`, a job `test` for every branch,
`"files": ["src/**"]`, version 0.1.0 on `main`. "Before" is a329fca, "after" is this change. "Token set" is
`CICD_WRITE_TOKEN=scratch-token`, shown as `...`; the origin is a local directory, which asks for none. The commands are
shown as `git-cicd` and `git-semver`, run from `.vendored/pkg/`; the output is whole. The commits that reached the
origin follow each run.

- **Below `main`:** the branch `unit` goes into `plan/x`, changes `src/a` and leaves the raise to the later pull request
  into `main`.
- **With `--base`:** the branch `raised` changes `src/a` with a raise to 0.1.1; a fix follows, checked from the commit
  before it.

## Below main, token set, before

Right work fails, and a version commit is pushed to the branch.

```text
$ CICD_WRITE_TOKEN=... git-cicd check --target plan/x --any-target
git-cicd check: target plan/x (from the --target argument; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target plan/x, source unit
  base 63ba04714cba4ce953d3d615128f56497f0ac8ff, head c658943465b35d515b9243088a9c391416e0b661
  1 changed file
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
  test: needed (src/a is in no job's paths and not in needs_nothing)
  check-version: needed (src/a is in no job's paths and not in needs_nothing)
  release: not needed (not an open job)
==> git-cicd: job test: step 1/1 ci/test.sh
tests pass
==> git-cicd: job check-version: step 1/1 .vendored/pkg/git-semver/git-semver check-bump
root: FAIL: configured files changed (src/a), but the version was not raised: VERSION is still 0.1.0 (base 63ba04714cba4ce953d3d615128f56497f0ac8ff has 0.1.0)
  fix: run `git-semver bump patch` on the branch, commit and push (minor or major instead of patch are accepted too)
Bumping root (patch): 0.1.0 -> 0.1.1
Updated VERSION
warning: CHANGELOG.md not found, skipping changelog
Committed cf7846c5fb729c1466ccd2edab7946a610af1197: chore: bump version (root 0.1.0 -> 0.1.1)
Raised root: 0.1.0 -> 0.1.1
Made commit cf7846c5fb729c1466ccd2edab7946a610af1197 with the missing bump; the commit under test still lacked it
Pushed cf7846c5fb729c1466ccd2edab7946a610af1197 to unit
The pushed commit cf7846c5fb729c1466ccd2edab7946a610af1197 starts its own run; wait for that one

git-cicd report: scratch at c658943 (the change under test; a version below is its owner's last release)
  Test / scratch:test                       passed  0.0s
    Test / scratch@0.1.1:test:test.sh  passed  0.0s
  Check Version / git-semver:check-version  failed (step .vendored/pkg/git-semver/git-semver check-bump, exit 1)  0.1s
    Check Version / git-semver:check-version:git-semver  failed (exit 1)  0.1s
    the lines of its output that carry the failure, and its last lines:
    | root: FAIL: configured files changed (src/a), but the version was not raised: VERSION is still 0.1.0 (base 63ba04714cba4ce953d3d615128f56497f0ac8ff has 0.1.0)
    |   fix: run `git-semver bump patch` on the branch, commit and push (minor or major instead of patch are accepted too)
    | Bumping root (patch): 0.1.0 -> 0.1.1
    | Updated VERSION
    | warning: CHANGELOG.md not found, skipping changelog
    | Committed cf7846c5fb729c1466ccd2edab7946a610af1197: chore: bump version (root 0.1.0 -> 0.1.1)
    | Raised root: 0.1.0 -> 0.1.1
    | Made commit cf7846c5fb729c1466ccd2edab7946a610af1197 with the missing bump; the commit under test still lacked it
    | Pushed cf7846c5fb729c1466ccd2edab7946a610af1197 to unit
    | The pushed commit cf7846c5fb729c1466ccd2edab7946a610af1197 starts its own run; wait for that one
  Release / git-semver:release              not needed (not an open job)
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
workflows match config
FAILED - 2 of 3 jobs needed, 1 passed, 1 failed
exit 1

$ git log --format=%s origin/main..unit, at origin
chore: bump version (root 0.1.0 -> 0.1.1)
change
```

## Below main, token set, after

```text
$ CICD_WRITE_TOKEN=... git-cicd check --target plan/x --any-target
git-cicd check: target plan/x (from the --target argument; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target plan/x, source unit
  base 3e288f1b2fc779c8760a235128aacdcbe98b6c12, head d43487596c8ef1a19ad086850df4b063134e5e99
  1 changed file
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
  not run locally, the job is the runner's: check-version
  test: needed (src/a is in no job's paths and not in needs_nothing)
  check-version: needed (src/a is in no job's paths and not in needs_nothing)
  release: not needed (not an open job)
==> git-cicd: job test: step 1/1 ci/test.sh
tests pass

git-cicd report: scratch at d434875 (the change under test; a version below is its owner's last release)
  Test / scratch:test                       passed  0.0s
    Test / scratch@0.1.0:test:test.sh  passed  0.0s
  Check Version / git-semver:check-version  not run locally (the job is the runner's)
  Release / git-semver:release              not needed (not an open job)
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
  not run locally, the job is the runner's: check-version
workflows match config
PASSED - 2 of 3 jobs needed, 1 passed, 1 not run locally
exit 0

$ git log --format=%s origin/main..unit, at origin
change
```

## Below main, token unset, before

```text
$ git-cicd check --target plan/x --any-target
git-cicd check: target plan/x (from the --target argument; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target plan/x, source unit
  base 63ba04714cba4ce953d3d615128f56497f0ac8ff, head c658943465b35d515b9243088a9c391416e0b661
  1 changed file
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
  not run locally, a declared secret is not set: check-version (CICD_WRITE_TOKEN)
  test: needed (src/a is in no job's paths and not in needs_nothing)
  check-version: needed (src/a is in no job's paths and not in needs_nothing)
  release: not needed (not an open job)
==> git-cicd: job test: step 1/1 ci/test.sh
tests pass

git-cicd report: scratch at c658943 (the change under test; a version below is its owner's last release)
  Test / scratch:test                       passed  0.0s
    Test / scratch@0.1.0:test:test.sh  passed  0.0s
  Check Version / git-semver:check-version  not run locally (declared secret CICD_WRITE_TOKEN is not set)
  Release / git-semver:release              not needed (not an open job)
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
  not run locally, a declared secret is not set: check-version (CICD_WRITE_TOKEN)
workflows match config
PASSED - 2 of 3 jobs needed, 1 passed, 1 not run locally
exit 0

$ git log --format=%s origin/main..unit, at origin
change
```

## Below main, token unset, after

```text
$ git-cicd check --target plan/x --any-target
git-cicd check: target plan/x (from the --target argument; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target plan/x, source unit
  base 3e288f1b2fc779c8760a235128aacdcbe98b6c12, head d43487596c8ef1a19ad086850df4b063134e5e99
  1 changed file
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
  not run locally, the job is the runner's: check-version
  test: needed (src/a is in no job's paths and not in needs_nothing)
  check-version: needed (src/a is in no job's paths and not in needs_nothing)
  release: not needed (not an open job)
==> git-cicd: job test: step 1/1 ci/test.sh
tests pass

git-cicd report: scratch at d434875 (the change under test; a version below is its owner's last release)
  Test / scratch:test                       passed  0.0s
    Test / scratch@0.1.0:test:test.sh  passed  0.0s
  Check Version / git-semver:check-version  not run locally (the job is the runner's)
  Release / git-semver:release              not needed (not an open job)
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
  not run locally, the job is the runner's: check-version
workflows match config
PASSED - 2 of 3 jobs needed, 1 passed, 1 not run locally
exit 0

$ git log --format=%s origin/main..unit, at origin
change
```

## With --base, token set, before

The version was raised, and is raised and pushed a second time.

```text
$ CICD_WRITE_TOKEN=... git-cicd check --target main --base 04540ac
git-cicd check: target main (from the --target argument; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target main, source raised
  base 04540acc86fca0a8ad0bbc096868ccb90225e75a, head d9d487b5d4fe24e1b0181f4f196a65669e1a73b0
  1 changed file
  --base: this verdict covers only the changes from 04540ac, so it is not the runner's for target main
  test: needed (src/a is in no job's paths and not in needs_nothing)
  check-version: needed (src/a is in no job's paths and not in needs_nothing)
  release: not needed (not an open job)
==> git-cicd: job test: step 1/1 ci/test.sh
tests pass
==> git-cicd: job check-version: step 1/1 .vendored/pkg/git-semver/git-semver check-bump
root: FAIL: configured files changed (src/a), but the version was not raised: VERSION is still 0.1.1 (base 04540acc86fca0a8ad0bbc096868ccb90225e75a has 0.1.1)
  fix: run `git-semver bump patch` on the branch, commit and push (minor or major instead of patch are accepted too)
Bumping root (patch): 0.1.1 -> 0.1.2
Updated VERSION
warning: CHANGELOG.md not found, skipping changelog
Committed 88c27c9e389fd44a4a6712b8d592b179ecb9d9aa: chore: bump version (root 0.1.1 -> 0.1.2)
Raised root: 0.1.1 -> 0.1.2
Made commit 88c27c9e389fd44a4a6712b8d592b179ecb9d9aa with the missing bump; the commit under test still lacked it
Pushed 88c27c9e389fd44a4a6712b8d592b179ecb9d9aa to raised
The pushed commit 88c27c9e389fd44a4a6712b8d592b179ecb9d9aa starts its own run; wait for that one

git-cicd report: scratch at d9d487b (the change under test; a version below is its owner's last release)
  Test / scratch:test                       passed  0.0s
    Test / scratch@0.1.2:test:test.sh  passed  0.0s
  Check Version / git-semver:check-version  failed (step .vendored/pkg/git-semver/git-semver check-bump, exit 1)  0.1s
    Check Version / git-semver:check-version:git-semver  failed (exit 1)  0.1s
    the lines of its output that carry the failure, and its last lines:
    | root: FAIL: configured files changed (src/a), but the version was not raised: VERSION is still 0.1.1 (base 04540acc86fca0a8ad0bbc096868ccb90225e75a has 0.1.1)
    |   fix: run `git-semver bump patch` on the branch, commit and push (minor or major instead of patch are accepted too)
    | Bumping root (patch): 0.1.1 -> 0.1.2
    | Updated VERSION
    | warning: CHANGELOG.md not found, skipping changelog
    | Committed 88c27c9e389fd44a4a6712b8d592b179ecb9d9aa: chore: bump version (root 0.1.1 -> 0.1.2)
    | Raised root: 0.1.1 -> 0.1.2
    | Made commit 88c27c9e389fd44a4a6712b8d592b179ecb9d9aa with the missing bump; the commit under test still lacked it
    | Pushed 88c27c9e389fd44a4a6712b8d592b179ecb9d9aa to raised
    | The pushed commit 88c27c9e389fd44a4a6712b8d592b179ecb9d9aa starts its own run; wait for that one
  Release / git-semver:release              not needed (not an open job)
  --base: this verdict covers only the changes from 04540ac, so it is not the runner's for target main
workflows match config
FAILED - 2 of 3 jobs needed, 1 passed, 1 failed
exit 1

$ git log --format=%s origin/main..raised, at origin
chore: bump version (root 0.1.1 -> 0.1.2)
fix
raise
```

## With --base, token set, after

```text
$ CICD_WRITE_TOKEN=... git-cicd check --target main --base f603be2
git-cicd check: target main (from the --target argument; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target main, source raised
  base f603be29b349d2d31f43204fb2a256fe299f6375, head 2d71d5f9d5a1f8849e0d7b3cab02baf718d2850a
  1 changed file
  --base: this verdict covers only the changes from f603be2, so it is not the runner's for target main
  not run locally, the job is the runner's: check-version
  test: needed (src/a is in no job's paths and not in needs_nothing)
  check-version: needed (src/a is in no job's paths and not in needs_nothing)
  release: not needed (not an open job)
==> git-cicd: job test: step 1/1 ci/test.sh
tests pass

git-cicd report: scratch at 2d71d5f (the change under test; a version below is its owner's last release)
  Test / scratch:test                       passed  0.0s
    Test / scratch@0.1.1:test:test.sh  passed  0.0s
  Check Version / git-semver:check-version  not run locally (the job is the runner's)
  Release / git-semver:release              not needed (not an open job)
  --base: this verdict covers only the changes from f603be2, so it is not the runner's for target main
  not run locally, the job is the runner's: check-version
workflows match config
PASSED - 2 of 3 jobs needed, 1 passed, 1 not run locally
exit 0

$ git log --format=%s origin/main..raised, at origin
fix
raise
```

## With --base, token unset, before

```text
$ git-cicd check --target main --base 04540ac
git-cicd check: target main (from the --target argument; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target main, source raised
  base 04540acc86fca0a8ad0bbc096868ccb90225e75a, head d9d487b5d4fe24e1b0181f4f196a65669e1a73b0
  1 changed file
  --base: this verdict covers only the changes from 04540ac, so it is not the runner's for target main
  not run locally, a declared secret is not set: check-version (CICD_WRITE_TOKEN)
  test: needed (src/a is in no job's paths and not in needs_nothing)
  check-version: needed (src/a is in no job's paths and not in needs_nothing)
  release: not needed (not an open job)
==> git-cicd: job test: step 1/1 ci/test.sh
tests pass

git-cicd report: scratch at d9d487b (the change under test; a version below is its owner's last release)
  Test / scratch:test                       passed  0.0s
    Test / scratch@0.1.1:test:test.sh  passed  0.0s
  Check Version / git-semver:check-version  not run locally (declared secret CICD_WRITE_TOKEN is not set)
  Release / git-semver:release              not needed (not an open job)
  --base: this verdict covers only the changes from 04540ac, so it is not the runner's for target main
  not run locally, a declared secret is not set: check-version (CICD_WRITE_TOKEN)
workflows match config
PASSED - 2 of 3 jobs needed, 1 passed, 1 not run locally
exit 0

$ git log --format=%s origin/main..raised, at origin
fix
raise
```

## With --base, token unset, after

```text
$ git-cicd check --target main --base f603be2
git-cicd check: target main (from the --target argument; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target main, source raised
  base f603be29b349d2d31f43204fb2a256fe299f6375, head 2d71d5f9d5a1f8849e0d7b3cab02baf718d2850a
  1 changed file
  --base: this verdict covers only the changes from f603be2, so it is not the runner's for target main
  not run locally, the job is the runner's: check-version
  test: needed (src/a is in no job's paths and not in needs_nothing)
  check-version: needed (src/a is in no job's paths and not in needs_nothing)
  release: not needed (not an open job)
==> git-cicd: job test: step 1/1 ci/test.sh
tests pass

git-cicd report: scratch at 2d71d5f (the change under test; a version below is its owner's last release)
  Test / scratch:test                       passed  0.0s
    Test / scratch@0.1.1:test:test.sh  passed  0.0s
  Check Version / git-semver:check-version  not run locally (the job is the runner's)
  Release / git-semver:release              not needed (not an open job)
  --base: this verdict covers only the changes from f603be2, so it is not the runner's for target main
  not run locally, the job is the runner's: check-version
workflows match config
PASSED - 2 of 3 jobs needed, 1 passed, 1 not run locally
exit 0

$ git log --format=%s origin/main..raised, at origin
fix
raise
```

## Named with --job, after

```text
$ CICD_WRITE_TOKEN=... git-cicd check --target plan/x --any-target --job check-version
git-cicd check: target plan/x (from the --target argument; pass --target or set CICD_TARGET_BRANCH to name another)
git-cicd decide: trigger open, target plan/x, source unit
  base 10332374cd67d1f6b6f5ea134403939660016266, head 916f4f50dfa9c70ef974fd6b2c762e08ee31a8f1
  1 changed file
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
  not run locally, the job is the runner's: check-version
  test: not needed (not selected (--job check-version))
  check-version: needed (src/a is in no job's paths and not in needs_nothing)
  release: not needed (not selected (--job check-version))

git-cicd report: scratch at 916f4f5 (the change under test; a version below is its owner's last release)
  Test / scratch:test                       not needed (not selected (--job check-version))
  Check Version / git-semver:check-version  not run locally (the job is the runner's)
  Release / git-semver:release              not needed (not selected (--job check-version))
  --any-target: branches were not applied, so this verdict is not the runner's for target plan/x
  not run locally, the job is the runner's: check-version
workflows match config
FAILED - nothing was run: 1 of 3 jobs needed, 1 not run locally; named with --job and not run, the job is the runner's: check-version
exit 1

$ git log --format=%s origin/main..unit, at origin
change
```

## The JSON of one run

`git-cicd check --target main --base <commit that passed> --result result.json`, token set, after:

```json
{
  "verdict": "passed",
  "line": "PASSED - 2 of 3 jobs needed, 1 passed, 1 not run locally",
  "target": "main",
  "base": "f603be29b349d2d31f43204fb2a256fe299f6375",
  "head": "2d71d5f9d5a1f8849e0d7b3cab02baf718d2850a",
  "notes": [
    "--base: this verdict covers only the changes from f603be2, so it is not the runner's for target main",
    "not run locally, the job is the runner's: check-version"
  ],
  "jobs": [
    {
      "name": "test",
      "needed": true,
      "reason": "src/a is in no job's paths and not in needs_nothing",
      "outcome": "passed",
      "blocking": true,
      "seconds": 0.008
    },
    {
      "name": "check-version",
      "needed": true,
      "reason": "src/a is in no job's paths and not in needs_nothing",
      "outcome": "not run locally",
      "blocking": true,
      "seconds": null,
      "not_run_reason": "the job is the runner's"
    },
    {
      "name": "release",
      "needed": false,
      "reason": "not an open job",
      "outcome": "not needed",
      "blocking": true,
      "seconds": null
    }
  ]
}
```

## By hand

With the token set, on `raised`, then on `unit`. Nothing was committed or pushed.

```text
$ CICD_WRITE_TOKEN=... git-semver check-bump --base origin/main --no-fix
root: version raised 0.1.0 -> 0.1.1 (VERSION)
exit 0

$ CICD_WRITE_TOKEN=... git-semver check-bump --base origin/main --no-fix
root: FAIL: configured files changed (src/a), but the version was not raised: VERSION is still 0.1.0 (base origin/main has 0.1.0)
  fix: run `git-semver bump patch` on the branch, commit and push (minor or major instead of patch are accepted too)
exit 1
```

## Consequences

- git-cicd before 0.23.0 refuses git-semver 0.11.0's `jobs.json`. Both changelogs say so; there is no compatibility
  code.
- This repository's own local check changes when both releases are installed under `.vendored/`.
