# git-vendored

Automated vendor install control for repo-embedded tools via GitHub workflows. Register external tools (like linters, CI helpers, or workflow utilities) in your repo, and git-vendored keeps them updated automatically — with PR-based updates, file protection, and private repo support.

## How It Works

git-vendored implements a **manifest-driven vendor contract**:

1. A vendor is a git repository with version tags and an `install.sh` at its root
2. The framework fetches it with git at the version's tag and runs `install.sh` from that checkout, with context via environment variables
3. `install.sh` copies its files (from the checkout, or by downloading them) and writes a manifest listing every file it installed
4. The framework stores the manifest, tracks versions, and derives file protection rules
5. A GitHub workflow runs on a schedule (or manually), checks for updates, and opens PRs

## Quick Start

git-vendored is the package `git-vendored` of [`mangimangi/git-cicd`](https://github.com/mangimangi/git-cicd) (vendor address `mangimangi/git-cicd:git-vendored`), in its directory `git-vendored/`, released as the tags `git-vendored/vX.Y.Z` of that repository. Bootstrap it in a new repo, from its root, with git (works on any git host):

```bash
tmp="$(mktemp -d)"
git clone --depth 1 --branch git-vendored/v0.5.0 https://github.com/mangimangi/git-cicd.git "$tmp"
VENDOR_CHECKOUT="$tmp" bash "$tmp/git-vendored/install.sh" 0.5.0
rm -rf "$tmp"
```

With `VENDOR_CHECKOUT` set, `git-vendored/install.sh` copies every file from that checkout's `git-vendored/`: no `gh`, no `curl`, no token. It takes the version as `0.5.0`, `v0.5.0` or `git-vendored/v0.5.0` (or a 40-character commit id) and refuses anything else, another package's tag among it, naming what it was given.

GitHub-specific shortcut (downloads each file from `raw.githubusercontent.com` at the tag `git-vendored/v0.5.0`, or through `gh api` when `GH_TOKEN` is set):

```bash
curl -fsSL https://raw.githubusercontent.com/mangimangi/git-cicd/refs/tags/git-vendored/v0.5.0/git-vendored/install.sh | bash -s 0.5.0
```

The bootstrap registers git-vendored when nothing does yet: `.vendored/manifests/git-vendored.registry` names `mangimangi/git-cicd` (the repository it was installed from) and the package `git-vendored`, with a `{}` `.vendored/configs/git-vendored.json` beside it, so `.vendored/install git-vendored` (or `all`) updates it from the newest `git-vendored/vX.Y.Z` of that repository. An existing registry is never overwritten, but for one: a registration naming `mangimangi/git-vendored` and no package (an install of a release of that repository) is moved to the package, in every form the installer reads: a registry file (from 0.5.1 on); from 0.7.1 on also a `_vendor` block or the pre-`_vendor` top-level registry fields in `.vendored/configs/git-vendored.json` (moved into the registry file, the config's other keys kept, so a config holding only the block becomes `{}`), and an entry in `.vendored/config.json`'s `vendors` (rewritten in place while `.vendored/configs/` holds no `.json` file, so the installer still reads every vendor of `config.json` and splits it on its next run; otherwise removed and moved into the registry file). Its `repo` and `package` are rewritten to the repository installed from and `git-vendored`, its other fields kept, and the bootstrap says so in one line for each move. A registration naming another repository or a package is left as it is, and so is everything when the bootstrap installs from `mangimangi/git-vendored` itself or runs without `python3`. Without this bootstrap, **a repository that installed git-vendored from `mangimangi/git-vendored` keeps updating from there** (its registry, or with none the installer's default, names that repository); see [Moving an install to the packages](#moving-an-install-to-the-packages).

This creates:
- `.vendored/install` — add new vendors or update existing ones
- `.vendored/check` — enforce file protection rules
- `.vendored/remove` — cleanly uninstall a vendor
- `.vendored/audit` — validate configs against vendor schemas
- `.vendored/feedback` — show support and bug-reporting info for installed vendors
- `.vendored/config.json` — framework-level config (legacy vendor registry)
- `.vendored/configs/` — per-vendor config files (`<vendor>.json`)
- `.vendored/pkg/` — vendor-installed files (`<vendor>/`)
- `.vendored/pkg/git-vendored/git-host.requires.json` — what git-vendored requires of its host (see [What the host must provide](#what-the-host-must-provide))
- `.vendored/manifests/` — manifest storage (file lists + versions); the bootstrap writes `git-vendored.files`, `git-vendored.version` and `git-vendored.commit`, the commit installed: the checkout's `HEAD` when `VENDOR_CHECKOUT` is a git work tree of its own, else a commit id given as the version, else what the tag points at (`git ls-remote`); when none can be read, an earlier `.commit` is removed and one line says so, and the next install records it
- `.vendored/lib/` — shared helper modules
- `.github/workflows/install-vendored.yml` — automated update workflow
- `.github/workflows/check-vendor.yml` — PR protection checks

The two workflows are installed only on this bootstrap install, into a repository with no earlier git-vendored install (no `.vendored/manifests/git-vendored.version`, `.vendored/manifests/git-vendored.files`, `.vendored/.version` or `.vendored/install`), and each is left out when the repository's git-cicd config (`.vendored/configs/git-cicd.json`) already has a job whose step runs `.vendored/check` (for `check-vendor.yml`) or `.vendored/install` (for `install-vendored.yml`), directly or from a script the step names; the installer prints one line saying why. An upgrade never adds either workflow: one that is present is kept and listed in the manifest, one that is absent was removed on purpose and stays absent. The manifest lists only files that are there: from 0.7.2 on also after a plain `.vendored/install git-vendored` (or `all`) that finds git-vendored already at the newest release, which drops a deleted workflow from `.vendored/manifests/git-vendored.files` and says so in one line (see [Manifest](#manifest)).

## Adding a Vendor

```bash
python3 .vendored/install owner/repo-name                          # github.com shorthand
python3 .vendored/install https://git.example.com/team/repo-name.git  # any URL git can fetch
python3 .vendored/install owner/suite:tool                         # package `tool` of owner/suite
```

git-vendored itself is the vendor `mangimangi/git-cicd:git-vendored` (see [Quick Start](#quick-start)); an install of it from `mangimangi/git-vendored` keeps that address until the bootstrap moves it (see [Moving an install to the packages](#moving-an-install-to-the-packages)).

A vendor is named by a URL git can fetch (`https://`, `ssh://`, `git@host:path`, `file://`) or by the `owner/repo` shorthand, which means that repository on github.com. Its default vendor name is the URL's last path component without `.git`.

**A package of a repository** is named by its address with `:<package>` after it: `owner/repo:package`, or `<url>:package`. The package is what follows a colon that comes after the last `/`, so `git@github.com:owner/repo:tool` and `https://host/owner/repo.git:tool` name package `tool`, while `git@github.com:owner/repo` names the repository's root vendor. A package name is letters, digits, `.`, `_` and `-`, starting with a letter or digit. Package `<name>` is installed by `<name>/install.sh` at a tag of its own series `<name>/vX.Y.Z` (see [Vendor Contract](#vendor-contract)), and its default vendor name is `<name>`. Its registry records `repo` and `package` separately; the combined form is only how it is typed (on the command line, as the `vendor` input of `update-vendored`, in a `deps.json` entry, as an override key). Two packages of one repository, or a package and the repository's root vendor, are separate vendors; the same package added again under another `--name` is refused, naming both. Naming a repository that has no `install.sh` at its root but releases packages (tags `<name>/vX.Y.Z`) installs nothing: the error lists the packages and the `owner/repo:<package>` form to use.

This will:
1. Resolve the version from the repo's version tags (`git ls-remote --tags`; a package's own series `<name>/vX.Y.Z`), then fetch the vendor once with git at that tag (a shallow clone into a temporary directory outside the repository, removed afterwards) and verify it has `install.sh` at its root (`<name>/install.sh` for a package)
2. Run the vendor's installer from that checkout with `VENDOR_REPO`, `VENDOR_REF`, `VENDOR_MANIFEST`, `VENDOR_INSTALL_DIR` and `VENDOR_CHECKOUT` set (and `VENDOR_PACKAGE` for a package); `deps.json` and `templates/config.schema` are read from the same checkout (under `<name>/` first for a package)
3. Read the manifest output and store it at `.vendored/manifests/<vendor>.files`
4. Store the version at `.vendored/manifests/<vendor>.version` and the commit its tag points at at `.vendored/manifests/<vendor>.commit`

A later install of the same version checks the tag: when it now points at another commit than the recorded one, the install prints `::warning::<vendor>: tag <tag> now points at <new sha>, recorded <old sha>` and still skips, unless `--force` is given, which reinstalls and records the new commit. An install made before commits were recorded has no `.commit` file; it gets one on its next install.

Use `--name` to override the vendor key:

```bash
python3 .vendored/install owner/repo-name --name my-custom-name
```

If `owner/repo-name` is already registered (a vendor's registry `repo` is that repository), the same command updates it instead of failing, and says which vendor it updates. If the name it would use is registered for a different repository, it fails naming both, unless it is a package's address and that vendor is the root vendor of a repository named after the package: then the vendor is moved to the package (see [Moving an install to the packages](#moving-an-install-to-the-packages)). Surrounding whitespace is trimmed from the arguments; an empty target, one with whitespace inside, or a malformed `owner/repo` is rejected with a message naming what is wrong, before any network call.

## How Updates Work

The `install-vendored.yml` workflow runs weekly (Mondays 9am UTC) or on manual dispatch:

```
schedule/manual trigger → .vendored/install all --pr → detect changes → create PR
```

Update a specific vendor manually:

```bash
# From GitHub Actions (workflow_dispatch)
# Or locally:
python3 .vendored/install my-vendor --version 2.0.0
python3 .vendored/install all  # update all vendors

# With automatic PR creation (used by CI):
python3 .vendored/install all --pr
```

**An update to `latest` never installs a lower version than the one installed** (from 0.7.1 on): when a vendor's `latest` resolves lower (a registry still naming a source whose newest release is older than the install), nothing is installed for it, one `::warning::` line names the installed version, the resolved one and the source it resolved from (`<vendor>: installed 0.7.0, latest of <url> is <tag> (0.4.1); not installed: ...`), and `all` goes on with the other vendors, its exit code unchanged; the handover does not hand over to such a release either, and `--force` does not lift the rule. A version named with `--version` is installed as asked, lower or not; an override is not compared.

In a repository that uses git-cicd, the update runs as the `update-vendored` job git-vendored ships (see [The jobs git-vendored ships](#the-jobs-git-vendored-ships)): take it with an include line rather than writing an update step of your own.

The update first brings git-vendored itself to the target version and installs the rest with that version's code. Run for `all`, `git-vendored` or git-vendored's repo, the installed `.vendored/install` resolves the target git-vendored (`--version`, default `latest`) from its tags (`git ls-remote --tags`) and its labels (see [Labels](#labels-versions-a-publisher-ruled-out)), or at an override (see [Installing at an override](#installing-at-an-override-for-a-test)), and when that is not the installed version it clones it at `v<X.Y.Z>` into a temporary directory outside the repository and runs that version's installer with the same arguments (`GIT_VENDORED_HANDOVER` is set for that run, so it does not hand over again). So a defect in the installed installer (version resolution, fetching vendors, manifests, pull requests) does not stop the update: a repository whose installed version is defective runs the same job, `.vendored/install all --pr` (the `update-vendored` job, or `install-vendored.yml`). This holds for every installed version from 0.1.0 on. When git-vendored's registry names a `package` (as a bootstrap from `mangimangi/git-cicd` writes it: `"repo": "mangimangi/git-cicd", "package": "git-vendored"`), the target is resolved in that package's tag series (`git-vendored/vX.Y.Z`; a version may be named `X.Y.Z`, `vX.Y.Z` or `git-vendored/vX.Y.Z`, and labels are those keyed by the full tag), the repository is cloned at that tag and its `git-vendored/templates/install` runs; `mangimangi/git-cicd:git-vendored` names it as a target too, while `mangimangi/git-cicd` alone is that repository's root vendor. A registry that names no package (an install from `mangimangi/git-vendored`) resolves `vX.Y.Z` there, as before. If the handover cannot list or fetch git-vendored, it fails with `::error::` and does not fall back to the installed code.

**git-cicd's workflows are regenerated.** When git-cicd is installed in the repository (`.vendored/pkg/git-cicd/git-cicd` and `.vendored/configs/git-cicd.json` exist), an install or update that changed a vendor ends by running `.vendored/pkg/git-cicd/git-cicd generate` from the repository's root, with the git-cicd installed now, so a vendor's new jobs file (such as git-vendored's `jobs.json`) reaches the generated `.github/workflows/git-cicd-*.yml` in the same commit and pull request; it says in one line which workflows changed, or that none did. When git-cicd itself is the last vendor the run changed, its own installer has just generated them and nothing is run again, unless git-cicd was moved to its package (its installer ran with the config set aside; see [Moving an install to the packages](#moving-an-install-to-the-packages)). Without git-cicd nothing is run. If `generate` fails, its message and the reason are printed on stderr, the pull request (`--pr`) is still opened with the vendor changes and a section saying why the workflows were not regenerated, and the run exits non-zero. A job that now asks for a secret its include line's limit leaves out is such a failure: git-cicd's refusal, quoted in that section, names the secret and the limit, and the owner widens the line on the pull request's branch and runs `generate` there (git-vendored neither reads the jobs files it ships nor edits git-cicd's config; see [Upgrading to 0.6.0](#upgrading-to-060)).

`all` includes git-vendored even when it was bootstrapped with an `install.sh` that wrote no registry (`mangimangi/git-vendored`'s, before the package) and has no registry or config: it is updated first and registered (`.vendored/manifests/git-vendored.registry`, plus `.vendored/configs/git-vendored.json` as `{}` when missing); `.vendored/install git-vendored` does the same. No workflow is added on such an update.

A repository on a version before 0.1.0 has no handover. Its one repair is the bootstrap installer, run from the repository's root:

```bash
git clone --depth 1 --branch v<X.Y.Z> https://github.com/mangimangi/git-vendored.git <tmpdir>
VENDOR_CHECKOUT=<tmpdir> bash <tmpdir>/install.sh <X.Y.Z>
```

The vendor, the version and the private flag can also be given through the environment, so a job can pass its declared inputs without building a command line. Command-line arguments win over the environment:

| Env var | Stands for | Used when |
|---------|------------|-----------|
| `VENDORED_VENDOR` | the target (`<vendor>`, a git URL, `owner/repo` or `all`) | no positional target is given |
| `VENDORED_VERSION` | `--version` (empty means `latest`) | `--version` is not given |
| `VENDORED_PRIVATE` | `--private` for `true`/`1`/`yes`; nothing for `false`/`0`/`no`/empty | `--private` is not given |

```bash
VENDORED_VENDOR=git-cicd VENDORED_VERSION=latest python3 .vendored/install --pr
```

### Labels: versions a publisher ruled out

A publisher can label a version it released `defect` (it should not be used) or `eol` (past end of life). The labels live in `release-labels.json` at the root of the publisher's default branch, format 1 (git-semver writes it with `git-semver label <version> defect --reason "..." --fixed-in <version>`). Only `release-labels.json` is read (from 0.7.2 on its old name is not). Publish labels as `release-labels.json`:

```json
{"format": 1, "versions": {"v1.2.0": [{"name": "defect", "reason": "crashes on start", "date": "2026-11-28", "commit": "<sha>", "fixed_in": "1.3.0"}]}}
```

git-vendored reads that file itself, for every vendor and on every install, through git: one shallow fetch of the vendor's default branch (`git fetch --depth 1 <url> HEAD` into a temporary repository), with the same token as the tag listing. Nothing else needs to be installed. Keys are full tag names (`vX.Y.Z`, or `<prefix>vX.Y.Z` for a component's tags). `defect` and `eol` rule a version out; a label name git-vendored does not know rules nothing out. Unknown fields and top-level keys are ignored.

- **`latest`** is the newest version no label rules out. Each newer version it passed over is named with its label, for example `tool: passed over 1.2.0 (newer than 1.1.0): defect: crashes on start (fixed in 1.3.0)`. When every version is ruled out, the install fails and installs nothing.
- **A version named with `--version X.Y.Z`** (or `VENDORED_VERSION`) that a label rules out is refused before anything is fetched or written. The install prints `::error::<vendor> X.Y.Z is ruled out by a label (release-labels.json of <repo>):` (naming the file it read), then each label (`defect: <reason> (fixed in <version>)`), then the flag that would install it anyway, and exits 1 with the working tree unchanged.
- **`--allow-labelled`** installs a version named with `--version` even though a label rules it out, and prints the same label lines as `::warning::`. It never applies to `latest`: with the flag, `latest` still installs no labelled version.
- **`all`** goes on past a refused vendor: the other vendors are updated (and with `--pr` their pull request is opened), then one `::error::` line names each refused vendor and version, and the run exits non-zero.
- **The handover** resolves git-vendored's own target with the same functions, so `latest` git-vendored is never a labelled version. A labelled version named with `--version` is refused unless `--allow-labelled` is given (the flag is passed on to the handed-over run).
- **A labels file that cannot be read** (the vendor's default branch cannot be fetched, the file is not valid JSON, or its `format` is not 1) means the vendor is not installed, and the error says why. It never falls back to resolving from tags alone, since that could pick a ruled-out version. A vendor with neither file (or no default branch) has no labels.
- **The `update-vendored` job** never passes `--allow-labelled` and has no input for it: a run naming a labelled version is refused.

#### Installing at an override, for a test

To test a change across two tools before either is released, install one at an unreleased ref (a branch, a tag or a full 40-hex sha) with **`VENDORED_OVERRIDES`**, which git-vendored reads itself. Only this name is read (from 0.7.2 on its old name is not). Its value is either:

- a comma-separated list of `<name-or-source>=<ref>` pairs (when the value contains `=`; each pair is split on its last `=`), or
- the path of a JSON file holding an object of strings, `{"<name-or-source>": "<ref>"}`.

A key names a vendor by its name (`git-vendored`) or by its source URL (the git URL of its `repo`: `owner/repo` means `https://github.com/owner/repo.git`), with or without a `git:` prefix. A key naming a source covers every vendor installed from it, its root vendor and each of its packages, at that one ref; a key naming a vendor, or a package of a source (`<source>:<package>`), covers only that vendor. A package's own tag as the ref (`<name>/vX.Y.Z`) records the bare `X.Y.Z`. A ref of 40 lowercase hex characters is a commit, confirmed by fetching it; any other ref is looked up with `git ls-remote` as a tag (an annotated tag gives its commit), then as a branch, so a short sha is not found. An empty value is no value.

```bash
VENDORED_OVERRIDES='git-vendored=<sha>' python3 .vendored/install git-vendored
```

- Before anything changes, the value is checked and the ref of every vendor it names in the run is looked up: a malformed value (a pair without a key or a ref, a file that cannot be read, is not valid JSON or is not an object of non-empty strings) or a ref the vendor does not have stops the run with an error naming it, and nothing is changed. A key that names no vendor of the run is said once and is not an error.
- The vendor is fetched at the override's commit (`git init` and `git fetch --depth 1 <url> <sha>`), whatever kind of ref it is, and its `install.sh` runs from that checkout as for a release, with `VENDOR_REF` set to the ref (the positional version argument is the bare version when the ref is a `vX.Y.Z` tag, else the ref). A package vendor's installer (`<package>/install.sh`) at a ref that is no version (a branch, a tag other than `vX.Y.Z` or `<package>/vX.Y.Z`) is given the ref's commit instead, as both `VENDOR_REF` and the argument: the 40-hex id every package installer accepts beside its versions (git-cicd's, git-semver's and git-vendored's refuse a branch name). An installer that fails at an override fails the run (exit 1), its error shown, for `all`, one vendor and through the handover alike. This installs the ref's files only for a vendor whose `install.sh` installs from `VENDOR_CHECKOUT` (git-vendored's own does).
- `.vendored/manifests/<vendor>.version` records the ref (the bare `X.Y.Z` when the ref is a `vX.Y.Z` tag) and `.commit` the sha. The vendor counts as up to date only when both are the recorded ones, so a branch that moved is installed again.
- One line per overridden vendor says so: `::warning::<vendor>: installing override <ref> (<sha>), not a release; labels not consulted`. Labels are not consulted for it, and `--allow-labelled` does not matter. Any other vendor in the same run resolves as usual, labels included.
- **`--pr` is refused while `VENDORED_OVERRIDES` is set** (to a non-empty value), before anything is changed or pushed: an install at an unreleased ref is for a test workspace and is never proposed to a repository. This refusal comes before the missing-token one, so it is the reason given in CI or not and with a write token or without. A pull request is also never opened for a result installed at an override.
- The handover hands over to an overridden git-vendored commit the same way, which is how an unreleased git-vendored is tested.

The token reaches git only through its environment (the vendor URL's HTTP header), never on a command line, and is removed from anything printed.


### Which token does what

The install uses two secrets, split by what a token may do. A git-cicd job is given a secret only when it declares it, so the job that runs `.vendored/install --pr` must declare `CICD_WRITE_TOKEN` (and `CICD_READ_TOKEN` when it installs a private vendor). The shipped `update-vendored` job declares both, so `CICD_READ_TOKEN`, when the repository sets it, reads private vendors and their dependencies.

| Token | What the install does with it | Read in this order | Fine-grained token permissions (on the repositories named) | Classic token scopes |
|-------|-------------------------------|--------------------|-------------------------------------------------------------|----------------------|
| `CICD_WRITE_TOKEN` | proposes changes: pushes the install branch (with its workflow files) and opens the PR (requesting auto-merge when every vendor it updates has `automerge` `true`), so the PR's checks run | `CICD_WRITE_TOKEN` | consuming repository: **Contents** read/write, **Pull requests** read/write, **Workflows** read/write | `repo`, `workflow` |
| `CICD_READ_TOKEN` | reads a private vendor repository (`private: true`, `--private`); cannot write | `CICD_READ_TOKEN`, then `CICD_WRITE_TOKEN` | each private vendor repository: **Contents** read-only (and **Metadata** read-only, which GitHub adds) | `repo` |
| `GITHUB_TOKEN` (the workflow's own) | reads public vendors; pushes the branch without workflow files; opens the PR only with `--allow-workflow-token` or outside CI | `GITHUB_TOKEN`, then `GH_TOKEN` | | |

This is the one order a vendor is read in: a private one with `CICD_READ_TOKEN`, then `CICD_WRITE_TOKEN`; a public one with `GITHUB_TOKEN`, then `GH_TOKEN`. Every reader follows it: the installer (which hands the vendor's `install.sh` the token it chose as `GH_TOKEN`), the handover, `check-vendor-contract` and `vendor-helpers.sh` (both of which do not know whether a repository is private, so try the private order, then the public one), and the bootstrap `git-vendored/install.sh` (`GITHUB_TOKEN`, then `GH_TOKEN`). Where `gh` reads, it is handed the chosen token as `GH_TOKEN`, since `gh` alone would prefer `GH_TOKEN`. `install-vendored.yml` sets `GITHUB_TOKEN` to the workflow's token, so the installer reads a public vendor with it. No token value is printed. A vendor is read with git (`git ls-remote`, `git clone`): the read token is handed to that one git command as an HTTP header scoped to the vendor's URL, through `GIT_CONFIG_*` environment variables, never in a URL or on the command line and never written to a git config file. With no token, git reads the vendor anonymously. When a read with the token's header fails, the same read is tried once without it (git's own credentials: a credential helper or proxy), and when that works the repository is read that way for the rest of the run, said in one line (`::notice::<url>: the token's Authorization header was refused ...`); when both fail the error is that of the read with the header.

### `--pr` in CI needs `CICD_WRITE_TOKEN`

GitHub starts no workflows for a pull request opened with a workflow's own `GITHUB_TOKEN`, so such an install PR gets no checks (and cannot merge where a status such as `Verdict / git-cicd:verdict` is required); where GitHub Actions may not create pull requests, the run fails after pushing its branch. So in `--pr` mode under CI (`GITHUB_ACTIONS` set) with no write token (`CICD_WRITE_TOKEN`), the install fails before changing any file or pushing any branch. Its message names `CICD_WRITE_TOKEN`, says the git-cicd job must declare it, and names `--allow-workflow-token`.

- **`--allow-workflow-token`** opens the PR with the workflow's own token on purpose, as before: its description then says in one line that no checks will run.
- **Outside CI** (`GITHUB_ACTIONS` unset) nothing is checked, and the PR is opened with whatever token `gh` has.

If the PR cannot be opened after the branch was pushed, the install names the branch, says how to open the PR by hand and exits non-zero; a PR that already exists for the branch is reused, its title and description updated to what the branch now installs (`gh pr edit`; if they cannot be updated, the install names the branch and exits non-zero).

**Auto-merge.** One rule decides for a PR that updates one vendor and for one that updates several (`all` with more than one new release, on `chore/install-vendors`): auto-merge (squash, when checks pass) is requested when **every vendor the PR changes** has `"automerge": true`, and not when any one of them has it `false` or unset. Only the changed vendors decide: one an `all` run skipped (unreadable, refused for a label) or found current does not count. The PR description says which in one line: `**Auto-merge:** requested: every updated vendor (a, b) allows it`, or `**Auto-merge:** not requested: c does not allow it`. Where the host does not allow auto-merge the request is refused, the PR stays open and the run still succeeds, printing `Auto-merge could not be requested for <url> ...; the pull request stays open for a person to merge`. A removal (`.vendored/remove --pr`) never requests it.

### Workflow files and `CICD_WRITE_TOKEN`

An install can change files under `.github/workflows/` (a vendor's workflows). The workflow's own `GITHUB_TOKEN` may not push those, so in `--pr` mode:

- **With `CICD_WRITE_TOKEN` set**, the workflow files the install wrote or removed stay in the commit, and the branch is pushed with it (sent as an HTTP header on the `git push` command line, never printed or written to `.git/config`). If the push is refused because the token may not write workflows, the install leaves the workflow files out, pushes the rest and still opens the PR.
- **Without a write token** (only with `--allow-workflow-token`, or outside CI), workflow files are left out.

Whenever workflow files are left out, the PR description lists them and says what to run and commit on the branch: for git-cicd, `.vendored/pkg/git-cicd/git-cicd generate`; for other vendors, `python3 .vendored/install <vendor> --force` with a token that may write workflows.

### What the host must provide

What git-vendored needs of the place a repository using it is hosted is also stated as a file, [`git-host.requires.json`](git-host.requires.json) (format 1 of the requirement files `git-cicd workspace check` reads; see "A workspace" in [git-cicd's README](../git-cicd/README.md#a-workspace)), which `install.sh` installs at `.vendored/pkg/git-vendored/git-host.requires.json` and lists in git-vendored's manifest; `git-cicd workspace check`, run from an owner's private workspace (git-cicd's shipped job `check-host`), reads it from each repository and compares the host with it. It states two things, for the setup documented here (the update job running `.vendored/install --pr` on `main`): the `CICD_WRITE_TOKEN` secret is present (see above), and scheduled CI runs are enabled (the weekly update run). Merge methods, required reviews and who may bypass a branch's rules are the owner's policy, not git-vendored's needs, and are not in it. git-vendored does not run the check or read the file itself.

## Removing a Vendor

```bash
python3 .vendored/remove my-vendor
```

This uses the manifest to cleanly remove all vendor files (except a file another vendor's manifest also lists, which it keeps), delete the manifest, and remove the config entry. A manifest is required — the command will error if none exists (re-install the vendor first to generate one).

Remove a vendor through a pull request from a branch named `chore/remove-<vendor>`. `--pr` does all of it:

```bash
CICD_WRITE_TOKEN=<token> python3 .vendored/remove my-vendor --pr
```

From the current commit it creates `chore/remove-my-vendor`, makes one commit holding exactly the removal, pushes the branch to `origin` and opens a pull request into the branch it started from, prints the pull request's URL, and checks the starting branch out again. It implies `--force` (no prompt). The token rules, the push and the pull request call are those of `.vendored/install --pr`: the write token (`CICD_WRITE_TOKEN`) pushes the branch (sent as an HTTP header for `origin`, never printed or written to `.git/config`) and opens the pull request, so its checks run; workflow files the vendor's manifest lists are removed in the same commit, and if the token may not write workflows the push is retried without them and the pull request lists them, as install does. The pull request says what was removed (the vendor, its version and commit as recorded, the number of files) and that the vendor check accepts it on this branch. **Auto-merge is never requested**, whatever the vendor's `automerge` says: the repository's owner merges a removal.

When git-cicd is installed, the removal regenerates its workflows as an install does (see [How Updates Work](#how-updates-work)): `.vendored/pkg/git-cicd/git-cicd generate` runs after the files are removed and before the `--pr` commit, which carries what it changed; if it fails (a config that still includes the removed vendor's jobs file), the pull request is still opened, says why, and the command exits non-zero.

A package vendor is removed the same way, by its vendor name (`.vendored/remove <name>`, `--pr` on `chore/remove-<name>`); the other packages of its repository are other vendors and stay.

`--pr` refuses, with nothing changed, when the vendor is not installed or has no manifest, the working tree is not clean, `HEAD` is not on a branch, `chore/remove-<vendor>` exists already (here or on `origin`), there is no write token, or `VENDORED_OVERRIDES` is set. If the push or the pull request call fails, the starting branch is checked out again with the working tree as it was, and the failure is printed. Without `--pr` the command only changes the working tree; commit that on `chore/remove-<vendor>` by hand:

```bash
git checkout -b chore/remove-my-vendor
python3 .vendored/remove my-vendor
git add -A
git commit -m "chore: remove my-vendor"
git push -u origin chore/remove-my-vendor   # then open the pull request
```

So that nobody pushes a removal branch by hand, take the `remove-vendored` job git-vendored ships (see [The jobs git-vendored ships](#the-jobs-git-vendored-ships)): Actions tab -> **Manual** workflow -> Run workflow, job `remove-vendored`, `vendor=my-vendor`, on the branch the removal goes into. The job opens the pull request; the repository's owner reviews and merges it.

The vendor check (`.vendored/check`) reads the vendors registered at the pull request's base. A vendor registered there and not on the branch is a removal, and it passes only on `chore/remove-<vendor>` (or `chore/remove-<vendor>/...`; `chore/remove-git` does not excuse `git-vendored`) and only when complete, as `.vendored/remove` leaves it: every file the vendor's manifest listed at the base is deleted (a file another vendor's manifest also lists stays, unchanged: `.vendored/remove` keeps it), its `.vendored/manifests/<vendor>.*` files are deleted and its config entry is gone. A file of that vendor modified instead of removed, anything the removal left, and a protected change to another vendor are violations on that branch; on any other branch the removal itself is. The repository's owner merges the pull request; nothing merges a removal by itself.

## The jobs git-vendored ships

`install.sh` installs three [git-cicd](https://github.com/mangimangi/git-cicd) jobs with their step scripts, so a repository that runs its CI through git-cicd takes them instead of writing its own: `update-vendored` and `remove-vendored` for any repository, and [`update-vendored-workspace`](#update-vendored-workspace) for a workspace. They are installed, listed in git-vendored's manifest and protected like every installed file:

| File | What it is |
|------|------------|
| `.vendored/pkg/git-vendored/jobs.json` | the three jobs, written exactly as jobs in a git-cicd config |
| `.vendored/pkg/git-vendored/update-vendored.sh` | the step of `update-vendored` |
| `.vendored/pkg/git-vendored/remove-vendored.sh` | the step of `remove-vendored` |
| `.vendored/pkg/git-vendored/update-vendored-workspace` | the step of `update-vendored-workspace` (Python) |

Take them with an include line in `.vendored/configs/git-cicd.json` (git-cicd's README, "Inheriting a job from a file (include)"):

```json
"include": [{"path": ".vendored/pkg/git-vendored/jobs.json", "jobs": {"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]}, "remove-vendored": {"secrets": ["CICD_WRITE_TOKEN"]}}}]
```

then run `.vendored/pkg/git-cicd/git-cicd generate` and commit the workflows it writes. The file names its source, `"source": "git-vendored"`, so the rows of its jobs show as `<name> / git-vendored:<job>` in every repository that takes them (git-cicd 0.9.0 and later): `Update Vendored / git-vendored:update-vendored`, `Remove Vendored / git-vendored:remove-vendored` and `Update Vendored Workspace / git-vendored:update-vendored-workspace`, in the check runs, the manual workflows' names, the report and the job summary. The limit on each job is the most it may ask for: `update-vendored` asks for `CICD_WRITE_TOKEN` (the pull request) and `CICD_READ_TOKEN` (private vendors and their dependencies), `remove-vendored` for `CICD_WRITE_TOKEN` alone, and neither for a permission, and a later `jobs.json` that asks for more makes the config invalid until the line is widened. A config that has its own job named `update-vendored` or `remove-vendored` renames or removes it first: a job name is taken once.

- **`update-vendored`** (Update Vendored): started, never scheduled in the shipped file (`"on": []`; an include line may schedule it, see "Your own schedule or settings" below), on `main`, by hand (Actions tab -> **Manual** workflow) or from another repository (`git-cicd start update-vendored`). Its step runs `.vendored/install <vendor> --version <version> --pr --deps=install` from the repository's root, plus `--private` when `private` is `true`. Inputs: `vendor` (default `all`), `version` (default `latest`), `private` (`false` or `true`, default `false`; needed once, when adding a private vendor). It declares `CICD_WRITE_TOKEN` and `CICD_READ_TOKEN`: `CICD_READ_TOKEN` reaches `.vendored/install` unchanged and reads private vendors and their dependencies (else `CICD_WRITE_TOKEN` does); `GH_TOKEN` is set from `CICD_WRITE_TOKEN` when it is set, so the pull request's checks run (see [`--pr` in CI needs `CICD_WRITE_TOKEN`](#--pr-in-ci-needs-cicd_write_token)). `--allow-labelled` is never passed.
- **`remove-vendored`** (Remove Vendored): started by hand only (`"on": []`), on `main`. Its step runs `.vendored/remove <vendor> --pr` from the repository's root, which commits the removal on `chore/remove-<vendor>`, pushes it and opens the pull request (never auto-merged; see [Removing a Vendor](#removing-a-vendor)). Input: `vendor` (required; an empty value is refused before anything runs). It hands `CICD_WRITE_TOKEN` to `.vendored/remove`, which also becomes `GH_TOKEN`.

Each input reaches the command as one argument, never through a shell, so a value is passed verbatim and never executed; no token is printed.

**Your own schedule or settings.** `update-vendored` and `remove-vendored` are shipped started, not scheduled. A repository that wants another trigger, a schedule or other branches states them in the include line's limit (`on`, `cron` and `branches`, which replace the shipped job's; git-cicd 0.10.0 and later; see git-cicd's README, "Inheriting a job from a file"). Weekly, Mondays 06:17 UTC on `main`, and still by hand:

```json
"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"], "on": ["cron"], "cron": "17 6 * * 1"}
```

then run `generate` and commit the cron workflow it writes. Only for what a limit cannot state (other steps or inputs, another secret) does a repository not include the job: it declares its own job in its config, with the shipped script as its step, for example

```json
"update-vendored": {
  "name": "Update Vendored",
  "on": ["cron"],
  "cron": "0 9 * * 1",
  "branches": ["main"],
  "inputs": {"vendor": {"default": "all"}, "version": {"default": "latest"},
             "private": {"choices": ["false", "true"], "default": "false"}},
  "secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"],
  "steps": [".vendored/pkg/git-vendored/update-vendored.sh"]
}
```

and keeps the include line for the other job only, or drops it.

### `update-vendored-workspace`

**Update Vendored Workspace** starts `update-vendored` in every repository of a workspace that has a vendor behind. It runs from the workspace's root, on a schedule (`"on": ["cron"]`, `23 7 * * *`) on `main`, and by hand. For each repository, and the workspace itself (its `origin`, started without `--repo`), it fetches the default branch with git and compares each installed vendor's `.vendored/manifests/<vendor>.version` with the newest release of the source its `.vendored/manifests/<vendor>.registry` names that no `defect` or `eol` label in the source's `release-labels.json` rules out (see [Labels](#labels-versions-a-publisher-ruled-out)); a package vendor (`repo` and `package`) is compared within its own `<package>/vX.Y.Z` series. That release is the one `.vendored/install` would install for `latest`: the step loads the installed `.vendored/install` and asks it, so there is one rule. Where a vendor is behind it runs `git-cicd start update-vendored [--repo <url>] --input vendor=<vendor>`. A repository that cannot be read, or whose vendor's source or labels cannot be read, is named with git's reason and started.

A workspace must have git-cicd and git-vendored installed and a `git-cicd.workspace.json` at its root: the step reads the repositories (names and URLs) through `git-cicd workspace list --json` (git-cicd's README, "A workspace"), never the file itself.

Inputs:
- `vendor`: the vendor to look at and update in each repository, or `all` (default). A repository that does not vendor it is not started.
- `mode`: `outdated` (default, and what the schedule runs) starts only the repositories with a vendor behind; `everywhere` starts every repository without looking.

Secrets, declared by purpose even where one token can do both: `CICD_READ_TOKEN` reads the repositories and the vendors' sources (handed to git as a header in the environment, scoped to the URL read), and `CICD_WRITE_TOKEN` starts the workflows (`git-cicd start` reads it). No token is printed. A workspace takes the job with the other two, limited to exactly those two secrets:

```json
"include": [{"path": ".vendored/pkg/git-vendored/jobs.json", "jobs": {"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]}, "remove-vendored": {"secrets": ["CICD_WRITE_TOKEN"]}, "update-vendored-workspace": {"secrets": ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"]}}}]
```

An include line's limit may change the job's schedule (`cron` in its limit, git-cicd 0.10.0 and later) or drop it: a workspace that pays for runner minutes can start the job by hand only, as git-cicd's include line states a taken job's triggers (`on` in its limit, git-cicd 0.9.0 and later; see git-cicd's README, "Inheriting a job from a file"), and `"on": []` keeps it as a manual job. medici-dev takes it so:

```json
"update-vendored-workspace": {"secrets": ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"], "on": []}
```

It exits 0 when every start it made succeeded (saying so when nothing needed starting), 1 when any start failed (each named), and 2 for a usage error: a `mode` other than `outdated` or `everywhere`, a `git-cicd workspace list` that fails, or no `.vendored/install` to compare with.

**The tools are not married.** git-vendored only ships a file in git-cicd's documented format and its step scripts; nothing in `.vendored/install`, `.vendored/remove` or any other git-vendored command reads them, and a repository that does not use git-cicd ignores them.

## Configuration

Each vendor has its own config file at `.vendored/configs/<vendor>.json`:

```json
{
  "repo": "owner/my-tool",
  "install_branch": "chore/install-my-tool",
  "allowed": [".vendored/pkg/my-tool/config.json"],
  "private": false,
  "automerge": false,
  "dogfood": false
}
```

| Field | Required | Description |
|-------|----------|-------------|
| `repo` | yes | A git URL of the vendor, or the `owner/name` shorthand for github.com; stored as given |
| `install_branch` | yes | Branch prefix for vendor update PRs |
| `allowed` | no | Patterns ([path patterns](#path-patterns)) of vendor-managed files that users *can* edit |
| `private` | no | If `true`, the vendor is read with `CICD_READ_TOKEN` (else `CICD_WRITE_TOKEN`) |
| `automerge` | no | If `true`, request auto-merge on vendor update PRs (default: `false`). A PR that updates several vendors (`chore/install-vendors`) requests it only when every vendor it changes has `true`; one with `false` or unset is enough to not request it, and a vendor the run skipped does not count. Where the host does not allow auto-merge, the request is ignored and the PR stays open |
| `dogfood` | no | If `true`, skips `VENDOR_INSTALL_DIR` (installs into framework paths) |

**Backwards compatibility:** If `.vendored/configs/` has no `.json` files, the framework falls back to reading from a monolithic `.vendored/config.json` with a `vendors` key. The first time `install` runs after upgrading, it automatically migrates the monolithic config into per-vendor files.

**Note:** The `protected` field is preserved in per-vendor config for v1 fallback compatibility. Protection rules are derived automatically from manifests at `.vendored/manifests/<vendor>.files`. For v1 vendors without manifests, `check` falls back to config `protected` patterns ([path patterns](#path-patterns)).

## Vendor Contract

A vendor is a git repository, on any host git can fetch from, that has:

1. **`install.sh` at repo root** — receives context via environment variables, copies its files from the checkout (`VENDOR_CHECKOUT`, e.g. with the `$VENDOR_LIB` helpers) or downloads them, and writes a manifest
2. **Version tags** — the vendor's versions are its version tags (`vX.Y.Z` or `X.Y.Z`, numeric parts), as `git ls-remote --tags` lists them; `latest` is the highest of them by version order (so `0.0.10` is above `0.0.9`). Tags that are not versions (such as `latest`) and tags that contain `/` (a package's series, below) are not the root vendor's versions. An explicit `--version X` (or `vX`) installs tag `vX`, else `X`; a version with no tag is an error

A repository can also release **packages**, each a vendor of its own, addressed as `owner/repo:<name>` (see [Adding a Vendor](#adding-a-vendor)). By convention, for package `<name>`:

1. **`<name>/install.sh`** is its installer, run with `VENDOR_CHECKOUT` the repository's root (not `<name>/`), `VENDOR_PACKAGE=<name>` and `VENDOR_REF` the full tag `<name>/vX.Y.Z`. The helpers `fetch_file` and `fetch_dir` resolve a relative path under `<name>/` when `VENDOR_PACKAGE` is set, so a package's installer is written as a root one is (`fetch_file tool.sh ...` copies `<name>/tool.sh`).
2. **Its versions are the tags `<name>/vX.Y.Z`** (or `<name>/X.Y.Z`), a series of its own: `latest` is the highest of that series, `--version X` (or `vX`) is the tag `<name>/vX`, and `.vendored/manifests/<vendor>.version` records the bare `X.Y.Z`. Labels for it are keyed by the full tag (`<name>/vX.Y.Z`); a root key never applies to a package, nor the reverse.
3. **`<name>/deps.json` and `<name>/templates/config.schema`** are read first; when a package has none, the repository's root ones are read.

A repository may have a root vendor and packages, or packages only. A root vendor's installer runs with `VENDOR_PACKAGE` removed from its environment.

### Environment Variables

`install.sh` receives these environment variables from the framework:

| Env var | Purpose |
|---------|---------|
| `VENDOR_REPO` | The vendor's repository as configured (a git URL or `owner/repo`) |
| `VENDOR_REF` | The version's tag, which `VENDOR_CHECKOUT` is checked out at (a package's full tag, `<name>/vX.Y.Z`) |
| `VENDOR_PACKAGE` | The package's name, for a package vendor; unset for a root vendor |
| `VENDOR_MANIFEST` | Path to write the file manifest to |
| `VENDOR_INSTALL_DIR` | Target directory for vendor files (e.g., `.vendored/pkg/<vendor>`) |
| `VENDOR_CHECKOUT` | Absolute path of the vendor fetched with git at `VENDOR_REF` (removed after the install); the repository's root, also for a package |
| `VENDOR_LIB` | Path of the helper library (`fetch_file`, `fetch_dir`), when installed |
| `GH_TOKEN` | Auth token (when available), for an installer that downloads by itself |

`VENDOR_INSTALL_DIR` is set for non-dogfood vendors. Vendors SHOULD install their primary files under this directory but MAY install to other paths (workflows) when the target system requires specific locations. If not set, the vendor falls back to its original file layout.

### Manifest

`install.sh` **must** write a manifest to `$VENDOR_MANIFEST` listing every file it created or modified, one path per line:

```
.my-tool/script.sh
.my-tool/config-template.json
.github/workflows/my-tool-check.yml
```

`install.sh` **must not**:
- Write version files (the framework handles this via `.vendored/manifests/<vendor>.version` and `.vendored/manifests/<vendor>.commit`)
- Modify `.vendored/config.json` (the framework handles vendor registration)

On every install, add or update, `.vendored/manifests/<vendor>.files` is replaced by the manifest that install wrote, so it always lists the files of the installed version. When an install leaves the manifest as it was (the vendor already at the version, `latest` not installed because it would go down a version, or an `install.sh` that wrote none), the files it lists that the repository no longer has (a workflow it deleted) are dropped from it, one line naming them (`<vendor>: dropped from .vendored/manifests/<vendor>.files (not there): ...`); nothing is installed again.

### Registry

A vendor's registry lives in `.vendored/manifests/<vendor>.registry`. `install.sh` ships it as a `_vendor` block in `.vendored/configs/<vendor>.json` (or as its entry under `vendors` in the legacy `.vendored/config.json`, or by writing the `.registry` file itself). The framework moves it into the `.registry` file and strips `_vendor` from the config. When `install.sh` fails (on an update or an add, from 0.7.1 on), `.vendored/configs/<vendor>.json`, `.vendored/manifests/<vendor>.registry` and `.vendored/config.json` are put back byte for byte as they were before it ran (one that did not exist is removed), so a `_vendor` block the installer wrote before failing is not left behind.

On every install, add or update, the registry is that of the installed version:

| Owned by | Fields | On an update |
|----------|--------|--------------|
| the vendor | `repo`, `package`, `install_branch`, `protected`, `allowed`, `dogfood`, `support` | replaced by what the installed version ships; a field it no longer ships is removed (`repo` and `package` keep their old values if `repo` is missing; `package` keeps its old value if the same `repo` is shipped without it) |
| the repository | `private`, `automerge`, `dependency_mode` | kept as they are |

A first install (`.vendored/install <repo>`) writes only the vendor-owned fields: a `private`, `automerge` or `dependency_mode` that `install.sh` writes is dropped, and one line names what was dropped (`<vendor>: not taken from the vendor's installer (repository-owned): automerge, dependency_mode, private`). `--private` sets `"private": true`; the repository sets the others itself, as below.

The repository's own `.vendored/configs/<vendor>.json` is never overwritten: its keys keep their values (a key `install.sh` adds is kept). If the installed version ships no registry at all, the existing one is kept unchanged. git-vendored itself ships its `protected` on every install and update (from 0.7.2 on; before, only on a first registration, so an old wider value such as medici's `[".github/**", ".vendored/**"]` stayed in force): its `install.sh` sets the registry file's `protected` to `.vendored/**` and those of its two workflows (`.github/workflows/install-vendored.yml`, `check-vendor.yml`) this install installed or kept, so a workflow the repository does not have, and a generated `.github/workflows/git-cicd-*.yml`, is never named. A different value is replaced, the other fields kept, in one line: `git-vendored's registry: protected was [...], is [...] (what git-vendored declares for this repository; .vendored/manifests/git-vendored.registry)`; an equal one is left as it is. `.vendored/check` reads `protected` only for a vendor with no manifest; with one, it protects the manifest's paths. So when a vendor changes which files it allows (git-cicd v0.0.4 allows `.github/workflows/git-cicd-*.yml` where v0.0.2 allowed `.github/workflows/git-cicd.yml`), `.vendored/check` uses the new rules as soon as the install is merged.

The repository changes its own fields by editing the `.registry` file in an ordinary pull request (for example to set `"automerge": true`): `.vendored/check` allows a change to `private`, `automerge` or `dependency_mode`, and rejects one to any vendor-owned field, naming the file and the fields (see [Protection Rules](#protection-rules)).

### Dependencies (`deps.json`)

A vendor repo may include a `deps.json` at its root to declare dependencies on other vendors. When a consumer installs the vendor with `--deps=install`, missing dependencies are automatically installed.

```json
{
  "pearls": {"repo": "mangimangi/pearls", "private": true},
  "some-tool": {"repo": "owner/some-tool"}
}
```

Each key is the dependency's vendor name, and the value is an object with:

| Field | Required | Description |
|-------|----------|-------------|
| `repo` | yes | A git URL of the dependency, or the `owner/name` shorthand for github.com; may be typed as an address with a package, `owner/name:package` |
| `package` | no | The package of `repo` the dependency is (installed by `<package>/install.sh`, under the vendor name the key gives); wins over a package typed in `repo` |
| `private` | no | If `true`, the dependency is read with `CICD_READ_TOKEN` (else `CICD_WRITE_TOKEN`). When omitted, inherits the parent vendor's `--private` flag |

Usage:

```bash
# Auto-install dependencies
python3 .vendored/install owner/my-tool --deps=install

# Private vendor with private dependencies
CICD_READ_TOKEN=<token> python3 .vendored/install owner/my-tool --private --deps=install
```

Dependency modes (`--deps`):
- `error` (default) — exit if any dependencies are missing
- `warn` — print a warning and continue
- `skip` — ignore dependencies entirely
- `install` — auto-install missing dependencies

## Protection Rules

`.vendored/check` runs on every PR via `check-vendor.yml`:

- Files listed in `.vendored/manifests/<vendor>.files` cannot be modified, nor the vendor's own `.files`, `.version`, `.commit`, `.deps`, `.post-installed` (and `.schema`) manifests
- The vendor's `.registry` may change only in its repository-owned fields (`private`, `automerge`, `dependency_mode`). A change to a vendor-owned field (`repo`, `package`, `install_branch`, `protected`, `allowed`, `dogfood`, `support`, the installer's one definition), to a field in neither set (unknown means protected), a registry that is not valid JSON, or one deleted while the vendor stays installed is a violation; the message names the file and the fields. A `.registry` new on the branch is a violation too
- Exception: files matching `allowed` patterns in config can be edited
- Exception: PRs from branches matching `install_branch` prefix bypass checks for that vendor
- `allowed` and `install_branch` are read from the vendor's registry at the base branch (the registry on the branch only for a vendor new on it), so a pull request cannot widen the exemptions it is checked against; `.vendored/install --pr` names an update's branch from the registry as it was before the update
- Fallback: for v1 vendors without manifests, config `protected` patterns are used
- <a id="path-patterns"></a>Path patterns (`protected`, `allowed`) match the whole path from the repository's root, with one matcher: `*` matches any characters within one path segment (never `/`), `?` one character other than `/`, `**` any number of segments: a trailing `dir/**` matches everything under `dir`, and a `**/` segment may also match no directory (`docs/**/*.md` matches `docs/a.md`); every other character is literal. There is no fallback to the file's name: `a/**/b/**/x.py` does not match `a/d/x.py` (from 0.7.5; before, `*` crossed `/` and a pattern with `**` could match by the file's name alone)

This prevents accidental edits to vendor-managed files while allowing the automated update workflow to function.

### Running the check as a git-cicd job

In a repository that uses [git-cicd](https://github.com/mangimangi/git-cicd), the check can run as a job instead of through `check-vendor.yml`. Declare it in `.vendored/configs/git-cicd.json` and run `.vendored/pkg/git-cicd/git-cicd generate`:

```json
"check-vendored": {"on": ["open"], "branches": ["**"], "paths": ["**"], "steps": [".vendored/check"]}
```

No wrapper script is needed. The source branch (which decides whether an `install_branch` is let through) is read in this order: `CICD_SOURCE_BRANCH` (git-cicd sets it for a step, in Actions and locally), then `GITHUB_HEAD_REF` (a GitHub pull request), then the current git branch; an empty variable counts as unset. Without `--base`, the base is `origin/$GITHUB_BASE_REF`, else `origin/main`.

`--base <ref>` reads only the commits in `<ref>..HEAD`. When the working tree or the index holds changes outside that range, the check prints one line saying so (`Note: N uncommitted or staged file(s) not checked ...; run with --staged to check staged files`); the note does not change the exit code. `--staged` checks the index instead (no note is printed in that mode).

## Directory Layout

```
.vendored/
  install                        # framework command: add/update vendors
  check                          # framework command: file protection checks
  remove                         # framework command: uninstall vendors
  audit                          # framework command: validate configs against schemas
  feedback                       # framework command: vendor support/bug-report info
  config.json                    # framework-level config (legacy)
  lib/                           # shared helper modules
    vendor-helpers.sh
  configs/
    my-tool.json                 # per-vendor config
    pearls.json
  pkg/
    git-vendored/
      git-host.requires.json     # what git-vendored requires of its host
      jobs.json                  # the git-cicd jobs git-vendored ships
      update-vendored.sh         # step of the update-vendored job
      remove-vendored.sh         # step of the remove-vendored job
    my-tool/                     # vendor-installed files
      script.sh
      lib.py
    pearls/
      prl.py
  manifests/
    my-tool.files                # one filepath per line
    my-tool.version              # single line: version string
    my-tool.commit               # single line: commit of the installed version's tag
    my-tool.schema               # config schema (if vendor provides one)
    my-tool.deps                 # dependency list (if vendor declares deps)
    pearls.files
    pearls.version
```

> **Note:** Session-hook orchestration (`.vendored/hooks/vendored-session.sh`,
> `--setup-hooks`, agent session hooks) was removed in phase 4.5. Target repos
> now use the image-baked model where health checks run via `session.sh` in the
> medici image. git-vendored's scope is now limited to host-side tool installs
> (git-semver, git-dogfood) and file-protection checks.

Vendor data files (e.g. `.pearls/issues.jsonl`, `.semver/.version`) remain in their original `.<vendor>/` directories — these are vendor-owned, not framework-managed. After migration, dot-directories become data-only zones. See `docs/vendor-install-dir-guide.md` for details.

Manifest `.files` are plain text, one-path-per-line. Easy to `cat`, `diff`, `grep`.

## Config Schemas

Vendor repos can ship a `templates/config.schema` file to declare the expected fields in their consumer config. During install, the framework copies it to `.vendored/manifests/<vendor>.schema`.

### Schema Format

```json
{
  "vendor": "<vendor-name>",
  "fields": {
    "field_name": {
      "required": true,
      "type": "string",
      "description": "Human-readable description"
    }
  }
}
```

Top-level fields only. Types: `string`, `number`, `boolean`, `array`, `object`.

### Audit Command

Run `.vendored/audit` to validate all consumer configs against installed schemas:

```bash
python3 .vendored/audit
```

Reports required-missing fields as errors (non-zero exit), unknown/misplaced fields as warnings (zero exit).

## Migration

### Upgrading to 0.6.0

0.6.0's `update-vendored` job declares `CICD_READ_TOKEN` beside `CICD_WRITE_TOKEN` (see [The jobs git-vendored ships](#the-jobs-git-vendored-ships)). A repository whose `.vendored/configs/git-cicd.json` includes `.vendored/pkg/git-vendored/jobs.json` with the limit `"update-vendored": {"secrets": ["CICD_WRITE_TOKEN"]}` widens it, before the update or on the update's pull request:

```json
"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]}
```

then runs `.vendored/pkg/git-cicd/git-cicd generate` and commits the workflows. A limit wider than a job asks for is allowed, so the line can be widened while 0.5.x is still installed. Without it, the update installs 0.6.0 but `git-cicd generate` refuses (`secret CICD_READ_TOKEN is not in the include line's limit`): the pull request is still opened, with the 0.6.0 files and a "Workflows not regenerated" section quoting that refusal, and the run exits non-zero until the line is widened and the workflows regenerated on that branch. Declaring the secret does not require setting it: with no `CICD_READ_TOKEN` secret, private vendors are read with `CICD_WRITE_TOKEN` as before.

### Moving an install to the packages

git-vendored, git-semver and git-cicd are the packages `git-vendored`, `git-semver` and `git-cicd` of `mangimangi/git-cicd`. A repository that installed them before the packages (git-vendored from `mangimangi/git-vendored`, git-semver from `mangimangi/git-semver`, git-cicd as the root vendor of `mangimangi/git-cicd`) is moved to the packages with these three commands, from its root, on a branch named `chore/install-vendors` (the vendor check accepts the change of several vendors' files there). `<X.Y.Z>` is a git-vendored release from 0.5.1 on:

```bash
git clone --depth 1 --branch git-vendored/v<X.Y.Z> https://github.com/mangimangi/git-cicd.git <tmpdir>
VENDOR_CHECKOUT=<tmpdir> bash <tmpdir>/git-vendored/install.sh <X.Y.Z>
python3 .vendored/install mangimangi/git-cicd:git-semver
python3 .vendored/install mangimangi/git-cicd:git-cicd
```

Then commit what they changed; `.vendored/check` passes on that branch, and a later `.vendored/install all` changes nothing. In a session whose token variables (`GH_TOKEN`, `GITHUB_TOKEN`) hold a placeholder and whose git proxy supplies the real credential, the installer's read with the placeholder's header is refused; from 0.7.2 on it reads the repository again without the header, with git's own credentials, says so in one line naming the repository, and goes on (before, it stopped with `Cannot access repo`, and only `env -u GITHUB_TOKEN -u GH_TOKEN` got past it). What each does:

1. **The bootstrap** installs git-vendored `<X.Y.Z>` from the package over the old install, and moves its registry: `.vendored/manifests/git-vendored.registry` named `mangimangi/git-vendored` and no package; it now names `mangimangi/git-cicd` and the package `git-vendored`, its other fields (`automerge`, `protected`, ...) kept. From 0.7.1 on every old form of registration is moved this way (see [Quick Start](#quick-start)): a registry file, a `_vendor` block or the top-level registry fields in `.vendored/configs/git-vendored.json`, and an entry in `.vendored/config.json`'s `vendors`. `.vendored/manifests/git-vendored.files` and `.version` are those of `<X.Y.Z>`, and `.commit` is the commit installed (from 0.7.1 on; before, an older install's `.commit` was left and the next install warned that the tag "now points at" another commit). Without the move, the next update would resolve git-vendored in `mangimangi/git-vendored`'s tags and hand over to its older release.
2. **`.vendored/install mangimangi/git-cicd:git-semver`** finds the vendor `git-semver` registered as the root vendor of `mangimangi/git-semver`, a repository named after the package, and moves it: the package's latest (or `--version`) is installed in its place (always, even at the same version number), with `.vendored/configs/git-semver.json` set aside while the package's installer runs, so the installer writes the config it ships and with it its registry; then the repository's file is put back as it was, byte for byte. It is the repository's: git-semver 0.6.0 refuses a config without `"bump_on": "pull_request"` (see [git-semver's README](../git-semver/README.md)), which the repository sets itself. The registry becomes the package's (`repo` `mangimangi/git-cicd`, `package` `git-semver`, its `protected` and `allowed`), the repository's own fields (`automerge`, `private`, `dependency_mode`) kept; `.files`, `.version` and `.commit` are the package's; each file the old manifest listed that the new one does not is removed and named (git-semver 0.5.1's `.github/workflows/version-bump.yml`).
3. **`.vendored/install mangimangi/git-cicd:git-cicd`** does the same for git-cicd. A git-cicd installed through the root `install.sh` of `mangimangi/git-cicd` at v0.6.1 already follows the package (that installer hands over to it), so the command finds it registered and changes nothing; an older root install (the vendor `git-cicd` of `mangimangi/git-cicd` with no package) is moved to the package as in 2, and the workflows are generated again from the repository's config afterwards.

The move is made only for a vendor registered under the package's name (or `--name`) as the root vendor of a repository whose name is the package's; any other vendor of that name is refused as before. `ci/check-install.sh`'s `move` case runs these commands on every pull request, from git-vendored 0.4.1, git-semver 0.5.1 and git-cicd 0.6.1 installed from the old repositories; its `move-config-registry` case runs them from madreperla's layout (git-vendored registered by a `_vendor` block in `.vendored/configs/git-vendored.json`, no registry file), then `.vendored/install all` against the real `mangimangi/git-cicd`, which changes nothing.

### From v1 to v2

If you're upgrading from a v1 git-vendored installation:

1. **Re-bootstrap**: Run the latest `install.sh` — it will clean up deprecated files (`.vendored/add`, `.vendored/update`, `.vendored/.version`) and create `configs/` and `pkg/` directories
2. **Config migration**: The first time `.vendored/install` runs, it automatically splits the monolithic `config.json` vendors dict into individual `configs/<vendor>.json` files
3. **Manifests generated on update**: The next time each vendor is updated via `.vendored/install`, a manifest will be generated and stored. Until then, `check` falls back to config `protected` patterns
4. **Vendor `install.sh` updates**: Vendor repos should update their `install.sh` to use `VENDOR_INSTALL_DIR` for file placement and write a manifest to `$VENDOR_MANIFEST`. The framework still runs old install.sh scripts — they just won't benefit from the new directory layout until updated

### Migrating vendor file layout

To move a vendor's files from dotdirs (e.g., `.my-tool/`) into `.vendored/pkg/my-tool/`:

```bash
python3 .vendored/remove my-tool --force
python3 .vendored/install owner/my-tool
```

This requires the vendor repo to have updated its `install.sh` to use `$VENDOR_INSTALL_DIR`. See `docs/vendor-install-dir-guide.md` for details.

## Developing git-vendored

git-vendored is developed in [`mangimangi/git-cicd`](https://github.com/mangimangi/git-cicd) as its package `git-vendored/`, beside the package `git-cicd/`; its history up to 0.4.1 came across from `mangimangi/git-vendored`, which stays the released source until the package is released from here. That repository's `README.md` and `AGENTS.md` say how to work on it. Its checks run the way CI runs them, from the repository's root:

```bash
git-cicd/git-cicd check --setup     # first run: ci/setup.sh (which runs git-vendored/ci/setup.sh), then the jobs
git-cicd/git-cicd check             # later runs reuse the virtualenvs
git-cicd/git-cicd check --job test-git-vendored  # one job
```

The repository's jobs are declared in its `.vendored/configs/git-cicd.json`; after a change there, run `git-cicd/git-cicd generate` and commit what it writes under `.github/workflows/` (`git-cicd/git-cicd verify` checks they match). git-vendored's own job scripts are in `git-vendored/ci/`. The jobs that concern git-vendored:

- `test-git-vendored` (Test git-vendored): runs when a change touches `git-vendored/**` or a file outside it that the suite reads (the job's `paths`). The repository's `ci/setup-git-vendored.sh` and `ci/test.sh git-vendored` hand git-vendored to its own `git-vendored/ci/setup.sh` and `git-vendored/ci/test.sh`, run from `git-vendored/`. `git-vendored/ci/setup.sh` installs the Python floor that `requires-python` in `git-vendored/pyproject.toml` names (`>=3.11`; on GitHub runners it looks in the tool cache at `$RUNNER_TOOL_CACHE`), plus `pytest`, `pyyaml` and `coverage` (with a startup hook so subprocess runs are measured), into a virtualenv under `$XDG_CACHE_HOME/git-vendored-ci`. `git-vendored/ci/test.sh` runs `pytest tests/ -v` under coverage and prints the line coverage of the seven shipped Python scripts (`templates/install`, `templates/check`, `templates/remove`, `templates/audit`, `templates/feedback`, `templates/update-vendored-workspace`, `check-vendor-contract`); scripts a test starts as a subprocess are counted too. The job fails when the total or any one of those files is below 99% (`fail_under` in `git-vendored/pyproject.toml`, and a per-file check in `git-vendored/ci/test.sh`): a change that lowers coverage below 99% adds its tests in the same pull request. A line is excluded (`# pragma: no cover`) only when no test can reach it, with the reason on the line. Then it runs the bats tests in `git-vendored/tests/bats/` (stubs, no network) for `install.sh`, `templates/lib/vendor-helpers.sh`, the shipped job scripts and the `ci/` scripts; a failing bats test fails the job.
- `check-install` (Check Install): runs on every pull request that changes `git-vendored/**` or `ci/**`, before anything is released, and is the only check that reaches the network. `git-vendored/ci/check-install.sh` lists its cases at its top: in scratch repositories inside the CI checkout it bootstraps this commit's package (`VENDOR_CHECKOUT=<checkout> bash git-vendored/install.sh $(cat git-vendored/VERSION)`) and proves installs, updates, labels, overrides, removals, registries, package vendors, the update through the package's own handover, and the regeneration of git-cicd's workflows on the real path. It runs once with no token, then, when the declared `CICD_WRITE_TOKEN` is set, once more with it as `GH_TOKEN`; no token is printed, it opens no pull request and pushes nothing. Its override cases fetch the commit under test from GitHub, so run locally they pass only once the branch is pushed; run it with `env -u PYTHONUNBUFFERED bash git-vendored/ci/check-install.sh` to see output-buffering bugs CI hits.
- `check-vendor-contract` (Check Vendor Contract): by hand only. `git-vendored/ci/check-vendor-contract.sh` runs the package's `git-vendored/check-vendor-contract <repo> --version <version>` to check whether a repository implements the vendor contract (nothing is installed). Inputs: `repo` (a git URL, or `owner/repo` for github.com, either with `:package` for a package of the repository; required) and `version` (default `latest`). `check-vendor-contract` reads the vendor with git, the way an install does.
- `check-vendored`, `check-version`, `release`, `check-upgrade` (the upgrade check, `ci/check-upgrade`), `update-vendored` and `remove-vendored` are the repository's, described in its `README.md` and `AGENTS.md`; `update-vendored` and `remove-vendored` are [the jobs git-vendored ships](#the-jobs-git-vendored-ships), taken from the git-vendored installed in that repository with an include line, as any repository takes them.

### How a release happens

The version is raised in the pull request, not after the merge. git-vendored's version is the component `git-vendored` of the repository's `.vendored/configs/git-semver.json` (`git-vendored/VERSION`, changelog `git-vendored/CHANGELOG.md`; its files are `git-vendored/install.sh`, `git-vendored/git-host.requires.json`, `git-vendored/check-vendor-contract`, `git-vendored/templates/**`, `git-vendored/docs/**` and `git-vendored/README.md`). A pull request that changes one of them raises it on its branch with `.vendored/pkg/git-semver/git-semver bump patch --subdir git-vendored --no-push` (or `minor` / `major` when it breaks an adopter), and `check-version` confirms it against `main`. Merging into `main` (only the owner merges) runs `release`, which tags that commit `git-vendored/v<VERSION>`. Nothing is pushed to `main`.

A released version found defective is labelled, not retagged: the labels file at the root of the repository's default branch (`release-labels.json`) holds the labels, keyed by the full tag (`git-vendored/vX.Y.Z`), written with `.vendored/pkg/git-semver/git-semver label`. The releases before 0.5.0 are tags `vX.Y.Z` of `mangimangi/git-vendored`, whose labels stay there under the file name git-vendored read before 0.7.2 (v0.0.32 and v0.0.33 are labelled `defect`, fixed in 0.0.34); from 0.7.2 on they are not read, and `ci/check-install.sh`'s `labelled` case publishes them as `release-labels.json` in a copy of that repository it builds.
