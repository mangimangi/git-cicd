# git-cicd docs: each package states its contract data; `git-cicd docs` builds a static site from it (no publishing yet)

Decided with the owner, 2026-11-30, 2026-12-01 and 2026-12-22. The rendered docs are generated deterministically from what the tools already have; nothing is a hand-written second copy. **The renderer lives in git-cicd** (this replaces the 2026-12-01 plan in which pearls owned it); pearls, madreperla and medici add their own pages on top later, through build steps. This unit is the first of three: data and renderer here; then a shipped job that builds and publishes to GitHub Pages; then this repository publishes its own site. **Nothing is published by this unit.**

## 1. Contract data per package

Each package (`git-cicd/`, `git-vendored/`, `git-semver/`) gets a `contract.json` at its root: a name, a one-line summary, and pointers, every section optional:

| Section | Points at |
|---|---|
| `config` | each config file the tool reads, with its JSON Schema |
| `jobs` | its jobs file (git-cicd's job format) |
| `commands` | each executable's help, committed as a generated `docs/cli.md` kept current by one of the package's own tests; the renderer reads files and never runs a tool |
| `files` | what it reads and writes in a repository (path, access `r`/`w`/`rw`, optional, format in a few words) |
| `env` | variables it reads |
| `requires` | host requirements (`git-host.requires.json`) |
| `docs` | `README.md`, `docs/` |

A file or variable several packages share is defined once by the package that owns it; the others reference it and state only their own access. `description` fields are display only. Decide the exact schema, ship it as a schema file beside git-cicd's other schemas, and validate the three `contract.json` files against it in a test. Point at existing data; where a package's data is missing or stale (a schema that lags the code, a help text without what it reads and exits with), tidy the data, do not write prose around it.

Each command's `--help` ends in man-style `FILES` and `EXIT STATUS` sections printed by the tool itself.

## 2. `git-cicd docs build`

`git-cicd docs build [--out <dir>]` reads a `docs` section in the repository's git-cicd config (`.vendored/configs/git-cicd.json`; in this repository, wherever its own config is) and writes a static site:

- The `docs` section names the contracts to render (paths to `contract.json` files), the site's title, the output directory, and `steps`: an ordered list of commands run before rendering, each given the build directory, that write Markdown (with a name and description) into it. That is how another tool adds pages later; no tool-specific code in the renderer. Schema-checked like the rest of the config.
- One site per repository: a front page, a page per contract, one page for shared files and variables, and the Markdown pages.
- Deterministic: the same inputs give byte-identical output (no timestamps, stable ordering). A test proves it.
- Markdown is rendered with a build-time dependency used only by `docs build` (installed by `ci/setup.sh` and named in the docs job later); every other git-cicd command stays dependency-free, and `docs build` without it fails with one line saying what to install.
- Static files only; search and filtering, if any, run in the page; no external requests from the page (no fonts or scripts from other hosts).

**The page form** (settled with the owner on a git-semver sample):

- Black and white, professional documentation; no accent colour; readable at phone width; light and dark.
- A section is headed by the file it comes from (`git-semver.json`, `jobs.json`).
- A config key or a job: its name, pills beside it (type; trigger, branch, secret, each with an icon), one short line. A job's steps are a numbered list. No column labels anywhere.
- Commands are the tool's own `--help`.
- Files are a directory tree: access and `optional` at the right of each file, the format as a comment underneath.
- Descriptions are a few words.

A fixed set of section types; no templating or theming.

## 3. This repository

Its config gets a `docs` section rendering the three packages. `ci/test.sh` (or a job of its own, if cheaper) builds the site so a broken contract fails a pull request. The built site is not committed.

## Acceptance

- `git-cicd docs build` in this repository writes the site; opening `index.html` from disk works (relative links only).
- The package README says how to build and look at the site locally. Screenshots are not this unit's: the planning session builds the site from the merged branch and takes them for the owner.
- The three `contract.json` validate; each `docs/cli.md` is proven current by a test; the build is byte-identical on a second run.
- git-cicd minor release; git-vendored and git-semver patch releases for their data files; changelogs.

## How to work

About five issues (schema and data; help sections and `cli.md`; renderer; page form; this repository's section and check). Build them yourself, one after another: no background agents, no worktrees; nothing under `.claude/` is committed. While working run only the tests of what you change; the full `ci/test.sh` once before pushing. Do not run `.vendored/install` here or edit files under `.vendored/`.

If a change would rewrite this repository's own workflows, regenerate them with the installed tool (`.vendored/pkg/git-cicd/git-cicd generate`), never from source.
