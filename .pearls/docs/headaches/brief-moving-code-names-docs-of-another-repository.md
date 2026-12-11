# A brief that moves code in from another repository names its docs as if they were here

> Captured: 2026-12-11

## What was happening

Refining epic gcd-f993 (git-dev's `roll-out` and upgrade check move into this repository). The planning doc `.pearls/docs/epics/gcd-f993.md` points at `.pearls/docs/ideas/a-read-of-what-is-outdated-that-respects-labels.md` and at the baseline `consumers-2026-11`. The idea exists only in git-dev's `.pearls/docs/ideas/`, and the baseline was already dropped at git-dev main 2fdb76e (git-dev-d673). No sibling `../git-dev` checkout existed, so git-dev had to be cloned to read the code being moved.

## Headache

A brief that moves code from another repository names that repository's docs and code as if they were here. It could name the source commit and say which repository each document lives in.
