# gcd-0c92: the documents

The record of gcd-0c92. Versions: git-cicd 0.17.1, git-vendored 0.10.1, git-semver 0.7.8 (documents, `contract.json`,
comments and two `why` texts only; no tool behaves differently).

## Line counts

"new" is a page created by this unit, "gone" one it deleted.

| Document | Before | After |
|---|---|---|
| `README.md` | 66 | 32 |
| `AGENTS.md` | 137 | 99 |
| `git-cicd/README.md` | 2801 | 79 |
| `git-cicd/docs/check-locally.md` | new | 72 |
| `git-cicd/docs/cli.md` | 672 | 672 |
| `git-cicd/docs/config.md` | new | 81 |
| `git-cicd/docs/host-facts.md` | new | 60 |
| `git-cicd/docs/include.md` | new | 105 |
| `git-cicd/docs/inputs.md` | new | 48 |
| `git-cicd/docs/installing.md` | new | 50 |
| `git-cicd/docs/report.md` | new | 63 |
| `git-cicd/docs/scripts.md` | new | 37 |
| `git-cicd/docs/secrets-and-permissions.md` | new | 61 |
| `git-cicd/docs/site.md` | new | 118 |
| `git-cicd/docs/start.md` | new | 79 |
| `git-cicd/docs/what-a-run-costs.md` | 363 | 35 |
| `git-cicd/docs/when-a-job-runs.md` | new | 69 |
| `git-cicd/docs/workflows.md` | new | 98 |
| `git-cicd/docs/workspace.md` | new | 208 |
| `git-vendored/README.md` | 587 | 87 |
| `git-vendored/docs/README.md` | 16 | gone |
| `git-vendored/docs/adding.md` | new | 45 |
| `git-vendored/docs/adoption.md` | 139 | gone |
| `git-vendored/docs/cli.md` | 239 | 239 |
| `git-vendored/docs/jobs.md` | new | 62 |
| `git-vendored/docs/labels.md` | new | 24 |
| `git-vendored/docs/layout.md` | new | 41 |
| `git-vendored/docs/overrides.md` | new | 22 |
| `git-vendored/docs/protection.md` | new | 53 |
| `git-vendored/docs/refused-install.md` | new | 44 |
| `git-vendored/docs/registry.md` | new | 33 |
| `git-vendored/docs/removing.md` | new | 24 |
| `git-vendored/docs/tokens.md` | new | 32 |
| `git-vendored/docs/updating.md` | new | 48 |
| `git-vendored/docs/vendor-install-dir-guide.md` | 268 | gone |
| `git-vendored/docs/writing-a-vendor.md` | new | 105 |
| `git-semver/README.md` | 672 | 84 |
| `git-semver/docs/README.md` | 6 | gone |
| `git-semver/docs/bumping.md` | new | 65 |
| `git-semver/docs/cli.md` | 440 | 440 |
| `git-semver/docs/comparison.md` | new | 13 |
| `git-semver/docs/config.md` | new | 76 |
| `git-semver/docs/jobs.md` | new | 25 |
| `git-semver/docs/labels.md` | new | 70 |
| `git-semver/docs/publishing.md` | new | 50 |
| `git-semver/docs/releasing.md` | new | 59 |

`docs/cli.md` is generated from `--help`; git-vendored's changed in one pointer.

## Decided

- **`docs/cli.md` is in each contract's `docs` list too.** It was rendered only inside the package's page. Listed, a
  link to it from another page works on the site, and the rule "every page is listed" has no exception.
- **git-vendored's README keeps a three-line section "An install that is refused".** The tool's messages name that
  section, and this unit changes no message. It links the page with the remedy.
- **Rule 12 is deleted whole from `AGENTS.md`; the others keep their numbers**, because tests and scripts cite them.
- **`*.md` left `needs_nothing`** in `.vendored/configs/git-cicd.json`, and `README.md`, `AGENTS.md` and the packages'
  changelogs joined the `paths` of `test-git-cicd`, which now reads them. A change to a root document runs that one
  suite. No generated workflow changes.
- **The versions are raised**, though they were above `main`'s already: `check-bump` against the plan branch asks for it.

## Tests removed

All asserted that a document holds a given text:

- `git-vendored/tests/test_shipped_jobs.py`: `test_readme_gives_the_include_line`,
  `test_readme_gives_the_workspace_include_line`, `test_readme_gives_the_by_hand_only_line`,
  `test_readme_gives_the_weekly_line`. The issue counts five; four were there.
- `git-cicd/tests/test_workspace_formats.py`: `test_there_are_examples_of_both_files`,
  `test_the_smallest_file_is_an_example`, `test_the_readme_formats_section_names_no_platform`.
- `git-cicd/tests/test_workspace_check.py`: `TestReadme.test_documents_the_check`.
- `git-cicd/tests/test_workspace_adapter_github.py`: `test_the_readme_table_names_every_fact`, and the helper that read
  the README's table; the tests of refusals take the permission from the tool's own table.
- `git-cicd/tests/test_contracts.py`: `test_every_package_document_is_named`, replaced by the new check.

Kept, reading the page the example moved to: `test_loader_and_schema_give_the_same_verdict` (`docs/workspace.md`) and
git-semver's labels example (`docs/labels.md`). Kept as they are: the tests that compare `docs/cli.md`, a generated
file, with `--help`.

Added: `git-cicd/tests/test_documents.py`. One test proves that every relative link of the documents resolves, to an
anchor where it names one, and that every page is in its contract; one proves that a broken link is found.
`test_the_real_contracts_build` now asserts that the built site has every listed page.

## Contradictions fixed: those the issue lists

- git-cicd README: the root component with its `install.sh`, `VERSION`, tag and bats; `update-vendored`'s limit; the
  planned weekly update, twice; "run on `ubuntu-latest`"; "still installs workflows"; the release `files` list. All went
  with "Developing git-cicd" or were rewritten.
- git-vendored README: `generate` from source; one "Manual" workflow; registry fields shown in `configs/<vendor>.json`
  (they are in `manifests/<vendor>.registry`, now the one answer, on `docs/registry.md`); `.vendored/config.json` as a
  registry. git-semver's table that listed git-vendored's files is gone.
- The two `docs/README.md` indexes, `docs/adoption.md` and `docs/vendor-install-dir-guide.md` are deleted. What was
  live in the last two is `docs/writing-a-vendor.md`.
- `docs/what-a-run-costs.md` is its conclusions.
- `AGENTS.md`: rule 12, the stale lines, and everything said twice.

## Contradictions fixed: found on the way

- **git-semver's `updates` example for `package.json` could not work.** The pattern `"version": ` has no `=`, so the
  code expects a bare version after it and finds a quote. The example is now `"version": "`.
- git-semver's README said a repository cannot change a taken job's `branches` or `paths`. An include line can.
- git-semver's README said by hand means a "Manual" workflow with a `job` dropdown. There is one workflow per job.
- git-semver's README called `files` and `updates` required. Neither is.
- git-semver's README did not say that no changelog entry is written while the changelog file does not exist.
- git-cicd's README said never to run `.vendored/install` by hand for a first install, and the root README said to. The
  first install has no `update-vendored` job to run, so it is by hand, on `chore/install-git-cicd`.
- git-vendored's Quick Start pinned 0.5.0. It now finds the newest tag.
- The `why` of `ci.schedules_enabled` in git-cicd's and git-vendored's `git-host.requires.json` named a weekly update
  job that ships unscheduled.
- `AGENTS.md` said everything only the platform knows is in the adapter section. Its header lists what is not.
- The installed scripts' comments and one `--help` pointed at README sections that moved, or, "Tokens", never existed.
- git-cicd's changelog had no upgrade notes for 0.5.0 and 0.5.2; they were only in the README, and moved there. Lines
  of git-cicd's and git-vendored's changelogs that pointed at deleted sections are corrected.

## Found and left

- `open.yml` and `merge.yml` under `git-cicd/templates/workflows/` still describe lanes in a comment, and the wait step
  names `git-cicd-manual.yml`. The templates are what `generate` writes, so a change rewrites every adopter's workflows;
  gcd-530f left them for that reason.
- git-vendored's `contract.json` describe `.vendored/config.json` as the vendor list of
  older installs, as `--help` does: true, since the install still refuses one that lists vendors.

## Proof

- The shell lines and configs of the three READMEs' install, smallest config and first run were run as written in a
  scratch repository, up to the steps that need a host (opening the pull request, starting a run): git-vendored 0.8.0,
  git-cicd 0.16.0 and git-semver 0.7.6 installed from the released tags, `check` passed, `check-bump` failed and passed
  as described, and the version was tagged.
- The installer on `docs/writing-a-vendor.md` was installed from a scratch repository and passed
  `check-vendor-contract`.
- The site was built with the installed git-cicd 0.16.0: 45 pages, no broken link or anchor. It was read as HTML; there
  was no browser in the session to see it drawn.
- `ci/test.sh` ran once in full: `git-cicd`, `git-semver` and `ci` passed; `git-vendored` had one failure, a word that
  names a platform in the new `why` text, corrected; that file's tests pass.
