# The agreed names, and git-semver ships its two jobs

Plan `git-dev-f30c`, units B4d and B6 (one release). Repository: `mangimangi/git-cicd` (three packages: `git-cicd/`, `git-vendored/`, `git-semver/`). Base: `plan/git-dev-f30c`.

## Why

The owner agreed a set of names in the plan ("names say what a thing does or holds; jobs are verb first"). They are built once, now that all three packages are in one repository and the repository runs its own installed packages. The consumers (pearls, madreperla, medici, medici-dev) move after this plan by a migration guide, from very old versions; they have never seen the names this unit removes. **So an old name is not kept as an alias unless this brief says so.** The owner's words: "we only need what's required to migrate the consumers; we don't anticipate long term support".

The only other user of today's names is the private workspace `mangimangi/git-dev`, which moves over in a later unit (B11). What it needs kept is listed below.

## Part 1: the renames

| Today | Becomes | Where |
|---|---|---|
| job `real-install` (and `ci/real-install.sh` or its script, wherever it lives) | `check-install` | this repository's jobs and scripts |
| job `vendor-check` (and `ci/vendor-check.sh`) | `check-vendored` | this repository's jobs and scripts |
| job `version-check` | `check-version` | this repository's jobs; shipped by git-semver (part 2) |
| git-vendored's `validate` (job, workflow, script, command) | `check-vendor-contract` | git-vendored and this repository's jobs |
| `GIT_DEPS_OVERRIDES` | `VENDORED_OVERRIDES` | git-vendored |
| `git-deps.labels.json` | `release-labels.json` | git-vendored, git-semver |
| `VENDOR_PAT` | `CICD_READ_TOKEN` for reading a private vendor; `CICD_WRITE_TOKEN` for opening the pull request | git-vendored |
| `GIT_HOST_TOKEN` | gone (the workspace check reads `CICD_READ_TOKEN`) | git-cicd |

Not in this unit: `upgrade-check` → `check-upgrade` (unit B8, when that check moves in from git-dev; the copy this repository runs today is git-dev's installed file and keeps its name until then) and `roll-out` → `update-vendored-workspace` (unit B7). `check-host` is already done.

Kept as they are: `git-host.requires.json`, `test`, `release`, `update-vendored`, `remove-vendored`, `Verdict / git-cicd:verdict`, `Checks / git-cicd:run`, the `CICD_*` job variables, the `git-cicd`, `git-semver` and `.vendored/*` commands.

Old names still read after this unit, and only these, because git-dev uses them until B11:

- `GIT_DEPS_OVERRIDES`, read when `VENDORED_OVERRIDES` is not set.
- `git-deps.labels.json`, read when a repository has no `release-labels.json`. This repository's own labels file is renamed here.

Before removing any other old name, search `mangimangi/git-dev` at its `main` (a sibling checkout may be at `../git-dev`; if you cannot read it, say so in the pull request and keep the fallback) for a use of it. If git-dev's `main` would stop working once it takes this release, keep the fallback for that name and list it in the pull request. Do not change git-dev.

Write each fallback so removing it later is one deletion, and list every remaining fallback in one place in the package's README ("Old names still read").

Generated workflow files change name with their jobs. The old generated files are removed by the same regeneration, not left behind.

## Part 2: git-semver ships `check-version` and `release`

git-semver gets a `templates/jobs.json` in git-cicd's job format, as git-vendored and git-cicd have, holding:

- `check-version`: what this repository's `version-check` job does today (`git-semver check-bump`, with `CICD_WRITE_TOKEN`, on a pull request into `main`).
- `release`: what this repository's `release` job does today (on a merge into `main`).

`git-semver/install.sh` installs the file and lists it in the manifest. This repository then takes both jobs by include, and its hand-written copies go from `.vendored/configs/git-cicd.json`. Read how an including repository changes a shipped job's branches or paths, and state it in git-semver's README in two or three sentences; a private repository limits its jobs to `main`.

If the same mechanism lets a repository limit branches, git-vendored also ships `check-vendored` (runs `.vendored/check`) and this repository takes it by include. If it does not, leave `check-vendored` as a job each repository writes and say so in the pull request.

## Part 3: four small fixes (each already described in a document in this repository)

1. **One order for the public read token.** Every place git-vendored reads a public vendor uses the same order of tokens. Find the places, pick the order the installer uses, and test it.
2. **`update-vendored` reads private vendors**, and a private vendor's dependency, with `CICD_READ_TOKEN`.
3. **The first install takes no repository-owned field.** A first install writes the vendor-owned registry fields only (`private`, `automerge`, `dependency_mode` are the repository's).
4. **Retire what no repository uses in git-semver**: `bump_on: merge`, `release bump` and `release publish`, `version-bump.yml`, `.semver/`, `templates/AGENTS.md`. Search this repository and `../git-dev` for a use first; if one is found, leave that item and say so.

If any of the four turns out not to be simple, leave it out, say why in the pull request, and file it as a headache. Do not let it hold the renames.

## What you must not do

- No change to `mangimangi/git-dev` or any other repository.
- No alias for an old name beyond the two listed (plus any you had to keep for git-dev, listed in the pull request).
- No rename the table does not list.

## Proof

- Each package's tests pass. **This unit changes what this repository has installed and what its jobs are called, so run the suites in both states**: on the branch as it is, and on a scratch copy where the packages built from this branch have been installed over it and the workflows regenerated (the last unit's `ci/test.sh` already ran both states; keep that). Tests must read job names and tool paths from this repository's files, not state them.
- `git-cicd verify` reports the workflows match the config after regeneration.
- `check-install` (the renamed real install) passes, proving the new names through a real install: `VENDORED_OVERRIDES` honoured; `GIT_DEPS_OVERRIDES` honoured when the new one is unset; `release-labels.json` read; `git-deps.labels.json` read when the new file is absent.
- A test that a first install leaves `private`, `automerge` and `dependency_mode` unset in the registry.
- A test that the included `check-version` and `release` jobs generate the same workflow steps as the hand-written ones did.

While working, run only the tests for what you changed. Run the full `ci/test.sh` once before pushing. Do not run the real install or the upgrade check locally except to prove a change to what they prove.

## Release

Minor bump for each package whose commands, files or shipped jobs change (git-vendored 0.6.0, git-semver 0.7.0; git-cicd 0.8.0 if `GIT_HOST_TOKEN` or anything else it reads changes, otherwise a patch or nothing). Each CHANGELOG lists the renames as "renamed", with the old and new name on one line, and the retired items as "removed".

`.pearls/docs/rules.md`, if this repository holds the rules page, gets the two corrections: `VENDOR_PAT` did two jobs (read and write), and old names are no longer read for a release except the two listed here.

## Issues

| Issue | Scope |
|---|---|
| gcd-56ee.1 | Part 1: this repository's jobs `real-install` → `check-install` (`git-vendored/ci/check-install.sh`), `vendor-check` → `check-vendored` (`ci/check-vendored.sh`), `version-check` → `check-version`; tests, docs, AGENTS.md, regenerate workflows |
| gcd-56ee.2 | Part 1: git-vendored `validate` → `check-vendor-contract` (command, `ci/` script, job, manual workflow, coverage gate, component files) |
| gcd-56ee.3 | Part 1: git-vendored stops reading `VENDOR_PAT` (unless git-dev needs it); `GIT_DEPS_OVERRIDES` and `git-deps.labels.json` kept as one-deletion fallbacks; README "Old names still read"; check-install proves the four name cases |
| gcd-56ee.4 | Part 1: git-cicd drops `VENDOR_PAT` as a declarable secret (unless git-dev needs it); `GIT_HOST_TOKEN` is already not read (kept test) |
| gcd-56ee.5 | Part 1: git-semver writes `release-labels.json` and refuses under `VENDORED_OVERRIDES`, with the two old-name fallbacks |
| gcd-56ee.6 | Part 2: git-semver ships `templates/jobs.json` (`check-version`, `release`), installs and manifests it; README on include and branches; generated-steps equivalence test |
| gcd-56ee.7 | Part 3.2: `update-vendored` declares `CICD_READ_TOKEN`; private vendors and their dependencies read with it |
| gcd-56ee.8 | Part 3.3: first install writes vendor-owned registry fields only |
| gcd-56ee.9 | Part 3.1: one public read-token order (installer's: `GITHUB_TOKEN`, then `GH_TOKEN`) in every reader, tested |
| gcd-56ee.10 | Release: minor bumps, CHANGELOGs, AGENTS.md, full suite in both states, PR body lists |

Owner step after the merge (not an issue, per the headache "vendor-bootstrap-planned-as-implement-task"): run `update-vendored` to install git-semver 0.7.0, git-vendored 0.6.0, git-cicd 0.8.0; then switch `.vendored/configs/git-cicd.json` to take `check-version` and `release` by an include line of `.vendored/pkg/git-semver/jobs.json`, delete the hand-written copies, run `git-cicd generate`.

## Refinement decisions

- Taking `check-version` and `release` by include in this repository is left out of the implement issues (gcd-56ee.6). It becomes an owner step after release. Reason: `.vendored/pkg/git-semver/jobs.json` exists only once the release is installed by `update-vendored` (rule 7; sessions never add files under `.vendored/`).
- `check-vendored` is not shipped by git-vendored (gcd-56ee.6, gcd-56ee.10). Reason: an include line limits only secrets and permissions (git-cicd README, "Inheriting a job from a file (include)"). So a repository cannot narrow a taken job's `branches`, and `check-vendored` runs on `**` while a private repository limits its jobs to `main`.
- `version-check` is renamed to `check-version` in the hand-written job now (gcd-56ee.1). Reason: the include switch waits for the owner step, and the name must change in this release.
- No issue for Part 3 item 4 (retire `bump_on: merge`, `release bump`/`publish`, `version-bump.yml`, `.semver/`, `templates/AGENTS.md`). The PR says so (gcd-56ee.10). Reason: git-semver 0.6.0 already removed all of it (`git-semver/CHANGELOG.md` Removed lines); the grep finds only history and tests of the removal.
- There is no labels file of this repository to rename (gcd-56ee.5). Reason: `git ls-files` finds no `git-deps.labels.json` at the root.
- `git-semver label`/`unlabel` edit `git-deps.labels.json` when only that file exists, and always create `release-labels.json` new (gcd-56ee.5). Reason: a repository's labels are not split across two files during the fallback release.
- git-semver also reads `VENDORED_OVERRIDES`, with `GIT_DEPS_OVERRIDES` as fallback (gcd-56ee.5). Reason: the brief's rename covers the variable everywhere it is read, and git-dev's upgrade-check sets the old name until B11.
- `VENDOR_PAT` is removed in git-vendored (gcd-56ee.3) and as a git-cicd declarable secret (gcd-56ee.4) only after a read-only search of git-dev `main`. Where git-dev uses it, or git-dev cannot be read, the fallback stays as one deletion and the PR lists it. Reason: the brief's rule. `../git-dev` is absent in this container, so the implementer must reach it with `gh`.
- `GIT_HOST_TOKEN` needs no code change (gcd-56ee.4). Reason: git-cicd 0.7.0 already does not read it, and `test_workspace_recorded.py` asserts that. The recorded git-host fixtures keep the old names because they are byte-for-byte recordings.
- The rules.md corrections are not made here, only noted in the PR (gcd-56ee.10). Reason: this repository holds no `rules.md` under `.pearls/docs/`, and the brief makes the correction conditional on it.
- The second-state run (packages from the branch installed over a scratch copy) is done by hand once and shown in the PR, not added to `ci/test.sh` (gcd-56ee.10). Reason: the brief says the last unit's `ci/test.sh` did it, but no such run exists (re-validated by grep). Adding it would be new scope (headache filed).
- First install drops repo-owned fields written by a vendor installer and prints one line naming them (gcd-56ee.8). Reason: a vendor author should see why the field did not stick. `--private` still sets `private`, because it is the repository's own choice.
- Display names follow the job names: Check Install, Check Vendored, Check Version, Check Vendor Contract (gcd-56ee.1, gcd-56ee.2). Reason: rule 12.
- An exception in the token-order fix (`install.sh`'s `gh` needing `GH_TOKEN`, or `install-vendored.yml`) is left out with a headache instead of a forced change (gcd-56ee.9). Reason: the brief says a fix that is not simple must not hold the renames.
- Version bumps happen once, in the release issue (gcd-56ee.10). Earlier issues add only Unreleased CHANGELOG lines. Reason: one minor bump per package for the whole release.

## Defect decisions (after the first eval)

- An adopter whose include line limits `update-vendored` to `["CICD_WRITE_TOKEN"]` widens it to `["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]`, before the update or on the update's pull request (gcd-56ee.12, gcd-56ee.13). git-vendored's README "Upgrading to 0.6.0" and its CHANGELOG 0.6.0 "Upgrading" state the one-line edit. No code changes: the update already installs 0.6.0, opens its pull request with a "Workflows not regenerated" section quoting git-cicd's refusal (the refusal names the secret and the limit), and exits non-zero until the line is widened. `check-install`'s case `regenerate-old-limit` proves this on the real path (gcd-56ee.11). Reason: detecting the limit in the installer, or editing git-cicd's config from it, would make git-vendored read its shipped jobs files or another package's config (git-vendored README "The tools are not married", rule 4). Dropping a secret outside the limit in git-cicd would change its refusal and would not help a consumer with an older git-cicd installed. Keeping `update-vendored` at `CICD_WRITE_TOKEN` would undo gcd-56ee.7. **The owner confirms this choice on the pull request** (the rule 4/5 boundary between git-cicd and git-vendored).
- `mangimangi/git-dev` at `main` has the old limit. Its `.vendored/configs/git-cicd.json` was read through the REST API on 2026-12-11 and includes `.vendored/pkg/git-vendored/jobs.json` with `{"update-vendored": {"secrets": ["CICD_WRITE_TOKEN"]}, "remove-vendored": {"secrets": ["CICD_WRITE_TOKEN"]}}`. Its update to git-vendored 0.6.0 therefore needs the edit above, on the update's pull request or before it. This repository's line is already widened (gcd-56ee.7). This is recorded here and in the pull request. git-dev is not changed (brief: no change to another repository).
- git-semver reads the two override names the way git-vendored's installer does: the first one with a non-empty value decides (gcd-56ee.14). Reason: if an empty `VENDORED_OVERRIDES` hid `GIT_DEPS_OVERRIDES`, a version installed at the old name's override could be released.

## Proof run (gcd-56ee.15)

All at `5f6991b`, pushed to `gcd-56ee/impl`, on 2026-12-11.

- **First state** (the branch as it is): `env -u PYTHONUNBUFFERED git-cicd/git-cicd check --target plan/git-dev-f30c --force` ran 5 of 9 jobs, and all 5 passed: Unit Tests (`ci/test.sh`, 768 s), Check Version, Check Vendored, Check Install (76 s, every case, `regenerate` and the new `regenerate-old-limit` among them) and Upgrade Check (3 baselines).
  - The check printed "workflows do not match the config". It printed this because it renders with the source `git-cicd/git-cicd`, whose 0.8.0 template text differs from the installed release's (headache `local-check-from-source-fails-verify-on-tool-path`).
  - `.vendored/pkg/git-cicd/git-cicd verify` (what CI runs) reports "workflows match config". The new text reaches `.github/workflows/` through `update-vendored` after the release (rule 7).
- **check-install alone**: `env -u PYTHONUNBUFFERED bash git-vendored/ci/check-install.sh` passed, exit 0, with every case passing in the anonymous run.
  - Under the old limit, the installer printed `::error::The workflows could not be regenerated: ... secret CICD_READ_TOKEN is not in the include line's limit (allowed: CICD_WRITE_TOKEN)`, as the case expects.
  - No `CICD_WRITE_TOKEN` was set here, so there was no token run. CI runs that one.
- **Second state** (this branch's packages installed over a scratch clone):
  - Commands: `git clone /root/workspace <scratch>`, `git checkout 5f6991b`, then `VENDORED_OVERRIDES="<p>=5f6991b..." python3 git-vendored/templates/install <p>` for git-vendored, git-semver and git-cicd. Each installed at the commit and regenerated the workflows (`git-cicd-manual-update-vendored.yml` changed, with this repository's widened limit). Then `.vendored/pkg/git-cicd/git-cicd generate` and `verify` ("workflows match config"), then `bash ci/test.sh`.
  - Results: git-cicd 1357 passed (100%); git-semver 545 passed (100%); bats suites passed.
  - git-vendored had 2 failures, both `_no_tmp_left` in `test_check_vendor_contract.py`. They ran while the first-state check ran its own suite at the same time (headache `parallel-ci-test-runs-trip-tmp-leak-check`). Rerun alone, `git-vendored/ci/test.sh` in the scratch gave 1400 passed, 100% coverage, and bats 1..340 passed, exit 0.
- `python3 .vendored/check --base origin/plan/git-dev-f30c` printed "No vendor file violations detected."

## Pull request (gcd-56ee.16)

The pull request is mangimangi/git-cicd#93, `gcd-56ee/impl` into `plan/git-dev-f30c`.
- Its body lists: the owner decisions (the include-limit choice for consumers with the old limit, git-dev's include line, and the rules.md correction); the two fallbacks kept; that `check-vendored` is not shipped; that Part 3 item 4 was already done in git-semver 0.6.0; the proof commands and results; and the owner steps after the merge.
- `Verdict / git-cicd:verdict` on its head `708ef9c` was success: "PASSED - 4 of 9 jobs needed, 4 passed". It was written by run 48815095103, the pull request's run. Its jobs were Checks, Check Version + Check Install, and Report.
- git-vendored's CHANGELOG 0.6.0 carries the adopter upgrade step ("Upgrading").
