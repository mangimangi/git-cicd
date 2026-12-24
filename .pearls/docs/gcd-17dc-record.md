# gcd-17dc: this repository's site with the installed git-docs

**Stopped, for the owner to decide.** Requirements 1 to 4 are done, but the unit cannot go green within requirement 5:
taking `publish-docs` breaks 24 tests under `git-cicd/tests/`, which this unit may not change.

## What stops it

| Tests | Why they fail |
|---|---|
| 23 of `git-cicd/tests/test_own_jobs.py` | they state this repository's jobs, include lines and workflows without `publish-docs` (`test_no_other_job_is_included` says so outright), and the fixture `own` does not copy git-docs's `jobs.json` |
| `git-cicd/tests/test_workflow.py::test_this_repository_is_migrated` | it lists the generated workflows |

So the jobs `test-git-cicd` and `check-upgrade` (its step `ci/check-installed-tools.sh`) fail. The config and these tests
have to change in one pull request: each fails without the other.

`gcd-17dc-git-cicd-tests.patch`, beside this record, is the change they need; it is not applied. It touches those two
files only, which no component in `.vendored/configs/git-semver.json` lists, so it raises no version. From the root:
`git apply .pearls/docs/gcd-17dc-git-cicd-tests.patch`.

**The question:** may this unit change those two test files (an exception to AC3), or does another unit take both?

## The config as committed

`.vendored/configs/git-docs.json`:

```json
{
  "title": "git- tools",
  "intro": "Four small programs that live in a repository under `.vendored/`. Together they decide which jobs a change needs, run them, report one verdict, release what merges, and publish the documentation.",
  "flow": [
    {
      "label": "Change",
      "text": "A pull request opens against a branch a job names."
    },
    {
      "label": "Needed",
      "text": "Each job's paths are matched against the changed files."
    },
    {
      "label": "Run",
      "text": "Only the needed jobs run, in one runner job where they can."
    },
    {
      "label": "Verdict",
      "text": "One required status: PASSED - 4 of 9 jobs needed, 4 passed."
    }
  ],
  "contracts": [
    "git-cicd/contract.json",
    "git-vendored/contract.json",
    "git-semver/contract.json",
    "git-docs/contract.json"
  ],
  "out": "_site",
  "branch": "docs"
}
```

Changed from the values in `gcd-54f8-record.md`: git-docs's contract and "Four", as it says; the intro also names what
git-docs does; the verdict is written as the tool writes it, `PASSED - `. The 9 jobs are still right: that many run on a
pull request here.

The include line in `.vendored/configs/git-cicd.json`:

```json
{
  "path": ".vendored/pkg/git-docs/jobs.json",
  "jobs": {
    "publish-docs": {
      "secrets": [
        "CICD_WRITE_TOKEN"
      ],
      "paths": [
        ".vendored/configs/git-docs.json",
        ".vendored/pkg/git-docs/**",
        "git-*/contract.json",
        "git-*/VERSION",
        "git-*/README.md",
        "git-*/CHANGELOG.md",
        "git-*/docs/**",
        "git-*/git-host.requires.json",
        "git-*/templates/jobs.json",
        "git-*/templates/*.schema"
      ]
    }
  }
}
```

The installed git-cicd 0.20.0 wrote the workflows, and its `verify` says `workflows match config`. The paths match each
of the 73 files checked that the site is built from.

## The pages

The installed git-docs 0.1.0 writes 62 files, 51 of them pages, without a warning. Before unit 7 there were 46 pages.

- New: `git-cicd/docs/shipping-a-job.html`, and git-docs's `index.html`, `README.html`, `docs/site.html`,
  `docs/publishing.html` and `docs/cli.html`.
- Gone: `git-cicd/docs/site.html`, whose subject moved to git-docs.

`ci/tests/test_own_site.py` builds the site with the installed tool and looks for every page a contract names. For it
`ci/setup.sh` installs `markdown` into the two virtualenvs that run the tests of `ci/`.

## `ci/check-upgrade.baselines.json`

`released` now starts git-docs at `latest`, and `python3 ci/check-upgrade --local` passes for both baselines. `previous`
keeps `none`: git-docs has one release, so there is none before it, and this baseline still proves that the package can be
added on the way. It can become `previous` after the second release.

## After the merge

The planning session checks that the job `publish-docs` runs on `main` and that the branch `docs` gets a commit.
