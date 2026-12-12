# git-vendored: refresh the registry's declared protected on the "already at, skipping" path too

> Captured: 2026-12-12

## Context

Came up while evaluating gcd-2354.5 (commit 9833ae0). `git-vendored/install.sh` now sets `.vendored/manifests/git-vendored.registry`'s `protected` to the declared value (`declare_protected`) on every run of install.sh. But a plain `.vendored/install git-vendored` that finds git-vendored already at the newest release returns at "already at ..., skipping" in `install_existing_vendor` (`git-vendored/templates/install`) and never runs install.sh. A repository with an old, wider `protected` (medici's `[".github/**", ".vendored/**"]`) keeps it until the next release. gcd-2354.2 already added `drop_missing_from_manifest` on that same path.

## Idea

git-vendored: refresh the registry's declared protected on the "already at, skipping" path too. That path could rewrite git-vendored's `protected` to `.vendored/**` plus the workflows actually present, with the same one-line notice.
