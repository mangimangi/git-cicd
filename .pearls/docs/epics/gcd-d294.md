# What a test run costs: pytest in parallel in the three packages; the install check's second pass

Decided with the owner, 2026-12-22 (roadmap "What a test run costs").

## Measured (2026-12-22, `main` 77bbf9a, pytest only, no coverage, 4 cores)

| Package | Tests | Serial | `-n 4` |
|---|---|---|---|
| git-cicd | 1,434 | 229s | 85s |
| git-vendored | 1,479 | 173s | 57s, one failure: `tests/test_check_vendor_contract.py::TestValidateEndToEnd::test_compliant_repo_passes_all_eight` |
| git-semver | 538 | 88s | 34s |

Time is spread evenly (git-cicd: 5 of 224 seconds in tests longer than one second): there are no few slow tests to fix. Not measured: coverage's share, bats (about 100s in git-vendored on 2026-12-10), `check-install` (102s; 13 network cases run twice, once anonymous and once with a token), `check-upgrade` (61s).

## Required

1. Each package's `ci/test.sh` runs pytest in parallel when the worker plugin is installed, serially with one line saying so when it is not; `ci/setup.sh` installs it as a test-only dependency. The tools themselves gain no dependency. Coverage still measures subprocesses and the per-file thresholds still hold under parallel runs.
2. Every test passes in parallel, repeatedly (run the parallel suite at least three times). Fix what a test shares with another (the failing one above first: find what it shares); do not mark tests serial unless the reason is stated beside the mark.
3. Measure before and after on the pull request's own CI and state the figures in the pull request: per package, pytest, bats, and the whole `test` job.
4. bats: measure; run files in parallel if bats and the tests allow it safely; otherwise say why not.
5. `check-install`: measure what the second (token) pass costs and proves. Propose in the pull request, with the figures, which cases need a token to prove something; change the job only where a case is plainly identical in both passes. Do not drop a case that proves something.
6. The source check (headache `source-check-verify-red-after-template-header-change`, 2026-12-22): `git-cicd/git-cicd check --setup` runs the whole suite, so AGENTS.md's advice to run `--setup` and then `--job test` runs it twice. Make the documented way to check a change from source run the suite once (correct AGENTS.md; change the tool only if `--setup` plainly does more than its help says). Say in AGENTS.md that from source `verify` reports a mismatch after a template change until the next `update-vendored`, and that the installed `verify` is the one that counts.

No product behaviour changes. No release unless a shipped file changed (a `ci/` script that ships counts).

## How to work

About three issues. Build them yourself, one after another: no background agents, no worktrees; nothing under `.claude/` is committed. This unit is about the full suites, so running them is the work; still run a package's suite, not all three, while changing that package.

If a change would rewrite this repository's own workflows, regenerate them with the installed tool (`.vendored/pkg/git-cicd/git-cicd generate`), never from source.
