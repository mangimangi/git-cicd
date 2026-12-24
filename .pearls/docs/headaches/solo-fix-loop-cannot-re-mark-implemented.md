# solo's fix loop cannot mark an implemented issue implemented again

> Captured: 2026-12-24

## What was happening

`/solo gcd-eabc`, step 8: the first judgement failed, the fix was committed (`8e059e6`), and
`/mark-issue-implemented gcd-eabc 8e059e6...` was run again as the step says:

```
Error: Issue 'gcd-eabc' is not in_progress (status: implemented)
```

`/judge-issue`, called in the same turn, judged the commit still recorded (`8d00cc5`) and failed it for the
same two reasons; its reply said so. `prl start gcd-eabc --reopen`, documented only in the start-issue skill,
made the mark possible.

## Headache

solo's fix loop says to run /mark-issue-implemented again after a failed judgement, but prl impl refuses an issue that is already implemented ('is not in_progress'); without `prl start <id> --reopen` first, the judge silently re-judges the old commit and a judgement of the bound of 3 is lost (gcd-eabc)
