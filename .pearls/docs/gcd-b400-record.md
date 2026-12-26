# gcd-b400: one way to hand a token to git, and to keep it out of printed text

The record of gcd-b400. Versions: git-cicd 0.30.1, git-vendored 0.17.1, git-semver 0.16.1, git-docs 0.6.1. "Before" is
the target branch, 49fa453.

## What is hidden

`shared/common.py`: `token_forms(tokens, credentials)` makes the strings to hide, `redact(text, forms)` hides them.

- **The value**, each line of it, and it without the white space around it. A bearer header holds the value.
- **Its basic header**, for each `user:password` form the caller gives: a host's `credentials` function, and in git-cicd
  the user `git-cicd` its askpass script answers with. `redact` names no host.
- **Each of these percent-encoded**, any of the characters, in upper or lower case.
- **The credentials of any address in the text**, also of a token the process does not hold: `user:password@`, and a user
  alone over http(s), where it may be a token. A user alone over ssh is a login name (`ssh://git@…`) and stays.
- **Overlapping forms are hidden as one**, so no part of the longer is left. The earlier ones replaced one after another.
- **The shortest value hidden has three characters.** One or two are in nearly every line: stars in their place destroy
  the text and hide nothing. From three on everything is hidden as before (an existing test has a token of three). The
  header form of a short value is long, and is hidden.

Each program hides every token it can hold, not only the one in use: `CICD_WRITE_TOKEN`, `CICD_READ_TOKEN`, and the
host's or runner's own (`GITHUB_TOKEN`, `GH_TOKEN` as their adapters name them; `update-vendored-workspace` has the
first two only). A program's `hide(text)` is `redact` with these; it takes nothing out itself. A test
(`test_no_program_takes_a_token_out_of_a_text_itself`) fails when one does.

**All a program prints goes through its `hide`.** `hide_output` in `shared/common.py` is the first call of every program
when it is run: it puts `hide` before stdout and stderr. This is the guard for a place nobody listed, and the only way
for the lines Python prints itself: argparse's, and a traceback. The places below hide on their own as well, for a text
that is raised, cut, or written to a file or a host. A test (`test_every_program_hides_what_it_prints_first`) fails for
a program without the call. What a child process writes to the terminal itself does not pass it (below).

What the earlier ones covered, and nothing of it is lost:

| Before | Hid | Missed |
|---|---|---|
| git-cicd `redact` | the values of the two secrets and the runner's | headers, percent-encoded, addresses |
| git-cicd `scrub` | the value of `CICD_READ_TOKEN` | the same, and every other token |
| git-semver `redact` | one token, its header for the remote's host | percent-encoded, addresses, other tokens |
| `update-vendored-workspace` `scrub` | two tokens, their headers | percent-encoded, addresses |
| `install` `_scrub` | one token, its header for every host; spaces around the text | percent-encoded, addresses, other tokens |
| `ci/check-upgrade` `Printer.redact` | the values of four | headers, percent-encoded, addresses |
| git-docs `said`, a sixth | one token, its header, credentials of addresses | percent-encoded, other tokens |

The spaces `_scrub` took off are taken off where its callers need it. git-docs's took a lone ssh user off too; that is
the one thing now shown that was not, and it is no secret.

## The places

"nothing" in the second column is a finding: the place could print a token in every form. "value" is that of the token in
use or of the ones named above. What a place missed is the third column, beside what its function missed (above). The
tests are `tests/test_tokens_hidden.py` of each package, and `ci/tests/test_units.py`; each fails when `redact` hides
nothing.

### git-cicd

| Place | Before | Missed |
|---|---|---|
| a job's output in the log (`_run_script`) | nothing | every form |
| a job's output in the report and `--result` | `redact` | headers, percent-encoded, addresses |
| a job that cannot be started, in the log and its result (`run_jobs`, `not_run_result`); git's message for a cron run's worktree | nothing | every form |
| `git diff` and `git ls-files` that fail (`changed_files`, `tracked_files`) | nothing | every form |
| `start`: the default branch cannot be read | basic header; then the value | percent-encoded; a value with `/` in the address |
| `start`: an address without a host or an adapter, given or origin's (`start_run`) | `shown_url` only | every form but the credentials of a plain address |
| `workspace check`: an address without a host (`adapter_for`) | `shown_url`, and `scrub` in the report | the same |
| `start`: why the host did not start it | value | headers, percent-encoded, addresses |
| `start`: the line with the run's link | nothing | every form |
| a token that is no header (`http_send`) | nothing: a traceback with the value | the value |
| an answer of the host that is cut (`_github_message`) | nothing before the cut | the first part of the value |
| `GitHub.said`, a reason of the reader, cut | value of the token in use | headers, percent-encoded |
| `workspace check`: a fact (`read_fact`), a fetch (`Fetched`), the report as text and JSON, a file that is wrong | `scrub` | headers, percent-encoded, other tokens, addresses |
| `workspace check`: a note | nothing | every form |
| `workspace list` | nothing | every form |
| `workspace list --json` | nothing | every form of a token; the credentials of an address stay (below) |
| an error of `post-status`, `wait-turn`, `read-role` (`RunError`) | `redact` | headers, percent-encoded, addresses |
| the verdict's commit status with a wrong config's errors: the file of `report --verdict-out`, and what `post-status` posts and prints | nothing, and cut | every form; the first part of one |
| an error in the config or the command line, `not inside a git repository` with git's reason included | nothing | every form |
| the summary on the run's page (`format_markdown`) | `redact`, for a job's output only | every form in a config's error, a detail, a note |
| an argument that is not known (argparse); a traceback | nothing | every form |

### git-semver

| Place | Before | Missed |
|---|---|---|
| a git command that fails (`git`), the push of a tag included | nothing | every form |
| why a bump cannot be pushed (`push_refusal`), a push that failed (`push_fix`) | `redact` | percent-encoded, addresses, other tokens |
| why there is no release page: what `gh` says | nothing | every form |
| every error, warning and notice (`say`), an error that ends a command | nothing | every form |
| the reason of a label: `labels`, as text and with `--json` | nothing | every form |
| an argument that is not known (argparse); a traceback | nothing | every form |

### git-docs

| Place | Before | Missed |
|---|---|---|
| the default branch cannot be read, a refused branch, a git command that fails (`_publish_git`) | `said`, where it is printed; when raised the basic header only, or nothing | percent-encoded; the value when raised |
| what was published | `said` | percent-encoded, other tokens |
| the build's error lines, an error in the config or the command line | nothing | every form |
| what a package's command prints (`run_command`) | nothing: it wrote to the terminal itself | every form |
| an argument that is not known (argparse); a traceback | nothing | every form |

### git-vendored

| Place | Before | Missed |
|---|---|---|
| `ls_remote`, `read_labels`, `resolve_override_ref`, `look_up_version`, `fetch_vendor`, a handover's fetch: git's message | `_scrub` | percent-encoded, other tokens; the address in the same line kept its credentials |
| a label (`label_lines`) | `_scrub` | percent-encoded, addresses, other tokens |
| every error, warning and notice (`say`) | nothing, but for a part a caller had scrubbed | every form |
| a vendor that cannot be read or is refused: its reason, also in a pull request's body | nothing | the address's credentials, every form in `install.json`'s errors |
| what is wrong with an `install.json` (`schema_errors`, cut at 60 characters; `refuse`) | nothing | every form; the first part of one |
| the details of a failed handover | `_scrub` | percent-encoded, other tokens, addresses |
| the text of a pull request (`create_pull_request`, `propose_removal`) | nothing | every form |
| the vendor's address when it is added, updated by it or releases only packages; an override not used | nothing | every form |
| a `generates` command and `git-cicd generate`: output, reason, the pull request's body; `git ls-files` | nothing | every form |
| a push that failed; a pull request that is not opened, updated or merged | `_scrub` | percent-encoded, addresses, other tokens |
| the address of the pull request | nothing | every form |
| arguments that are not known | nothing | every form |
| `remove`: a push, a pull request | `_scrub` | percent-encoded, addresses, other tokens |
| `remove`: git's `status` and `commit`, the pull request's address | nothing | every form |
| `check`: `git diff` that fails | nothing | every form |
| `check-vendor-contract`: the address, a check's detail | `_scrub`, for git's message only | the address's credentials, every form in a vendor's file |
| `update-vendored-workspace`: its lines, `workspace list`, `start` | `scrub` | percent-encoded, addresses |
| `remove`, `check`, `check-vendor-contract`: an argument that is not known (argparse); in each program a traceback | nothing | every form |
| `audit`: a path it cannot read or write, the name of a config's field, a program's error | nothing | every form |

### ci/check-upgrade

Every line goes through `Printer.line`. Before: the values. Missed: headers, percent-encoded, addresses. argparse's line
and a traceback hid nothing.

### Places that stay

- **`workspace list --json`** is what other programs fetch the addresses from, "as the file writes them". Without an
  address's credentials such a program would read another way than the file says, so they stay; a token of this process
  is hidden there too. It is the one text written past `hide_output`'s stream (`unhidden`).
- **The loader's line** without `common.py` names a path. There is no `redact` without the file. The same for the
  line of `remove`, `check` and `audit` without the installer beside them.
- **A program that writes to the terminal itself**: the installer a handover runs, the git-cicd of a cron run's
  worktree. Each hides its own, from this version on.
- **`git-vendored/ci/check-install.sh`** is a test of this repository. It prints what the installer printed.

## token_git_env

One, in `shared/common.py`: `token_git_env(key, credentials)`. `basic(credentials)` is beside it. The caller gives the
config key and the `user:password`, which are the host's.

git-cicd's and git-docs's was the same, and is the one kept. git-semver's differed; its key stays its own (its host's
`header_key`, given as `key`), and the rest is now as in the others:

| | git-semver before | Now | Why |
|---|---|---|---|
| the caller's `GIT_CONFIG_COUNT` | replaced: its entries were lost | kept, the token's after them | an address rewritten there, a proxy or a `safe.directory` is what makes the caller's git work; a header there for the same key is reset all the same |
| `GIT_CONFIG_PARAMETERS` | kept | dropped | git reads it after the count, so a parent's `-c` could add a second header |
| credential helpers, askpass | on | off | git's answer to a refused token is to tell the helper to forget its credential |
| messages | the caller's language | English | the reason is the same in every log |

The bound does not apply. This environment is only that of git-semver's own `ls-remote` and push in `check-bump`, never
that of a job's git commands; all a repository can notice is that its config is followed where it was dropped. This was
real here: this session's own environment holds three entries in `GIT_CONFIG_COUNT`. The case has a test in
`shared/tests/test_tokens.py` and in git-semver's `test_tokens_hidden.py`.

`install`'s `_auth_env` stays: it also resets headers without giving a token, and keeps git's credential helpers for the
read without the header that follows a refused one. It uses the shared `basic`.

## Findings

1. **A traceback with the token.** Python's HTTP client refuses a header with a line break, and its message quotes the
   header. Run on the target branch: `CICD_WRITE_TOKEN=$'made-up\n' git-cicd start …` ended in `ValueError: Invalid
   header value b'Bearer made-up\n'`. Now: `could not reach api.github.com: Invalid header value b'Bearer ***\n'`. The
   message has the line break escaped, so the value as stored would not be found in it; hence the value without the white
   space around it.
2. **A cut before the hiding** leaves the first part of a token. An adapter cuts the host's answer, and may use nothing of
   git-cicd: the loader gives it one function, `hide`. The programs were searched for every text that is cut: besides the
   adapter's two there are the commit status (140 characters), hidden before the adapter gets it, and a value of an
   `install.json` (60). The interface's functions are what they were, so an adapter written
   for 0.30.0 loads.
3. **A job's output in the log** was printed as it came, though the docs say that no secret is. The runner may mask it;
   a local check has no runner. Bytes that are no text pass unchanged.
4. **An address printed beside a scrubbed message** (`cannot fetch the default branch of <url>: ***`) kept its own
   credentials. The whole line is hidden now.
5. **`shown_url` is no redaction**: it takes the credentials off an address it can read. With a `/` in them it cannot, and
   what is before the `@` of `user@host:path` it leaves. Every message with it goes through `hide` too; git-cicd's
   `StartError` and `RunError` hide their text when they are made, so none can be raised with a token.
6. **Lines a program does not word.** argparse repeats an argument it does not take: `git-cicd start job <address>`, the
   address given without `--repo`, printed the address with its token. Hence `hide_output`. `audit` and `check` now read
   the installer beside them at every start, for its `hide`.
7. **A command of git-docs's packages** wrote to the terminal itself. Its output is taken and printed when it has ended.

## Tests that changed

- git-semver's two that pinned `GIT_CONFIG_COUNT=2` and the entries' numbers: they look at the entries, whatever the
  caller's environment holds, and one removes the caller's.
- The names `scrub`, `_scrub`, `_basic` and `token_git_env` in tests of git-cicd, git-docs and git-vendored; the stand-in
  hosts of git-docs and git-semver have the new function `tokens`.

## Proofs

`ci/test.sh`, each suite: git-cicd 2264, git-vendored 1349, git-semver 562, git-docs 345, ci 223 and shared 95 tests
passed, with the bats tests; every coverage gate met, `shared/common.py` at 100%. The gate of git-vendored was missed at
first: the test of `audit` without the installer ran a copy, whose lines are not counted, and left `templates/audit` at
98.63%. It now calls the script's own function, and `templates/audit` is at 100%. Before `hide_output` was added, with `redact` made to hide nothing, in
a scratch copy, every test of the four `test_tokens_hidden.py` failed but the one on git's config, which hides nothing.

`ci/check-upgrade --local`: both baselines passed. `ci/check-installed-tools.sh` passed with this change installed.
`git-vendored/ci/check-install.sh`: every case of the anonymous run passed, from GitHub at the pushed commit, without the
session's global git config, whose credential helper answers the test's proxy (gcd-b789's record says the same); there
was no token for the other run. All were run again after `hide_output` was added.
