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

## Measured while implementing (2026-12-22, local, 4 cores; for the pull request)

These figures come from the implementation container, not from the pull request's CI. The CI
figures (before: `main`; after: this branch) still have to be read from the pull request's own
`test` and `check-install` runs. check-install now prints a `check-install: time: ...` line for
each case in each run, and a total for each run, so every CI run shows them.

### pytest (gcd-d294.1)

| Package | Tests | Serial, no coverage (planning, `main` 77bbf9a) | `-n auto`, no coverage, 3 runs | `-n auto` under coverage, in the `test` job |
|---|---|---|---|---|
| git-cicd | 1,483 | 229s | 64s, 54s, 53s | 88s |
| git-vendored | 1,505 | 173s (1 failure in parallel) | 104s, 96s, 111s (after the fix) | 250s |
| git-semver | 538 | 88s | 14s, 15s, 15s | 19s |
| ci/tests (check-upgrade) | 163 | not measured | 83s, 83s, 81s | 90s |

Whole `test` job (`git-cicd/git-cicd check --job test`): 963s with parallel pytest and serial bats; 697s with bats in parallel too (gcd-d294.2). Every gate at 100%.

### bats (gcd-d294.2)

| Package | Serial | Files in parallel (`--jobs 4 --no-parallelize-within-files`) | Files and tests within them (`--jobs 4`), 3 runs |
|---|---|---|---|
| git-cicd | 29s | 17s, 17s | 13s, 13s, 13s |
| git-vendored | 538s (ci-check-install.bats alone: 417s) | 471s | 182s, 190s, 180s (ci-check-install.bats alone: 149s, 133s, 133s) |
| git-semver | 7s | 3s | 14s, 13s, 12s |

Chosen: git-cicd and git-vendored split within files too (every test has its own
`BATS_TEST_TMPDIR` directories and only reads the checkout; three runs green); git-semver files
only (splitting its short files is slower). git-semver's `sandbox` built its shared
`$BATS_RUN_TMPDIR/sysbin` with `ln -sf` on every test, which leaves a moment with no link: it is
now built once and moved into place in one rename. bats `--jobs` needs GNU parallel; setup does
not install it; without it (or with one core) the tests run one after another and one line says
so. Whether the runners have GNU parallel is shown by the pull request's own run (rule 14).

### check-install: what the token run costs and proves (gcd-d294.2)

Anonymous seconds measured locally; upgrade, unreadable and the three regenerate cases need the
commit under test on GitHub, so they are measured only on CI. The token run cannot be measured
here (no real `CICD_WRITE_TOKEN`); CI prints it per case.

| Case | Anonymous (local) | Token | What the token run proves |
|---|---|---|---|
| install | 8s | CI | git-semver read from GitHub through the installer's token header (the update-vendored path; v0.0.32 failed there) |
| labelled | 4s | CI | git-vendored's tags and labels read with the header |
| override | 3s | CI | `git ls-remote` and the install at a commit with the header |
| remove | 4s | CI | git-semver installed with the header (the `--pr` part uses its own fake token either way) |
| registry | 4s | CI | git-semver installed with the header |
| upgrade | CI | CI | the handover reading this repository with the header |
| first | 12s | CI | the handover from 0.1.0 reading git-vendored with the header |
| unreadable | CI | CI | a repository that cannot be read, read with a header |
| regenerate, -old-limit, -control | CI | CI | releases cloned and this repository read at a commit with the header |
| manifest-drop | 3s | CI | the `git-vendored` handover reading this repository with the header |
| registry-protected | 5s | CI | `install git-vendored --force` reading this repository with the header |
| move, move-config-registry | 15s, 16s | CI | the old repositories' releases read with the header |
| package, package-labelled, package-override, package-bare | 1s each | 1s each (bogus token) | nothing: file:// vendors, no handover. Anonymous run only |
| refused-header | 1s | 1s (bogus token) | nothing: it sets its own placeholder tokens over GH_TOKEN and reads loopback HTTP. Anonymous run only |
| workspace | 0s | 1s (bogus token) | nothing: file:// repositories, and its step reads CICD_READ_TOKEN, never GH_TOKEN. Anonymous run only |

The six cases left out of the token run printed the same output in both runs with a bogus
`GH_TOKEN` (scratch paths and ports aside), and with that token any GitHub read would have
failed. Leaving them out saves about 6s locally. The rest of the token run proves reads that use
the token, so it stays.
