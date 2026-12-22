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

## Issues

- **gcd-d294.1** — Run pytest in parallel in the three packages (pytest-xdist), every test passing in parallel: Required items 1, 2 and 3 (pytest). Covers the three setup scripts, the three test paths (`ci/test.sh` `pytest_suite`, `git-vendored/ci/test.sh`, `git-semver/ci/test.sh`), coverage under xdist, the fix of `test_compliant_repo_passes_all_eight` (its `_tmp_entries`/`_no_tmp_left` list the shared `tempfile.gettempdir()`), three green parallel runs, and before/after figures.
- **gcd-d294.2** — Measure bats and the check-install token pass; run bats files in parallel where safe: Required items 3 (bats), 4 and 5. Blocked by gcd-d294.1.
- **gcd-d294.3** — AGENTS.md: check a change from source with one suite run; say the source verify mismatches after a template change: Required item 6.

## Refinement decisions

- Three issues in the existing epic gcd-d294 (gcd-d294.1, .2, .3), as the doc's "about three issues"; gcd-d294.2 is blocked by gcd-d294.1 because both change the same `ci/test.sh` scripts and its "after" figures build on parallel pytest.
- gcd-d294.1: the worker plugin is pytest-xdist run with `-n auto`, so no core count is written into a script (on the 4-core runners measured it is 4).
- gcd-d294.1: a missing xdist is never a failure, in CI or locally: one line, then serial (the doc's item 1), unlike a missing pytest-cov.
- gcd-d294.1: `ci/tests/` (the `ci/check-upgrade` suite) runs in parallel too, because it goes through the same `pytest_suite` function as git-cicd, and splitting the function would add a branch for no gain.
- gcd-d294.1: the failing test's likely cause is that its leak check reads the shared system temp dir. The fix gives the test its own temp dir and keeps the leak check's meaning; the implementer confirms this by reading first (rule 15).
- gcd-d294.1, gcd-d294.2: no release. `ci/` scripts, `tests/` and `pyproject.toml` are in no component's `files` in `.vendored/configs/git-semver.json`. A package is bumped only if a test fix forces a change to a shipped file.
- gcd-d294.2: bats runs in parallel only when GNU parallel (which `bats --jobs` needs) is on PATH; setup scripts do not install it, because it is a system package and not a pinned, verified tarball like bats itself. Within-file parallelism stays off unless a file is shown safe. If runners lack GNU parallel, the PR says so with the figures (the doc's "otherwise say why not").
- gcd-d294.2: check-install keeps one timing line per case and pass in its output, so the measurement repeats on every run, and the per-case table (anonymous seconds, token seconds, what the token proves) is the PR's proposal. Only plainly identical cases are reduced to one pass.
- gcd-d294.3: docs only, no tool change. `check --setup` does what its help says (run setup scripts, then the needed jobs), so the double run comes from AGENTS.md's instructions, not from the tool.
- gcd-d294.3: AGENTS.md's `git-cicd/git-cicd generate` instruction is corrected to `.vendored/pkg/git-cicd/git-cicd generate` in the same issue. It is the same source-versus-installed mismatch, and the doc's "How to work" already requires the installed generate.
