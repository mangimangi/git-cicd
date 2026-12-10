# Audit fails on a boolean changelog config the tool still accepts

> Captured: 2026-11-29

## What was happening

Solo session for gsv-287d, checking its acceptance criteria. `python3 .vendored/audit` failed with
`git-semver.json: [FAIL] changelog: expected object, got bool`, on `origin/plan/git-dev-4ed0` as well, so the failure was there before this unit. `.vendored/configs/git-semver.json` had `"changelog": true`.

## Headache

.vendored/audit failed on plan/git-dev-4ed0 before gsv-287d: git-semver.schema types changelog as object while git-semver still accepts (deprecated) bool and this repo's own config used true. Fixed in config; the shipped templates/config.schema may need to allow bool or consumers with changelog:true fail audit.
