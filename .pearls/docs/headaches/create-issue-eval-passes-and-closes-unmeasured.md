# create-issue-eval drops the check and base arguments, so an evaluation passes and auto-closes unmeasured

> Captured: 2026-12-23

## What was happening

The eval of gcd-2203. The first `/create-issue-eval` call for gcd-2203.1 passed the check `none` and the base in
the documented positions. The command template in the skill substitutes only the first three arguments, and the
forked run added neither `--check` nor `--base`. The evaluation recorded scope and hygiene as not measured, passed
and closed the issue, although scope was the fact that had failed before. A second call was refused
(`Issue 'gcd-2203.1' is not implemented (status: closed)`), so correcting it needed `--force`.

What worked for all eleven issues: `--check` and `--base` inside the quoted verdicts argument.

## Headache

create-issue-eval drops the check and base arguments, so an evaluation passes and auto-closes unmeasured
