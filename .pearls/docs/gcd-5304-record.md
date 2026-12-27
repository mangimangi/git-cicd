# gcd-5304: no vendor by name, nothing of the repository's overwritten, a removal removes

The record of gcd-5304. Versions: git-vendored 0.22.0, git-cicd 0.34.1 (the program of 0.34.0).

## What changes for a consumer

A vendor that replaced a file of the repository was accepted and is refused now, with nothing changed: outside
`.vendored/` a vendor writes only where nothing is, or what its own previous install copied or generated. Whoever adds a
vendor to a repository that has a file of that name, such as a workflow written by hand, removes or renames it first. The
same holds for a vendor that was removed and is added again: a removal leaves the files it generated, and they are the
repository's then. Nothing else needs an act. `.vendored/install all` updates git-vendored and git-cicd together, and
git-cicd's workflows are written again as before, with other words in the lines and in the pull request's section.

## 1. The installer names no vendor

- **Was**: a section "git-cicd's workflows" that ran `git-cicd generate` by its path after another vendor changed.
- **Is**: `regenerate(changed)`. It runs the `generates` of every installed vendor through `generated`, the function of a
  vendor's own install, but not of the vendor that changed last. What all of them write is written in one step or not at
  all. `remove` calls the same function.
- **The registry has one field more, `generates`**, written by every install (`null` for a vendor without one). An install
  leaves no manifest behind, so nothing else in a repository says what a vendor generates. The name is the manifest's, and
  only the installer writes the file. `.vendored/check` refuses an edit of it, as of the vendor's other fields.
- **A gap, once.** A registry of 0.21.2 or older has no such field, so that vendor is not run again until its next
  install. No branch bridges it, since the four tools are updated together. git-cicd is raised to 0.34.1 for this alone: a
  repository that has 0.34.0 would skip it as current. Who updates git-vendored alone, by name, closes it with
  `.vendored/install git-cicd --force`; until then git-cicd's `verify` fails if a shipped job changed.
- **A failure** is reported as before: output, reason, exit code 1, and with `--pr` a section with the commands to run. The
  vendor that changed stays installed; the repository is otherwise as before the second run.
- **`update-vendored-workspace` is unchanged.** It runs two documented commands of git-cicd, `workspace list --json` and
  `start`, at the path `.vendored/pkg/git-cicd/git-cicd` or the one in `GIT_CICD`, and reads no file of git-cicd. That is
  rule 4's optional call that fails loudly: without git-cicd it ends with exit code 2 and says which program it could not
  run.
- **The scan** reads `install`, `check` and `remove` for the names of the repository's other packages. Its list of
  exceptions is empty.

Tests, in `git-vendored/tests/test_generated_again.py` (before: `test_regenerate_workflows.py`):
`test_one_changed_both_are_run_again`, `test_the_one_that_changed_last_is_not_run_twice`,
`test_a_removal_runs_the_others`, `test_one_that_writes_outside_its_paths_leaves_all_as_it_was`,
`test_none_sees_a_token`, `test_no_command_names_another_vendor`, and those that were there.

## 2. A vendor never overwrites what is not its own

- **Was**: a `to`, or a generated file, that matched `allowed` was written over whatever was there.
- **Is**: `not_its_own` names the files that are there and that the vendor's previous install neither listed in its
  `.files` nor generated (the `paths` its registry records). `install_from` refuses before the first write.
- An untracked or ignored file counts too: the owner's text says "a path that does not exist". So does one with the same
  content: it would become protected, and deleted with the vendor.
- **Once, an exception** for generated files: the row on `not_its_own` in the table of item 4.
- A generating command that leaves an existing file as it is stops nothing.
- **No need for a flag that forces it was found.** The tests, both upgrade baselines and the install check pass without.

Tests, in `test_install_json.py`: `test_a_copied_file_that_is_there` (`allowed: ["**"]` over a tracked file, a link, an
untracked and an ignored one, at a first install and at an update), `test_a_workflow_written_by_hand_and_a_new_one`,
`test_a_generated_file_that_is_there`, `test_an_update_that_begins_to_generate_a_file_that_is_there`,
`test_a_registry_that_does_not_say_what_was_generated`. What `allowed` is
for is said in `docs/protection.md`; `docs/writing-a-vendor.md` links it.

## 3. What a vendor's code can do

The comment at the `generates` code says what holds: what the command changes outside its `paths`, in the copy it runs in,
never gets into the repository's files, and it is given no token; it runs as the user, with `HOME` and `PATH`, and reaches
what the user can. The issue's words, "it cannot change the repository's files outside its `paths`", hold for the copy
alone, since a program of the user's can write to the repository by its path; so the text says that. `docs/writing-a-vendor.md` has the section "What installing
a vendor means".

## 4. A removal removes

pearls, madreperla and medici have git-vendored 0.12.2.

| Where | What it was for | Now |
|---|---|---|
| `install`, `FORMER_ENV` | refused `VENDORED_VENDOR`, `VENDORED_VERSION`, `VENDORED_PRIVATE` (until 0.18) | deleted |
| `install`, `install_from` and `tidy_manifest` | delete `manifests/<vendor>.schema`, which installs up to 0.19 wrote; an update's ordinary clean-up leaves everything under `manifests/` | **kept**: 0.12.2 wrote it. Goes when no repository updates from 0.19 or older |
| `install`, `not_its_own` | a registry without `generates`: a file the vendor generates now counts as its own when its old `allowed` matches it. A file it copies does not: the list of files says which those are | **kept**, new here: without it the update from 0.12.2, and from 0.21.2, is refused for git-cicd's own workflows. At that one update a vendor that newly generates a file `allowed` matches could replace one of the repository's; nothing recorded tells the two apart. Goes when no registry of 0.21.2 or older is left |
| `install`, `no_longer_shipped` and `not_its_own`, `normpath` | the lists that vendors' own install scripts wrote could hold `./` | **kept**: 0.12.2 took such lists. Goes with the first row kept |
| `install`, `read_install_json` | ignores `registry.protected` | **kept**: the exception for a released `install.json` |
| `install`, the handover, and `main`'s warning for an unknown option | what any two releases rely on | **kept** for good: it is the protocol between releases, not a branch for an old one |
| `remove`, `<vendor>.schema` by name | the same copy | deleted: it deletes every `manifests/<vendor>.*`, the rule `check` uses |
| `.vendored/audit`, `.vendored/lib/` | shipped until 0.19 and 0.15 | no branch was left: an update's ordinary clean-up deletes them (tested) |
| `docs/layout.md` | said what an update from 0.19 deletes | deleted |
| `ci/check-install.sh`, `bootstrap_release` | ran `install.sh` of a release up to 0.15.0 | deleted, with `REGEN_FROM`, `REGEN_CICD`, `REGEN_OVERRIDES` and `expect_cicd` |
| `ci/check-install.sh`, `VENDOR_PAT` | unset a name nothing reads | deleted |
| `ci/check-install.sh`, case `labelled` | versions 0.7.1 to 0.7.6 | **kept**: only names of tags it puts labels on; it runs none of them. Goes with the tags |
| `ci/check-install.sh`, case `manifest-drop` | two workflows that releases before 0.12.0 installed | **kept**: the rule it proves holds for any listed file a repository deleted; the two names are its example |
| `ci/check-upgrade`, `VENDOR_` | dropped the variables an `install.sh` was given | deleted |
| `git-vendored/tests/`: updates from 0.8.0, 0.15.0 and 0.19.0 | fixed old releases | deleted |
| `ci/tests/test_install_and_update.py`: from 0.15.0, 0.16.0 and 0.17.1 | the same | one release now, 0.12.2 with those beside it. Goes, or moves up, with the last repository there. One package updated alone starts at the newest release |
| `ci/tests/test_install_together.py`: from git-cicd 0.8.2, git-vendored 0.7.2 and git-semver 0.7.2, with a branch for each older layout of a package | the update to a jobs file with `source`, which 0.8.2 refused | deleted. What it says of the shipped jobs taken together stays, from this source alone |
| `git-vendored/tests/conftest.py`, `released_commit` | found the commit of a release older than the tags | deleted: its callers went |
| `ci/tests/test_released_manifests.py`, `REFUSED_UP_TO` | 0.19.0 ships `.vendored/audit` | **kept**: the exception for released manifests |
| `test_check.py`, `test_git_cicd_config.py`, `test_adapters.py` | a schema copy that is listed, the registry's `protected`, git-semver's old `release` script, and what 0.17.1 did | deleted, or said without the old release |
| tests that `VENDOR_PAT` is ignored | a name nothing reads | deleted; `test_clean_environment.py` still removes it from a test's environment |

**What an update from 0.12.2 needs** is the first two rows kept. `test_an_update_from_the_oldest_release_in_use` runs that
update with the real releases and finds nothing left of `.vendored/audit`, `.vendored/lib/` and the copies of the schemas.

**The case `regenerate`** is built from two commits of a scratch vendor whose jobs file git-cicd's config includes. It is
smaller, reads nothing from GitHub, and proves what the old one did not: an update of one vendor writes another's files
again.

## 5. `{workflows}`

- `_named` replaces it beside `{vendor}`, with `words()["workflows"]` of the runner adapters. An entry of a list that holds
  it stands for one entry for each runner. Without an adapter of a runner, a manifest that uses it is refused with that
  reason; one that does not is installed. `install.schema` describes it, and its two examples use it.
- Tests: `test_workflows_is_each_runners_directory`, `test_workflows_without_a_runner_is_refused`, and
  `test_a_manifest_with_workflows_is_read_after_the_handover` in `ci/tests/test_install_and_update.py`.

**git-cicd's manifest is unchanged, because a released installer meets it before a handover.** An update of git-vendored
hands over first, and then all is well: that is the last test above. But `.vendored/install git-cicd`, and the job
`update-vendored` with `vendor=git-cicd`, hand nothing over. Tried with the released git-vendored 0.21.2 and git-cicd
0.34.0, updated to a git-cicd whose manifest holds `{workflows}`:

- **when a workflow changes** the update is refused: `.vendored/pkg/git-cicd/git-cicd generate changed what it may not
  (paths of generates): .github/workflows/git-cicd-manual-update-vendored.yml`. Nothing is changed, exit code 1;
- **when none changes** it succeeds, exit code 0, and the registry holds `"{workflows}git-cicd-*.yml"` in `allowed`, as
  text. Nothing says so.

The smallest options, for the owner:

1. Let git-cicd's manifest use it in a later release, once every repository has git-vendored 0.22.0. It is two lines, and
   the check is `git-vendored.version` in each repository. This one is recommended.
2. Do it now and say in git-cicd's changelog that `all` or `git-vendored` is updated first. Who does not read it gets one of
   the two results above.
3. Leave the two paths as they are for good. `{workflows}` then serves other vendors.

So one `install.json`, git-cicd's, still names a runner's directory, and `shared/tests/test_adapters.py` still lists it. In
git-vendored's documents `.github/workflows/` stands where the placeholder is explained, and in the README's and
`docs/protection.md`'s example of a git-cicd config, which has no placeholder; each says whose directory it is.

## The size

`install` has 3567 lines, 2 more than before; `install`, `check` and `remove` together have 6 fewer. The section on git-cicd
and the refusals of item 4 went. What is new, and what breaks without it:

- `not_its_own`: a vendor overwrites a file of the repository.
- `regenerate`: takes the place of two functions; without it a vendor's files are out of date after another's update.
- `generate_commands`: the pull request's two sections name the command to run; both need the same list.
- `GENERATED_HELP`: one text in two `--help`.
- the refusal of `{workflows}` without a runner: a path would begin at the repository's root.

## What was run

- `ci/test.sh git-vendored` (1313 tests, and the bats tests; 100% of lines), `ci` (223 and 214), `git-cicd`, `git-semver`
  and `git-docs`.
- `ci/check-upgrade --local`: both baselines pass.
- `git-vendored/ci/check-install.sh`, anonymous: all 18 cases pass, run in groups at the same time. `refused-header` passes
  here only with `GIT_CONFIG_GLOBAL=/dev/null`: this machine's global credential helper answers before the case's own. The
  target branch fails in the same way.
