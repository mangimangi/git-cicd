# gcd-f3dc: the host adapter without `gh`, one shape of function, described once

## 1. What replaced `gh`

All of it goes through `http_send` in `shared/hosts/github.com.py`. The calls were read in the source of GitHub's
documentation, the public repository `github/docs` at commit `4810584fb4e8cbac9a162cda0bdcad0b35de0dea` (2026-12-23):
`src/rest/data/fpt-2022-11-28/` for REST, which is the API version the client asks for, and
`src/graphql/data/fpt/schema-pulls.json` for GraphQL. The pages themselves could not be opened from the session. The
page of each is named below.

| Function | Was | Is now | Page |
|---|---|---|---|
| `open_request` | `gh pr create` | `POST /repos/{o}/{r}/pulls` with `title`, `body`, `head`, `base`. On 422, `GET /repos/{o}/{r}/pulls?state=open&head={o}:{branch}`: `(None, None)` when one of them goes into the same branch | [Create a pull request](https://docs.github.com/en/rest/pulls/pulls#create-a-pull-request), [List pull requests](https://docs.github.com/en/rest/pulls/pulls#list-pull-requests) |
| `update_request` | `gh pr edit` | the same `GET`, then `PATCH /repos/{o}/{r}/pulls/{number}` with `title`, `body` | [Update a pull request](https://docs.github.com/en/rest/pulls/pulls#update-a-pull-request) |
| `merge_request` | `gh pr merge --auto --squash` | `GET /repos/{o}/{r}/pulls/{number}` for its `node_id`, then the GraphQL mutation `enablePullRequestAutoMerge(input: {pullRequestId, mergeMethod: SQUASH})` | [Get a pull request](https://docs.github.com/en/rest/pulls/pulls#get-a-pull-request), [enablePullRequestAutoMerge](https://docs.github.com/en/graphql/reference/pulls#mutation-enablepullrequestautomerge) |
| `has_page` | `gh release view` | `GET /repos/{o}/{r}/releases?per_page=100&page={n}`, page by page, until the tag or an empty page | [List releases](https://docs.github.com/en/rest/releases/releases#list-releases) |
| `make_page` | `gh release create --generate-notes` | `POST /repos/{o}/{r}/releases` with `tag_name`, `name`, `generate_release_notes` | [Create a release](https://docs.github.com/en/rest/releases/releases#create-a-release) |

Choices:

- **`has_page` reads the list, not the release of a tag.** By tag, 404 is the answer for "no release" and for "a
  repository this token may not see", and a draft is not found. `gh` told all three apart. The list is 404 only for the
  repository and holds drafts for a token that may push.
- **A pull request that is there is recognised by looking, not by the words** of the 422, which is also the answer to a
  branch without commits and others.
- **What GitHub says includes its `errors`**, joined to its `message` (`_github_message`): for a 422 the message is only
  "Validation Failed", and GraphQL has nothing else.
- **Without a token** each of the five asks nothing and returns "it takes a token, and none was given: set
  CICD_WRITE_TOKEN". None reads the environment.

Gone, with nothing in their place: `_gh`, `_gh_pr`, `_gh_release`, `_gh_repository`, `GH_READS`, `GITHUB_NO_RELEASE`,
`GH_ENTERPRISE_TOKEN`, `GH_HOST`, `GH_REPO`, and the `GH_TOKEN` handed to a command.

- **`own_names` is gone, whole.** It kept a job from declaring a secret that `gh` would read as its own. Of its names,
  `GITHUB_TOKEN` and `GITHUB_ENTERPRISE_TOKEN` are still GitHub's own: it stores no secret that starts with `GITHUB_`.
  git-cicd's runner adapter already refuses every such name (`secret_limit`), so what is still true was said twice. The
  others (`GH_TOKEN`, `GH_HOST` and so on) mean nothing to a tool any more.
- **`request_words` keeps `workflows_refused` only.** `open_by_hand` and `update_by_hand` are gone: the messages now say
  which branch has no pull request and into which to open it, or the title to give it.
- **`tokens` still reads `GH_TOKEN`.** It is a variable that a person's shell holds, not something of the program: a
  public vendor is read with it when there is no `GITHUB_TOKEN`, which the issue leaves unchanged (the plain install), and
  it is hidden from what is printed. The issue's "`GH_TOKEN`/`GH_ENTERPRISE_TOKEN` handling" was taken to be what `_gh`
  did with them.
- **`update-vendored.sh` and `remove-vendored.sh` no longer export `GH_TOKEN`.** That was for `gh`; the write token
  reaches the commands as `CICD_WRITE_TOKEN`.

### New functions, and what breaks without each

- `_answer`: the one place that turns an answer into its JSON or a reason. Without it each function repeats the
  reading, and a GraphQL failure, which is HTTP 200, is taken for success.
- `_repository_answer`: the path of an address, or the reason there is none. Seven functions use it.
- `_open_requests`: the open pull requests of a branch, for `open_request` and `update_request`.

No option, setting or environment variable is new.

## 2. Unproven until a real run

No call was made to the real host. The tests replace `http_send`. After this is released and installed:

| Call | First proved by | If it is wrong |
|---|---|---|
| `POST pulls` | Update Vendored, for a branch without a pull request | "Failed to create PR: github.com answered HTTP ..." and exit 1; the branch is pushed |
| `GET pulls?head=` after a 422 | Update Vendored, run again while its pull request is open | the same failure, with "A pull request already exists" in it, where "PR already exists" is expected |
| `PATCH pulls/{n}` | the same run | "Failed to update the PR", the title to give it, and exit 1 |
| `GET pulls/{n}` and `enablePullRequestAutoMerge` | Update Vendored, where every updated vendor has `automerge` | "Auto-merge could not be requested for ..." with GitHub's reason; the pull request stays open and the run passes |
| `GET releases` | Release, on the merge | "cannot tell whether <tag> has a release page"; the tag is pushed and stays |
| `POST releases` | the same run | "no release page for <tag>"; run release again at the commit |

Another instance than github.com, `/api/v3` and `/api/graphql`, has no run here that proves it.

Three differences known beforehand:

- `gh pr merge --auto` merges at once a pull request that nothing keeps from merging. The mutation refuses one ("is in
  clean status"), so it stays open and the line above says why. The issue asks for the one mutation.
- `gh` follows the redirect of a repository that was renamed. The client does for a `GET` and not for a `POST` or a
  `PATCH`: an origin with the old name gets a failure that says HTTP 307.
- `gh` also took a pull request that is closed or merged for the branch's in `gh pr edit`. `update_request` takes an open
  one only, as its docstring always said.

## 3. The signature rule

A function that acts on a repository takes the repository's address first and a token's value last; one that needs
neither takes neither. A test of the shared suite reads the signatures.

| Function | Before | After |
|---|---|---|
| `start` | `path, job, file, branch, inputs, (name, value)` | `address, job, file, branch, inputs, token` |
| `read` | `path, what, (name, value)` | `address, what, token` |
| `set_status` | `path, commit, name, state, description, link, (name, value)` | `address, commit, name, state, description, link, token` |
| `has_request` | `path, commit, (name, value)` | `address, commit, token` |
| `role` | `path, person, (name, value)` | `address, person, token` |

`open_request`, `update_request`, `has_page` and `make_page` had this shape. Two differ, and say why in their docstrings:

- `merge_request` takes the pull request's address, which holds the repository's.
- `request` takes a path of the API, which need not be a repository's.

`credentials` and `header_key` act on nothing: each turns a token or an address into the form git takes.

`read_fact` of git-cicd's facts file, which is not in the host's `ADAPTER`, keeps the token with its variable's name: its
reason for a fact names the variable that is not set. Its docstring says so.

`start` no longer names the variable in "did not accept the token". `git-cicd start` uses `CICD_WRITE_TOKEN` and no other.

## 4. Where the interface is described

In the docstrings of `shared/hosts/github.com.py`, and nowhere else. Deleted:

- the text for each host and facts function in `INTERFACE` of `git-cicd`; the names stay;
- the text in `HOST_NEEDS` of `git-semver`, `git-docs` and git-vendored's `install`; the names stay. The same for
  `RUNNER_NEEDS` in `git-semver` and `install`, whose functions have docstrings in `shared/runners/github-actions.py`;
- in `git-cicd/docs/platforms.md`, the host's column of "What each adapter owns" and "What it asks of the host"; in
  `git-docs/docs/publishing.md`, the table of the three functions.

`INTERFACE["runner"]` keeps its texts: they are the only description of git-cicd's own runner functions, whose
docstrings point there. Moving them is another change.

**Proposal, not built:** the interface as a page of the site, written from the docstrings, would take a command of
`git-cicd` or a document of `git-cicd docs`. That is a public name, so it is the owner's to decide.

## 5. The site's address

It stands once, in the root `README.md`, as `https://mangimangi.github.io/git-cicd`. The package READMEs link to that
section, `https://github.com/mangimangi/git-cicd#documentation`, in the form they already use for `#requirements`: a
relative link would have no page on the site. The pages under `docs/` had the old link too, and follow. No test pinned it.

## 6. Lines

| File | Before | After |
|---|---|---|
| `shared/hosts/github.com.py` | 518 | 508 |
| `shared/runners/github-actions.py` | 59 | 59 |
| `shared/common.py` | 871 | 871 |
| `git-cicd/git-cicd` | 4906 | 4851 |
| `git-cicd/facts/github.com.py` | 690 | 692 |
| `git-vendored/templates/install` | 3536 | 3516 |
| `git-vendored/templates/remove` | 481 | 479 |
| `git-vendored/templates/remove-vendored.sh` | 31 | 26 |
| `git-vendored/templates/update-vendored.sh` | 40 | 32 |
| `git-semver/git-semver` | 1770 | 1760 |
| `git-docs/git-docs` | 1758 | 1754 |

## 7. The tests

- `GitHubApi` in `ci/pytest-plugins/adapter_cases.py` takes the place of `http_send` for git-vendored and git-semver. It
  is in every git-vendored test, so that none can reach the real host.
- Every fixture that put a `gh` on `PATH` is gone, and the ones that made a `PATH` without it. The scan for the name of a
  host's command line stays: it is what keeps one from coming back.
- `git-vendored/ci/check-install.sh` ends the installed adapter with an `http_send` of its own, committed in the scratch
  repository, where it had a `gh`.
- `shares()` in `ci/tests/test_install_and_update.py` took a package with this `common.py` for one with these adapters.
  This is the first change of an adapter alone since, so it compares both.

## 8. What changes for a consumer

- No tool needs `gh`.
- By hand, `.vendored/install --pr`, `.vendored/remove --pr` and `git-semver release` take `CICD_WRITE_TOKEN`; the login
  that `gh auth login` stored is not used. `GH_TOKEN` or `GITHUB_TOKEN` in a shell still serves `install --pr` and
  `release`.
- In the jobs nothing is to be set. The permissions of `CICD_WRITE_TOKEN` are the same.
- In the job `update-vendored`, a vendor whose repository is private and not marked so was read with the write token when
  the job had no `GITHUB_TOKEN`. It is now read as the public one it is said to be, and fails. `"private": true` is the
  setting for it.
- A job may declare a secret named `GH_TOKEN`.
- Versions: git-vendored 0.23.0, git-semver 0.21.0, git-cicd 0.35.0, git-docs 0.8.1.
