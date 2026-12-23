# create-issue-eval drops the check and base arguments

> Captured: 2026-12-23

## What was happening

Evaluating gcd-2203.1 in an eval session. `/create-issue-eval` was called as the eval skill says, with check, check_command and base as arguments 4 to 6. The skill's command template places only the first three, and its forked context reported that no check or base was given. The evaluation was recorded with every fact "not measured" and the issue was closed, although its scope fact fails.

Passing `--check none --base <ref>` inside the quoted verdicts argument worked; gcd-2203.1 was recorded again with `--force` and went back to `implemented`.

## Headache

create-issue-eval drops the check and base arguments. Its template should place them, so an evaluation cannot pass quietly without its facts.
