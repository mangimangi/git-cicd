# solo cannot pass a criterion about the pull request's text

> Captured: 2026-12-23

## What was happening

`/solo gcd-fc2e`, step 8 (`/judge-issue`). AC2 and AC3 of the issue say what the pull request must say. solo opens the pull request only after `RESULT: PASS`, and the judge may read only git and the tracker. All 3 judgements failed on them: twice because no pull request existed, once because the text of draft #144 was not readable to the judge ("unverified, not found false").

## Headache

solo cannot pass a criterion about the pull request's text. Either such statements stay out of acceptance criteria, or the judge is given the pull request's body.
