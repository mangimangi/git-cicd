# build-name --semver can print an invalid semver

> Captured: 2026-11-28

## Context

Implementing gsv-1d57 (git-semver `build-name` subcommand, `git-semver` script; implementation commit f90fbe8). The decided version-shaped form is `0.0.0-dev.<first 12 hex of the commit>`.

## Idea

`build-name --semver` can print an invalid semver: when the 12 hex characters are all digits and start with 0 (about 1 in 3000 commits), `0.0.0-dev.<12 hex>` has a numeric pre-release identifier with a leading zero, which semver 2.0.0 forbids. A prefix such as `0.0.0-dev.g<12 hex>` would always be alphanumeric; it needs an owner decision because the form was fixed in gsv-1d57.
