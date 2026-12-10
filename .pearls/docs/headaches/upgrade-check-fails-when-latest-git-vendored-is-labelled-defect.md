# upgrade-check fails every pull request once the latest git-vendored release is labelled defect

> Captured: 2026-12-10

## What was happening

Solo session for gcd-acf8, re-dispatched after PR #70 (`gcd-acf8/impl` → `plan/git-dev-f30c`) was not merged
because of failing checks. Run 48471060679: `test` and `vendor-check` passed; `upgrade-check`
(`.vendored/pkg/git-dev/upgrade-check`, git-dev 0.2.1) failed 2 of 4 baselines:

- `released`: "registering git-vendored failed ... git-vendored 0.4.0 is ruled out by a label (defect: the vendor
  check rejects an ordinary pull request that changes a repository-owned registry field ...)".
- `consumers-2026-11`: "1 tool(s) left behind: git-vendored is at 0.4.0, not the expected 0.3.3".

`gcd-47f5/impl` passed at 03:47Z, before the label. `chore/install-vendors` fails too.

## Headache

The upgrade check takes "released" from the latest tag, so when the owner labels that release a defect, every
pull request in this repository fails, whatever it changes. The baselines are in vendor-protected
`.vendored/pkg/git-dev/`, so no feature branch can fix them. A session can only stop. The way out is either
git-dev's upgrade-check skipping labelled releases (and expecting what the installer would really pick), or
git-vendored 0.4.1 being released.
