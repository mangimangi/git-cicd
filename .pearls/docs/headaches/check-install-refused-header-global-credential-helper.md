# check-install's refused-header case fails with a global credential helper

> Captured: 2026-12-26

## What was happening

gcd-a4b8: running `git-vendored/ci/check-install.sh` locally before the pull request. The case `refused-header` failed with
`Cannot access repo: http://127.0.0.1:<port>/vendor-suite.git`, `The requested URL returned error: 403`. The target
branch fails the same way on that machine.

## Headache

check-install's case refused-header fails on a machine whose global git config has a credential helper: its answer (user
x-access-token) comes before the helper the case sets, and the stand-in proxy refuses it. Running
git-vendored/ci/check-install.sh with GIT_CONFIG_GLOBAL=/dev/null passes. The case should reset credential.helper with an
empty value first (rule 13).
