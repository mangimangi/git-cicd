# gt-7ba1.5: this repository publishes its state

Released with git-docs 0.17.0 (its `docs/publishing.md` changes). Nothing that another package installs changes here.

## From a real build

`build-state` in this repository with this change, by the installed git-docs 0.16.0 and by the source alike, exit 0:

| Tool | Settings | Kind | Records |
|---|---|---|---|
| git-cicd | yes | jobs | 15 (9 of its own, 6 taken) |
| git-vendored | yes | vendors | 4 |
| git-semver | yes | components | 4 |
| git-docs | yes | | |
| tracker | | issues | 276 |
| tracker | | sessions | 261 |

There is no `policy`: this repository has no workspace file. The footer of the reference has `<a href="state/">Repository
state</a>`, that of the state site `<a href="../">Reference</a>`.

**Nothing is red between the merge and the update of the installed tools.** On the merge `publish-state` runs the
installed git-docs 0.16.0, which knows records, `directory`, `links` and the job, with the state commands of the source;
that is the first row of the build above. `publish-docs` with the new config was built with it too. The committed
workflows are written by the installed git-cicd, and its `verify` says `workflows match config`. No publish was made:
that takes the merge and its token.

## The three checks, a rule each

1. **No test holds the list of the config's jobs or include lines.** A test says what must be true of whatever jobs there
   are, and reads them from the config. It was tried: in a copy of this tree, `update-vendored-workspace` and
   `check-host` taken by an edit of `.vendored/configs/git-cicd.json` and `generate` alone left every test that reads the
   installed tools green, in all suites.
   **The issue names `git-cicd/tests/test_own_jobs.py`; three more held the list**: `test_this_repository_is_migrated` in
   `git-cicd/tests/test_workflow.py`, which `test_the_committed_workflows_are_what_generate_writes` replaces,
   `git-vendored/tests/test_git_cicd_config.py` and `git-semver/tests/test_cicd_jobs.py`. They are settled the same way,
   since otherwise the edit would have failed there.
2. **An entry of `links` is its author's, and the build does not check where it leads.** `docs/publishing.md` says so.
   `test_every_link_of_the_real_site_resolves` takes out of each page exactly the entries of the config's `links`, each of
   which must be there once, and checks every other link as before.
3. **A scratch repository takes every job that the jobs file it has installed ships**, each with the secrets it declares
   (`jobs_of` in `ci/check-upgrade`). `SHIPPED_JOBS` is gone, and no shipped job is named there. A baseline of a release
   without a job does not take it; `test_a_baseline_takes_the_jobs_its_own_release_ships` has a commit under test with a
   job no release has, for a repository that has the package and one that adds it. What follows: a new job is not proved by
   the upgrade of a repository that had the package before. `test_install_together.py`, by the same function, takes all
   that this tree ships.

## What each test of the repository's own jobs protects

In `git-cicd/tests/test_own_jobs.py`:

| Test | What it protects |
|---|---|
| `test_no_job_is_scheduled` | rule 8: the workspace starts updates, no schedule here does |
| `test_a_taken_job_has_the_secrets_its_line_grants_and_declares_them` | no job gets a secret its line does not grant, and no line grants one in vain |
| `test_an_update_of_a_package_finds_the_secrets_its_jobs_need_granted` | the next release of a package is not refused for a secret |
| `test_what_a_package_installs_is_proved_by_an_upgrade` | the `paths` of the upgrade check and the real install have every installed file; the upgrade check, which runs the change's code, has no secret |
| `test_the_committed_workflows_are_what_generate_writes` | each workflow file, and no other, is the config's |
| `test_a_job_started_by_hand_has_a_form_of_its_inputs` | a person is asked for what the job takes, and only administrators may start one |
| `test_semver_files_list_every_template` | a change to an installed file of git-cicd needs a higher version |
| `test_test_jobs_watch_no_root_installer` | a root installer that came back runs every suite |
| `test_one_test_job_per_suite` | every suite of `ci/test.sh` has a job, for every branch, without a secret |
| `test_an_install_pull_request_needs_only_cheap_jobs` | an update of the installed tools runs no suite |
| `test_a_change_needs_the_suites_that_read_it` | the `paths` of the suites |
| the tests that run `release`, `check-version`, `check-vendored`, `update-vendored` and `remove-vendored` on fakes | each calls its tool with what it is given, and sees no other secret |
| `test_a_decision_names_the_jobs_its_workflow_runs` | what `decide` says is what the workflow's runner jobs ask for |
| `test_a_job_runs_by_itself_and_reads_its_own_secrets` | each runner job has one job and its secrets, and nothing else in a workflow reads one |
| `test_updates_of_the_owners_tools_merge_on_green` and the two of a registry's fields | not about jobs; unchanged |

In the other two: `test_semver_files_are_not_needs_nothing` (a change to a file git-vendored releases still needs its
version checked) and `test_config_is_valid_and_workflows_match` (the installed git-cicd takes the config, by its own
`validate` and `verify`). What went from them repeated the config, or the shape of a shipped job, which each package's own
`test_shipped_jobs.py` holds.

## The upgrade check

`ci/check-upgrade --local` with this change, and `ci/check-installed-tools.sh`:

- The baseline `released` passes, and so do the tests that read the installed tools with this commit installed.
- **The baseline `previous` fails, and it does on `main` (576b08a) too**: `git-cicd generate` of 0.37.0 refuses the
  `secrets_optional` in the jobs file of git-docs 0.15.0, which needs git-cicd 0.38.0, as its changelog says. Each package
  is one release back by itself, and these two do not go together. It is not a job the baseline does not ship, so the
  rule above does not settle it, and it ends when both packages have had a next release, as this unit gives them.
  **The pull request is red in `check-upgrade` until the owner decides**: `"git-docs": "none"` in that baseline of
  `ci/check-upgrade.baselines.json` makes it pass, and proves less. It was not changed here, since a check is not made to
  prove less without the owner. With a baselines file that has it, `previous` passes.

## What is new, and what for

| New | What for |
|---|---|
| `jobs_file` in `ci/check-upgrade` | The path of a package's jobs file, which `jobs_of` reads and `hold_workflows` looks for; the keys of the table were it. |
| `declared`, `loaded`, `on` in `test_own_jobs.py` | The jobs as the config has them, as git-cicd resolves them and by trigger, in place of lists. |
| `.github/workflows/git-cicd-manual-publish-state.yml` | Written by `generate` for the taken job. |

`ci/tests/test_own_state.py` carries the marker `installed_tools` as a module: its one build reads the installed jobs files
and the manifests.
