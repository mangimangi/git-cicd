# gt-fa80: the previous baseline starts from releases that stood together

No package's file changes, so no version is raised.

## What `previous` resolves to

Against the real source, on 2027-01-02. The newest release is git-docs 0.16.0, alone on its commit.

| Tool | Before this change | Now |
|---|---|---|
| git-vendored | 0.25.2 | 0.25.3 |
| git-semver | 0.22.0 | 0.22.1 |
| git-cicd | 0.37.0 | 0.38.0 |
| git-docs | 0.15.0 | 0.15.0 |

## How "before" is learned

`Tags.before_newest` makes a bare clone of the source's default branch with `--single-branch --filter=tree:0`: its
commits and the tags on them, no directory and no file. That is 1.2 MB and under a second, once per run. One `git log
--first-parent` of it prints the tags of each commit, newest first. The first commit with a release tag of a tool is the
newest release, and the release tags on the commits after it in that list are the ones made before. No date and no
version number is compared across packages.

- **First parents**, because those are the commits of the default branch itself, in one line: of any two, one is before
  the other. All 148 release tags of the four packages are on it.
- **A clone and not the caller's history**, because a runner's checkout can be shallow.
- **A labelled release still marks the newest moment**, as the issue defines it; it is only never started at.

## What the new part is for

- `Tags.before_newest`: says which releases came before the newest one; without it the baseline is a set of versions
  that no repository had, and the check fails for a reason no consumer meets.

There is no new option, setting, environment variable or baseline. The note for a tool with nothing to go back to has
new words, since such a tool can now have more than one release.

## The tests' source

The stand-in source released each package's versions in turn, a history in which nothing stood together. It now
releases them together, the newest versions of all on one commit. A test that needs another pace releases on top of it.

## The full run

`python3 ci/check-upgrade --local` at the commit of the code, exit code 0 (the commit after it adds this record and
wraps lines). `--local` because the commit was not pushed;
the start and the releases are read from the real source all the same. Its main lines:

```text
check-upgrade: the caller is a checkout of git-vendored, git-semver, git-cicd, git-docs (origin https://github.com/mangimangi/git-tools); the commit under test is a7c4e739a2ab8590aac16dbc8bc29f51752ca601
check-upgrade: --local: steps 3 and 4 read the commit under test from the local checkout (a bare copy of it with the tags of https://github.com/mangimangi/git-tools, reached by git in place of the source); steps 1 and 2 read the source
baselines: released, previous (from /root/workspace/ci/check-upgrade.baselines.json)
[released] start: install git-vendored 0.25.3, git-semver 0.22.1, git-cicd 0.38.0, git-docs 0.16.0
[released] to the releases: every tool is at the expected version: git-vendored 0.25.3 (git-vendored/), git-semver 0.22.1 (git-semver/), git-cicd 0.38.0 (git-cicd/), git-docs 0.16.0 (git-docs/)
[released] to the releases: git status is clean
[released] as released: skipped: the commit under test would release nothing (no VERSION; git-cicd/VERSION 0.38.0 is the newest tag git-cicd/v0.38.0; git-vendored/VERSION 0.25.3 is the newest tag git-vendored/v0.25.3; git-semver/VERSION 0.22.1 is the newest tag git-semver/v0.22.1; git-docs/VERSION 0.16.0 is the newest tag git-docs/v0.16.0)
[released] to the commit under test: every tool is at the expected version: git-vendored at a7c4e739a2ab8590aac16dbc8bc29f51752ca601, git-semver at a7c4e739a2ab8590aac16dbc8bc29f51752ca601, git-cicd at a7c4e739a2ab8590aac16dbc8bc29f51752ca601, git-docs at a7c4e739a2ab8590aac16dbc8bc29f51752ca601
[released] to the commit under test: git status is clean
[previous] start: install git-vendored 0.25.3, git-semver 0.22.1, git-cicd 0.38.0, git-docs 0.15.0
[previous] to the releases: every tool is at the expected version: git-vendored 0.25.3 (git-vendored/), git-semver 0.22.1 (git-semver/), git-cicd 0.38.0 (git-cicd/), git-docs 0.16.0 (git-docs/)
[previous] to the releases: git status is clean
[previous] as released: skipped: the commit under test would release nothing (no VERSION; git-cicd/VERSION 0.38.0 is the newest tag git-cicd/v0.38.0; git-vendored/VERSION 0.25.3 is the newest tag git-vendored/v0.25.3; git-semver/VERSION 0.22.1 is the newest tag git-semver/v0.22.1; git-docs/VERSION 0.16.0 is the newest tag git-docs/v0.16.0)
[previous] to the commit under test: every tool is at the expected version: git-vendored at a7c4e739a2ab8590aac16dbc8bc29f51752ca601, git-semver at a7c4e739a2ab8590aac16dbc8bc29f51752ca601, git-cicd at a7c4e739a2ab8590aac16dbc8bc29f51752ca601, git-docs at a7c4e739a2ab8590aac16dbc8bc29f51752ca601
[previous] to the commit under test: git status is clean
baseline released: passed
baseline previous: passed
check-upgrade: every baseline passed (2)
```
