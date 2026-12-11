# GitHub adapter: make two silent edge cases visible

> Captured: 2026-11-28

## Context

Came up during the eval pass of epic ght-16d1, while reviewing ght-16d1.4 (the GitHub host adapter, the `# --- host adapter: GitHub ---` section of `git-host`). Both behaviours are tested and documented well enough to pass eval, but each can give a confident answer where the true one is "unknown".

## Idea

git-host GitHub adapter: make two silent edge cases visible.

1. `GitHub.pages()` stops after `GITHUB_MAX_PAGES` (20 pages of 100) without saying so, so a secret past the cut can be reported absent. Return Unknown when the last page read is full.
2. Classic branch protection is read only through branches that already exist and are protected (`/branches?protected=true`). A classic wildcard rule with no matching branch yet is invisible, so the host defaults are reported. Consider reading the protection rules' own patterns, or say so in the README.
