# A git-vendored bootstrap from a root-layout checkout registers a package the source repository does not have

> Captured: 2026-12-10

## Context

Found while evaluating gcd-ab12.3 (commit 7a07624, `git-vendored/install.sh`) in the eval pass of epic
gcd-ab12. `git-vendored/install.sh` still reads a checkout laid out like `mangimangi/git-vendored`
(its files at the root, so `SOURCE_DIR` is empty). With no registry installed, it still writes
`.vendored/manifests/git-vendored.registry` naming `package: git-vendored` and `repo: $VENDOR_REPO`.

Reproduced from a root-layout copy of `git-vendored/`:

    VENDOR_CHECKOUT=<root-layout copy> VENDOR_REPO=mangimangi/git-vendored bash install.sh 0.4.2
    # -> {"repo": "mangimangi/git-vendored", "package": "git-vendored", ...}

The next update's handover looks for `git-vendored/vX.Y.Z` tags in `mangimangi/git-vendored`,
which has none, so it fails. The framework's own paths (`register_git_vendored` in `main`) register
git-vendored before `install.sh` runs, so nothing reaches this today. A manual bootstrap from a
future root-layout release of this code would reach it, and so might the hand-over release of
`mangimangi/git-vendored`.

## Idea

git-vendored install.sh bootstrap from a root-layout checkout registers a package the source repository does not have

When `SOURCE_DIR` is empty (root layout), write the registry without `package` (or do not write it).
Add a case for it in `git-vendored/tests/test_installer.py` / `tests/bats/install.bats`.
