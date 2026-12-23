# check-vendor-contract fails git-cicd's own package

> Captured: 2026-12-23

## What was happening

During gcd-b9e3, checking every check of the repository by hand:
`git-vendored/check-vendor-contract mangimangi/git-cicd:git-cicd` (0.15.0) exits 1, 3 of 8 checks failed.
It dry-runs `install.sh` in a directory that is not a git repository, and git-cicd's installer stops there:

```
[FAIL] Dry-run install -- exit code 2: git-cicd: not inside a git repository: fatal: not a git repository (or any of the parent directories): .git
[FAIL] Manifest written -- install.sh did not write to $VENDOR_MANIFEST
[FAIL] Manifest files exist -- skipped (no manifest)
```

`mangimangi/git-cicd:git-semver` and `:git-vendored` pass 8/8. The job is manual only, so no pull request shows it.

## Headache

check-vendor-contract fails git-cicd's own package
