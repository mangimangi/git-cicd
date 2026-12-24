# gcd-54f8: git-docs, a package of its own; how to ship a job

The record of gcd-54f8. Versions: git-docs 0.1.0 (new), git-cicd 0.20.0, git-semver 0.10.0 (one field of a shipped job),
git-vendored 0.12.2 (documents).

## Line counts

| File | Before | After |
|---|---|---|
| `git-cicd/git-cicd` | 8,066 | 6,285 |
| `git-docs/git-docs` | none | 2,111 |

The sum grows by 330 lines: the helpers both tools use (paths, steps, git, the token), the command line, and the host
section with its comment block. Sharing them would make one package read the other's code (rule 4).

## What moved unchanged

Of the 128 top-level names of `git-docs/git-docs`, 97 (1,163 lines) are the text they were in git-cicd: the contract's
checks, the schema readers, every `render_*`, the pages, the stylesheet, `site_tree`, the token's git environment. Moved
as files, unchanged: the six fonts and their licences. The tests moved too; what changed in them is the command, the
config's place and the names below.

## What had to change, and why

| What | Why |
|---|---|
| `git-cicd docs build` → `git-docs build` in messages, the footer and `--help`; the marker `.git-cicd-docs` → `.git-docs`; the author of the published commit | they name the package |
| `load_config`, `_validate_docs`: the keys are the file's top level; errors start with `config:` and not `config: docs:`; `_vendor` is ignored | requirement 3 |
| `build_docs` takes these settings, not a git-cicd config; "the config has no docs section" is gone | the same |
| `default_branch` has only the case `publish` used: the repository's own `origin`, read with git's own credentials | the rest was for `git-cicd start` |
| `platform_token` and `short_head` are one expression each | the same |
| `.nojekyll` comes from the host adapter (`branch_files`) | requirement 5 |
| `--help` says "the empty files the host needs", not `.nojekyll` | the core names no host |
| `main` and the parser: two commands at the top level | requirement 2 |
| `contract.schema` moved with the tool; its `$id` is `git-docs.contract.schema` | git-docs is what reads a `contract.json` |

In git-cicd, `default_branch` lost its parameter `hint`, which only the site used.

## Requirement 5: what knows a host

Two things, so there is a section, `host adapter: GitHub`, registered in `HOSTS` like the other packages': the form of a
token (`credentials`) and the empty file for GitHub Pages (`branch_files`). `git-docs/docs/publishing.md` says so, and
`git-docs/tests/test_adapters.py` fails when GitHub is named outside it, and publishes through a stand-in host.

## Requirement 7: a `docs` section that is left

git-cicd refuses an unknown top-level key, so a `docs` that is left is an error, `config: unknown field docs`, exit 2. No
code knows the old key. An update that meets it fails, because `install.sh` runs `generate`. The changelog's "Upgrading"
therefore gives an order: add git-docs, move the settings, change the include line, then update git-cicd. Each step is
valid with git-cicd 0.19.1.

## The site before and after

Both tools built this repository's site from one tree, the commit before this change, with the same settings: 57 files
each.

| Files | Difference |
|---|---|
| 46 pages | one line, the footer: `Built by git-cicd docs build from contract.json` → `Built by git-docs build from contract.json` |
| `.git-cicd-docs` → `.git-docs` | the marker, renamed, with its line of text |
| `style.css`, the 9 files of `fonts/` | none |

With the new footer replaced by the old one the 46 pages are byte for byte the same. The site of the tree after this
change differs also by its content: the documents and contracts changed.

## This repository, in two steps

This unit removes `docs` and the include line of `publish-docs` from `.vendored/configs/git-cicd.json`; the workflows
were regenerated with the installed 0.19.1. **The site is not republished until the next unit.** After the release:

1. The planning session adds the vendor `mangimangi/git-cicd:git-docs` with the job `update-vendored`.
2. A following unit commits `.vendored/configs/git-docs.json`:

```json
{
  "title": "git- tools",
  "intro": "Three small programs that live in a repository under `.vendored/`. Together they decide which jobs a change needs, run them, report one verdict, and release what merges.",
  "flow": [
    {"label": "Change", "text": "A pull request opens against a branch a job names."},
    {"label": "Needed", "text": "Each job's paths are matched against the changed files."},
    {"label": "Run", "text": "Only the needed jobs run, in one runner job where they can."},
    {"label": "Verdict", "text": "One required status: PASSED, 4 of 9 jobs needed, 4 passed."}
  ],
  "contracts": [
    "git-cicd/contract.json",
    "git-vendored/contract.json",
    "git-semver/contract.json"
  ],
  "out": "_site",
  "branch": "docs"
}
```

   These are today's values. Two of them are out of date once git-docs is installed, for that unit to change:
   `"git-docs/contract.json"` belongs in `contracts`, and "Three" in `intro` becomes "Four".

3. The same unit adds the include line, and runs `generate`:

```json
{
  "path": ".vendored/pkg/git-docs/jobs.json",
  "jobs": {
    "publish-docs": {
      "secrets": ["CICD_WRITE_TOKEN"],
      "paths": [
        ".vendored/configs/git-docs.json",
        ".vendored/pkg/git-docs/**",
        "git-*/contract.json", "git-*/VERSION", "git-*/README.md", "git-*/CHANGELOG.md", "git-*/docs/**",
        "git-*/git-host.requires.json", "git-*/templates/jobs.json", "git-*/templates/*.schema"
      ]
    }
  }
}
```

It can also set git-docs to `latest` and `previous` in `ci/check-upgrade.baselines.json` once there are such releases.

## What each shipped `jobs.json` needed

Held against `git-cicd/docs/shipping-a-job.md`; `ci/tests/test_shipped_jobs.py` checks what a file can show.

| Package | Fixed | Not kept, and why it stays |
|---|---|---|
| git-cicd (`check-host`) | nothing to fix; its schedule is allowed, it is a workspace's job | `install.sh` does not use the helper library (below) |
| git-docs (`publish-docs`) | written to the rules; the installer is the helper library alone | without its setup the step needs `markdown` on the machine, and otherwise says so in one line. The setup names `GITHUB_TOKEN` and `GH_TOKEN` only to keep them from pip |
| git-semver (`check-version`, `release`) | `check-version` lists `CICD_WRITE_TOKEN` in `secrets_optional_locally`: without it the job only checks, and a local check did not run it | `release` makes GitHub's release page with `gh`, and an error is an annotation where `GITHUB_ACTIONS` is set; both in the tool's host section. `install.sh` as above |
| git-vendored (`update-vendored`, `remove-vendored`, `update-vendored-workspace`) | nothing to fix; the one schedule is a workspace's job | the first two open a pull request with `gh`, and read the host's own variables, in the host section of `.vendored/install`. `install.sh` as above |

The three older installers copy from the checkout, but with functions of their own that also refuse a wrong version or
another package's tag; git-vendored's must run in the bootstrap, before a helper library is installed. gcd-e329 and
gcd-7dec settled that shape, so it is named here and not changed.

## Choices the issue left open

- **The upgrade check starts without git-docs.** It has no release to start at, so `ci/check-upgrade.baselines.json`
  says `none`, a new word: the scratch repository starts without the package and adds it, with its job, at the first
  step that can. `ci/check-installed-tools.sh` adds a package this repository does not have in the same way.
- **The suite `ci` no longer builds the site.** git-docs's suite builds it from the real contracts, on every change to
  one, so `markdown` is in that suite's virtualenv alone.
- **git-docs has no `git-host.requires.json`.** What it needs, a host that serves the branch, is no fact of the
  vocabulary.
- **`check-vendor-contract` and `git-vendored/ci/check-install.sh` needed no change.** They name no list of packages;
  the first passes for `git-docs`.
- **The rules are a page beside `include.md`**, since who takes a job and who ships one are different readers.
