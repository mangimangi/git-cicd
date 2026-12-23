# create-issue-eval drops check and base

> Captured: 2026-12-23

## What was happening

Eval of gcd-8199.6: `/create-issue-eval` was called with all its documented
arguments, `<check>` `none`, `<check_command>` `""` and the `<base>` commit
included. The command template in `.claude/skills/create-issue-eval/SKILL.md`
is only `prl eval $0 --evaluator $1 $2`; appending `--check` and `--base` is
left to prose, and the forked context did not do it.

## Headache

create-issue-eval drops check and base

The evaluation was recorded as `RESULT: PASS (closed)` with check, hygiene and
scope not measured: a quiet pass, of a defect about scope. Workaround used:
`--force --check none --base <ref>` written inside the verdicts string, which
the template inserts verbatim. Possible fix: put the check and base arguments
into the command template itself.
