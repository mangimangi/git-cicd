# ci/test.sh's messages name a command that no longer exists

> Captured: 2026-12-10

## What was happening

Implementing epic gcd-3617 (git-cicd's own code moves into the package directory `git-cicd/`). gcd-3617.1 rewrote `ci/test.sh` to loop over the packages and asked that its CI-vs-local messages stay exactly as they were. Those messages (`ci/test.sh: pytest is not installed; run: ./git-cicd check --setup`, and the pytest-cov and bats ones) still name `./git-cicd`. After the move that path no longer exists at the repository root. gcd-3617.4 changed the docs (AGENTS.md, git-cicd/README.md) to say `git-cicd/git-cicd check --setup`. The script still prints the old command.

## Headache

ci/test.sh's messages still tell the reader to run ./git-cicd check --setup, which no longer exists after the move to git-cicd/ (gcd-3617.1 kept the CI-vs-local messages exactly as they were, as its issue asked); the right command is git-cicd/git-cicd check --setup. The bats tests in git-cicd/tests/bats/test.bats assert the old text, so fixing it is a message change plus those assertions.
