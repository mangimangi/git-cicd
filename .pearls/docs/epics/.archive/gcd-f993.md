# The workspace update job and the upgrade check come in from git-dev

Plan `git-dev-f30c`, units B7 and B8 (one release). Repository: `mangimangi/git-cicd` (packages `git-cicd/`, `git-vendored/`, `git-semver/`). Base: `plan/git-dev-f30c`.

## Why

The private workspace `mangimangi/git-dev` still carries two pieces of the tools' own work: the script that starts vendor updates across a workspace's repositories (`ci/roll-out.sh`, job `roll-out`) and the upgrade check (`checks/upgrade-check`, shipped to this repository as the vendor `git-dev`). The plan ends with git-dev shipping nothing: both move here, under their agreed names. The next unit (B11) then empties git-dev.

Read both in git-dev at its `main` before writing anything (a sibling checkout may be at `../git-dev`; this repository also has the upgrade check installed at `.vendored/pkg/git-dev/`). Read their tests too (`tests/bats/roll-out.bats`, and the upgrade check's tests) and bring across every test that still describes wanted behaviour. Do not change git-dev.

The consumers migrate after this plan from very old versions, by a guide, and are not supported on an old update path. **No alias for an old name, and no baseline for a release of the old repositories**, unless this brief says so.

## Part 1 (B7): git-vendored ships `update-vendored-workspace`

A job in `git-vendored/templates/jobs.json`, manual and on a schedule, with a script beside `update-vendored.sh`, that starts `update-vendored` in every repository of a workspace that needs it. It is git-dev's `roll-out`, with these changes:

- **The list of repositories comes from `git-cicd workspace list`**, not from reading a workspace file. git-vendored does not read git-cicd's files. If `git-cicd workspace list` does not give what the script needs (each repository's name and url, machine-readable), add that to git-cicd in this unit and say so.
- **The start is `git-cicd start update-vendored`**, as today.
- **It knows packages.** A vendor installed from `owner/repo:package` is behind when its installed version is lower than the source's newest `<package>/vX.Y.Z` tag. Read how the installer resolves "latest" and use the same rule; do not write a second one if the installer's can be called or shared.
- **Labels are read.** A release ruled out by a label in the source's `release-labels.json` (`defect`, `eol`) is not "newest": the job starts an update only where a vendor is behind its newest unlabelled release. See `.pearls/docs/ideas/a-read-of-what-is-outdated-that-respects-labels.md`. If the installer already has this read, use it.
- Inputs as today: `vendor` (default `all`) and `mode` (`outdated`, the default and what the schedule runs; `everywhere`).
- Secrets: what it needs and no more. It reads other repositories (`CICD_READ_TOKEN`) and starts workflows in them (`CICD_WRITE_TOKEN`); if one token can do both in practice, still declare the two by their purpose.
- A repository that cannot be read is named with git's reason and started, as today. Exit 1 when any start failed, 2 for a usage error. No token is ever printed.

This repository is not a workspace and does not take the job. Its proof is its tests and one `check-install` case that runs it against scratch repositories through git.

git-vendored's README gets a short section: what the job does, what a workspace must have for it (git-cicd installed, a `git-cicd.workspace.json`), its two inputs, its secrets.

## Part 2 (B8): `check-upgrade` lives in this repository

The upgrade check proves that a repository on an earlier release of the three packages can take the commit under test. It tests the three packages together, so it is this repository's own check, not part of a package: put it under `ci/` (script, baselines file, tests), as the job `check-upgrade`, in place of the job `upgrade-check` that runs `.vendored/pkg/git-dev/upgrade-check`.

- **Baselines: `released` and `previous` only**, each naming the three packages of this repository (`mangimangi/git-cicd:git-vendored`, `:git-semver`, `:git-cicd`) by the requests `latest` and `previous`. `tools-2026-11-28` and `consumers-2026-11` are dropped, with the code that exists only for them (the `gh` and token need of old git-vendored, the old repositories as sources, `git-host` as a tool). Say in the pull request what was deleted.
- The "as released" rehearsal step stays: before a merge releases, the check installs what the merge would release.
- **A local mode, if it is simple**: the check can prove a commit that is not pushed, reading the packages from the local checkout. Three documents describe the need: `upgrade-check-fails-locally-before-push.md`, `local-cicd-check-needs-push-and-bump-writes-auto-changelog.md`, `real-install-override-to-head-needs-pushed-commit.md` (find them under `.pearls/docs/`). If it is not simple, leave it, say why, and keep the documents.
- The line "kept equal to git-dev's VERSION" and its test go; the check has no version of its own.
- The job's `paths` cover what can break an upgrade: the three packages and `ci/`.

Then this repository stops using the vendor `git-dev`: no job, test, script or document here calls or reads `.vendored/pkg/git-dev/`. **Do not remove the installed vendor's files yourself** (sessions do not run `.vendored/install` or `.vendored/remove`); the planning session starts this repository's Remove Vendored job after the merge. Tests must pass both with the vendor's files present and absent.

## Part 3: this repository takes git-semver's shipped jobs

git-semver 0.7.0 ships `check-version` and `release` in `.vendored/pkg/git-semver/jobs.json`, and it is installed here. `.vendored/configs/git-cicd.json` takes both by an include line; the hand-written copies go; `git-cicd generate` is run and its output committed. The generated workflows' steps for those two jobs are the same as before (a test or a diff in the pull request shows it).

## Part 4: one small fix

**A release per new version tag.** When a release run pushes a tag and then fails, the next run finds the tag and makes no release page for it (this happened: `git-cicd/v0.7.0` has a tag and no release). `release` creates the release page for any version tag of the commit that has none, whether or not this run created the tag. Test it. If it is not simple, leave it and file a headache.

## What you must not do

- No change to `mangimangi/git-dev` or any other repository.
- No rename beyond `roll-out` → `update-vendored-workspace` and `upgrade-check` → `check-upgrade`.
- No baseline, source or code path for the old repositories (`mangimangi/git-vendored`, `git-semver`, `git-host`).

## Proof

- Each package's tests and `ci/`'s tests pass. **This unit changes this repository's jobs and what it uses of its installed vendors, so run the suites in both states**: the branch as it is, and a scratch copy with the packages built from this branch installed over it, the workflows regenerated, and `.vendored/pkg/git-dev/` with its manifest removed. Tests read job names and tool paths from this repository's files.
- `git-cicd verify` reports the workflows match the config.
- `check-upgrade` passes on this branch for both baselines, run once before pushing.
- `check-install` passes, with its new case for `update-vendored-workspace`.

While working, run only the tests for what you changed. Run the full `ci/test.sh` once before pushing.

## Release

git-vendored 0.7.0 (a new shipped job). git-semver: a patch if the release fix goes in. git-cicd: a minor only if `workspace list` gains output, otherwise nothing. Each CHANGELOG says what came from git-dev.

## Issues

- **gcd-f993.1** (Part 1, B7) — git-vendored ships `update-vendored-workspace`: the job in `git-vendored/templates/jobs.json`, the script `git-vendored/templates/update-vendored-workspace` (list from `git-cicd workspace list --json`, packages, labels through the installer's own functions), shipped by `git-vendored/install.sh`, tests (roll-out.bats ported), coverage gate.
- **gcd-f993.2** (Part 1, B7) — `check-install` case `workspace`, git-vendored README section, git-vendored 0.7.0 and CHANGELOG. Blocked by .1.
- **gcd-f993.3** (Part 2, B8) — `ci/check-upgrade`, `ci/check-upgrade.baselines.json`, `ci/tests/` from git-dev's `checks/upgrade-check` and its tests; baselines `released` and `previous` over `mangimangi/git-cicd:<package>`; tools-2026-11-28, git-host, the old repositories and the VERSION line deleted.
- **gcd-f993.4** (Part 2, B8) — own job `check-upgrade` (paths: three packages and `ci/`) replaces the git-dev include of `upgrade-check`; workflows regenerated; every test, script and document stops reading `.vendored/pkg/git-dev/`; tests pass with the vendor present and absent. Blocked by .3.
- **gcd-f993.5** (Part 2, B8) — `check-upgrade --local`: redirect the source to the local checkout for the as-released and commit-under-test steps. Blocked by .3.
- **gcd-f993.6** (Part 3) — `check-version` and `release` taken from `.vendored/pkg/git-semver/jobs.json` by an include line; hand-written copies removed; generate run, steps shown unchanged. Blocked by .4.
- **gcd-f993.7** (Part 4) — `git-semver/release` creates the release page for every version tag of the landed commit that has none; tests; git-semver patch.
- **gcd-f993.8** (Proof) — suites in both states, `git-cicd verify`, check-upgrade both baselines, check-install, `.vendored/check`, versions. Blocked by .1–.7.

## Refinement decisions

- `git-cicd workspace list --json` (`cmd_workspace_list`, git-cicd/git-cicd ~4046) already prints `{name: {url}}`, which is all the script needs: git-cicd gains nothing and is not released (gcd-f993.1, gcd-f993.8). Reason: the brief adds output only if missing.
- The workspace script is Python (`git-vendored/templates/update-vendored-workspace`) and loads the installed `.vendored/install` as a module to call `list_tags`, `read_labels`, `choose_version` and `package_prefix` (gcd-f993.1). Reason: the brief forbids a second "latest" rule where the installer's can be called; the installer is Python.
- The workspace itself is still started without `--repo`, added when `workspace list` does not name it (gcd-f993.1). Reason: "as today" in the brief; roll-out did so.
- Reads use CICD_READ_TOKEN, starts CICD_WRITE_TOKEN; the job declares both, schedule `23 7 * * *` as roll-out's (gcd-f993.1). Reason: secrets by purpose; keep today's schedule.
- A source whose labels cannot be read counts as unreadable: named and started (gcd-f993.1). Reason: the installer never resolves from tags alone.
- The check-install case uses a stub git-cicd for `start` and the checkout's real `git-cicd/git-cicd` for `workspace list` (gcd-f993.2). Reason: proof through git against scratch repositories, no real workflow start.
- check-upgrade's tests live in `ci/tests/` with a 99% coverage gate run by `ci/test.sh` (gcd-f993.3). Reason: the brief puts script, baselines and tests under `ci/`; git-dev's gate was 99%.
- `UPGRADE_CHECK_BASELINES` becomes `CHECK_UPGRADE_BASELINES` with no old name read; the override is passed as `VENDORED_OVERRIDES` and labels read from `release-labels.json` (gcd-f993.3). Reason: no alias for old names; git-vendored 0.5.2 (the oldest `previous`) already reads VENDORED_OVERRIDES.
- git-host's proof leaves check-upgrade; validity of `git-host.requires.json` is proved only if a git-cicd command can do it without a host, else dropped and said in the PR (gcd-f993.3). Reason: git-host is not a tool of the check any more.
- `consumers-2026-11` is already gone at git-dev main 2fdb76e (git-dev-d673); only `tools-2026-11-28` is left to drop (gcd-f993.3). Reason: re-validated against git-dev.
- The idea `a-read-of-what-is-outdated-that-respects-labels.md` lives in git-dev's `.pearls/docs/ideas/`, not here; its content is carried into gcd-f993.1. Reason: re-validated reference.
- `check-upgrade` keeps only the `open` trigger and stays manual like upgrade-check, with no secrets (gcd-f993.4). Reason: no other change was asked; the include limit gave it none.
- `git-cicd/README.md` examples that used git-dev's jobs.json are rewritten with git-semver's shipped jobs (gcd-f993.4). Reason: no document may read `.vendored/pkg/git-dev/`.
- The local mode is built, reusing the `url.<copy>.insteadOf` redirect the as-released step already has; if it proves not simple, it is left and the three headaches kept (gcd-f993.5). Reason: the redirect exists, so the mode looks simple.
- git-semver's `release` limit in the include is what the shipped job declares (none today) (gcd-f993.6). Reason: secrets no more than needed.
- The release-page fix stays beside the existing `gh release create` in `git-semver/release`, checking with `gh release view`; the missing `git-cicd/v0.7.0` page (a tag of an older commit) is a one-time owner step (gcd-f993.7). Reason: the brief names `release` for the fix; the fix only covers tags of the commit a run releases.

## Proof record (gcd-f993.8)

For the pull request body. Runs made by the implement session on `gcd-f993/impl`, base `origin/plan/git-dev-f30c`. Steps 3 and 4 ran at 325baed (the last package change). Steps 1 and 2 ran again at 15b08e2, after the one fix the full run found.

1. **The branch as it is** (git-dev's vendor present), in a clone at 15b08e2: `.vendored/pkg/git-cicd/git-cicd check --target plan/git-dev-f30c --force --job test --job check-vendored` → `PASSED - 2 of 9 jobs needed, 2 passed` (test 1041 s, check-vendored).
   - Suites: git-cicd 1358 passed, `git-cicd` 100%; git-vendored 1460 pytest and every bats test passed, the seven scripts 100% each; git-semver 552 passed, 100%; `ci/tests/` 155 passed, `ci/check-upgrade` 909/909 lines (100%).
   - `.vendored/pkg/git-cicd/git-cicd verify`: workflows match config.
   - The source `git-cicd/git-cicd verify`/`check` reports a mismatch here, and it reported the same at the untouched base 076db68. The committed workflows are rendered by the installed tool, so this was there before the unit; it is recorded as a headache (`source-git-cicd-check-always-fails-workflows-mismatch.md`). That is why the check was run with the installed tool, which is the tool the workflows run.
   - First full run (at 325baed): the step failed on `git-semver/tests/test_shipped_jobs.py` (2 tests still read the hand-written check-version/release that gcd-f993.6 removed), in both states. Fixed in gcd-f993.6's follow-up commit 15b08e2.
   - One rerun failed 2 tests of git-vendored's `test_check_vendor_contract.py` (`_no_tmp_left`). The state-2 suite was running at the same time in the shared `/tmp`. Run alone, they pass. Recorded as a headache (`vendor-contract-tests-read-the-shared-tmp.md`).
2. **A scratch clone with the built packages installed and git-dev removed** (at 15b08e2):
   - Installs: git-vendored via `VENDOR_CHECKOUT=<clone> bash git-vendored/install.sh 0.7.0`; git-semver and git-cicd via `VENDORED_OVERRIDES=<vendor>=325baed… python3 .vendored/install <vendor>`.
   - `.vendored/pkg/git-cicd/git-cicd generate`: no workflow changed.
   - Removed `.vendored/pkg/git-dev/` and `.vendored/manifests/git-dev.*`.
   - Result: `.vendored/pkg/git-cicd/git-cicd verify` reports the workflows match the config, and `bash ci/test.sh` exits 0, with the same counts and 100% coverage as step 1.
3. **`python3 ci/check-upgrade --local --baseline released` and `--baseline previous`**, before a push of that commit: both pass (exit 0).
   - `released` is git-vendored 0.6.0, git-semver 0.7.0, git-cicd 0.8.0; `previous` is 0.5.2, 0.6.1, 0.7.0.
   - The as-released step rehearsed git-vendored/v0.7.0 and git-semver/v0.7.1.
   - `git-cicd workspace check` found the three `git-host.requires.json` valid without a host.
   - Without `--local`, an unpushed commit is "could not be checked" (`not our ref`), as before (gcd-f993.5 agent's run).
4. **`env -u PYTHONUNBUFFERED bash git-vendored/ci/check-install.sh`** on the pushed branch: `check-install: passed` (exit 0), the `workspace` case among the cases. Anonymous run only: no `CICD_WRITE_TOKEN` was set in the session.
5. **`python3 .vendored/check --base origin/plan/git-dev-f30c`**: `No vendor file violations detected.`
6. **Versions:** git-vendored 0.6.0 → 0.7.0, git-semver 0.7.0 → 0.7.1, git-cicd unchanged at 0.8.0. `git-semver check-bump --base origin/plan/git-dev-f30c --head HEAD --no-fix` passes. The CHANGELOGs say what came from git-dev (git-vendored 0.7.0: `update-vendored-workspace` from `roll-out`) and only the fix (git-semver 0.7.1).

**What check-upgrade deleted** (gcd-f993.3):
- the baseline `tools-2026-11-28` and everything only for it: the oldest-git-vendored refusal, the newest-tag expectation for installers before labels, and the known-result path for old git-vendored;
- git-host as a tool: TOOLS, its path, its proof, and `GIT_HOST_TOKEN`. The `git-host.requires.json` validity proof moved to `git-cicd workspace check --file <scratch> --json`, which reads no host;
- the old repositories (`mangimangi/git-vendored`, `git-semver`, `git-host`) as sources. Nothing of `consumers-2026-11` remained;
- `VERSION = 0.4.0`, its comment, its test and `--version`;
- `VENDOR_PAT` from the token names;
- the old names: it passes `VENDORED_OVERRIDES` and reads `release-labels.json`;
- the tests of the deleted code.

**Owner steps after the merge:**
- start Remove Vendored for `git-dev`, and update-vendored to install git-vendored 0.7.0 and git-semver 0.7.1;
- create the missing release page once: `gh release create git-cicd/v0.7.0 --title git-cicd/v0.7.0 --generate-notes` (gcd-f993.7).
