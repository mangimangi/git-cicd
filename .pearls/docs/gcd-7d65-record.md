# gcd-7d65: one host adapter for the four tools

The record of gcd-7d65. Versions: git-cicd 0.31.0, git-vendored 0.18.0, git-semver 0.17.0, git-docs 0.7.0. "Before" is
the target branch, 37c71c9.

## The files

| File | What | Installed as | Taken by |
|---|---|---|---|
| `shared/hosts/github.com.py` | the host's access, once | `.vendored/pkg/<package>/hosts/github.com.py` | all four |
| `shared/runners/github-actions.py` | what a tool needs to know of a run | `.vendored/pkg/<package>/runners/github-actions.py` | git-semver, git-vendored |
| `git-cicd/facts/github.com.py` | how the host's settings are read | `.vendored/pkg/git-cicd/facts/github.com.py` | git-cicd |
| `git-cicd/runners/github-actions.py` | unchanged: generates the workflows | as before | git-cicd |

- **The manifests name the directories** `../shared/hosts` and `../shared/runners`, not the files, so a second host changes no
  `install.json`.
- **One loader**: the class `Adapters` in `shared/common.py`. It names no host. Its directory is the one beside `common.py`,
  which is right in an install and in a checkout alike, so a handover needs nothing new.
- **The facts file is `git-cicd/facts/<host>.py`**, named as the host's adapter is, in a directory of its own: the host's
  file and its facts are found by the same name, and `hosts/` holds shared files only. The bound did not apply: the file has no
  client. It is given the host's functions as `access` and uses three (`request`, `refusal`, `repository_path`). A
  test fails when it names `urllib.request`, a header or an address of the API.
- **git-cicd's own runner adapter does not use the shared runner file.** The two have one thing in common, a line
  appended to `$GITHUB_OUTPUT`, with other arguments (one value; a mapping). git-cicd's asks `GITHUB_REPOSITORY` and its
  like for which run this is, the shared one whether it is one at all. Loading a second file for four lines would give
  git-cicd two runner files, where it refuses two on purpose.

## The interface each tool declares

A file that lacks one is refused by the function's name; what else a host's file has is another tool's.

| Function | git-cicd | git-semver | git-docs | git-vendored |
|---|---|---|---|---|
| `credentials` | x | x | x | x, and `update-vendored-workspace` (it alone) |
| `tokens` | x | x | x | x |
| `identity` | | x | | x |
| `header_key`, `has_page`, `make_page` | | x | | |
| `branch_files` | | | x | |
| `repository_url`, `open_request`, `update_request`, `merge_request`, `request_words` | | | | x |
| `start`, `status`, `read`, `set_status`, `has_request`, `role` | x | | | |
| `request`, `refusal`, `repository_path` (for the facts file) | x | | | |
| facts: `read_fact`, `facts` | x | | | |
| runner: `in_run`, `annotation` | | x | | x |
| runner: `change`, `output`, `words` | | | | x |

git-cicd's own runner interface (14 functions) is as it was. The declarations are `INTERFACE` in `git-cicd`, and `HOST_NEEDS`
and `RUNNER_NEEDS` in `git-semver`, `git-docs` and `install`. `remove`, `check` and `check-vendor-contract` go through
`install`. A test of each package compares the declaration with what its programs call.

## The differences, decided

| | Before | Kept, and why | The test of the case that differed |
|---|---|---|---|
| **Default branch**: what the checkout knows | git-cicd, git-docs read the short form of `refs/remotes/origin/HEAD`; git-semver the ref | the ref, `origin_head` in `shared/common.py`. The short form is another name when a branch or tag is called `origin/<branch>`, and the two then took the branch for unknown | `test_origin_head`; git-semver `test_the_default_branch_beside_a_branch_named_like_a_remotes`; git-docs's `published` fixture has such a branch |
| Default branch: what the remote says | three copies of one loop | one, `listed_head`. It is a question git answers, so it is not in the host's file | `test_listed_head` |
| Default branch: whose, and with what | git-cicd also reads another repository, with a token and once more without; git-docs reads origin with git's own credentials; git-semver reads its config first | each its own, around the two shared pieces: the token is needed only for a repository that is not the checkout's | git-cicd `test_another_repository_on_its_default_branch`; git-docs `test_an_unreadable_default_branch_is_refused`; git-semver's `test_default_branch.py` |
| Default branch: `install` | fetches `HEAD` of a source for its labels and never names a branch | kept: another question. Its pull request goes into the branch the run started from, not the default one | `test_into_the_branch_the_run_started_from`, as before |
| **`open_request`** | git-cicd: has this commit an open request? `install`: open one | both, under two names: `has_request` asks, `open_request` opens | `test_whether_a_commit_has_a_request_is_not_opening_one` |
| **Identity**: the host's | the same pair twice | once, `identity` | `test_names_and_tokens` |
| Identity: when it is used | `install --pr` wrote it into the repository's git config whoever was configured; `remove` and git-semver only without one | only without one. A person's repository no longer has a bot as its author afterwards | `test_the_committer_is_the_one_configured` |
| Identity: without a host | GitHub's bot | git-semver commits and tags as itself, as git-docs publishes. git-docs's own identity stays: the site's commits are the tool's on every host | `test_a_repository_without_a_host_is_released_by_git_semver_itself` |
| **Tokens**: hidden | git-cicd did not know `GH_TOKEN` | `tokens` of the host in all four | git-cicd `test_the_token_of_the_hosts_command_line_is_hidden` |
| Tokens: read with | `install` sent the run's token to every public vendor's host, in GitHub's form | to its own host only; elsewhere git reads without one | `test_a_token_goes_to_no_host_but_its_own` |
| Tokens: pushed with | `CICD_WRITE_TOKEN` in three; `install` falls back to the run's own | kept. The fallback is what `--allow-workflow-token` is for | `test_pr_token_is_write_token_else_github_token`, as before |
| Header's key | git-semver the server's, which a CI checkout uses; the others the whole address | both: git-semver replaces the header the checkout left, the others add one for one command | `test_the_header_key_follows_the_address` |
| `gh` that is not there | git-semver said so; `install` ended in a traceback after its push | said, by the one function that runs `gh` | `test_a_pull_request` |

## No default host

- **An address whose host has no adapter is an error** that names the host and the file: `no host adapter for <host>: <file>
  does not exist (installed: …)`. git-cicd: `start` and the commands of a run 1, a fact unknown (3), `report --verdict-out` 2.
  git-semver 1. git-docs 2. git-vendored: `--pr` 2; a private vendor 1, and `all` goes on with the others.
- **`host` in the config**, one setting, says what a repository's own host is an instance of. **The issue says that
  git-cicd's config could already say this. It could not**: no field of it, and nothing in the code, did. It has the field
  now, the same as the others. git-vendored had no config schema; it has `templates/config.schema` with this one field.
  The setting holds for addresses on origin's host only.
- **An instance is asked itself.** The file is loaded with the host's own name, so its API, its pages and `gh` go there and
  no token goes to github.com. What is known of an instance's addresses (`/api/v3`, `/api/graphql`, `GH_HOST`,
  `GH_ENTERPRISE_TOKEN`) is from GitHub's documentation and **was not proved by a run**: there is no such instance here.
- **An address without a host** (no `origin`, a path, `file://`) needs none. `install`, updates, `remove`, `check`,
  `version`, `bump`, `check-bump`, `release` (tags only), `build`, `publish` (no token, no `.nojekyll`) and `report` work. `--pr` is
  refused: there is nowhere to open a request.
- **A public vendor on a host without an adapter is still read**, by git and without a token. git-vendored promises any git
  host, and nothing of the host is needed. This is the one address with an unknown host that is no error; it falls back
  to no other host's form.

## What still names a host or a runner

Found by a scan of every file git knows, for the words in `ci/pytest-plugins/adapter_cases.py` (`NAMES`). Two kinds of test hold
the list: each package's `test_adapters.py` for its programs, line by line, and
`test_every_file_that_names_a_host_is_known` in `shared/tests/test_adapters.py` for every other file. Both fail for a place
that is not listed.

**The adapters**: `shared/hosts/github.com.py`, `shared/runners/github-actions.py`, `git-cicd/facts/github.com.py`, and
`git-cicd/runners/github-actions.py` with its four templates.

**In a program or a script a package ships:**

| Where | What | Why it stays |
|---|---|---|
| `git-vendored/templates/install` | `SHORTHAND_HOST = "github.com"` | what `owner/repo` is short for. Installed registries hold it: read by the host at hand, the same registry would name another source in a repository that moves. It is a documented abbreviation and serves no unknown address |
| `git-vendored/templates/update-vendored.sh`, `remove-vendored.sh` | `GH_TOKEN`, `GITHUB_TOKEN` (three lines and two) | the job's script hands the write token to the host's command line under the name that reads it, before any program of git-vendored runs |
| `git-docs/git-docs` | `DEFAULT_DOCS_BRANCH = "gh-pages"` | the default of the config's `branch`. Sites are on that branch, and another default would publish them anew elsewhere |
| `git-docs/templates/setup-docs.sh` | one line that unsets the four tokens | before pip runs, and before git-docs could be asked for their names |

**In a schema or a manifest a package ships:**

| Where | What | Why it stays |
|---|---|---|
| the four `templates/config.schema` | `github.com` | the example of `host` |
| `git-cicd/templates/config.schema`, `runner` | `runs-on`, the default `ubuntu-latest`, the example `self-hosted` | the field's words are the runner's ([Platforms](../../git-cicd/docs/platforms.md) lists such fields); the default is written into every generated workflow |
| the same, `branches`, an input's value and a line of text | `${{` cannot be written there | what the runner's files cannot hold, checked by the runner adapter |
| the same, `inputs` | "at most 25 … GitHub's limit" | a limit of the runner's form, checked by its adapter |
| the same, `permissions` | "in GitHub's words" | its scopes and levels are the runner's |
| `git-docs/templates/config.schema` | `gh-pages` | the default above |
| `git-cicd/install.json` | `.github/workflows/git-cicd-*.yml`, in `allowed` and in `generates` | where `generate` writes. A manifest is data that git-vendored checks before any program runs, so it cannot ask the adapter. A second runner adds its place here |
| `git-vendored/templates/install.schema` | `.github/workflows/{vendor}-*.yml` | an example of `allowed` |

**In this repository's own checks and settings**, which no package ships:

| Where | What | Why it stays |
|---|---|---|
| `ci/check-upgrade`, `ci/check-upgrade.baselines.json`, `ci/check-installed-tools.sh`, `git-vendored/ci/check-install.sh` | the address of this repository, the token variables, `x-access-token`, a stub of `gh` | they test this repository's releases at their real address, and keep a run's tokens and variables out of the scratch repositories. They read nothing of a tool on purpose |
| `ci/check-vendored.sh` | `GITHUB_HEAD_REF` | hands the branch of a local check to the installed release's check |
| `ci/test.sh` | the token variables, `.github/workflows/` | sets them to made-up values; says what a suite reads |
| `git-semver/ci/setup.sh`, `git-vendored/ci/setup.sh` | `RUNNER_TOOL_CACHE`, which GitHub sets; the address of bats | where this repository's runner keeps Python; where bats is fetched from |
| `git-vendored/ci/check-vendor-contract.sh` | "owner/repo for github.com" | says what its input means, as `SHORTHAND_HOST` |
| `git-cicd/pyproject.toml` | the names of the adapter files | what coverage measures |
| `ci/pytest-plugins/adapter_cases.py` | every word | the scan itself |
| `.vendored/configs/git-cicd.json` | `.github/workflows/git-cicd-*.yml`; "GitHub repo to validate" | the paths of a job of this repository; the description of an input |
| `.github/workflows/` | | generated by git-cicd's runner adapter |

**In documents**: the four packages' `README.md` and `docs/`, the root's `README.md` and `AGENTS.md` say what is true on GitHub, where
it is the one host there is, and give its addresses as examples. The tests use its addresses and made-up tokens, since
they test its adapter.

## Lines

| | Before | After |
|---|---|---|
| `git-cicd/git-cicd` | 5335 | 5294 |
| `git-semver/git-semver` | 2057 | 1964 |
| `git-docs/git-docs` | 1920 | 1884 |
| `git-vendored/templates/install` | 3366 | 3328 |
| `git-vendored/templates/remove` | 490 | 498 |
| `git-vendored/templates/check` | 611 | 611 |
| `git-vendored/templates/update-vendored-workspace` | 323 | 339 |
| `git-vendored/check-vendor-contract` | 248 | 254 |
| `git-cicd/hosts/github.com.py` | 958 | gone |
| `git-cicd/facts/github.com.py` | | 681 |
| `shared/hosts/github.com.py` | | 484 |
| `shared/runners/github-actions.py` | | 59 |
| `shared/common.py` | 329 | 508 |

## What a second host takes

`shared/hosts/<host>.py`, with the functions of the table above. If its settings are to be checked,
`git-cicd/facts/<host>.py`. If it runs jobs in its own way, a runner file with its templates in `git-cicd/runners/` and one in
`shared/runners/`. No program and no `install.json` changes. The proof is `shared/tests/stand_ins/hosts/forge.example.py`:
one file, with which git-cicd carries a run, git-semver a pushed bump and a release, git-docs a publish, and git-vendored an
update and a removal with their requests.

## Proofs

The suites were run on the last commit but for this record. The upgrade and install proofs were run on the branch's first two
commits; after them no line of a program was changed, only two comments, tests and this record.

| | |
|---|---|
| `ci/test.sh`, each suite | git-cicd 2302, git-vendored 1334, git-semver 568, git-docs 367, ci 224 and shared 151 tests passed, with the bats tests; every coverage gate met, `shared/` at 100% |
| `ci/check-upgrade --local` | both baselines (`released`, `previous`) passed |
| `ci/check-installed-tools.sh` | the marked tests passed with this change installed |
| `git-vendored/ci/check-install.sh` | the anonymous run passed, 18 cases, from GitHub at the pushed commit, without the session's global git config, whose credential helper answers the test's proxy (gcd-b789's record says the same). The run with a token was not made: there was none |

Its case `refused-header` failed on the first commit. It reads a vendor from a proxy at `127.0.0.1` and expects the token to be offered
there, which was so only because every host got GitHub's form. The case now states in the config what host the proxy stands
for. A session whose git is sent to a proxy by `insteadOf` needs nothing: the address is github.com's.

**In a scratch copy**, with this commit tagged as the four releases it would become:

- An update from 0.30.1, 0.17.1, 0.16.1 and 0.6.1: `.vendored/install all` handed over and brought the four packages and
  their adapters in one run, exit 0. A second run said `already at` for each and left `git status` empty.
  `test_an_update_from_the_releases_before_the_shared_files` does the same in the suite, with the vendor check.
- Each installed tool with `origin` at `https://nowhere.example/team/r.git`. Every line names the file,
  `.vendored/pkg/<package>/hosts/nowhere.example.py`:

| Command | Exit | It begins |
|---|---|---|
| `git-cicd start x` | 1 | `git-cicd start: no host adapter for nowhere.example: …` |
| `git-semver release` | 1 | `error: no host adapter for nowhere.example: …`, and nothing is tagged |
| `git-docs publish` | 2 | `git-docs: publish: no host adapter for nowhere.example: …` |
| `.vendored/install all --pr` | 2 | `error: --pr: no host adapter for nowhere.example: …` |
| `.vendored/remove git-docs --pr` | 2 | the same |

## Found and left

- **A run on an instance of its own** has a `GITHUB_TOKEN` for that instance, and `install` offers it to a public vendor on
  github.com too, since the variable's name does not say whose it is. github.com refuses it and the read is made again
  without. `GITHUB_SERVER_URL` would tell; it was left because the same function names the tokens to hide.
- **An instance on a port of its own**: the API is asked at the host's name, without the port.
- **`--config` of git-cicd** is followed for `host` by `report` alone; `start` and the commands of a run read the config at its
  usual place, since they take no `--config`.
- **The 28 helpers** of one name and different behaviour that gcd-b789 lists are as they were, `default_branch` aside.

## Tests that changed

- **Fixtures of git-vendored** use local repositories as vendors and origins. They now say that those stand for github.com
  (`conftest.py`), and a test of a host as it is asks for `hosts_as_they_are`.
- **Tests that publish or report** gave an origin on a made-up host, or none, and expected GitHub's form. They have a github.com
  address, which git sends to a local repository.
- **git-semver's bump in a repository whose origin is a path** is made as git-semver, not as GitHub's bot.
- **`git-vendored/ci/check-install.sh`**: the scratch origin of its removal has a host's address, which a pull request needs.
