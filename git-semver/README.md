# git-semver

Config-driven semantic versioning for git repos. Declare which files matter: a pull request that changes them raises the version, and the merge tags it. Zero dependencies beyond Python 3.11 or later and git.

## Features

- **File-driven, not commit-driven** — declare which file changes constitute a release, no commit conventions required
- **Single script** — one Python file, zero dependencies
- **Config-driven** — `.vendored/configs/git-semver.json` controls everything
- **Monorepo support** — subdirectory configs for independent versioning of multiple artifacts
- **Bumped in the pull request** — `git-semver check-bump` fails a pull request that changes configured files without raising the version, and can push the missing patch bump itself; minor and major are the author's choice
- **Tagged on merge** — `release` tags the merged commit and creates its GitHub Release; nothing is pushed to the branch
- **Changelog generation** — from commit messages, with configurable noise filters
- **No PAT required** — core versioning uses `GITHUB_TOKEN`
- **CI-agnostic core** — the script works anywhere git and Python are available

## Installation

git-semver is the package `git-semver` of [`mangimangi/git-cicd`](https://github.com/mangimangi/git-cicd), in its directory `git-semver/`, released as the tags `git-semver/vX.Y.Z` of that repository. It is installed and updated by [git-vendored](https://github.com/mangimangi/git-cicd/tree/main/git-vendored) (0.4.0 or later) from the vendor address `mangimangi/git-cicd:git-semver`:

```bash
.vendored/install mangimangi/git-cicd:git-semver   # add it (the newest git-semver/vX.Y.Z)
.vendored/install git-semver                        # update it later (or: .vendored/install all)
```

git-vendored runs the package's installer, `git-semver/install.sh`, from a checkout of the repository at the tag. The installer takes the version as `X.Y.Z`, `vX.Y.Z` or `git-semver/vX.Y.Z` (or a 40-character commit id) and refuses anything else, another package's tag among it, naming what it was given; `install.sh`'s header lists its environment. The registry it ships (in [`templates/config.json`](templates/config.json)) names `mangimangi/git-cicd` and the package `git-semver`, so updates come from that package's tags.

**Until the owner releases `git-semver/v0.6.0`** (the first release from `mangimangi/git-cicd`), installs come from [mangimangi/git-semver](https://github.com/mangimangi/git-semver), which stays git-semver's released source (`.vendored/install mangimangi/git-semver`, releases `vX.Y.Z` up to 0.5.1). A repository that installed git-semver from there keeps updating from there (its registry names that repository) until it is moved to the package.

### What gets installed

```
your-project/
└── .vendored/
    ├── pkg/git-semver/
    │   ├── git-semver              # Core versioning script (don't edit)
    │   ├── release                 # Tags and releases the merged commit (don't edit)
    │   ├── git-host.requires.json  # What git-semver requires of its host
    │   └── jobs.json               # The git-cicd jobs git-semver ships (check-version, release)
    ├── configs/git-semver.json     # Your config (edit this! created only when missing)
    └── manifests/git-semver.schema # The config's schema, read by git-vendored's audit
```

Nothing is installed under `.github/`: the version is checked in pull requests and released on merge by jobs of [git-cicd](https://github.com/mangimangi/git-cicd) (see [The jobs git-semver ships](#the-jobs-git-semver-ships)). What the installed files are is the installer's manifest, `.vendored/manifests/git-semver.files`.

## Quick Start

```bash
# 1. Install git-semver: .vendored/install mangimangi/git-cicd:git-semver
#    (creates .vendored/pkg/git-semver/ and, when missing,
#    .vendored/configs/git-semver.json from the default config)

# 2. Configure .vendored/configs/git-semver.json
cat > .vendored/configs/git-semver.json << 'EOF'
{
  "version_file": "VERSION",
  "bump_on": "pull_request",
  "files": [
    "src/**/*.py",
    "lib/*.js"
  ],
  "updates": {
    "src/version.py": ["VERSION = "]
  },
  "changelog": {"enabled": true}
}
EOF

# 3. Create a VERSION file
echo "0.1.0" > VERSION

# 4. Take the check-version and release jobs git-semver ships into git-cicd
#    (see "The jobs git-semver ships"); a pull request then raises the version with
#    `git-semver bump patch --no-push` and its merge is tagged
```

## Commands

```
git-semver version [--subdir <name>]                 # Print current version
git-semver check [--since <commit>] [--subdir <name>] # Check if a bump is needed (exit 0=yes, 1=no)
git-semver bump [patch|minor|major] [opts]            # Bump version, commit, tag, push
git-semver bump-all --since <commit> [opts]           # Check all components, bump all triggered
git-semver tag [--push] [--subdir <name>]             # Create version tags from VERSION files
git-semver released [<ref>]                           # Print the version tags released at a commit
git-semver releasable [<ref>]                         # Exit 0 when a commit is on the default branch (may be tagged)
git-semver build-name [<ref>] [--semver]              # Print the name of a build of an unreleased commit
git-semver label <version> defect --reason "..."      # Label a released version in release-labels.json
git-semver unlabel <version> <name>                   # Withdraw a label
git-semver labels [<version>] [--json]                # List labels
git-semver check-bump [--base <rev>] [--head <rev>] [--fix|--no-fix]  # Fail when configured files changed but the version was not raised; in fixing mode push the patch bump
```

All commands accept `--config <path>` to specify a non-default config file.

### `git-semver version`

Reads `version_file` from `.vendored/configs/git-semver.json` and prints the current version. Use `--subdir <name>` to read a subdirectory's version instead.

### `git-semver check [--since <commit>]`

Diffs changed files since the given commit (or `HEAD~1` if omitted) against the `files` patterns in config. Exit 0 = bump needed, exit 1 = no bump needed. Outputs matched files and patterns to stdout. Use `--subdir <name>` to check a specific subdirectory.

### `git-semver bump [patch|minor|major]`

The complete version release operation:

1. Reads current version from `version_file`
2. Computes new version (default: `patch`)
3. Writes new version to `version_file`
4. Applies `updates` — pattern-based find-and-replace across configured files
5. Updates changelog (if enabled) — collects commits since last tag, filters noise prefixes, prepends dated entry
6. Commits as `chore: bump version to vX.Y.Z` (or `chore: bump version to <subdir>/vX.Y.Z`)
7. Creates annotated tag `vX.Y.Z` (or `<subdir>/vX.Y.Z`); no `latest` tag is created or moved
8. Pushes the commit, then the new tag by name (`git push origin <tag>`, never forced)

| Flag | Behavior |
|------|----------|
| (default) | update files, commit, tag, push |
| `--no-push` | update files, commit (no tag, no push) |
| `--no-commit` | update files only |
| `--subdir <name>` | Bump a specific subdirectory instead of root |
| `--description "..."` | Override auto-collected changelog with a curated description |

A bump that tags (no `--no-push`, no `--no-commit`) refuses, before it writes anything, unless `HEAD` is on the [default branch](#only-the-default-branch-is-released) and the checked-out branch is the default branch (the bump commit is made and pushed there). On any other branch, bump with `--no-push` and let the version be tagged once it lands.

### `git-semver bump-all --since <commit>`

Checks all configured components (root + subdirectories) for changed files and bumps all triggered ones in a single commit with individual tags.

| Flag | Behavior |
|------|----------|
| `--since <commit>` | Required — commit ref to diff against |
| `--no-push` | Commit only (no tag, no push) |
| `--no-commit` | Update files only |

Like `bump`, a `bump-all` that tags refuses off the [default branch](#only-the-default-branch-is-released) before it writes anything.

### `git-semver tag [--push]`

Creates version tags from VERSION files without modifying any files. Reads the current version from each component's `version_file` and creates annotated tags.

- Root: `vX.Y.Z`
- Subdirectories: `<subdir>/vX.Y.Z`
- Never creates or moves a `latest` tag

| Flag | Behavior |
|------|----------|
| (default) | Create tags locally only |
| `--push` | Create tags and push each created tag by name (`git push origin <tag>`), never forced |
| `--subdir <name>` | Tag a specific subdirectory instead of all components |
| `--config <path>` | Specify a non-default config file |

Idempotent: if a version tag already exists (at any commit), it is skipped. In a monorepo this is the expected state for untouched components — only the bumped component has a new version that needs tagging.

When it has a tag to create, `tag` refuses (exit 1, nothing tagged or pushed) unless `HEAD` is on the [default branch](#only-the-default-branch-is-released).

### `git-semver released [<ref>]`

Prints the version tags pointing at a commit (default `HEAD`), one per line, sorted, as full tag names: `vX.Y.Z` for the root, `<subdir>/vX.Y.Z` for a subdirectory. Never prints `latest` or any other non-version tag. When no version was released at the commit it prints nothing and exits 0; a ref that is not a commit is an error (exit 1).

Read-only and local: it reads only the repository's tags, so it needs no config file, no token and no network. A repository's own step after git-semver's release uses it to tell whether this run released a version, and which (see [Publishing after a release](#publishing-after-a-release)).

```bash
git-semver released              # e.g. v1.4.0
git-semver released "$CICD_HEAD" # ask about a specific commit
```

### `git-semver releasable [<ref>]`

Exits 0 and prints `<12 hex> is on the default branch <branch>` when a commit (default `HEAD`) is on the [default branch](#only-the-default-branch-is-released), the only commits a version may tag; otherwise prints the refusal on one line and exits 1. It is the check `tag`, a tagging `bump` and `release` make, for a script that tags or releases by other means. It reads the config when there is one.

### `git-semver build-name [<ref>] [--semver]`

Prints the name of a build made from a commit (default `HEAD`) that is not released, on one line and nothing else:

| Form | Example |
|------|---------|
| (default) | `dev-3f9a1c2b7e4d` — `dev-` and the first 12 characters of the commit hash |
| `--semver` | `0.0.0-dev.3f9a1c2b7e4d` — a semver pre-release of `0.0.0`, below every release, for a format that insists on a version |

The name comes from the commit alone: no user, no branch, nothing from `VERSION`, no environment variable. It is never created as a git tag. For a released commit (a version tag points at it) it says so on stderr and exits 1, so a build step cannot give a released commit a dev name by mistake; `git-semver released` prints that commit's version. See [Builds before the merge](#builds-before-the-merge).

### `git-semver label <version> defect --reason "..." [--fixed-in <version>]`

Labels a released version `defect` in [`release-labels.json`](#labels-release-labelsjson) at the root of the working tree. `<version>` is `X.Y.Z` or `vX.Y.Z`; the label goes on its tag (`vX.Y.Z`, or `<subdir>/vX.Y.Z` with `--subdir`).

- The version must be released: its tag must exist (`git rev-parse --verify refs/tags/<tag>^{commit}`), or it fails naming the tag. The label records the commit the tag points at as `commit`, and today's UTC date as `date`.
- `defect` is the only label git-semver makes; any other name is refused. Labels of other names already in the file are kept and can be removed with `unlabel`.
- `--reason` is required: one line, not empty.
- `--fixed-in` names the version that fixes it. It must be a tagged version of the same component and strictly higher than the labelled one; otherwise it fails saying why.
- Labelling a version that already has the label updates its `reason` (and `fixed_in`, when given; omitting `--fixed-in` keeps the old one) without adding a second one. The original `date` and `commit` are kept: they say when the label was made and what the tag pointed at then. Unknown fields on the label are kept.

| Flag | Behavior |
|------|----------|
| `--reason "..."` | Why, in one line. Required |
| `--fixed-in <version>` | The tagged, higher version that fixes it |
| `--subdir <name>` | Label a subdirectory component's version (`<subdir>/vX.Y.Z`) |

It prints what it did (`Labelled v0.1.2 defect ...` or `Updated defect on v0.1.2 ...`) and reminds you to commit the file. `label`, `unlabel` and `labels` change or read only `release-labels.json` in the working tree: they never commit, tag or push, read no config file, and need no token and no network. The change reaches the default branch as any other change does (see [Labelling a release](#labelling-a-release)).

### `git-semver unlabel <version> <name>`

Removes the label `<name>` from a version. Any name can be removed, including one git-semver does not make, and the version's tag need not exist. A version left with no labels is dropped from the file, and a file left with nothing in it is deleted, so `label` followed by `unlabel` leaves the working tree as it was. When the version has no such label it says so (`No defect label on v0.1.2`) and exits 0. `--subdir <name>` removes it from `<subdir>/vX.Y.Z`.

### `git-semver labels [<version>] [--json]`

Lists the labels, one line per label in the file's order, unknown names included:

```
v0.1.2  defect  2026-11-28  455ee13  fixed in 0.1.3  — medici init fails on a fresh checkout
```

With `<version>` it lists that version's labels only; with `--subdir <name>` and no version, that component's. `--json` prints the (filtered) content as JSON in the canonical form git-semver writes. It prints nothing (exit 0) when there are none; a malformed file is an error with the reader's message.

| Flag | Behavior |
|------|----------|
| `<version>` | Only this version (`X.Y.Z` or `vX.Y.Z`) |
| `--subdir <name>` | A subdirectory component's versions |
| `--json` | Print JSON instead of lines |

### Labelling a release

For a repository whose default branch is protected, a label reaches it through a pull request like any other change:

```bash
git switch -c label-v0.1.2
git-semver label 0.1.2 defect --reason "medici init fails on a fresh checkout" --fixed-in 0.1.3
git add release-labels.json
git commit -m "label v0.1.2 defect"
git push -u origin label-v0.1.2
gh pr create --fill     # or open the pull request in the browser; merge it when it passes
```

`release-labels.json` is not one of the configured `files`, so labelling does not ask for a version bump (`check-bump` does not fire on it). Withdraw a label the same way with `git-semver unlabel 0.1.2 defect`.

### Labels (`release-labels.json`)

A **label** is something the publisher says about a version it already released. The first label is `defect`: the version should not be used (it cannot run, it broke its adopters), usually with the version that fixes it. A version tag is never moved or deleted to say this; the label sits beside it in a file.

The file is `release-labels.json` at the root of the repository, and what counts is the copy on the default branch: whoever keeps that branch vouches for it. An installer reads it through git before it installs a version, and nothing calls a platform: git-vendored, for one, has `latest` skip a version a `defect` label rules out, and refuses a labelled version named explicitly unless it is allowed. A repository that has only the file under its old name, `git-deps.labels.json`, keeps it: see [Old names still read](#old-names-still-read). This section is the contract such a reader relies on; [`templates/labels.schema`](templates/labels.schema) is the same format as a JSON Schema.

```json
{
  "format": 1,
  "versions": {
    "v0.1.2": [
      {
        "name": "defect",
        "reason": "medici init fails on a fresh checkout",
        "date": "2026-11-28",
        "commit": "455ee13c1f0e5d8b7a2f3e9c6d4b1a0f8e7d6c5b",
        "fixed_in": "0.1.3"
      }
    ],
    "backend/v2.3.0": [
      {
        "name": "defect",
        "reason": "migrations drop the sessions table",
        "date": "2026-11-28",
        "commit": "0123456789abcdef0123456789abcdef01234567"
      }
    ]
  }
}
```

| Field | Type | Meaning |
|-------|------|---------|
| `format` | integer, required | Format version of the file. This is format `1`; a reader refuses a higher format it does not know |
| `versions` | object, required | Labels per released version, keyed by the full version tag name as `git tag` shows it: `vX.Y.Z` for the root, `<subdir>/vX.Y.Z` for a [subdirectory component](#subdirectory-configs-monorepo-support). Each value is a list of labels |
| `name` | string, required | The label. git-semver makes `defect`; a reader ignores a name it does not know (for example a later `eol`) |
| `reason` | string | Why, in one line (no newline). `git-semver label` requires it for `defect` |
| `date` | string, required | UTC date the label was made, `YYYY-MM-DD` |
| `commit` | string, required | The 40-hex commit the version's tag pointed at when the label was made. A pin is a version and a sha: a reader can tell a label applies to the commit it holds |
| `fixed_in` | string | The version (`X.Y.Z`, same component) that fixes it, when there is one |

**Strict about structure, tolerant about content.** git-semver refuses a file, with a message naming what is wrong and where (for example `versions['v0.1.2'][0]: 'commit' must be a 40-hex commit sha`), when it is not valid JSON, the top level is not an object, `format` is missing, not an integer or not `1`, `versions` is missing or not an object, a key is not a version tag, a value is not a list, or a label is not an object or has a missing or ill-typed `name`, `commit` or `date`, a `reason` that is not a one-line string, or a `fixed_in` that is not an `X.Y.Z` version. It keeps, ignores and writes back unchanged a label name it does not know, an extra field on a label and an extra top-level key. A missing file means no labels.

**Stable under version control.** git-semver writes the file as JSON indented by two spaces, with a trailing newline and non-ASCII characters as they are. Top-level keys are `format`, `versions`, then unknown keys in the order read; versions are sorted by component (root first, then subdirectories by name), then by version precedence (`v0.9.0` before `v0.10.0`); labels in a version are sorted by name, with fields in the order `name`, `reason`, `date`, `commit`, `fixed_in`, then unknown fields in the order read. Reading and writing a file already in this form leaves it byte for byte the same, so a change shows as only the lines it touched.

**`latest` is computed, not a tag.** A reader's latest version is the newest version no label rules out. git-semver does not keep a `latest` tag.

### `git-semver check-bump [--base <rev>] [--head <rev>] [--fix|--no-fix]`

Fails a pull request that changes configured files without raising the version. For the root and for each subdirectory component, when a file changed on `<head>` since it left `<base>` (`git diff <base>...<head>`, as git-cicd computes a pull request's changed files) matches the component's `files`, the version in its `version_file` at `<head>` must be a valid `X.Y.Z` strictly higher than the one at `<base>` (the target branch). Any increase passes: patch, minor or major.

- No configured file and no version file changed: passes and says so (`root: no configured file changed`).
- Version unchanged, lower, missing or malformed: fails (exit 1), naming the component, the version at the base and the version found, and prints the command that fixes it: `git-semver bump patch --no-push` (root) or `git-semver bump patch --no-push --subdir <name>` (minor or major are accepted too). `--no-push` commits the bump on the branch without tagging or pushing; the tag is made on merge.
- Version file changed alone: passes when the version went up, fails when it went down or is malformed.
- A version file missing at the base counts as no base version: any valid version at the head passes.
- A component with no `files` configured is skipped with a message.

| Flag | Behavior |
|------|----------|
| `--base <rev>` | Commit to compare with; default `$CICD_BASE`. Required from one or the other |
| `--head <rev>` | Commit under test; default `$CICD_HEAD`, else `HEAD` |
| `--fix` / `--no-fix` | Force fixing mode on or off (see below); default the [`push_bump`](#keys) key, on unless set to `false` |
| `--source-branch <name>` | Pull request branch the fix is pushed to; default `$CICD_SOURCE_BRANCH` |
| `--target-branch <name>` | Branch the pull request goes into; default `$CICD_TARGET_BRANCH` |
| `--config <path>` | Specify a non-default config file |

The check itself is local: it needs no token and no network. With fixing mode off (`"push_bump": false` or `--no-fix`) it writes nothing (no file edits, commits or tags).

The config must set `"bump_on": "pull_request"`. A config with any other value, or without the key, is refused before anything is compared: one error naming the config file, saying that bump-on-merge was removed in 0.6.0 and what to do (set `"bump_on": "pull_request"` and raise the version in the pull request), exit 1.

**Fixing mode** (on by default). When the only failures are components whose version is *unchanged* from the base's, the check first decides whether a fix could be pushed (the cases in the table below, except a failing `git push`). **By default it never leaves a commit it is not going to push**: when the fix cannot be pushed (a local run with no `CICD_WRITE_TOKEN`, for one), nothing in the working tree, the index or the history changes; it prints `Not making the bump: it could not be pushed: <reason>`, a hint to pass `--fix`, and the `fix:` command, and exits 1. To make the commit in a local checkout anyway, pass `--fix` explicitly: the commit is made and the run says `Not pushing the bump: <reason>` and `Commit <sha> was made here and not pushed`. When the fix can be pushed (or with `--fix`), the check raises each of them by a **patch** the way `git-semver bump` does (version file, `updates`, changelog entry) and makes one commit on top of the commit under test, `chore: bump version (root 0.1.1 -> 0.1.2, backend 0.3.0 -> 0.3.1)`, holding only the files the bump wrote (other changes in the worktree stay out). The commit under test must be the checked-out `HEAD`; otherwise it is an error naming both. When git has no committer identity (a CI runner), the commit is made as `git-semver <git-semver@users.noreply.github.com>`.

- A component already raised by any amount (patch, minor or major) is left alone: a minor or major bump stays a person's decision. With nothing to fix no commit is made.
- A version that went down, is malformed or is missing is an error, never fixed; when any component is in that state no commit is made at all.

It then pushes the commit, never forced, to the pull request's source branch on `origin` (`git push origin HEAD:refs/heads/<source>`) with the token in `CICD_WRITE_TOKEN`. It cannot push, with the reason below, when (by default every case but the last is known before anything is written, so no commit is made; with `--fix` the commit is made and the run prints `Not pushing the bump: <reason>` plus the `fix:` command to run by hand):

| Case | Reason printed |
|------|----------------|
| `CICD_WRITE_TOKEN` is unset or empty (no secret, a fork, the job did not declare it) | `no CICD_WRITE_TOKEN: declare it on the version check job` |
| No source branch (neither `--source-branch` nor `CICD_SOURCE_BRANCH`) | `source branch unknown` |
| The source branch is the target branch | `source branch <b> is the target branch` |
| The source branch is a release branch (the target, `main` or `master`) | `source branch <b> is a release branch` |
| The source branch is not on `origin` (`git ls-remote`; a fork's branch is never in this repository) | `branch <b> is not on origin` |
| The branch on `origin` is no longer the commit under test | `branch <b> moved on from <head> (now <sha>)` |
| `git push` itself fails | `git push failed: <git's message>` |

Whether it pushed or not, the run exits 1: the commit under test lacked the bump, so it never records a pass. When it pushed it says `The pushed commit <sha> starts its own run; wait for that one` — that run checks the bumped commit and passes.

The token is given to git for that one `ls-remote` and push only, through the environment (`GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_n`/`GIT_CONFIG_VALUE_n` setting `http.https://github.com/.extraheader`: first an empty value, which drops the header `actions/checkout` stored with `GITHUB_TOKEN`, then `AUTHORIZATION: basic <base64 of x-access-token:token>`). It is never on a command line, never written to `.git/config`, and git's messages are printed with the token and its base64 form replaced by `***`.

`CICD_WRITE_TOKEN` must be able to push to this repository: a fine-grained personal access token or a GitHub App token with **Contents: read and write** on it. `GITHUB_TOKEN` does not do: a push made with it starts no workflow, so the bumped commit would never be checked. To turn pushing off, set `"push_bump": false` (check only, as before) or pass `--no-fix`.

It is meant as the step of a git-cicd `open` job, which sets `CICD_BASE` (the target branch tip), `CICD_HEAD` (the pull request head), `CICD_SOURCE_BRANCH` and `CICD_TARGET_BRANCH`. git-cicd gives a job a secret only when the job declares it, so the job declares `CICD_WRITE_TOKEN` under `secrets` (as git-cicd's README defines it); without the declaration the check fails naming the command, as before. The `check-version` job git-semver ships does exactly this (see [The jobs git-semver ships](#the-jobs-git-semver-ships)).

A local run on a branch that lacks the bump (including `git-cicd check`) makes the fix commit in your checkout too; it is pushed only when `CICD_WRITE_TOKEN` is exported. Pass `--no-fix` to only check.

### Local usage

```bash
# Bump patch locally (useful for testing or non-CI workflows)
./git-semver bump patch

# Check if files changed since a specific commit
./git-semver check --since abc123

# Bump without pushing (review before push)
./git-semver bump minor --no-push

# Bump a specific subdirectory
./git-semver bump patch --subdir frontend

# Check all components and bump triggered ones
./git-semver bump-all --since HEAD~5 --no-push

# Create and push version tags (after bump --no-push)
./git-semver tag --push
```

## Configuration

### `.vendored/configs/git-semver.json`

```json
{
  "version_file": "VERSION",
  "bump_on": "pull_request",
  "files": [
    "src/**/*.py",
    "lib/*.js",
    "templates/**/*"
  ],
  "updates": {
    "src/version.py": ["VERSION = "]
  },
  "changelog": {
    "file": "CHANGELOG.md",
    "ignore_prefixes": ["chore:", "docs:"]
  }
}
```

The keys and what each accepts are in the config's schema, [`templates/config.schema`](templates/config.schema) (installed as `.vendored/manifests/git-semver.schema`); the default config a first install writes is [`templates/config.json`](templates/config.json).

### Keys

**`version_file`** (default: `"VERSION"`)

Path to the file holding the current version string. Read before a bump, written with the new version after. Does not need to appear in `files` or `updates` — it is managed implicitly.

**`files`** (required for root, or per subdirectory)

Glob patterns for files whose changes need a version bump in the pull request (checked by [`check-bump`](#git-semver-check-bump---base-rev---head-rev---fix--no-fix)). Supports `*`, `**`, and `?` patterns. The bump `check-bump` can make itself is a patch; a minor or major bump is the author's, with `git-semver bump minor --no-push` (or `major`).

**`updates`** (required for root, or per subdirectory)

Map of files to update with the new version string when a bump occurs. Two action types:

| Action | Format | Example |
|--------|--------|---------|
| `"file"` | Write entire file as version + newline | `"VERSION": "file"` |
| `["pattern", ...]` | Regex find-and-replace | `"src/lib.py": ["VERSION = "]` |

Pattern matching for updates:
- Pattern containing `=`: matches `pattern + quoted_version`, replaces with `pattern + "new_version"` (preserves quote style)
- Pattern without `=`: matches `pattern + version`, replaces with `pattern + new_version`

**`default_branch`** (default: the remote's `HEAD`)

The branch whose commits may be tagged and released (see [Only the default branch is released](#only-the-default-branch-is-released)), as a branch name such as `"main"`. When absent, it is `origin/HEAD` (the local `refs/remotes/origin/HEAD`, else what `git ls-remote --symref origin HEAD` says). A repository that releases from a branch other than the remote's default states that branch here.

**`push_bump`** (default: `true`)

`git-semver check-bump` raises a missing version by a patch and pushes it to the pull request branch with `CICD_WRITE_TOKEN` (see [`check-bump`](#git-semver-check-bump---base-rev---head-rev---fix--no-fix)). `false` = check only, as before. `--fix`/`--no-fix` override it for one run.

**`bump_on`** (required: `"pull_request"`)

The version is bumped in the pull request: `git-semver check-bump` fails a pull request that changes configured files without raising the version (and, unless `push_bump` is `false`, pushes the missing patch bump to its branch), and `release` only tags the landed commit and publishes it (see [Bumping in the pull request](#bumping-in-the-pull-request)). `"pull_request"` is the only value accepted: bump-on-merge (`"merge"`, also what an absent key meant) was removed in 0.6.0, and `release` and `check-bump` refuse a config without `"bump_on": "pull_request"`, naming the file and what to do. Commands that do not read the key (`version`, `bump`, `tag`, `released`, `releasable`, `build-name`, the label commands) are unaffected.

**`changelog`** (default: enabled)

Object with optional keys:

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `enabled` | boolean | `true` | Enable/disable changelog generation |
| `file` | string | `"CHANGELOG.md"` | Path to the changelog file |
| `ignore_prefixes` | array | `[]` | Commit message prefixes to filter out |

Example: `{"enabled": true, "file": "CHANGES.md", "ignore_prefixes": ["chore:", "docs:"]}`

> **Deprecated shorthand**: boolean `true`/`false` values are still accepted for backward compatibility but the object format is preferred.

When enabled, collects commit messages since the last tag, filters out noise prefixes, and prepends a dated entry under `## [version] - date`.

An `install` object left in a config by an older git-semver is ignored (it is never read as a subdirectory component).

### Subdirectory configs (monorepo support)

Any top-level key in the config that is **not a reserved key** and whose value is a **dict** is treated as a subdirectory configuration. This enables independent versioning of multiple artifacts in the same repo.

Reserved keys: `version_file`, `files`, `updates`, `changelog`, `install` (plus any key starting with `_`).

Each subdirectory config supports: `version_file`, `files`, `updates`, `changelog`. Tags for subdirectories use the format `<subdir>/vX.Y.Z`.

A repo can have root versioning, subdirectory versioning, or both. If only subdirectories are configured, root-level `files` and `updates` are optional.

**Changelog inheritance**: if a subdirectory doesn't specify its own `changelog` key, it inherits the root's enabled/disabled state and `ignore_prefixes`. The changelog file defaults to `<subdir>/CHANGELOG.md` regardless of root's file path.

#### Example: monorepo with frontend and backend

```json
{
  "version_file": "VERSION",
  "files": ["core/**/*.py"],
  "updates": { "VERSION": "file" },
  "changelog": {
    "ignore_prefixes": ["chore:", "docs:"]
  },
  "frontend": {
    "version_file": "frontend/VERSION",
    "files": ["frontend/src/**/*.js", "frontend/package.json"],
    "updates": {
      "frontend/VERSION": "file",
      "frontend/package.json": ["\"version\": "]
    }
  },
  "backend": {
    "version_file": "backend/VERSION",
    "files": ["backend/**/*.py"],
    "updates": {
      "backend/VERSION": "file",
      "backend/setup.py": ["version="]
    }
  }
}
```

This config produces:
- Root changes to `core/**/*.py` → tag `v1.2.3`
- Frontend changes → tag `frontend/v1.0.1`
- Backend changes → tag `backend/v2.3.0`

Each component is versioned and tagged independently. `check-bump` checks every component of a pull request, and a bump of one component is made with `git-semver bump <patch|minor|major> --no-push --subdir <name>`; on merge, `release` tags each component whose version has no tag yet.

## Releasing

### `release`

`release` takes no subcommand. It works out the case from the run and does it:

| Run | What `release` does |
|-----|---------------------|
| merge (a change landed on a branch) | tags the landed commit with each version it raised and creates their GitHub Releases (see [Bumping in the pull request](#bumping-in-the-pull-request)) |
| manual (started by hand) | the same, for the current commit |
| any other trigger (`open`, `cron`, another GitHub event, or none) | refused with a reason, non-zero exit |

Before it does anything on a merge or a manual run it reads `"bump_on"` from `.vendored/configs/git-semver.json` and refuses (exit 1, with what to do) unless it is `"pull_request"`. A subcommand (`release bump`, `release publish`, removed in 0.6.0, or any other) is refused too.

It reads the run from git-cicd's variables when they are set and from the GitHub Actions variables otherwise; whenever both are set (a git-cicd job on Actions), git-cicd's win:

| git-cicd | GitHub Actions | Meaning |
|----------|----------------|---------|
| `CICD_TRIGGER` (`merge`, `manual`) | `GITHUB_EVENT_NAME` (`push`, `workflow_dispatch`) | Which case |
| `CICD_BASE` | `GITHUB_EVENT_BEFORE` | Commit before the merge (whether the merge changed a version file) |
| `CICD_HEAD` | `GITHUB_SHA` (else `HEAD`) | Landed commit, the one tagged |
| `CICD_INPUT_BUMP_TYPE`, `CICD_INPUT_SUBDIRECTORY`, `CICD_INPUT_CHANGELOG_DESCRIPTION` | `INPUT_BUMP_TYPE`, `INPUT_SUBDIRECTORY`, `INPUT_CHANGELOG_DESCRIPTION` | Manual-run inputs: refused when given |

`gh` reads its token from `GH_TOKEN` or `GITHUB_TOKEN` (git-cicd's merge and manual workflows pass `GITHUB_TOKEN`).

### What the host must provide

Two settings of the place the repository is hosted, which git itself cannot hold:

- **Version tags cannot be moved or deleted** (`v*`, and `*/v*` for [subdirectory components](#subdirectory-configs-monorepo-support)); creating them stays allowed, since the release creates them. git-semver reads tags as the record of what was released and never moves or deletes one (see [No `latest` tag](#no-latest-tag)).
- **`main` must be up to date before a merge** ("require branches to be up to date before merging"), so two pull requests cannot both raise the version to the same number (the second one's release would fail).

The same requirements are stated, for checking, in [`git-host.requires.json`](git-host.requires.json) (format 1 of the requirement files `git-cicd workspace check` reads; see "A workspace" in [git-cicd's README](../git-cicd/README.md#a-workspace)), which `install.sh` installs next to the tool as `.vendored/pkg/git-semver/git-host.requires.json`; `git-cicd workspace check`, run from an owner's workspace (git-cicd's shipped job `check-host`), reads it and compares the host with it. git-semver does not run the check or read the file itself. `CICD_WRITE_TOKEN` is not among them: without it `check-bump` only checks (see [Authentication](#authentication)).

### No `latest` tag

No git-semver path creates, moves or pushes a `latest` tag, and tags are never force-pushed: `bump`, `bump-all`, `tag --push` and `release` push each version tag they create by name (`git push origin <tag>`), so a tag held elsewhere is never overwritten. A moved tag made `git fetch --tags` fail in every clone that held the old one ("would clobber existing tag"); a version tag, once pushed, never moves.

A `latest` tag an older git-semver left in a repository is left alone and ignored wherever tags are read as versions (it is never released, never used as a bump baseline and never printed by `git-semver released`). Deleting it is the owner's choice: `git push origin :refs/tags/latest` and `git tag -d latest` in each clone. Anything that read from the `latest` ref pins a version tag (`vX.Y.Z`) or reads the default branch instead; a reader that wants the newest usable version computes it as the newest version no [label](#labels-release-labelsjson) rules out.

### Only the default branch is released

A version exists only for a commit on the default branch. Every path that creates a version tag (`vX.Y.Z` or `<subdir>/vX.Y.Z`) or a release — `git-semver tag`, `bump` and `bump-all` when they tag, and `release` in every mode — first checks that the commit it would tag is reachable from the default branch's tip as the remote has it (`git merge-base --is-ancestor`). When it is not, the command says so in one line naming the commit and the branch, exits non-zero, and nothing is tagged, pushed or released. There is no flag that turns this off.

- **The default branch** is the config's [`default_branch`](#keys) when stated, else `origin/HEAD`: the local `refs/remotes/origin/HEAD` (set by `git clone`), else the remote's own `HEAD` (`git ls-remote --symref origin HEAD`, which is how a CI checkout without `origin/HEAD` learns it). When neither answers, the command refuses and says to set `default_branch`; it does not guess. No platform API is called.
- **The tip** is asked of the remote (`git ls-remote origin refs/heads/<branch>`); when the remote cannot be reached, the remote-tracking ref from the last fetch answers. A clone that lacks the tip fetches it, and a shallow clone that cannot answer is deepened (`git fetch --unshallow`).
- The tip itself and any older commit of the branch can be tagged. A release job's checkout (detached `HEAD` at the merged commit, shallow or not) is on the branch, so it releases as before.
- Raising `VERSION` on a branch is expected (`check-bump` and the bump it pushes to a pull request branch are unchanged); tagging it is not. `released` still prints nothing for a commit with no tag.

**No release while a dependency override is active.** When `VENDORED_OVERRIDES` (the variable under which an installer, git-vendored, installs a tool at an unreleased ref for one run, for a test) is set to a non-empty value, the same paths — `git-semver tag`, `bump` and `bump-all` when they tag, and `release` in every mode — refuse before anything else: one line saying an override is active and naming the variable that is set, to be run again without it; exit non-zero; nothing tagged, pushed or released. git-semver only checks that the variable is non-empty: it calls no installer and does not parse the value or print it. Unset or empty, nothing changes, unless its old name has a value (see [Old names still read](#old-names-still-read)), and commands that only read or change files (`version`, `check`, `check-bump`, a `--no-push` bump, `released`, `releasable`, `build-name`, the label commands) ignore it.

### Builds before the merge

A branch carries the next release's version before anything is released, but that number is the release's, not the branch's: a build made before the merge is named by [`git-semver build-name`](#git-semver-build-name-ref---semver) (`dev-<12 hex>`, or `0.0.0-dev.<12 hex>` with `--semver`) and is short-lived, unlike the default branch's versions. Nothing derives a build's name from `VERSION`. A publish step that runs on any commit asks `released` first and falls back to the build name:

```bash
#!/bin/bash
# ci/publish-image.sh
set -euo pipefail
semver=.vendored/pkg/git-semver/git-semver
names=$("$semver" released)                 # vX.Y.Z on a released commit
[ -n "$names" ] || names=$("$semver" build-name)   # dev-<12 hex> otherwise
for name in $names; do
    echo "publishing $name"
    # build and push the image as $name; a dev-* image is short-lived:
    # expire it, never promote it
done
```

### Bumping in the pull request

With `"bump_on": "pull_request"` in `.vendored/configs/git-semver.json` (the only value accepted), the bump (version file, changelog, `updates`) is part of the pull request, checked by a [`git-semver check-bump`](#git-semver-check-bump---base-rev---head-rev---fix--no-fix) job (which, with `CICD_WRITE_TOKEN` declared, pushes a missing patch bump to the pull request's branch itself, so the author need not remember it), and `release`, on a merge, does not bump, commit or push to the branch. For the root and each subdirectory it reads the version at the landed commit (`CICD_HEAD`, else `GITHUB_SHA`, else `HEAD`) and:

| The version's tag (`vX.Y.Z` or `<subdir>/vX.Y.Z`) | What `release` does |
|------------------------------------------------|---------------------|
| does not exist | creates it, annotated, at the landed commit |
| exists at the landed commit, with a GitHub release page | nothing for that component |
| exists at the landed commit, with no release page (an earlier run pushed the tag and stopped before creating its page) | creates the page (`gh release create`), says `tagged, no release page: creating it`; nothing is tagged or pushed |
| exists at an ancestor of the landed commit | nothing for that component |
| exists at another commit, and this merge did not change the version file | nothing to release for that component |
| exists at another commit, and this merge changed the version file to that version | fails (exit 1), naming the tag, the commit that holds it and the fix: bump to a higher version in a new pull request |

Every component is checked before any tag is made, so a failure creates nothing. The new tags are then pushed one by one by name (`git push origin <tag>`, never `--force`, so a tag held elsewhere is never overwritten), Then each version tag of the landed commit, the new ones and those already there, gets one release page if it has none: `release` asks `gh release view <tag> --repo <repo>` and runs `gh release create <tag> --generate-notes` for each tag gh reports `release not found` for; any other failure of `gh release view` fails the run (exit 1), naming the tag. When every version is already tagged and released it says so and exits 0, so a second run at the same commit does nothing, while a run after one that pushed a tag and failed before its page creates the page. Only tags of the landed commit are looked at: a tag of an older commit with no page is left for the owner (`gh release create <tag> --title <tag> --generate-notes`). Whether the merge changed the version file is read from `CICD_BASE` (else `GITHUB_EVENT_BEFORE`); without one, or with the all-zero SHA, the file counts as changed, so a version already tagged elsewhere fails loudly rather than passing.

- The `latest` tag is not created or moved, here or on any other path (see [No `latest` tag](#no-latest-tag)).
- The landed commit's subject is not consulted.
- A manual run releases the current commit the same way. The bump inputs do not apply: a non-empty `bump_type`, `subdirectory` or `changelog_description` is refused with the reason and the command to use instead (`git-semver bump <type> --no-push` on a branch). Declare no inputs on such a job.
- Two pull requests can each bump to the same version without a git conflict; the second to merge fails here. Turn on "require branches to be up to date before merging" on the release branch so the second has to re-run `check-bump` against the first.


### Releasing with git-cicd

A repository runs git-semver through [git-cicd](https://github.com/mangimangi/git-cicd) jobs: a `check-version` job on pull requests (it runs [`check-bump`](#git-semver-check-bump---base-rev---head-rev---fix--no-fix)) and a `release` job on merge. git-semver ships both; a repository takes them as below and does not write them itself.

#### The jobs git-semver ships

`templates/jobs.json`, installed as `.vendored/pkg/git-semver/jobs.json` (and listed in git-semver's manifest), holds two git-cicd jobs:

- `check-version` (Check Version): on `open`, pull requests into `main`; runs `.vendored/pkg/git-semver/git-semver check-bump`; declares `CICD_WRITE_TOKEN` (so `check-bump` can push a missing bump); no manual run.
- `release` (Release): on `merge` into `main`, and by hand; runs `.vendored/pkg/git-semver/release`; declares no secret.

A repository takes them with one include line in `.vendored/configs/git-cicd.json`:

```json
"include": [
  {"path": ".vendored/pkg/git-semver/jobs.json",
   "jobs": {"check-version": {"secrets": ["CICD_WRITE_TOKEN"]}, "release": {}}}
]
```

then runs `.vendored/pkg/git-cicd/git-cicd generate` and commits the generated workflows. The limit gives `check-version` the write token and `release` nothing; git-cicd refuses a later release of the file that asks for more.

git-cicd's include line limits only a taken job's secrets and permissions (git-cicd's README, "Inheriting a job from a file (include)": the line has exactly `path` and `jobs`, and each job's limit holds `secrets` and `permissions`). A repository cannot change a taken job's `branches` or `paths`: one that needs other branches writes the job in its own config, under a name of its own, instead. Both shipped jobs run only on `main`, which is what a private repository wants.

- **On merge** to `main`, `release` tags the merged commit with each version it raised and releases it. Every merge into `main` reaches `release` (it has no `paths`); a merge that raised no version releases nothing.
- **By hand**, the Actions tab's **Manual** workflow runs the job (pick `release` in its `job` dropdown) and releases the current commit the same way. Declare no inputs: a minor or major bump is made in a pull request.
- git-cicd's merge and manual workflows already give the job `contents: write`, fetch all history and tags, pass `GITHUB_TOKEN` (which `gh` reads) and run one after another.

### Publishing after a release

git-semver's publish is a tag plus a GitHub Release. Publishing anything else (a package to PyPI, a container image) is the repository's own later step in the same git-cicd job, after `release`:

```json
"release": {
  "name": "Release",
  "on": ["merge"],
  "branches": ["main"],
  "paths": ["**"],
  "steps": [".vendored/pkg/git-semver/release", "ci/publish-image.sh"]
}
```

The later step asks `git-semver released` whether this run released a version and stops when none was:

```bash
#!/bin/bash
# ci/publish-image.sh
set -euo pipefail
tags=$(.vendored/pkg/git-semver/git-semver released)
[ -z "$tags" ] && exit 0
for tag in $tags; do
    echo "publishing $tag"
    # build and push the image for $tag
done
```

The run for a merge that raised a version tags and releases it, so its later step sees the new version.

### Authentication

| Workflow | Auth | Notes |
|----------|------|-------|
| git-cicd release job (`release`) | `GITHUB_TOKEN` | No PAT required |
| git-vendored's `update-vendored` job (`.vendored/install`) | `GITHUB_TOKEN` / `CICD_WRITE_TOKEN` | See git-vendored's README; a public `mangimangi/git-cicd` needs no token to read |
| git-cicd version check job (`git-semver check-bump`) | `CICD_WRITE_TOKEN` | Optional; lets the check push the missing patch bump to the pull request branch. Needs Contents: read and write on the repository (fine-grained PAT or App token; a `GITHUB_TOKEN` push starts no workflow). Declare it with `"secrets": ["CICD_WRITE_TOKEN"]` on the job. Without it the check only fails and names the command |

## Old names still read

| Old name | New name | Kept because |
|---|---|---|
| `git-deps.labels.json` | `release-labels.json` | git-dev's upgrade check reads the old name from a source's default branch until its unit B11. A repository with only `git-deps.labels.json` has `label`, `unlabel` and `labels` read and edit that file, not a second one beside it, with one line on stderr naming the new name; a new file is always `release-labels.json`, and when both exist only `release-labels.json` is used. |
| `GIT_DEPS_OVERRIDES` | `VENDORED_OVERRIDES` | git-dev's upgrade check sets the old name until its unit B11. The first of the two with a non-empty value decides, as git-vendored's installer reads them: `GIT_DEPS_OVERRIDES` set refuses a release while `VENDORED_OVERRIDES` is unset or empty (an empty `VENDORED_OVERRIDES` does not hide it, since the installer then installs the old name's override), and the refusal names the variable that has the value. |

## Working on git-semver

git-semver's source, tests and changelog are the directory `git-semver/` of [`mangimangi/git-cicd`](https://github.com/mangimangi/git-cicd), whose root `README.md` lists the packages and how they are tested, and whose `AGENTS.md` says what a session working on a package needs. The package's own checks are `ci/setup.sh` and `ci/test.sh` (pytest under coverage, at least 99% of `git-semver` and `release` in total and per file, then the bats tests in `tests/bats/`), which that repository's `test` job runs. Its version is `VERSION` (the component `git-semver` of that repository's `.vendored/configs/git-semver.json`), raised in the pull request that changes the package.

## File Classification

| File | Type | Can Edit? |
|------|------|-----------|
| `.vendored/pkg/git-semver/git-semver` | Implementation | No — updated by `.vendored/install` |
| `.vendored/pkg/git-semver/release` | Implementation | No — updated by `.vendored/install` |
| `.vendored/configs/git-semver.json` | Config | Yes — your versioning settings |
| `.vendored/manifests/git-semver.schema` | Schema | No — installed by git-semver, used by `audit` |
| `.vendored/install` | Implementation | No — updated by `.vendored/install` |
| `.vendored/check` | Implementation | No — updated by `.vendored/install` |
| `.vendored/config.json` | Config | Yes — vendor registry |
| `.vendored/manifests/*` | Meta | Auto-managed |
| `.github/workflows/check-vendor.yml` | Workflow | No — installed by git-vendored |

## How it Differs

| | git-semver | semantic-release | release-please |
|-|-----------|-----------------|----------------|
| Dependencies | Python + git | Node.js ecosystem | GitHub-only service |
| Config model | File patterns trigger bump | Commit conventions trigger bump | Commit conventions trigger bump |
| Commit format | Any (doesn't parse commits) | Conventional Commits required | Conventional Commits required |
| Changelog | Optional, from commit messages | Plugin-based | Automatic |
| Bump level | Chosen in the pull request (check-bump's own fix is a patch) | Derived from commit type | Derived from commit type |
| CI platform | GitHub Actions (v1), extensible | Multiple | GitHub only |

The key difference: **file-driven, not commit-driven.** You don't adopt a commit convention — you declare which file changes constitute a release. A patch can be made for you; minor/major releases are semantic decisions that should be deliberate.

## License

MIT
