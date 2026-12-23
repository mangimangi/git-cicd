# create-issue-eval drops the check, check command and base arguments

> Captured: 2026-12-23

## What was happening

Evaluating gcd-8199.1 in an eval session. The eval skill says to call
`/create-issue-eval <issue-id> <evaluator> "<verdicts>" <check> "<check_command>" <base>`.
The command template in `.claude/skills/create-issue-eval/SKILL.md` is
`prl eval $0 --evaluator $1 $2`: the last three arguments never reach the
forked context. No error: the issue was closed with hygiene and scope recorded
as not measured. Worked around by putting `--check none --base <ref>` inside
the verdicts string, and re-recording gcd-8199.1 with `--force`. With the base
passed, gcd-8199.5 failed on scope, which the plain call would have missed.

## Headache

create-issue-eval drops the check, check command and base arguments
