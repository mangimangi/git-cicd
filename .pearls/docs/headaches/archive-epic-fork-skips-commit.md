# archive-epic's forked run archives but does not commit or push

> Captured: 2026-12-10

## What was happening

Cleanup of epic gcd-86ca. `/archive-epic gcd-86ca` ran `prl archive gcd-86ca` (8 issues moved to
`.pearls/archive/gcd-86ca.jsonl`) and then stopped, leaving the archive uncommitted. It said the
skill's last line ("Run the command above and report its output. Do not invoke any other commands
or skills.") ruled out the `git add`/`git commit`/`git push` block. `/close-issue`, which has the
same wording, did commit and push. Cleanup committed `pearls: archive gcd-86ca` by hand.

## Headache

archive-epic: the "run the command above" wording is ambiguous when the skill has two command
blocks, so a forked run may skip the commit and push.
