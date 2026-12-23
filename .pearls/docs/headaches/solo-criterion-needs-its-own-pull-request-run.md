# Solo cannot pass a criterion that needs a run in its own pull request

> Captured: 2026-12-23

## What was happening

Running `/solo gcd-90b0` on branch `gcd-90b0/impl`. The work was implemented, pushed and passing locally: `git-vendored/ci/check-install.sh` anonymously and with the session's placeholder token, every test suite, and `ci/check-upgrade --local`. The second `/judge-issue` replied `RESULT: FAIL (criterion not met: AC2)`: no pull request exists for the unit, so there is no run of its own to show. In `.vendored/configs/git-cicd.json`, `check-install` has `"on": ["open"]` and `"manual": false`, so nothing but a pull request starts it.

## Headache

Solo cannot pass an issue whose criterion needs a run in its own pull request: gcd-90b0 AC2 asks for check-install passing in the unit's own pull request, check-install runs only on open, and /solo opens the pull request only after /judge-issue passes, so the judge can never see that run. Such a criterion should be checked after the pull request is opened, or solo should open it before judging.
