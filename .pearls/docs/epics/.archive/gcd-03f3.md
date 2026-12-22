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

## Issues

| Issue | Scope |
|---|---|
| gcd-03f3.1 | §1: `git-cicd/templates/contract.schema` (JSON Schema 2020-12) and `contract.json` at the root of each package; shared entries defined once with `owner` references; stale data tidied; `git-cicd/tests/test_contracts.py`. |
| gcd-03f3.2 | §1 `commands` and the help rule: every command's `--help` ends in `FILES` and `EXIT STATUS` (git-cicd, git-semver + `release --help`, git-vendored's seven scripts); generated `docs/cli.md` per package kept current by `tests/test_cli_md.py`. Blocked by .1. |
| gcd-03f3.3 | §2: `git-cicd docs build`, the `docs` config section (schema + `validate_config`), build steps, contract reading, deterministic static site, Markdown dependency only for `docs build` (`ci/setup.sh`), README. Blocked by .1, .2. |
| gcd-03f3.4 | §2 page form; README how-to; git-cicd minor, git-vendored and git-semver patch releases with changelogs. Blocked by .3. |
| gcd-03f3.5 | §3: this repository's `docs` section and the build in `ci/test.sh`; site not committed. Blocked by .4 and by an owner step: the release installed by `update-vendored`. |

## Refinement decisions

- **Contract schema form** (gcd-03f3.1): `git-cicd/templates/contract.schema` is JSON Schema draft 2020-12 with `$id`/`title`/`additionalProperties: false`, like `requires.schema` and `workspace.schema` beside it. Why: the doc says to ship it beside git-cicd's other schemas, and those two are the JSON Schema ones that tests check with jsonschema.
- **Shared entries** (gcd-03f3.1): a referencing entry is `{path|name, owner, access}` and nothing else, and the schema rejects `format`/`description` when `owner` is there. Why: the doc wants each shared thing defined once, with the others stating only their own access.
- **Config schema optional; git-vendored gets none here** (gcd-03f3.1): adding `git-vendored/templates/config.schema` would change what its installer puts in `.vendored/manifests/`. Why: that changes git-vendored's behaviour and is out of this unit's scope (rule 2), so it is filed as an idea.
- **Existing schema formats kept** (gcd-03f3.1, gcd-03f3.3): the `config.schema` files stay in git-vendored's `fields` format and the renderer reads both that and JSON Schema. Why: `.vendored/audit` reads the `fields` format (rule 4).
- **Which commands count** (gcd-03f3.1, gcd-03f3.2): the executables that take arguments count. The job step scripts (`*.sh`, `ci/`) and `install.sh` do not. Why: jobs already describe the step scripts, and the doc's `commands` section is about each executable's help.
- **`release --help`** (gcd-03f3.2): `release` gains `-h/--help`, and any other argument still fails as it does now. Why: the doc says every command's help ends in `FILES`/`EXIT STATUS`, and today `release` rejects every argument.
- **cli.md generation** (gcd-03f3.2): `COLUMNS=80`; regenerate with `CLI_MD_WRITE=1 python3 -m pytest tests/test_cli_md.py`; the comparison runs only on the floor Python (3.11) and otherwise skips with a reason. Why: argparse's layout differs between Python minors, and rule 13 says a test states the condition it needs.
- **Step contract** (gcd-03f3.3): a step is a file or `[file, args...]` run without a shell, with the build directory appended as its last argument. It writes `<slug>.md` files that start with `name:`/`description:` front matter. Why: this matches job steps and gives each page the name and description the doc asks for, with no tool-specific code.
- **Contracts checked with the standard library in the tool** (gcd-03f3.3): jsonschema is used only in tests. Why: git-cicd stays dependency-free, apart from Markdown for `docs build`, and the workspace formats already work this way.
- **Markdown library** (gcd-03f3.3): Python-Markdown (`markdown`), installed by `ci/setup.sh`. Without it, `docs build` prints one line and exits 2. Why: it is pure Python, installs with pip, and the doc asks for a build-time dependency used only by `docs build`.
- **One version raise per pull request** (gcd-03f3.4): the releases and changelogs go in .4, and .2 raises them only if it lands in its own pull request into main. Why: rule 9, and `check-version` needs one raise per pull request.
- **Gated on the installed release** (gcd-03f3.5): the `docs` section in `.vendored/configs/git-cicd.json` waits until git-cicd's minor release is installed by `update-vendored`, and the implement session stops with `madp stop` if it is not. Why: the installed 0.11.0 rejects the unknown field `docs`, so every job would fail, and rule 7 says automation runs the installed release. Until then, .3's test that builds this checkout's real contracts is what fails a pull request on a broken contract.
- **A step in `ci/test.sh`, not a new job** (gcd-03f3.5): the site builds at the end of `ci/test.sh`. Why: the `test` job already runs `ci/setup.sh` (which installs markdown) and its paths cover every package, so it costs less than a job with its own setup.
