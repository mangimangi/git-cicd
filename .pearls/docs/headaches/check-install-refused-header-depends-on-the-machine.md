# check-install refused-header depends on the machine

> Captured: 2026-12-26

## What was happening

gcd-32ff, the anonymous run of `git-vendored/ci/check-install.sh` in a cloud session. The case `refused-header` failed:
`Cannot access repo: http://127.0.0.1:.../vendor-suite.git`, `The requested URL returned error: 403`.

## Headache

The case fails on a machine whose global git config has a `credential.helper`: that helper answers before the case's
own, and the stand-in proxy refuses what it says. It fails the same way on `3e5cec5`, so it says nothing of the change.
It passes with `GIT_CONFIG_GLOBAL` set to a file without a helper. The case should make its own global git config, as
rule 13 asks.
