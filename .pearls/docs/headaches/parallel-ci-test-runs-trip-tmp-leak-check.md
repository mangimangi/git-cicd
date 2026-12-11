# Parallel ci/test.sh runs trip git-vendored's temp-leak check

> Captured: 2026-12-11

## What was happening

Solo session gcd-b77b had to prove its changed tests in two states (this branch, and a
worktree at `origin/chore/install-vendors`). To save time, `bash ci/test.sh` was run in both
checkouts at once. The chore run then failed one test it passes alone:
`git-vendored/tests/test_validate.py::TestValidateEndToEnd::test_compliant_repo_passes_all_eight`,
`assert _no_tmp_left(before)` (`git-vendored/tests/test_validate.py:439`).

## Headache

Running ci/test.sh in two checkouts at once makes git-vendored's test_validate tmp-leak check
(`_no_tmp_left`) fail: it compares entries in the shared system temp dir, so the other suite's
files look like a leak. So proving a change in two states takes two ~11-minute runs, one after
the other. A per-run TMPDIR (set by ci/test.sh or the test) would allow parallel runs.
