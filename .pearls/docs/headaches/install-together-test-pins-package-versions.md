# ci/tests/test_install_together.py pins the packages' current versions

> Captured: 2026-12-22

## What was happening

gcd-4898 raised git-cicd to 0.12.1 with `git-semver bump`. `ci/test.sh` then failed after some 14 minutes in `test_the_commit_under_test_is_the_release_it_raises`: `'0.12.1' == '0.12.0'`. `NEW` in `ci/tests/test_install_together.py` repeats each package's `VERSION`; the bump does not raise it and `AGENTS.md` does not mention it.

## Headache

ci/tests/test_install_together.py pins the packages' current versions
