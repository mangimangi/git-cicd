# gcd-feb1: git-semver, one model of releasing and one host section

The record of gcd-feb1. Versions: git-semver 0.9.0; git-cicd 0.19.1, for one line of its `contract.json` (below).

## Line counts

| File | Before | After |
|---|---|---|
| `git-semver/git-semver` | 1,927 | 2,003 |
| `git-semver/release` | 443 | removed |
| Together | 2,370 | 2,003 |

The host's section is 94 lines; the interface's comment block with `host_name`, `host_adapter` and `say` is 58.

## Each removed path and who called it

Looked for in this repository: the configs, `ci/`, `templates/jobs.json`, the tests and the documents.

| Removed | Who called it | Now |
|---|---|---|
| `bump` that commits, tags and pushes; `push_tags`, `require_bump_tags_default_branch` | nobody but its tests | `bump` edits files; `release` tags |
| `bump --no-push` | `AGENTS.md`, `README.md`, `docs/bumping.md`, and what `check-bump` and `release` told a person to run | `bump`, then a commit |
| `bump --no-commit` | nobody but its tests | `bump` |
| `bump-all` | nobody but its tests and one line of `docs/bumping.md` | removed: `bump --subdir` raises one component, `check-bump --fix` every one that needs it |
| `tag`, `tag --push` | `git-cicd/tests/test_package_versions.py`, one line of `docs/releasing.md` | `release`; that test runs the release job's own step |
| the script `release` | the shipped job `release`; `install.sh`; `contract.json`; `docs/publishing.md`; `git-cicd/docs/secrets-and-permissions.md`; paths in `.vendored/configs/git-semver.json` and `git-cicd.json`; tests of the three packages and of `ci/` | the command `git-semver release` |
| `GITHUB_EVENT_NAME`, `GITHUB_EVENT_BEFORE`, `GITHUB_SHA`, `INPUT_*` | nobody: git-cicd sets `CICD_TRIGGER`, `CICD_BASE`, `CICD_HEAD` in every job | those |
| `GITHUB_REPOSITORY` | the job `release`, for `gh --repo` | the address of `origin` |
| `bump_on` | both configs named above and the scratch configs of `ci/` | ignored |
| the reserved key `install`, the messages "removed in 0.6.0", `release bump` and `release publish` refused by name | nobody | nothing |

`check-bump` still commits `chore: bump version (...)` and pushes it to the pull request's branch.

**Still in this repository's config: `bump_on`.** The installed release, 0.8.0, refuses a config without it, and this
repository's jobs run the installed release. It can be deleted once `update-vendored` has installed 0.9.0. For the same
reason `AGENTS.md` names `--no-commit` for a git-semver older than 0.9.0.

## Chosen: `release` is a command (requirement 2)

`git-semver release`. An imported script would have been a second file to install, with a second `--help`, coverage gate
and contract entry. The shipped job's step is `[".vendored/pkg/git-semver/git-semver", "release"]`, `install.sh` no
longer installs the script, and an update deletes it, since it is in the old manifest and not in the new one:
`test_an_update_removes_the_installed_release_script` goes from the real 0.8.0 to this source.

## Chosen: `bump_on` is ignored (requirement 6)

With one accepted value it said nothing, so it is not read. One that is left is ignored, whatever its value, as
git-vendored ignores what is left of its removed features (gcd-1342), for the same reason: refusing would keep code that
knows the removed thing. Refusing would also break each consumer at the update, whose config has the key because the
release before demanded it. `.vendored/audit` warns of it as an unknown field.

`install` is no longer reserved, so an `install` object that is left is read as a component of that name. The changelog
says to delete it. `ci/check-upgrade`, which rehearses a release, has the same list of keys.

## Tagging, then the page

`cmd_release` checks everything, makes every tag, pushes each by name, then calls `make_release_pages`. As before, a page
that fails ends the run with exit 1, the tags stay, and the pages still missing are made by the next run at the commit.
New: the message says that the tag stays, and a missing `gh` is such a failure instead of a traceback.

"When the config asks for it" needed a key: `release_page`, default `true`, so nothing changes for a config without it. A
host without release pages, or one with no adapter, gets the tags, one line saying so, and exit 0.

## The host functions as built

A mapping of plain functions, `HOSTS["github.com"]`, between the marks "BEGIN/END host adapter: GitHub". The comment
block above it lists them; a test compares the two and that the core calls each.

| Function | Gives |
|---|---|
| `credentials` | a token as the `user:password` git sends |
| `header_key` | the git config key of the http header that carries a token to the address's host |
| `identity` | the name and email the host's CI commits and tags with |
| `has_page` | whether a tag has a release page, or why it cannot tell |
| `make_page` | makes the page; why not |
| `in_run` | whether this is a run of the host's CI |
| `annotation` | the line that shows an error, a warning or a notice on the run's page |

- The address is `remote.origin.url` as the config states it. A token and an identity take the first registered host's
  form when the address has no adapter, as in git-cicd and git-vendored; a release page does not.
- `header_key` takes the server of an https address, with its port. An ssh address or a path sends no http header.
- `identity` is one for commits and tags. `check-bump` used `git-semver@users.noreply.github.com` before; both are used
  only where git has nobody configured. `release` passes the name to `git tag` and no longer writes it into the config.
- `say(level, text)` is the one way to say a problem, with git-vendored's behaviour: an annotation on stdout in a run,
  `error: ...` on stderr elsewhere. The two "not found, skipping" warnings of a bump go through it too.

## `GITHUB_*` variables kept

| Variable | Why | Where |
|---|---|---|
| `GITHUB_ACTIONS` | no `CICD_*` variable says that a log is GitHub's, and a local `git-cicd check` sets the `CICD_*` ones too | `in_run` |

`GITHUB_TOKEN` and `GH_TOKEN` are read by `gh`, not by the tool. git-semver's contract defined `GITHUB_REPOSITORY` for
the three packages; git-cicd, which still reads it, defines it now, and that is git-cicd's patch release.

## Kept

`release` refuses the inputs `CICD_INPUT_BUMP_TYPE`, `_SUBDIRECTORY` and `_CHANGELOG_DESCRIPTION` as before: git-cicd
passes them from a job of one's own, and a person who fills them in expects a bump that will not happen.

## The allowlist

**Empty.** `git-semver/tests/test_adapters.py` scans the tool outside the section for `github` in any case (so `GITHUB_`
too), `GH_TOKEN`, `gh` as a command, `x-access-token`, `actions/` and the three annotation marks. An entry would be a
section with its reason; a test fails on one without a reason or one that excuses nothing.

## The proof

- `tests/test_release.py` takes a scratch repository through a bump on a branch, the merge and `release`, for one
  component and for three, with tags pushed to a local remote and pages made by a stand-in for `gh`; a second run finds
  nothing to do. A stand-in host carries a pushed bump and a release in `tests/test_adapters.py`, where another test
  reads from the syntax tree that `release` alone tags and `check-bump` alone commits.
- `ci/check-installed-tools.sh` runs this repository's tests of the installed tools with this commit installed, the
  release of its three packages among them.
- Not proved: a real run on GitHub. The first is the merge after `update-vendored` installs 0.9.0 here.
