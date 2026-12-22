# git-vendored ships a config schema for .vendored/config.json

> Captured: 2026-12-22

## Context

While refining epic gcd-03f3 (contract data per package, `git-cicd docs build`), the contract.json of git-vendored (issue gcd-03f3.1) needs a schema for each config file it reads. `git-vendored/templates/` has `config.json` only and no `config.schema`, so the docs site can show no keys for `.vendored/config.json`.

## Idea

Add `git-vendored/templates/config.schema` (in git-vendored's own `fields` format) and point git-vendored's contract.json at it. This would change what `templates/install` writes into `.vendored/manifests/` (it reads `<package>/templates/config.schema`, ~line 1033), and so what `.vendored/audit` checks. It needs its own unit, not part of gcd-03f3.
