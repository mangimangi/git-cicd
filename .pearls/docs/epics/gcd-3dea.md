# What four consumer migrations showed: the installer in a cloud session, a manifest that lists deleted workflows, an unset secret, and the last old names

Plan `git-dev-f30c`, follow-up after pearls, madreperla, medici and medici-dev moved to the packages (2026-12-12, all at git-vendored 0.7.1, git-semver 0.7.1, git-cicd 0.8.0). Repository: `mangimangi/git-cicd`. Base: `plan/git-dev-f30c`. No long-term support for old layouts is wanted: build only what is below.

## What was seen

1. **The installer fails in a medici-launched cloud session.** In all four repositories `python3 .vendored/install mangimangi/git-cicd:git-semver` failed on its first run:
   ```
   ::error::Cannot access repo: mangimangi/git-cicd
   fatal: could not read Username for 'https://github.com': terminal prompts disabled
   Ensure the repo exists; a private vendor needs CICD_READ_TOKEN (or CICD_WRITE_TOKEN).
   ```
   There `GH_TOKEN` and `GITHUB_TOKEN` hold a placeholder and a git proxy supplies the real credential through git's own credential handling. The installer sends the variable as its own `Authorization` header, which the proxy refuses. A plain `git ls-remote` of the same repository worked, and so did the installer under `env -u GITHUB_TOKEN -u GH_TOKEN`.
2. **A deleted workflow stays in git-vendored's manifest.** madreperla and medici `main` have neither `.github/workflows/install-vendored.yml` nor `check-vendor.yml`, and `.vendored/manifests/git-vendored.files` lists both. Only a forced reinstall (`.vendored/install git-vendored --version 0.7.1 --force`) rewrote the manifest without them (pearls did that).
3. **An unset declared secret fails late.** medici-dev had no `CICD_READ_TOKEN`. The job printed "job test: declared secret CICD_READ_TOKEN is not set", went on, and failed seconds later at a clone with "fatal: could not read Username for 'https://github.com'" (exit 128).
4. **Old names are still read.** git-vendored's `.vendored/install` and `.vendored/remove` fall back to `GIT_DEPS_OVERRIDES` and `git-deps.labels.json` (`OLD_OVERRIDES_ENVS`, `OLD_LABELS_FILES`). Their comment says "until its unit B11"; B11 is done and nothing sets or ships either name.
5. **medici's registry protects all of `.github/**` for git-vendored**, carried from its old registration (`"protected": [".github/**", ".vendored/**"]`, no `allowed`). By the check's code a change to a generated `.github/workflows/git-cicd-*.yml` from an ordinary branch is then a violation of git-vendored's rule, although git-cicd's own registry allows it. The other three have `[".vendored/**", ".github/workflows/install-vendored.yml", ".github/workflows/check-vendor.yml"]`. `protected` is a vendor-owned field (`VENDOR_OWNED_FIELDS`), yet the move kept the repository's old value.

## What to build

1. **git-vendored: a refused token header falls back to git's own credentials.** When a read of a vendor's repository with the installer's own `Authorization` header fails, the installer tries the same read once without the header (git's configured credentials) before it reports the repository as unreachable; when that works it goes on that way for that repository and says so in one line. Applies to every read the installer and `update-vendored-workspace` make through that helper. First reproduce it: a test with a remote that refuses the header and accepts the request without it.
2. **git-vendored: the manifest lists only files that are there, after any install.** An install or update of git-vendored (not only a forced one) writes `git-vendored.files` without a workflow the repository no longer has. README already says "The manifest lists only files that are there"; make it true on the plain update path and test it from madreperla's state (both workflows deleted, manifest listing them, then `.vendored/install git-vendored`: nothing reinstalled, manifest without them, one line saying so).
3. **git-cicd: a job whose declared secret is unset stops there.** The job fails before its step runs, with one line naming the job, the secret, and that it is not set in the repository (or not passed to this run). Check first where "declared secret … is not set" is printed and what relies on going on (a fork's pull request, where secrets are withheld by the host, must keep its present behaviour if it has one; read the code and the tests and say in the pull request what you found). If stopping would change a documented behaviour, keep that behaviour and make only the message at the later failure name the unset secret.
4. **git-vendored: delete the old-name fallbacks.** `GIT_DEPS_OVERRIDES`, `git-deps.labels.json` and their code, comments, usage text and tests go. A search of the three packages for `GIT_DEPS`, `git-deps` finds nothing but changelog history.
5. **git-vendored: its registration's `protected` is the vendor's on an update.** Find out why medici's `.github/**` survived the move and later installs. After an install or update of git-vendored, `protected` in its registry is what git-vendored declares, and what it declares names `.vendored/**` and only workflow files it actually installs in that repository; a repository's old wider value is replaced, one line saying what it was and what it is. If vendor-owned fields are deliberately kept on some path, say which and why in the pull request and change only what makes medici's case come out right. Test from medici's registry verbatim.

## Proof

- Tests for each item as named above; items 1, 2 and 5 also as `check-install` cases where they run through the real install path.
- The packages' tests pass in both states (the branch as it is, and a scratch copy with the packages built from this branch installed).
- While working run only the tests for what you change; the full `ci/test.sh` once before pushing.

## Release

git-vendored 0.7.2 and, if item 3 changes git-cicd, git-cicd 0.8.1; changelog entries name what a consumer sees. README of git-vendored: "Moving an install to the packages" gains one sentence on a session whose token variables hold a placeholder.

No change to any other repository.

## Issues

| Item | Issue | Scope |
|---|---|---|
| What to build 1 | gcd-3dea.1 | git-vendored: a refused token header (`_git_env`, `_hv_git_env`, `update-vendored-workspace`) is retried once with git's own credentials; reproduction test first; check-install case |
| What to build 2 | gcd-3dea.2 | git-vendored: a plain install (also the `already at <tag>, skipping` path of `install_vendor`) drops a deleted `install-vendored.yml`/`check-vendor.yml` from `git-vendored.files`; test from madreperla's state; check-install case |
| What to build 5 | gcd-3dea.3 (after gcd-3dea.2) | git-vendored: `protected`/`allowed` of its registry are git-vendored's after every install; find why medici's `.github/**` survived (`refresh_registry`'s `shipped is None`, `move_old_registry`, the skip path); test from medici's registry verbatim; check-install case |
| What to build 4 (git-vendored) | gcd-3dea.4 | git-vendored: delete `OLD_OVERRIDES_ENVS`, `OLD_LABELS_FILES` and every `GIT_DEPS`/`git-deps` mention outside its CHANGELOG |
| What to build 4 (search of the three packages) | gcd-3dea.5 | git-semver (`OVERRIDES_VARS`, the old labels-file function, README section) and git-cicd (README examples, two test filters): the same deletion |
| What to build 3 | gcd-3dea.6 | git-cicd: a job that fails with a declared secret unset names it at the failure and in the report |
| Proof, Release | gcd-3dea.7 (after all) | versions git-vendored 0.7.2, git-semver 0.7.2, git-cicd 0.8.1; changelogs; the README sentence in "Moving an install to the packages"; AGENTS.md; full `ci/test.sh` and the both-states proof |

## Refinement decisions

- **The fallback covers the handover's reads (`_hv_git_env`) as well as `_git_env`, and its retry does not reset inherited headers or credential helpers** (gcd-3dea.1). Reason: the handover reads the same repository with the same header and fails the same way, and the reset in `_auth_env` is what hides the proxy's credential.
- **Only git-vendored's two optional workflows are dropped from its manifest when they are missing; other vendors' missing files stay listed** (gcd-3dea.2). Reason: README declares only those two removable on purpose; another missing file marks a damaged install that `.vendored/check` must keep seeing.
- **The stale manifest is fixed on the skip path (`already at <tag>, skipping` in `install_vendor`), not only in install.sh** (gcd-3dea.2, gcd-3dea.3). Reason: install.sh already writes a correct manifest; madreperla's plain install never ran it because git-vendored was already at 0.7.1.
- **git-vendored declares its own `protected`/`allowed` on every run, computed from the workflows present, instead of `refresh_registry` replacing vendor-owned fields for every vendor that ships no registry** (gcd-3dea.3). Reason: the doc asks to change only what makes medici's case right; other vendors' registries are out of scope.
- **gcd-3dea.3 is blocked by gcd-3dea.2** (gcd-3dea.3). Reason: both change the skip path of `install_vendor`.
- **A job with a declared secret unset is not stopped before its steps; the failure line and the report note name the unset secret instead** (gcd-3dea.6). Reason: git-cicd/README.md (~125-135) and templates/config.schema document that the secret reaches the script unset, so the script runs; `check-version` (CICD_WRITE_TOKEN, on open, optional push) and `check-install` must keep running in a fork's pull request and a local check. The doc says to keep a documented behaviour and change only the message.
- **The old names are also deleted from git-semver and git-cicd, in a separate issue, and git-semver is released as 0.7.2** (gcd-3dea.5, gcd-3dea.7). Reason: item 4's acceptance search covers the three packages and git-semver still reads both names (`OVERRIDES_VARS` in `git-semver` and `release`, the `git-deps.labels.json` function); a change to git-semver's files needs its own patch bump.
- **`test_never_runs_git_deps.py` and check-install's git-deps tripwires are deleted, and the README sections "Old names still read" go** (gcd-3dea.4, gcd-3dea.5). Reason: the tool they guard against is gone and the sections list nothing else; the search must find only changelog history.
- **`ci/check-upgrade` and `ci/tests/` keep dropping `GIT_DEPS_OVERRIDES`** (gcd-3dea.4, gcd-3dea.5). Reason: they are not one of the three packages, and the old releases the upgrade check installs still read that name.
- **Versions, changelogs, the README sentence and AGENTS.md change once, in the release issue** (gcd-3dea.7). Reason: one release per package for the epic; one place avoids conflicting edits of VERSION and CHANGELOG (the pattern of gcd-dd2d).
