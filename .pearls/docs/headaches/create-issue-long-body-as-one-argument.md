# /create-issue takes a long issue body as one quoted argument

> Captured: 2026-12-11

## What was happening

Refining epic gcd-36c3 into four issues whose bodies are many paragraphs with backticks, double quotes, `$` and code blocks. `/create-issue "<title>" <type> <parent> "<body>"` passes the whole body as one skill argument that is substituted into `prl create --push --body "$3"`.

## Headache

Passing such bodies through a skill argument is fragile (quoting, substitution of `$`-digit placeholders inside the text). Refine ran the skill's own command directly, `prl create --push --title ... --type ... --parent gcd-36c3 --body "$(cat <file>)"`, with bodies written to files in the scratchpad. A body-file form of `/create-issue` would remove the workaround.
