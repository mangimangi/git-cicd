# git-vendored's removed-features test needs a release that is not in history

> Captured: 2026-12-24

## What was happening

Running `ci/test.sh git-vendored` for gcd-2bbe, which changes nothing under `git-vendored/`. The same error occurs on
its base commit `8ec9a0f`:

```
Failed: git-vendored's release 0.9.0 is not in this repository's history (a shallow checkout? CI checks out with fetch-depth: 0)
ERROR tests/test_removed_features.py::test_an_update_removes_the_installed_feedback
```

## Headache

git-vendored test_removed_features needs release 0.9.0 in git history, which was never released (0.10.1 followed), so
test_an_update_removes_the_installed_feedback errors on the plan branch and ci/test.sh git-vendored fails for every
change (seen in gcd-2bbe, also on its base 8ec9a0f).

Fixed with gcd-2bbe: the test starts from 0.8.0, which is in the history.
