# A reported exit 0 of a failing override could not be reproduced

> Captured: 2026-12-22

## What was happening

Implementing gcd-42c1.3 (/implement gcd-42c1). The issue said `VENDORED_OVERRIDES='mangimangi/git-cicd=<branch>' python3 .vendored/install all` stops in the package installer ("neither a version ... nor a commit id") and that "the run exits 0". It asked for the failure to be reproduced first. The branch failure reproduced: `<package>/install.sh` was handed the branch name. The exit 0 did not. The current `git-vendored/templates/install` exits 1 for `all`, for one vendor and through the handover. This was checked in-process (tests/test_packages.py, tests/test_handover.py), by subprocess and against the real git-cicd and git-vendored package installers in a scratch clone of this repository (/tmp/repro2). The installed `.vendored/install` is identical to the source on `origin/main`.

## Headache

gcd-42c1.3: the reported exit 0 of a failing branch override could not be reproduced. Today's source exits 1 for `all`, for one vendor and through the handover, tested in-process, by subprocess and against the real package installers in a scratch clone. The issue named candidates but did not record how the 0 was seen (a pipe into `tail`? an older installer?). An issue that reports an exit status should carry the exact command line and the version that ran.
