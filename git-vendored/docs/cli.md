# git-vendored commands

Generated from each command's `--help` by `tests/test_cli_md.py`; do not edit. Regenerate from the package directory on Python 3.11: `CLI_MD_WRITE=1 python3 -m pytest tests/test_cli_md.py`.

## install

```text
usage: install [-h] [--version VERSION] [--force] [--pr] [--name NAME]
               [--deps {error,warn,install,skip}] [--post-install-only]
               [--list] [--private] [--allow-workflow-token]
               [--allow-labelled]
               [target]

Install or update vendored tools

positional arguments:
  target                git URL or owner/repo, either optionally :package (new
                        vendor), vendor name, or "all"

options:
  -h, --help            show this help message and exit
  --version VERSION     Version to install (default: latest, or
                        $VENDORED_VERSION); latest never installs a lower
                        version than the installed one, a version named here
                        is installed as asked
  --force               Force reinstall even if already at target version
  --pr                  Create a PR with the changes (for CI use)
  --name NAME           Override the vendor key name (new vendor only)
  --deps {error,warn,install,skip}
                        Dependency handling mode (default: from config or
                        'error')
  --post-install-only   Skip install, only run post-install steps (used by
                        self-bootstrap)
  --list                List installed vendors in dependency order
  --private             Treat vendor as private (read it with CICD_READ_TOKEN,
                        else CICD_WRITE_TOKEN)
  --allow-workflow-token
                        With --pr under CI and no CICD_WRITE_TOKEN, open the
                        pull request with the workflow's own token anyway (it
                        gets no checks)
  --allow-labelled      Install a version named with --version even though its
                        publisher's label (defect, eol) rules it out; never
                        applies to latest

FILES
  .vendored/config.json
      the vendor list of older installs, read and kept current
  .vendored/configs/<vendor>.json
      a vendor's config and its _vendor block; written on a first install
  .vendored/manifests/<vendor>.{version,commit,files,registry,schema,deps}
      what is installed, from where and which files: read and rewritten
  .vendored/pkg/<vendor>/, .vendored/install, check, remove, audit, feedback
      the vendor's files, as its install.sh writes them
  .github/workflows/
      regenerated with git-cicd generate when .vendored/configs/git-cicd.json
      is there
  release-labels.json
      the vendor's labels, read through git from its repository; a defect
      or eol label rules a version out

EXIT STATUS
  0  installed, already current, or listed
  1  refused or failed: an unknown or unreadable vendor, a version a label
     rules out, a failed install, push or pull request
  2  the command line is wrong
```

## check

```text
usage: check [-h] [--base BASE] [--staged]

Check for unauthorized vendor file modifications

options:
  -h, --help   show this help message and exit
  --base BASE  Base ref to diff against (default: origin/<base_branch> from
               env)
  --staged     Check staged files only

FILES
  .vendored/config.json
      the vendor list, read at the head and at the base
  .vendored/manifests/<vendor>.registry
      a vendor's protected and allowed paths and install branch, read at
      the base (at the head for a vendor new on the branch)
  .vendored/manifests/<vendor>.files
      the files a vendor installed, read at the base for a removal
  <changed files>
      the commits in <base>..HEAD, or the index with --staged

EXIT STATUS
  0  no protected file was changed (or there was nothing to check)
  1  a protected file was changed, or a removal is incomplete
  2  the command line is wrong
```

## remove

```text
usage: remove [-h] [--force] [--pr] vendor

Remove a vendored tool

positional arguments:
  vendor      Vendor name to remove

options:
  -h, --help  show this help message and exit
  --force     Skip confirmation prompt
  --pr        Commit the removal on chore/remove-<vendor>, push it and open a
              pull request into the current branch (implies --force)

FILES
  .vendored/config.json
      the vendor list; the vendor's entry is removed
  .vendored/configs/<vendor>.json
      the vendor's config, removed
  .vendored/manifests/<vendor>.*
      the vendor's manifests, removed; <vendor>.files names the files to
      delete (a file another vendor's manifest lists is kept)
  .github/workflows/
      regenerated with git-cicd generate when .vendored/configs/git-cicd.json
      is there

EXIT STATUS
  0  removed, or aborted at the prompt
  1  an unknown vendor, or a failed removal, regeneration, push or pull
     request
  2  the command line is wrong
```

## audit

```text
usage: audit [-h]

Check each installed vendor's config against the schema it installed:
required fields, unknown fields, a field in the wrong vendor's config, and
basic types. Advisory: warnings do not fail. Run from the repository's root.

options:
  -h, --help  show this help message and exit

FILES
  .vendored/manifests/<vendor>.schema
      each installed vendor's config schema (fields format)
  .vendored/configs/<vendor>.json
      each vendor's config, checked against its schema

EXIT STATUS
  0  no errors (warnings are OK)
  1  errors: a required field missing or a type mismatch
```

## feedback

```text
usage: feedback [-h] [VENDOR]

Show where to get support and report bugs for the installed vendors, or for
one. Run from the repository's root.

options:
  -h, --help  show this help message and exit

FILES
  .vendored/config.json
      the vendor list of older installs
  .vendored/configs/<vendor>.json
      a vendor's _vendor block (its support fields)
  .vendored/manifests/<vendor>.registry
      a vendor's registry (its repository and support fields)
  .vendored/manifests/<vendor>.version
      which vendors are installed

EXIT STATUS
  0  the support information was shown (or no vendor is installed)
  1  an unknown vendor was named
```

## update-vendored-workspace

```text
Start update-vendored in every repository of a workspace that needs it.

.vendored/pkg/git-vendored/update-vendored-workspace - shipped by
git-vendored: the step of the `update-vendored-workspace` job in
.vendored/pkg/git-vendored/jobs.json (a git-cicd job a workspace takes with
an include line; see git-vendored's README, "The jobs git-vendored ships").
Run it from the workspace's root. It takes no arguments.

The repositories are the workspace's own list, as git-cicd gives it:
`git-cicd workspace list --json` ({name: {url}}), and the workspace itself
(its origin; a listed repository with the same url, compared without a
trailing / and .git, is the workspace), added when it is not listed. A
failed `workspace list` is a usage error.

Inputs, as git-cicd hands a job's declared inputs to its step:
CICD_INPUT_VENDOR (default all) and CICD_INPUT_MODE (outdated, the default
and what the schedule runs, or everywhere; anything else is a usage error).
An input left empty gets its default. In mode outdated it looks first,
with git alone: for each repository it fetches the default branch and reads
each installed vendor's .vendored/manifests/<vendor>.version and the `repo`
(and `package`) of its .vendored/manifests/<vendor>.registry, and compares
the version with the newest release of that source that no `defect` or `eol`
label in its release-labels.json rules out: a package's within its own
`<package>/vX.Y.Z` series. Which release that is, is the installer's
answer: this script loads the installed .vendored/install as a module and
asks it (its ls_remote, read_labels, package_prefix and choose_version, the
path its resolve_version takes for `latest`), so there is one rule. Only a
repository with a vendor behind is started; one that cannot be read, or
whose vendor's source or labels cannot be read, is named with git's reason
and started. In mode everywhere every repository is started without a look.

The act is git-cicd's: `git-cicd start update-vendored [--repo <url>]
--input vendor=<vendor>`, one call per repository, every value one argv
element; the workspace itself is started without --repo. GIT_CICD names
git-cicd (default .vendored/pkg/git-cicd/git-cicd).

Tokens: the reads of the repositories and of the vendors' sources use
CICD_READ_TOKEN, handed to git as an http header in the environment scoped
to the URL read (never argv, a URL or a config file); `git-cicd start`
reads CICD_WRITE_TOKEN itself. Neither is ever printed: all output, git's
and git-cicd's included, is scrubbed of both.

FILES
  git-cicd.workspace.json
      the workspace's repositories, read by git-cicd workspace list
  .vendored/install
      the installed installer, loaded to choose the release to update to
  .vendored/manifests/<vendor>.version, <vendor>.registry
      read through git from each repository's default branch (mode
      outdated)
  release-labels.json
      each vendor source's labels, read through git (mode outdated)

EXIT STATUS
  0  every needed start succeeded, or nothing needed one
  1  a start failed (the repositories are named)
  2  a usage error: an argument, a bad mode, or a failed workspace list
```

## check-vendor-contract

```text
usage: check-vendor-contract [-h] [--version VERSION] repo

Check whether a repo implements the git-vendored vendor contract.

positional arguments:
  repo               Repo to validate: a git URL, or owner/repo for
                     github.com; either with :package for a package

options:
  -h, --help         show this help message and exit
  --version VERSION  Version to validate against (default: latest)

FILES
  (none in this repository)
      the vendor's tags, and its install.sh (<package>/install.sh for a
      package) at the version's tag, are read through git into a temporary
      directory, removed afterwards; install.sh is run there as a dry run
      and must write its manifest

EXIT STATUS
  0  every check passed
  1  a check failed
  2  the command line is wrong
```
