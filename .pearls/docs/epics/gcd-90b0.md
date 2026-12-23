# gcd-90b0: check-install no longer reads the retired repositories

The text of this unit's pull request, and what was measured while implementing.

`git-vendored/ci/check-install.sh` now reads one repository through the network, `mangimangi/git-cicd`.

## Where the cases read from now (AC2)
- **Real vendor**: `mangimangi/git-cicd:git-semver`, installed at 0.7.3 and updated to 0.7.4 (tags `git-semver/v0.7.3`, `git-semver/v0.7.4`).
- **labelled**: this repository's `git-vendored/vX.Y.Z` tags, in a local copy where 0.7.2 and 0.7.3 are labelled (this repository labels nothing). The copy leaves out tags not below the candidate, so the never-goes-down rule is also tested when the candidate is already released.
- **override**: the head of this repository's `main`.
- **regenerate, regenerate-control**: git-vendored 0.7.2 with git-cicd 0.8.2. **regenerate-old-limit**: git-vendored 0.5.2 with git-cicd 0.7.0, the last pair before `CICD_READ_TOKEN`.

## Cases removed, and what is no longer proved (AC3)
- **first**: `all` from git-vendored 0.1.0, the first release with the handover, ends at the newest release. (`labelled` now also checks the tag's commit and the reported version after a handover to the newest release.)
- **move**: git-vendored 0.4.1, git-semver 0.5.1 and git-cicd 0.6.1 from the old repositories and root release move to the packages with the README's three commands, over the real network. Unit tests on local repositories still cover the move.
- **move-config-registry**: the same move from madreperla's `_vendor` layout.

Kept from them: the new case **current** proves that `all` with the three packages up to date changes nothing against the real source, with the never-goes-down line. Every bootstrap now checks that `.commit` is the checkout's HEAD.

The new case **root** installs, updates and removes a root vendor from a repository built locally (`file://`): git-semver 0.1.2 was that proof, and no root vendor is released here. Every other case keeps its claim.

## How the reads were checked (AC1)
- Searched `ci/`, the packages' `ci/` and `tests/` for the three names and for `GV_URL`, `VENDOR_SPEC`, `SEMVER_SPEC`, `MOVE_*`, `GV_OLD_REPO`. What is left is strings: parsed URLs, registry fixtures, comments. `ci/real-install.sh` does not exist; `ci/check-upgrade` names only `mangimangi/git-cicd`. Old releases that unit tests use come from this repository's history.
- Ran `check-install` with the retired URLs rewritten to a missing path and every git command logged: the only GitHub URLs were `git-cicd.git` and the unreadable case's deliberately missing `git-cicd-check-install-no-such-repo.git`.
- Ran the whole test suite with the proxy pointed at a closed port and git logged: all passed, and no git command named a retired repository.
- A new bats test fails if a command or a code line of the script names one.

## Installer code that serves installs registered to the retired repositories (AC4)
All of it is **left**: none is both small and certain, and removing it is a change to the installer's behaviour with many tests.
- `git-vendored/install.sh:115-123`: reads a checkout laid out as the old repository (files at the root).
- `git-vendored/install.sh:387-484`, called at 500: `OLD_REPO`, `move_old_registry`, which moves a registration naming the old repository to the package. It is the only way out for such an install.
- `git-vendored/install.sh:540-576`: only the "installed from the old repository" exits of `declare_protected`; the rest serves every install.
- `git-vendored/templates/install:2921-2973`: `GIT_VENDORED_REGISTRY`, `unregistered_git_vendored`, `register_git_vendored`, for a git-vendored installed with no registry (before 0.5.0). They register the retired repository, so the update that follows cannot work; the README now says to bootstrap instead. **Worth an owner decision.**
- `git-vendored/templates/install:3394`, used at 3728: `_HV_DEFAULT_REPO`, the same default in the handover; `_HV_REPAIR` (3404), its repair text for a registry with no package.
- `git-vendored/templates/install:2843-2903` and the `moving` branches of `install_existing_vendor` (1824-1944): `vendor_to_move`, `move_vendor`, `remove_unlisted`. Not only for the retired repositories: they also move a root git-cicd of this repository to its package.
- `git-vendored/templates/remove`: nothing.

## Documents and versions (AC5)
The header of `check-install.sh` describes the cases as they are. The READMEs, `AGENTS.md` and `docs/adoption.md` name the old repositories only as retired. README and docs changes ask for a bump: git-vendored 0.7.7, git-semver 0.7.5, each with a changelog entry. No installed file changes. `ci/tests/test_install_together.py` needed no change: it pins older releases as its start and reads the end from the checkout.

## Measured while implementing

Run locally in the session at commit `bcb46f6927446f6d5fe57697131fdd57989d634f` (pushed), the retired repositories' URLs rewritten to a missing path, through the real network: `git-vendored/ci/check-install.sh` with `CICD_WRITE_TOKEN` set from the session's `GH_TOKEN` (the placeholder its git proxy exchanges, not the repository's own secret). Its lines, exit code 0:

```
check-install: git-semver 0.7.3 installed, manifests complete
check-install: git-semver 0.7.4 installed, manifests complete
check-install: anonymous run, case install, passed
check-install: git-vendored 0.7.3 refused, nothing changed
check-install: latest (0.7.6) below the candidate 0.7.7 installed nothing
check-install: latest git-vendored is 0.7.6, past the labelled releases
check-install: anonymous run, case labelled, passed
check-install: anonymous run, case override, passed
check-install: git-semver 0.7.3 installed, manifests complete
check-install: anonymous run, case remove, passed
check-install: anonymous run, case registry, passed
check-install: git-semver 0.7.3 installed, manifests complete
check-install: anonymous run, case upgrade, passed
check-install: git-semver 0.7.3 installed, manifests complete
check-install: git-semver 0.7.4 installed, manifests complete
check-install: anonymous run, case unreadable, passed
check-install: anonymous run, case regenerate, passed
check-install: anonymous run, case regenerate-old-limit, passed
check-install: anonymous run, case regenerate-control, passed
check-install: anonymous run, case package, passed
check-install: root vendor vendor-suite added, updated and removed through git
check-install: anonymous run, case root, passed
check-install: anonymous run, case package-labelled, passed
check-install: anonymous run, case package-override, passed
check-install: anonymous run, case package-bare, passed
check-install: anonymous run, case refused-header, passed
check-install: anonymous run, case manifest-drop, passed
check-install: anonymous run, case registry-protected, passed
check-install: all in an up-to-date repository changed nothing; git-vendored stays at 0.7.7 (newest released: 0.7.6)
check-install: anonymous run, case current, passed
check-install: anonymous run, case workspace, passed
check-install: anonymous run passed
check-install: time: anonymous run: 100s
check-install: git-semver 0.7.3 installed, manifests complete
check-install: git-semver 0.7.4 installed, manifests complete
check-install: token (CICD_WRITE_TOKEN) run, case install, passed
check-install: git-vendored 0.7.3 refused, nothing changed
check-install: latest (0.7.6) below the candidate 0.7.7 installed nothing
check-install: latest git-vendored is 0.7.6, past the labelled releases
check-install: token (CICD_WRITE_TOKEN) run, case labelled, passed
check-install: token (CICD_WRITE_TOKEN) run, case override, passed
check-install: git-semver 0.7.3 installed, manifests complete
check-install: token (CICD_WRITE_TOKEN) run, case remove, passed
check-install: token (CICD_WRITE_TOKEN) run, case registry, passed
check-install: git-semver 0.7.3 installed, manifests complete
check-install: token (CICD_WRITE_TOKEN) run, case upgrade, passed
check-install: git-semver 0.7.3 installed, manifests complete
check-install: git-semver 0.7.4 installed, manifests complete
check-install: token (CICD_WRITE_TOKEN) run, case unreadable, passed
check-install: token (CICD_WRITE_TOKEN) run, case regenerate, passed
check-install: token (CICD_WRITE_TOKEN) run, case regenerate-old-limit, passed
check-install: token (CICD_WRITE_TOKEN) run, case regenerate-control, passed
check-install: token (CICD_WRITE_TOKEN) run, case package, not run: it reads nothing the token changes (the anonymous run proved it)
check-install: token (CICD_WRITE_TOKEN) run, case root, not run: it reads nothing the token changes (the anonymous run proved it)
check-install: token (CICD_WRITE_TOKEN) run, case package-labelled, not run: it reads nothing the token changes (the anonymous run proved it)
check-install: token (CICD_WRITE_TOKEN) run, case package-override, not run: it reads nothing the token changes (the anonymous run proved it)
check-install: token (CICD_WRITE_TOKEN) run, case package-bare, not run: it reads nothing the token changes (the anonymous run proved it)
check-install: token (CICD_WRITE_TOKEN) run, case refused-header, not run: it reads nothing the token changes (the anonymous run proved it)
check-install: token (CICD_WRITE_TOKEN) run, case manifest-drop, passed
check-install: token (CICD_WRITE_TOKEN) run, case registry-protected, passed
check-install: all in an up-to-date repository changed nothing; git-vendored stays at 0.7.7 (newest released: 0.7.6)
check-install: token (CICD_WRITE_TOKEN) run, case current, passed
check-install: token (CICD_WRITE_TOKEN) run, case workspace, not run: it reads nothing the token changes (the anonymous run proved it)
check-install: token (CICD_WRITE_TOKEN) run passed
check-install: time: token (CICD_WRITE_TOKEN) run: 99s
check-install: passed
```

The same day: `python3 ci/check-upgrade --local` passed every baseline (2). Tests: git-cicd 1726, git-vendored 1514, git-semver 557 and ci 165 passed; every bats file passed, `ci-check-install.bats` with 135 of 135.

## The pull request's own run (AC2)

Pull request #132 (`gcd-90b0/impl` into `plan/git-dev-f30c`), opened by the planning session because `check-install` runs on nothing else. Its `pull_request` run [51282043740](https://github.com/mangimangi/git-cicd/actions/runs/51282043740), at commit `2d19c175493f4e8ffb603a84c967fa5992eb7c72`, ended in success, `Verdict / git-cicd:verdict` "PASSED - 4 of 9 jobs needed, 4 passed". The job [Check Install](https://github.com/mangimangi/git-cicd/actions/runs/51282043740/job/158418229304) ran with the repository's own `CICD_WRITE_TOKEN`. From its log (the lines on installed git-semver versions, each case's result and the totals; the rest left out):

```
check-install: git-semver 0.7.3 installed, manifests complete
check-install: git-semver 0.7.4 installed, manifests complete
check-install: anonymous run, case install, passed
check-install: anonymous run, case labelled, passed
check-install: anonymous run, case override, passed
check-install: git-semver 0.7.3 installed, manifests complete
check-install: anonymous run, case remove, passed
check-install: anonymous run, case registry, passed
check-install: git-semver 0.7.3 installed, manifests complete
check-install: anonymous run, case upgrade, passed
check-install: git-semver 0.7.3 installed, manifests complete
check-install: git-semver 0.7.4 installed, manifests complete
check-install: anonymous run, case unreadable, passed
check-install: anonymous run, case regenerate, passed
check-install: anonymous run, case regenerate-old-limit, passed
check-install: anonymous run, case regenerate-control, passed
check-install: anonymous run, case package, passed
check-install: anonymous run, case root, passed
check-install: anonymous run, case package-labelled, passed
check-install: anonymous run, case package-override, passed
check-install: anonymous run, case package-bare, passed
check-install: anonymous run, case refused-header, passed
check-install: anonymous run, case manifest-drop, passed
check-install: anonymous run, case registry-protected, passed
check-install: anonymous run, case current, passed
check-install: anonymous run, case workspace, passed
check-install: anonymous run passed
check-install: time: anonymous run: 52s
check-install: git-semver 0.7.3 installed, manifests complete
check-install: git-semver 0.7.4 installed, manifests complete
check-install: token (CICD_WRITE_TOKEN) run, case install, passed
check-install: token (CICD_WRITE_TOKEN) run, case labelled, passed
check-install: token (CICD_WRITE_TOKEN) run, case override, passed
check-install: git-semver 0.7.3 installed, manifests complete
check-install: token (CICD_WRITE_TOKEN) run, case remove, passed
check-install: token (CICD_WRITE_TOKEN) run, case registry, passed
check-install: git-semver 0.7.3 installed, manifests complete
check-install: token (CICD_WRITE_TOKEN) run, case upgrade, passed
check-install: git-semver 0.7.3 installed, manifests complete
check-install: git-semver 0.7.4 installed, manifests complete
check-install: token (CICD_WRITE_TOKEN) run, case unreadable, passed
check-install: token (CICD_WRITE_TOKEN) run, case regenerate, passed
check-install: token (CICD_WRITE_TOKEN) run, case regenerate-old-limit, passed
check-install: token (CICD_WRITE_TOKEN) run, case regenerate-control, passed
check-install: token (CICD_WRITE_TOKEN) run, case package, not run: it reads nothing the token changes (the anonymous run proved it)
check-install: token (CICD_WRITE_TOKEN) run, case root, not run: it reads nothing the token changes (the anonymous run proved it)
check-install: token (CICD_WRITE_TOKEN) run, case package-labelled, not run: it reads nothing the token changes (the anonymous run proved it)
check-install: token (CICD_WRITE_TOKEN) run, case package-override, not run: it reads nothing the token changes (the anonymous run proved it)
check-install: token (CICD_WRITE_TOKEN) run, case package-bare, not run: it reads nothing the token changes (the anonymous run proved it)
check-install: token (CICD_WRITE_TOKEN) run, case refused-header, not run: it reads nothing the token changes (the anonymous run proved it)
check-install: token (CICD_WRITE_TOKEN) run, case manifest-drop, passed
check-install: token (CICD_WRITE_TOKEN) run, case registry-protected, passed
check-install: token (CICD_WRITE_TOKEN) run, case current, passed
check-install: token (CICD_WRITE_TOKEN) run, case workspace, not run: it reads nothing the token changes (the anonymous run proved it)
check-install: token (CICD_WRITE_TOKEN) run passed
check-install: time: token (CICD_WRITE_TOKEN) run: 43s
check-install: passed
```

Commits after that one change only `.pearls/` and `.madreperla/` records.
