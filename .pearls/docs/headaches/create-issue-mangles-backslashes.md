# create-issue mangles backslashes in issue bodies; prl dep add reads backwards

> Captured: 2026-12-22

## What was happening

Refining epic gcd-4f9f. The bodies of gcd-4f9f.1 and gcd-4f9f.2 listed GitHub's filter-pattern special characters (`?`, `+`, `[`, `]`, `!`, `\`). The quoted body went through `/create-issue` and came out with `\\` (two backslashes) where one was meant, and with ` \! ` or ` ! ` where `!` was meant. Both bodies needed a `prl edit --body` to fix them.

Separately, `prl dep add gcd-4f9f.2 gcd-4f9f.1` recorded "gcd-4f9f.2 blocks gcd-4f9f.1", the opposite of the intent. `prl dep add <issue> --blocked-by <blocker>` gave the right direction.

## Headache

create-issue: backslash and `!` escaping is lost between the skill's quoted argument and the stored body. The positional `prl dep add A B` means "A blocks B", which is easy to read backwards.
