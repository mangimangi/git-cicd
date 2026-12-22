# CI figures required from an implement session that never opens the PR

> Captured: 2026-12-22

## What was happening

Implementing epic gcd-d294 (implement mode, branch `gcd-d294/impl`). gcd-d294.1 and gcd-d294.2 ask for before/after figures (pytest, bats, the whole `test` job, check-install per case and per run) "from the pull request's own CI", plus check-install's token-run seconds. The session has no upstream for its branch (`git push` from mark-issue-implemented fails: "The current branch gcd-d294/impl has no upstream branch"), opens no pull request and has no real `CICD_WRITE_TOKEN`. check-install's upgrade, unreadable and regenerate cases also need the commit under test on GitHub. So only local figures could be recorded, in `.pearls/docs/epics/gcd-d294.md` ("Measured while implementing"), and the CI figures are left for whoever opens the PR.

## Headache

Issues gcd-d294.1 and .2 require before/after figures 'from the pull request's own CI', and the check-install token-pass seconds need a real CICD_WRITE_TOKEN. An implement session never pushes or opens the PR (the branch has no upstream), so it can only record local figures (.pearls/docs/epics/gcd-d294.md) and leave the CI figures for whoever opens the PR. Acceptance criteria that need a CI run should say who takes them and when.
