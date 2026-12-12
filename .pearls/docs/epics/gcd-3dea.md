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
