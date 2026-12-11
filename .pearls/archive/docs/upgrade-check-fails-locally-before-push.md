# Upgrade Check cannot pass in a local check before the commit is pushed

> Captured: 2026-11-29

## What was happening

Implementing epic gcd-d30f (one generated workflow per manual job) on branch
`gcd-d30f/impl`, running `./git-cicd check --target plan/git-dev-4ed0` after
each child commit. Unit Tests and Check Vendor Files passed; `Upgrade Check /
git-cicd:upgrade-check` (`.vendored/pkg/git-dev/upgrade-check`) failed every
baseline (released, previous, tools-2026-11-28, consumers-2026-11) at step
"to the commit under test":

```
COULD NOT BE CHECKED: ... the commit under test <sha> could not be fetched from https://github.com/mangimangi/git-cicd (it must be reachable from the source)
  command: git fetch --quiet --depth 1 https://github.com/mangimangi/git-cicd <sha>
  | fatal: remote error: upload-pack: not our ref <sha>
```

So the local verdict was FAILED (3 of 6 jobs needed, 2 passed, 1 failed)
even though nothing was wrong with the change.

## Headache

upgrade-check cannot pass in a local ./git-cicd check before the commit is pushed: it fetches the commit under test from https://github.com/mangimangi/git-cicd and fails every baseline with 'not our ref', so a local check of an unpushed branch always reports FAILED (seen implementing gcd-d30f). A local run could install from the working checkout instead, or report the job as could-not-be-checked without failing the local verdict.

## Answered

gcd-f993.5: the upgrade check is this repository's `ci/check-upgrade`, and
`python3 ci/check-upgrade --local` (or `CHECK_UPGRADE_LOCAL=1`) proves an
unpushed commit: steps 3 and 4 reach a bare copy of the checkout (the
source's tags and the commit under test) in place of
https://github.com/mangimangi/git-cicd, through `url.<copy>.insteadOf`, as
the as-released rehearsal reaches its copy. Without `--local` the check
still fetches the commit from GitHub and cannot pass before a push.
