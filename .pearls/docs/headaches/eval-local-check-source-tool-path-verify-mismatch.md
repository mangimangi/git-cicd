# Eval: the source tool's generate and local check disagree with the committed workflows

> Captured: 2026-12-11

## What was happening

I was evaluating epic gcd-56ee on branch gcd-56ee/impl. Following AGENTS.md, I ran `git-cicd/git-cicd generate`. It rewrote all seven `.github/workflows/git-cicd-*.yml` files: the tool path changed from `.vendored/pkg/git-cicd/git-cicd` to `git-cicd/git-cicd`, and the comments came from the source templates. I had to revert them with `git checkout -- .github/workflows`.

The full local run, `git-cicd/git-cicd check --setup`, then ended with "FAILED ... the workflows do not match the config" for the same reason. Meanwhile `.vendored/pkg/git-cicd/git-cicd verify` reports "workflows match config". To tell this artifact from a real failure, I had to read the log by hand.

## Headache

eval: AGENTS.md says run git-cicd/git-cicd generate, but it rewrites every workflow to the source tool path; and a local git-cicd/git-cicd check always reports 'the workflows do not match the config' for the same reason, so the evaluator must tell that artifact from a real failure by running .vendored/pkg/git-cicd/git-cicd verify
