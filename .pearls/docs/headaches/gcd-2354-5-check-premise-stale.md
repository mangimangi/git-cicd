# gcd-2354.5's premise about .vendored/check was stale

> Captured: 2026-12-12

## What was happening

Implementing gcd-2354.5 (git-vendored's registry `protected` should be what the vendor declares). The issue and epic item 5 said that, "by the check's code", medici's registry protecting `[".github/**", ".vendored/**"]` makes a change to a generated `.github/workflows/git-cicd-*.yml` a git-vendored violation. That is not what the check does. `git-vendored/templates/check` `get_protected_files` uses a registry's `protected` only for a vendor that has no manifest. When `git-vendored.files` exists (medici has one), the check protects the exact paths in the manifest. The test from medici's registry therefore could not show a "before" violation. The fix was still made: install.sh now declares `protected` on every install.

## Headache

gcd-2354.5's premise about .vendored/check was stale. A plan that cites "the check's code" should name the function it read.
