# AGENTS.md

git-semver is config-driven semantic versioning for git repositories: it decides when files changed need a version bump, bumps, tags and releases. It is to become a package of `mangimangi/git-cicd` (rule 1); until then it is its own tool repository.

## Where things are

- `git-semver` (the tool; `./git-semver --help` lists its subcommands), `release` (CI orchestration run by the `release` job), `install.sh` (installs into consumers), `git-host.requires.json` (what the host must provide), `templates/` (installed files; `templates/labels.schema` is the labels file's format). `README.md` is the contract.
- `.vendored/configs/git-semver.json` versions this repository (`"bump_on": "pull_request"`); `.vendored/configs/git-cicd.json` declares the jobs: `test`, `vendor-check`, `upgrade-check`, `version-check` (into `main` only), `release`, `update-vendored`, `remove-vendored`. `.github/workflows/` is generated from it by `.vendored/pkg/git-cicd/git-cicd generate`; never edit it.
- Python 3.11+ (`requires-python` in `pyproject.toml`), no external dependencies. Tests: `tests/` (pytest under coverage, 99% floor for `git-semver` and `release`) and `tests/bats/` (bats, for `install.sh` and `ci/`). The suite removes token variables before every test (`tests/conftest.py`, `tests/bats/helpers.bash`); a test that needs one sets a fake one.
- Run the checks as CI does: `.vendored/pkg/git-cicd/git-cicd check --setup` the first time, then `.vendored/pkg/git-cicd/git-cicd check`. Tests only: `ci/test.sh`. Upgrade check by hand: `.vendored/pkg/git-dev/upgrade-check`.
- Issues: `prl` (`prl docs`).

## The rules

The full text, with its evidence, is the owner's `rules.md` in the planning workspace (`mangimangi/git-dev`, plan `git-dev-f30c`).

1. Three packages (`git-cicd`, `git-vendored`, `git-semver`) in one tool repository, `mangimangi/git-cicd`, each with its own `VERSION`, `install.sh`, tests and `<package>/vX.Y.Z` tags; `mangimangi/git-dev` is the private workspace. (Phase B; today there are four tool repositories.)
2. A new need is a feature of the package that already owns the concern; a new package, repository or script is the owner's decision.
3. A unit names the problem felt in this workspace or a consumer that it answers; otherwise it is a roadmap entry.
4. Packages meet only through a documented file format, the repository's config naming a path or command, or an optional call that fails loudly when the other is absent; none reads another's internals.
5. A job other repositories run is shipped by the package owning the concern, in git-cicd's job format, and taken with an `include` line that limits its secrets and permissions.
6. A package's contract is its data (config schema, `jobs.json`, `--help`, host requirements); docs are generated from those and `README.md`/`docs/`, never a second copy.
7. A tool repository's automation runs its installed (vendored) release of each package, never the source under change; the source is proved by its tests and its install and upgrade checks. (Phase B.)
8. No repository schedules its own updates; the workspace starts them; the owner's packages merge on green where the registry says `"automerge": true`.
9. A release is a merge: the version is raised in the pull request, merging into `main` tags it; only the owner merges into `main`.
10. A behaviour is a git question where git can answer it; what only a host or CI platform knows sits in one delimited section of `git-cicd`, reached through its commands. (Phase B.)
11. A brief says for each new behaviour whether it is git or platform; a platform one goes to the owner.
12. A name says what the thing does or holds, never a tool that is gone; jobs are verb first; a renamed file or variable is read under its old name for one release, loudly.
13. Tests build the world they describe: a test depending on a tool, token, Python version or the network creates or removes that condition itself; a meeting point between packages names the real-path check that proves it.
14. A platform mechanism is proved by a named real run, not by recalled documentation.
15. Read how the code does a thing before proposing to change it, and run a fix on the real path before calling it done.

When the rules are silent, or a boundary is unclear, stop and ask the owner; do not decide by building.

To be renamed (built later, in one go; use today's names until then): `upgrade-check` → `check-upgrade`, `version-check` → `check-version`, `vendor-check` → `check-vendored`, `VENDOR_PAT` → `CICD_READ_TOKEN`, the labels file → `release-labels.json`.

## Process

- Never edit a vendor-protected file (`.vendored/pkg/`, `.vendored/install`, `.vendored/check`) and never run `.vendored/install` or `.vendored/remove` by hand; vendors are updated by the `update-vendored` job and removed by the `remove-vendored` job.
- A release is made by raising the version in the pull request: a change to a file in `files` of `.vendored/configs/git-semver.json` needs `./git-semver bump patch --no-push` (or `minor`/`major`) in the same pull request. `version-check` fails until it is raised, and pushes the patch bump itself when `CICD_WRITE_TOKEN` is set. Merging into `main` tags it.
- The thing to wait on is the `Verdict / git-cicd:verdict` commit status.
- After changing `.vendored/configs/git-cicd.json`, run `.vendored/pkg/git-cicd/git-cicd generate` and commit what it writes under `.github/workflows/`.
- One commit per logical change.

## From incidents

- On a branch stacked on another than `main`, a local check reports vendored files as changed; set `GITHUB_BASE_REF` to the target branch too ([headache](.pearls/docs/headaches/local-check-vendor-check-wrong-base.md)).
