# create-issue-eval drops the check and base arguments

> Captured: 2026-12-23

## What was happening

Eval session of gcd-2203. `/create-issue-eval` was called for gcd-2203.15 and gcd-2203.14 with check
`none`, an empty check command and a base ref as arguments 4 to 6. Both times the forked skill ran
`prl eval` without `--check` and `--base`: no error, `check: not measured (not passed in)`,
`hygiene: not measured (no diff passed in)`, and the issue closed with `RESULT: PASS (closed)`.

The `Run:` block in `.claude/skills/create-issue-eval/SKILL.md` holds only the first three arguments
and leaves appending the others to the model that runs it.

Worked around by calling the skill again with `--check none --base <sha> --force` inside the verdicts
argument; the first records are in `evaluation_history`.

Also: the defect filed for failed checks (gcd-2203.14, label `checks-failed`) had no acceptance
criteria, so `prl eval` refuses it; the eval session added one from its body with
`prl edit --add-criterion`.

## Headache

create-issue-eval drops the check and base arguments
