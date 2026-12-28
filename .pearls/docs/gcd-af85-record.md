# gcd-af85: this repository publishes its site with the installed git-docs

The record of gcd-af85. It takes over gcd-17dc, which had done requirements 1 to 4 and stopped because its brief forbade
any change under `git-cicd/`. Its two commits and the test change it left as a patch are applied here, each checked
again; its patch and its own record are not kept, and this record replaces them.

No shipped source of a package changes and no version is raised.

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

The installed git-cicd 0.20.0 wrote the workflows, and its `verify` says `workflows match config`.

## The tests that change with the config

`git-cicd/tests/test_own_jobs.py` and `git-cicd/tests/test_workflow.py` state this repository's own jobs, include lines
and workflows, so they change in the same commit as the config: each fails without the other. Nothing else under a
package changes, and `.vendored/configs/git-semver.json` lists neither file.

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
