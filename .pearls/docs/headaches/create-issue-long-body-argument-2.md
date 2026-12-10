# create-issue still takes a long issue body as one quoted argument

> Captured: 2026-12-10

## What was happening

Refining epic gcd-ab12 into gcd-ab12.1–.5 with `/create-issue "<title>" <type> <parent> "<body>"`. Each body was 3–6 KB of markdown with backticks, double quotes and JSON. Each was written to a scratch file and handed to the forked executor as a "BODY-FILE: pass it as --body \"$(cat <file>)\"" note, then diffed against the file with `prl show` afterwards. The same happened in gcd-1dec (`create-issue-long-body-argument.md`).

## Headache

create-issue takes the whole issue body as one quoted skill argument, so long markdown bodies need a file-path workaround and a check afterwards. A `--body-file` option on `prl create` and on the skill would remove it.
