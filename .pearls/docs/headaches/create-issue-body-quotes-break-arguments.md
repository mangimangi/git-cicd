# create-issue fails when the body contains escaped double quotes or a $ and a digit

> Captured: 2026-12-10

## What was happening

Refining epic gcd-3617. The first `/create-issue` call for what became gcd-3617.2 had a body with JSON snippets written with escaped double quotes (`\"repo\": ...`) and shell text such as `$1` and `"$@"`. The skill replied `MISSING ARGUMENT: 1` and created nothing. Rewriting the body with backticks instead of double quotes, and without `$<digit>`, worked.

## Headache

create-issue: the argument splitting breaks on `\"` inside the quoted body, and a `$` followed by a digit in the body is read as an unfilled placeholder. A refine body that quotes JSON or shell has to be rewritten to get past it, and the failure message names the wrong cause.
