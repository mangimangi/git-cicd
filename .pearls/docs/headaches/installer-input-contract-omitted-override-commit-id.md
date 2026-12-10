# An installer input contract in a brief omitted the override's commit id

> Captured: 2026-12-10

## What was happening

Solo session on gcd-23dd: making the root `install.sh` and `git-cicd/install.sh` validate the version or tag they are handed. The end-of-work `.vendored/pkg/git-dev/upgrade-check` run failed in the `released`, `previous` and `tools-2026-11-28` baselines at "to the commit under test":

```
Error: install.sh was given 'cb2e1390f1b6ee9794099ac81360744f73114f81', which is neither a version (X.Y.Z or vX.Y.Z) nor a tag of a package of this repository (<package>/vX.Y.Z)
::error::git-cicd/install.sh failed for mangimangi/git-cicd:git-cicd (exit 1)
```

Fixed by taking a full 40-hex commit id as given.

## Headache

gcd-23dd: the issue listed the inputs installers get (versions, tags) but not the full commit id git-vendored's override hands them; a strict validator built to that list broke the upgrade check's 'to the commit under test' step in released/previous/tools baselines. Only the end-of-work upgrade-check run caught it. Briefs that restrict an input contract should list every caller's form, overrides included.
