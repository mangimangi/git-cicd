# gcd-b22e: git-docs publishes to the branch `docs` by default

## What the search found

`grep -rnI gh-pages`, outside `.git/`, `.pearls/` and the changelogs.

| Where | What was done |
|---|---|
| `git-docs/git-docs`, `DEFAULT_DOCS_BRANCH` | `docs`. The comment "a config default, fixed for good" is gone: it was not true. `--help` prints this constant |
| `git-docs/templates/config.schema`, `default` of `branch` | `docs` |
| `git-docs/README.md`, "The first run" | "pushes it to the branch docs" |
| `git-docs/tests/`: `test_publish.py`, `test_config.py`, `test_install.py`, `test_adapters.py` | `docs`, where they mean the default |
| `git-docs/tests/test_adapters.py`, `ALLOWED` | the entry that excused the old default is removed, so the scan's list is one shorter |
| `shared/tests/test_adapters.py`, `STAYS` (names the files, not the branch) | the program's entry is removed, since it names no host now, and the schema's reason no longer speaks of the default |
| `git-cicd/tests/test_run_commands.py` | `gh-pages` was only a word that starts with `gh-` and is not the command `gh`. It is `gh-docs` now |

`git-docs/docs/` never named the default.

## What was left

- `ci/pytest-plugins/adapter_cases.py`, in the pattern `NAMES` and in one of `LINES`: the words the scan tests look for in
  the programs. It is meant as GitHub's own name for the branch, and the comment above the pattern now says so. Without
  it a program could name that branch again unseen.
- `.vendored/pkg/git-docs/`, the program and its schema: the installed release, 0.8.1. It is not edited by hand; the job
  `update-vendored` replaces it once this is released.

## This repository's config

`"branch": "docs"` stays in `.vendored/configs/git-docs.json`. The configs here do write a value equal to a default: the
line above it is `"out": "_site"`, which is one. The installed 0.8.1 also still has the old default, so without the line
this repository's site would go to another branch until the update.

## What changes for a consumer

Only a repository that publishes with no `branch` set. It adds `"branch": "gh-pages"` to keep publishing where it did, or
sets what serves its site to `docs`. If it does neither, `publish` succeeds and pushes to `docs`, while the host goes on
serving the old branch, which no longer changes. Nothing warns of it, since no other behaviour was to change; the
changelog entry says it.

Two things in the entry follow from the name. `docs` is a likelier name than the old one for a branch that already holds
something, which a publish replaces, in a commit on its history. And git cannot have a branch `docs` beside `docs/<name>`,
so there the push fails.

The version is 0.9.0, a minor one, because the default changes what a config means. No function, option, setting or
environment variable is new.
