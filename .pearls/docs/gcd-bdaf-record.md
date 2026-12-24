# gcd-bdaf: git-vendored's one host section

The record of gcd-bdaf. Version: git-vendored 0.12.0.

## Line counts

| File | Before | After |
|---|---|---|
| `git-vendored/templates/install` | 3,443 | 3,650 |
| `git-vendored/templates/remove` | 802 | 575 |
| `git-vendored/install.sh` | 400 | 298 |

`install` grew by 207 lines: the host's section is 141, the interface's comment block with `host_adapter`, `ci_host` and
`say` is 82. The rest of the file is 16 lines shorter.

## The host functions as built

A mapping of plain functions, `HOSTS["github.com"]`, between the marks "BEGIN/END host adapter: GitHub" near the top of
`templates/install`. The comment block above it lists them; a test compares the two and that each is called.

| Function | Gives |
|---|---|
| `repository_url` | the URL `owner/repo` stands for |
| `repository_name` | `owner/repo` of an address on this host, else the address |
| `credentials` | a token as the `user:password` git sends |
| `tokens` | the run's own token, and the one of the host's command line |
| `token_env` | the variables that hand a token to a command (`GH_TOKEN`) |
| `identity` | the name and email the host's CI commits with |
| `open_request` | opens a change request; its address, that there is one already, or why not |
| `update_request` | gives the open one a new title and text |
| `merge_request` | asks for auto-merge |
| `in_run` | whether this is a run of the host's CI |
| `change` | the source and target branch of the change the run is for |
| `annotation` | the line that shows an error, a warning or a notice on the run's page |
| `output` | hands values to the run's later steps |
| `words` | names for messages: the CI, the directory of its workflow files, the word in its refusal of a push for them, the two commands to type by hand |

The core picks the adapter by the address (`host_adapter`: an unknown host gets the first one registered, as in
git-cicd), and for what only a run knows by `in_run` (`ci_host`). A `why` is the host's message as it is; the core takes
the token out before printing.

## One way to say a problem

`say(level, text)`. **The annotation form is the host section's**, not a second "runner" mapping: git-vendored needs two
small functions of the runner (`annotation`, `output`) and one fact (`in_run`), and the token a run holds is the host's
in any case. In a run it prints the annotation on stdout, elsewhere `error: ...`, `warning: ...` or `notice: ...` on
stderr, after flushing stdout so that the order stays. The lines that follow an error, such as git's own message, are
printed on stdout as before.

Two lines moved within a run: "The workflows could not be regenerated" and the notice of a refused header were
annotations on stderr, and are on stdout now like all others. The runner reads both.

## What `remove` imports

The whole file `install` beside it, loaded as a module when `remove` starts (so also when it removes git-vendored
itself). It uses `say`, `host_adapter`, `write_token`, `overrides_set`, `read_registry`, `read_manifest`,
`read_manifest_version`, `read_manifest_commit`, `staged_workflow_files`, `unstage_workflow_files`, `workflows_dir`,
`regenerate_workflows`, `regeneration_note`, `push_branch`, `_push_url`, `_auth_env`, `_auth_header`, `_scrub`, and the
constants of paths and variables.

**No copy is kept.** `test_remove_pr.py` compares the code of every function of the two files. Two names occur in both:
`main`, and `load_config`, which does another thing in `remove`: it still reads the older registries (a `_vendor` block,
`config.json`) that the installer refuses, so that such a vendor can be removed as before.

Importing wrote a `__pycache__` into `.vendored/`, an uncommitted file that `remove --pr` would commit; `remove` and
`check` turn that off, and a test holds it.

## The allowlist

**Empty.** `git-vendored/tests/test_adapters.py` scans `install` outside the section, and `remove`, `check` and `audit`
whole, for `github` in any case (so `GITHUB_` too), `GH_TOKEN`, `gh` as a command, `x-access-token`, `actions/` and the
three annotation marks. An entry would be a file and a section with its reason; tests fail on one without a reason or
one that excuses nothing.

The handover needed no entry. It runs inside an older release as the whole file of that release, so it may call the
section and `say` of the same file. Its own copies of the installer's git helpers stay for the next unit.

A stand-in host carries an update, the check and a removal in the same test file.

## Behaviour that differs, beyond the issue's list

- `check` ended with "use the install-vendored workflow instead". That workflow is one of the two removed, so the line
  names the job `update-vendored` and `.vendored/install`.
- `check` reads the installer beside it also for the branches the host's CI gives (without `--base`, or without
  `CICD_SOURCE_BRANCH`) and to say a violation, before only for a changed registry. Both files are installed together;
  without the installer it fails, saying so.
- `remove --pr`, when the branch has a pull request already, says that in its own words instead of `gh`'s. It is
  reached only in a race: an existing branch is refused before.

## Still `gh`, and what replacing it would take

Three calls, all in `github_pr`: create, edit and merge of a pull request. A direct request would need: `POST
/repos/{owner}/{repo}/pulls` to open; to update, a `GET` of the open pull request by its head branch, then `PATCH`; and
for auto-merge GraphQL (`enablePullRequestAutoMerge` with the pull request's node id), since the REST interface has
none. With one function that sends a request and turns a failure into a message, as `http_send` in git-cicd's tool, that
is about 80 to 100 lines in the section and nothing outside it. The endpoints are from memory, not from a run.
