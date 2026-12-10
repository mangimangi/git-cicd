# Planning doc asks a session to run .vendored/install, and misstates what is installed

> Captured: 2026-12-10

## What was happening

Refining epic gcd-478d ("This repository runs its own packages", `.pearls/docs/epics/gcd-478d.md`). Entry 2 says to run the documented `.vendored/install` commands in this repository. Re-checking facts at main 6b22813 found `.vendored/manifests/` with git-dev, git-semver (0.5.1) and git-vendored (0.4.1) only: there is no git-cicd vendor; the workflows run the source `git-cicd/git-cicd`.

## Headache

The planning doc asks the session to run .vendored/install for this repository's move (entry 2), but AGENTS.md forbids sessions running .vendored/install. The doc also says git-cicd is installed here through the root installer, but .vendored/ has no git-cicd vendor (the workflows run the source git-cicd/git-cicd). Before a planning doc agreed in git-dev is accepted, it should be checked against AGENTS.md's process and the actual .vendored/manifests.
