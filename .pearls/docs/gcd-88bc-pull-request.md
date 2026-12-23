# gcd-88bc: publish-docs, a runner job per job, cheap install pull requests

Issue: gcd-88bc (`prl show gcd-88bc`). This is the text of its pull request.

## What changes

- **`publish-docs`** is taken from `.vendored/pkg/git-cicd/jobs.json` (AC1), limited to `CICD_WRITE_TOKEN`, with `paths`: the config, the installed fonts, and each package's `contract.json`, `VERSION`, `README.md`, `CHANGELOG.md`, `docs/**`, schemas, `templates/jobs.json` and `git-host.requires.json`. Checked against a trace of the files `docs build` opens. The site does not render the changelogs; they are listed because the issue names them, and an unchanged site pushes nothing.
- **`"runner_jobs": "per-job"`** (AC1). `max_parallel` stays unset: at most eight `open` jobs, no shared resource between them, and lanes would only make a short job wait for a long one.
- **`check-vendored` gets `paths`** (`.vendored/**`, `.github/workflows/git-cicd-*.yml`) and the `test-` jobs lose what an install writes (AC3). They keep `.vendored/configs/**`; `test-git-cicd` also keeps `.vendored/manifests/*.registry`, which is edited by hand.
- Workflows regenerated with the installed 0.15.0; `git-cicd verify` and `.vendored/check` pass (AC2).
- `AGENTS.md`, `README.md` and `git-cicd/README.md` ("Developing git-cicd") describe the CI as it now is (AC4). Some row names there were out of date (`git-semver:release`, `git-vendored:update-vendored`, ...) and are corrected.

## Runner jobs of the generated Open workflow

| id | row |
|---|---|
| `decide` | `Checks / git-cicd:run` |
| `run-test-git-cicd` | `Test git-cicd / git-cicd:test-git-cicd` |
| `run-test-git-vendored` | `Test git-vendored / git-cicd:test-git-vendored` |
| `run-test-git-semver` | `Test git-semver / git-cicd:test-git-semver` |
| `run-test-ci` | `Test CI Scripts / git-cicd:test-ci` |
| `run-check-vendored` | `Check Vendored / git-cicd:check-vendored` |
| `run-check-install` | `Check Install / git-cicd:check-install` |
| `run-check-upgrade` | `Check Upgrade / git-cicd:check-upgrade` |
| `run-check-version` | `Check Version / git-semver:check-version` |
| `verdict` | `Report / git-cicd:report` |

Merge has `decide`, `run-release`, `run-publish-docs` and `verdict`.

## What `decide` says for an install pull request

`.vendored/pkg/git-cicd/git-cicd decide --trigger open --target main --base 91b2009^ --head 91b2009` (the 8 files of #139, installed 0.15.0):

| Job | Before | After |
|---|---|---|
| `test-git-cicd` | needed (8 changed files match paths) | not needed |
| `test-git-vendored` | needed (1 changed file match paths) | not needed |
| `test-git-semver` | needed (1 changed file match paths) | not needed |
| `test-ci`, `check-install`, `check-upgrade` | not needed | not needed |
| `check-vendored` | needed (no paths) | needed (8 changed files match paths) |
| `check-version` | needed (no paths) | needed (no paths) |

The files of #118 (`4b4def9`: 27 files, regenerated workflows and a changed git-semver script among them) also need only `check-vendored` and `check-version` after the change.

**What this gives up:** some tests read the installed tools, so a test that a new release breaks now fails in the next pull request that needs its suite, not in the install's. The documents say so.

An install of git-cicd itself still runs `publish-docs` when it merges ("its script changed"): the tool builds the site.

## Left to others

- **Owner:** once, after the first publish has made the branch, set the host's Pages setting to serve `gh-pages`, `/ (root)`.
- **Planning session:** read the timings of the first `per-job` runs. This pull request's own run is the first proof of `per-job` on the host.

## Versions

None raised: no file in a component's `files` changes (`git-cicd/README.md` and tests are not among them). `git-vendored/README.md` still says `test-git-vendored` runs for a file outside the package "that the suite reads (the job's `paths`)"; making that exact would need a git-vendored release, so it is left.
