# gcd-b0a4: git-cicd, a missing adapter is named for what it is

The record of gcd-b0a4. Version: git-cicd 0.21.1. `<dir>` is the directory of the `git-cicd` file; the messages print it in
full.

Every string of `git-cicd/git-cicd`, `runners/github-actions.py` and `hosts/github.com.py` that holds "runner", "host" or
"adapter" was read; they were listed from the syntax tree, so none is missed for being split over lines. The words are used
as `git-cicd/docs/platforms.md` defines them: the runner runs the jobs, the host is where the repository lives.

## Changed

Exit is what the command ends with, as `docs/cli.md` states it. No exit status of the code changed.

| # | Where | Before | After | Exit |
|---|---|---|---|---|
| 1 | `start`, no adapter for the address | `git-cicd has no runner adapter for github.com, so it cannot start a run in <url> (it can for: )` | `no host adapter for github.com: <dir>/hosts/github.com.py does not exist (no host adapter is installed), so git-cicd cannot start a run in <url>`; with others there, `(installed: <names>)` | 1 |
| 2 | `post-status`, `wait-turn`, `read-role`, no adapter for the run's host | `no host adapter for https://github.com/o/r` | `no host adapter for github.com: <dir>/hosts/github.com.py does not exist (...)`, as in 1 | 1 |
| 3 | the same three, the run's address names no host | `no host adapter for nowhere/o/r` | `the run's repository nowhere/o/r names no host (expected https://<host>/<path>)` | 1 |
| 4 | `workspace check`, reason of an unknown fact, no adapter for the host | `no host adapter for git.example` | `no host adapter for git.example: <dir>/hosts/git.example.py does not exist (...)`, as in 1 | 3, or 1 when a difference is found too |
| 5 | `workspace check`, reason of an unknown fact, the address names no host | `no host adapter for file:///srv/r` | `file:///srv/r names no host, so no host adapter can read its facts` | as 4 |
| 6 | loader, a name without a file | `no runner adapter 'x' is installed (installed: github-actions)` | `no runner adapter 'x' is installed in <dir>/runners (installed: github-actions)` | 2 |
| 7 | `start`, the host answered without a link | `(the runner gave no link to the run)` | `(the host gave no link to the run)` | 0, no refusal |
| 8 | `check --any-target`, note | `this verdict is not the host's for target <t>` | `this verdict is not the runner's for target <t>` | the verdict's |
| 9 | `check --force`, note | `this verdict is not the one the host would compute` | `this verdict is not the one the runner would compute` | the verdict's |
| 10 | `check --help`, `--any-target` | `decide the rest as the host does` | `decide the rest as the runner does` | 0 |
| 11 | EXIT STATUS of every `--help` | see "Exit statuses" | see "Exit statuses" | 0 |

3 and 5: an address without a host is not missing an adapter, so the message names what is missing, the host. In 5 the
address is now shown without credentials, as in `start`.

## Exit statuses: the document moved

The code ended each refusal below as `platforms.md` says. `docs/cli.md`, which is the `--help` text, was silent about 2 for
an adapter: it named only the config and the command line. So the document moved, and no code.

| Refusal | Commands | Exit | `docs/cli.md` before | Now |
|---|---|---|---|---|
| the runner adapter is missing, broken or one of several | every command, `--help` too | 2 | silent | `the runner adapter is missing, broken or not the only one` |
| no host adapter for the address, or no host in it | `start` | 1 | `it could not be started` | the same |
| the same | `post-status` | 1 | `a status could not be set` | the same |
| the same | `wait-turn` | 1 | `the runs could not be read` | the same |
| the same | `read-role` | 1 | `it could not be read` | the same |
| the same | `workspace check` | 3, or 1 with a difference | `facts were unknown and nothing else was found` | the same |
| the address's host adapter is broken | `start`, `post-status`, `wait-turn`, `read-role`, `workspace check` | 2 | silent | `the host adapter is broken`; `a host adapter is broken` |
| no host adapter at all, or the one used is broken | `report --verdict-out` | 2 | silent | `with --verdict-out, no host adapter is installed or the one used is broken` |

`docs/platforms.md`, `docs/workspace.md`, `docs/check-locally.md` and `docs/start.md` say the same.

## Read and left as they are

Refusals about an adapter (all exit 2, the last one an unknown fact):

| Where | Message | Why it stays |
|---|---|---|
| `runner_adapter` | `one runner adapter must be installed in <dir>/runners (installed: none)`, or the names of several | names the thing, the place, and "none" in words |
| `host_adapter`, the fallback to the first host | `no host adapter is installed in <dir>/hosts` | the same. The fallback itself says nothing, and only `report` reaches this |
| `load_adapter` | `the <kind> adapter <path> cannot be loaded: <type>: <why>` | names the file |
| `load_adapter` | `the <kind> adapter <path> has no mapping ADAPTER` | the same |
| `load_adapter` | `the <kind> adapter <path> lacks <f>; has <f>, which the interface does not name; has <f>, which is not a function` | the same |
| `generated_files` | `cannot read the workflow template <path>: <why>` | names the file of the runner's that is missing |
| `read_fact` | `the host adapter failed: <why>` (exit 3 or 1) | an adapter that is there and failed |

Other messages of the core:

| Where | Message | Exit |
|---|---|---|
| `start` | `<url> names no host: start needs the URL of a hosted repository (https://<host>/<path> or <host>:<path>)` | 1 |
| `post-status`, `wait-turn`, `read-role` | `this is not a run (<variables> say which)`, `<token> is not set` | 1 |
| the report | `its own runner job`: where a job ran | the verdict's |
| `workspace`, the fact `ci.may_open_change_requests` | `the CI runner's own token may open change requests` | none |
| `--help` of `git-cicd` | `what a run asked of the host`: exit code 1 | 0 |
| `--help` of `run-jobs` | `each job runs in a runner job of its own` | 0 |
| `--help` of `post-status`, `wait-turn`, `read-role` | `the host is asked with the run's own token` | 0 |
| `--help` of `workspace` and its commands | `where each repository's host differs`, `read the host's facts`, `nothing to any repository or host`, `what an installed tool requires of the host`, `where they are hosted` | 0 |

`runners/github-actions.py`: "runner" is the machine label or a runner job in each, and none is about an adapter.

| Message | Exit |
|---|---|
| `runner must be a runner label (...)` | 2, the config is invalid |
| `runner_jobs must be single (... in the runner job that decides) or per-job (a runner job for each job)` | 2 |
| `job <name>: ... in the row name of the job's own runner job (<why>)`, where why may be `runner_jobs is per-job` | 2 |
| `jobs <names>: their runner jobs on <trigger> would both have the id <id>` | 2 |

`hosts/github.com.py`: "host" is GitHub in each, and `github.com` is named where the message has it.

| Message | Exit |
|---|---|
| `start`: `github.com/<path> is not a repository URL`, `github.com did not accept the token`, `github.com refused to start <job>`, `github.com answered HTTP <n> when asked to start <job>`, with `(github.com said: <message>)` | 1 |
| `post-status`, `wait-turn`, `read-role`: `could not reach <host>: <why>`, `<host> answered HTTP <n> (<host> said: <message>)`, `github.com's answer is not JSON`, `... is not a list`, `... names no permission` | 1 (the first also for `start`) |
| `workspace check`: `the host could not be reached reading <what>: <why>`, `the host answered HTTP <n> reading <what>`, `the host's answer reading <what> is not JSON`, `... has no list`, `... is not an object` | 3, or 1 with a difference |
| `workspace check`: `<setting> is not in the host's answer` (visibility, `can_approve_pull_request_reviews`, `enabled`), `the host did not show <settings>: ...` | the same |
| `workspace check`: `the host adapter cannot read <fact>`: the adapter is there and lacks the fact | the same |

No message prints an empty list or `None`: the lists that can be empty are those of 1, 2, 4, 6 and of `runner_adapter`, and
each says so in words.

## Tests

In `git-cicd/tests/test_adapters.py`, on a scratch install, with the tool run as a command:

| Test | Shows |
|---|---|
| `test_start_without_the_hosts_adapter` | 1, with `hosts/github.com.py` absent, alone and with another host's file there |
| `test_a_step_without_the_hosts_adapter` | 2 and 3, for each of the three commands, the file absent |
| `test_workspace_check_without_the_hosts_adapter` | 4 and 5, the file absent |
| `test_report_without_any_host_adapter`, `test_no_adapter_is_installed` | the two unchanged refusals with none installed, exit 2 |
| `test_a_broken_host_adapter_is_a_usage_failure` | 2 for a broken host adapter |
| `test_a_name_without_a_file` | 6, by the loader; no command passes it a name that is not installed |

7 is `test_no_run_link_when_the_host_gives_none` (`test_start.py`); 8 and 9 are in `test_check.py`; 10 and 11 are
`docs/cli.md`, compared with each `--help` by `test_cli_md.py`.

`test_workspace_recorded.py` compares with a recording of git-host 0.1.2, which has message 4 as it was. The recording is
unedited; the test replaces that reason, as it does the tool's name.
