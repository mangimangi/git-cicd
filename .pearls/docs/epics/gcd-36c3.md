# git-host's work becomes git-cicd's: the workspace

> Unit B5 of plan `git-dev-f30c` (the owner's planning workspace `mangimangi/git-dev`, private). Decided by the owner on 2026-11-29 and confirmed on 2026-12-10 ("let's migrate git host before consumers"). Facts below were read at git-host `main` (0.1.2) and this repository's `main` after it moved to its own packages; re-check before use.

## Problem

git-host is a separate tool and repository with one command, `git-host check`: it gathers what each installed tool requires of the place a repository is hosted (`git-host.requires.json` files), joins that with an owner's policy for a set of repositories (`git-host.json`), reads each fact from the host, and reports what differs. About a third of it is a reader for one platform. git-cicd talks to the same platform with its own client (for `git-cicd start`) and its own token names. Two tools hold one idea: "the repositories an owner manages, and what must be true of them where they are hosted".

git-host is being retired (its repository archived). This unit gives git-cicd what git-host does, so that nothing needs git-host.

## The rules this unit is held to

The fifteen rules in `AGENTS.md`. No behaviour, name or interface changes beyond what is stated here. Tests build the world they describe (no network, no token; a host is a stand-in built in the test). Read how git-host does a thing before moving it. Never edit a file under `.vendored/`. When this document is silent or a boundary is unclear, stop and ask (`madp stop "<question>"`).

Nothing here is for consumers on old versions; add no compatibility path except where an entry names one.

## How to work

While working, run the tests for what you changed. Run `ci/test.sh` for the package once before pushing. Do not run `real-install` or the upgrade check locally.

## Decided by the owner (do not reopen)

1. The file is `git-cicd.workspace.json` at the workspace repository's root. Its content is `git-host.json` format 1, unchanged in meaning: `repositories` (name to `{"url": ...}`), `requirements` (path globs where installed tools' requirement files are found), `policy` (the owner's statements, each optionally scoped with `repositories`). The fifteen facts, the statement keys, `exactly`, the scoping rule and "facts are only added within a format" are kept as git-host's README states them.
2. The commands are `git-cicd workspace check [--file PATH] [--json]` and `git-cicd workspace list [--file PATH] [--json]`.
3. The requirement files keep their name, `git-host.requires.json` ("git host" reads as the place a repository is hosted). No rename.
4. The token that reads the host is `CICD_READ_TOKEN`. `GIT_HOST_TOKEN` is not read.
5. The shipped job is named `check-host` (display name "Check Host").
6. The update fan-out (`update-vendored-workspace`) is git-vendored's and is a later unit; this unit only provides `workspace list` for it.

## What ships

- `git-cicd workspace check` and `workspace list`
  - issue: gcd-36c3.1
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-cicd/git-cicd`, `git-cicd/tests/`, `git-cicd/README.md`, `git-cicd/docs/`
  - shape: `workspace check` does what `git-host check` 0.1.2 does, with the same report, the same exit codes (0, 1, 2, 3 as git-host's README states them) and the same `--json` object: it reads the workspace file, gathers each repository's requirement files through git, joins them with the policy, reads each fact from the host, and reports met, differs, conflict, unknown per repository and statement. It only reads. The fix of git-host 0.1.1 comes with it (a fact readable without a token is not unknown under a weaker token). `workspace list` prints the repositories, name and URL, one per line, or as JSON. With no `--file`, both read `git-cicd.workspace.json` at the root of the checkout they run in; a missing file is a named error. Code is moved from `mangimangi/git-host` `main` (clone it read-only outside this repository), not rewritten: bring each function with its tests, renaming only what the decisions above rename. git-host's tests come across with it, each still proving what it proved.
  - acceptance criteria: every test of git-host 0.1.2 has a counterpart here that passes (state both counts; list any test not carried, with its reason); `workspace check` against a stand-in host in a test gives byte for byte the report git-host 0.1.2 gives for the same policy and facts, apart from the tool's name and the file's name (a test that runs both, taking git-host's script from the read-only clone, or compares against outputs recorded from it and committed as fixtures: say which); `workspace list` round-trips the file's repositories; `--help` for both, with `FILES` and `EXIT STATUS`.

- One platform section
  - issue: gcd-36c3.2
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-cicd/git-cicd` (the section that starts a manual run, `GITHUB_API`; the reader moved in), tests
  - shape: everything in `git-cicd` that only one platform knows sits in one delimited section: what is there today for starting a run, and git-host's reader (one function per host fact, read requests only). One client for the platform's API, one place that reads a token, one way a request failure is reported. The rest of `git-cicd` calls that section through named functions and never builds a platform URL itself. Do not move the workflow templates or the code that writes runner output: that is a later item.
  - acceptance criteria: a test that fails if a platform host name, API path or token variable name appears in `git-cicd/git-cicd` outside the section (written the way the repository's existing structure tests are); `git-cicd start` behaves as before (its tests pass unchanged).

- A shipped `check-host` job
  - issue: gcd-36c3.3
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: a jobs file shipped by the package (`git-cicd/templates/jobs.json`, installed as `.vendored/pkg/git-cicd/jobs.json` by `git-cicd/install.sh`, the way git-vendored ships its jobs), `git-cicd/README.md`, install tests
  - shape: the file defines one job, `check-host`: weekly on a schedule and by hand, on the default branch, declaring `CICD_READ_TOKEN`, step `.vendored/pkg/git-cicd/git-cicd workspace check`. A workspace takes it with an `include` line whose limit allows `CICD_READ_TOKEN`; a repository that includes nothing never sees it. Follow exactly how git-vendored's shipped jobs are written, limited and included; if including a job from git-cicd's own package needs something `include` does not do today, stop and say what.
  - acceptance criteria: an install test shows the file installed and listed in the manifest; a test with a scratch config that includes it shows `git-cicd decide --trigger cron` choosing the job and `git-cicd verify` passing; without the include nothing changes for a repository (existing tests unchanged).

- The token and the documents
  - issue: gcd-36c3.4
  - vehicle: type: issue
  - source repo: git-cicd
  - target repo: git-cicd
  - affected surface: `git-cicd/README.md`, the root `README.md`, `AGENTS.md`, `git-cicd/CHANGELOG.md`, `git-vendored/README.md` and `git-semver/README.md` where they mention git-host, `.pearls/docs/`
  - shape: the README has a section "A workspace" (the file, the two commands, the job, what `CICD_READ_TOKEN` must be allowed to read, carried over from git-host's "Token permissions") and says the requirement files are read by `git-cicd workspace check`. Every mention of git-host as a tool, in all three packages' documents, becomes git-cicd's workspace check; the requirement file's name stays. git-host's two kept documents are copied into this repository's `.pearls/docs/` (`headaches/mark-issue-implemented-push-no-upstream.md`, `ideas/github-adapter-silent-edge-cases.md`), with `git-host-` before the name only where one of that name exists. The changelog entry says what someone using git-host does: rename `git-host.json` to `git-cicd.workspace.json`, include `check-host`, give the job `CICD_READ_TOKEN`, remove git-host.
  - acceptance criteria: every path and command the documents name exists at the commit; `grep -rn "git-host" --include=*.md` over the three packages shows only the requirement file's name and the changelogs' history.

The `git-cicd` component is raised by a minor (0.7.0); `git-vendored` and `git-semver` by a patch only if a file in their `files` changed.

## Acceptance criteria

- Every entry's criteria hold. No test is skipped or loosened.
- On the pull request: `Verdict / git-cicd:verdict` is success with `test`, `real-install`, `vendor-check` and `upgrade-check` among the jobs that ran.

## Out of scope

- Any change in `mangimangi/git-host` or `mangimangi/git-dev` (git-dev takes the file and the job in a later unit); removing git-host anywhere; the upgrade check's baselines.
- `update-vendored-workspace`; the other agreed renames; applying anything to a host (the check reports and never applies).
- A second platform.

## Issues

| Issue | Entry | Blocked by |
|---|---|---|
| gcd-36c3.1 | `git-cicd workspace check` and `workspace list` (code and tests moved from git-host 0.1.2; raises git-cicd to 0.7.0) | |
| gcd-36c3.2 | One platform section (start and the host-fact reader: one client, one token reader, one failure report; structure test) | gcd-36c3.1 |
| gcd-36c3.3 | A shipped `check-host` job (`git-cicd/templates/jobs.json`, installed as `.vendored/pkg/git-cicd/jobs.json`) | gcd-36c3.1 |
| gcd-36c3.4 | The token and the documents (README "A workspace", git-host mentions in all three packages, changelog, two copied pearls docs) | gcd-36c3.1, gcd-36c3.3 |

## Refinement decisions

- Four issues, one per entry of "What ships", in the order the doc gives (gcd-36c3.1-.4). Reason: each entry is its own vehicle with its own criteria; .2-.4 need the moved code of .1.
- gcd-36c3.1 brings git-host's GitHub reader into `git-cicd/git-cicd` in a delimited section of its own beside the start section, adjusting only the "one BEGIN runner adapter" count of `test_the_platform_occurs_only_in_the_adapter_section`; merging into one section is gcd-36c3.2. Reason: moved, not rewritten, then unified in the entry that asks for it.
- gcd-36c3.1: the commands take only `--file` and `--json`; git-host's `--repository NAME` is not carried and its tests are listed as not carried. Reason: owner decision 2 states the interface, and the doc allows no interface beyond what it states.
- gcd-36c3.1: the byte-for-byte comparison uses outputs recorded from git-host 0.1.2 and committed as fixtures, not git-host's script run from the clone. Reason: rule 13, the suite must not depend on a clone outside the repository.
- gcd-36c3.1: tests not carried: `test_readme.py` (git-host's README), `test_vendored_registries.py` (git-host's own registries), `test_network_guard.py` (git-cicd's conftest has the same guard), `tests/bats/*` (git-host's installer and CI). Reason: they prove things of git-host's repository that do not come across.
- gcd-36c3.1: git-cicd is raised by a minor to 0.7.0 in the first issue; .2-.4 add to that changelog entry without another raise. Reason: one release for the unit, as the doc states.
- gcd-36c3.1: with no `--file` outside a git checkout, exit 2 asking for `--file`. Reason: the default is "the root of the checkout they run in", which then does not exist.
- gcd-36c3.2: the merged section gets one banner naming both acts (e.g. `platform adapter: GitHub`), and the structure test moves from `test_start.py` to `git-cicd/tests/test_platform_section.py`, extended with the reader's API paths and token reads. Reason: one section, one count; the existing structure test is the pattern the doc names.
- gcd-36c3.3: the step is written in array form `[".vendored/pkg/git-cicd/git-cicd", "workspace", "check"]`. Reason: `_validate_step` refuses a string step with whitespace; `include` needs nothing new.
- gcd-36c3.3: `"branches": ["main"]`, schedule `"0 6 * * 1"`, manual runs allowed by default. Reason: as git-vendored's shipped jobs write the default branch; the doc says weekly and names no time.
- gcd-36c3.3: `git-cicd/templates/jobs.json` is added to `files` of the component `git-cicd` in `.vendored/configs/git-semver.json`; this repository's own config does not include `check-host`. Reason: a shipped file is released with the package; this repository is not a workspace (git-dev takes the job later).
- gcd-36c3.4: `git-vendored` and `git-semver` are raised by a patch, since their `README.md` are in their `files`. Reason: the doc's rule for the two components, and `version-check`.
- gcd-36c3.4: AGENTS.md's "beside git-dev and git-host" stays, archived/other `.pearls/docs/` are not rewritten, and changelog history stays. Reason: they describe what is installed today or history; removing git-host anywhere is out of scope.
- gcd-36c3.4: the two copied documents keep their names (no `git-host-` prefix). Reason: no file of either name existed in `.pearls/docs/` at refinement.
