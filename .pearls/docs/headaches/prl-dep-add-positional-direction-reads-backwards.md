# prl dep add's positional form reads backwards

> Captured: 2026-12-12

## What was happening

While refining epic gcd-dd2d, I made the release issue gcd-dd2d.5 depend on gcd-dd2d.1–.4 with `prl dep add gcd-dd2d.5 gcd-dd2d.N`. prl printed `Added: gcd-dd2d.5 blocks gcd-dd2d.N`, which is the opposite of what I meant. I removed the four dependencies and added them again with `prl dep add gcd-dd2d.5 --blocked-by gcd-dd2d.N`.

## Headache

The positional form `prl dep add <a> <b>` records that a **blocks** b. That reads backwards when you mean "a depends on b". The refine and implement skills could tell you to always use `--blocked-by`.
