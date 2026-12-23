# gcd-ef5a: the tests that use the installed tools, with the commit under test installed

The record of gcd-ef5a, and the text of its pull request.

## What the job now proves

`check-upgrade` has a second step, `ci/check-installed-tools.sh`. It clones the checkout at the commit
under test (`$CICD_HEAD`, else `HEAD`) into a temporary directory, installs git-vendored, git-semver and
git-cicd from that commit there (`.vendored/install all` with `VENDORED_OVERRIDES`, run by the installer
the repository has now, as the update does), checks that all three manifests hold that commit, commits,
and runs there the tests that use the tools under `.vendored/`. The caller's checkout is only read.

**Why a step beside `ci/check-upgrade`, not inside it.** `ci/check-upgrade` uses the standard library and
git only and loops over baselines in made-up repositories; this step needs pytest and a copy of this
repository, once. Beside it, the step also runs alone, in seconds, on an unpushed commit and without
network: git reaches the packages' source as a copy of the checkout. The job gets a `setup`
(`ci/setup-check-upgrade.sh`: git-cicd's virtualenv, which holds what all the selected tests need).

## How the tests are chosen

By a pytest marker, `installed_tools`, that a test cannot forget: every suite's `conftest.py` loads
`ci/pytest-plugins/installed_tools.py`, which watches what each test reads and **fails a test that reads
anything under `.vendored/` but `.vendored/configs/` without the marker**, in its own `test-` job. It sees
files opened and directories listed by the test, its fixtures, its module's import or a `conftest.py`; a
command naming such a path; and any command but git started at the repository's root.
`ci/tests/test_installed_tools.py` proves each way, that every suite loads the guard, and that no bats
test (which cannot carry the marker) names the installed tools.

Its limits: it does not see a bare existence check, nor what a child of a child reads, and what a
module- or session-wide fixture reads counts for the test that set it up.

Why observed and not searched for in the text: `test_git_semver_config.py` (git-vendored) loads the
installed git-semver at import, and `test_runner.py` (git-cicd) reads the installed jobs files through
`load_config` without naming them. Neither is in gcd-b9e3's list.

Marked now, 218 tests: in git-cicd's suite `test_own_jobs.py`, `test_package_versions.py`, two tests of
`test_install.py`, three of `test_workflow.py`, one of `test_runner.py` (151); in git-semver's
`test_cicd_jobs.py` (11); in git-vendored's `test_owner_tools_automerge.py`, `test_git_cicd_config.py`,
`test_git_semver_config.py` (56); in ci's none.

## It would have caught #139

A scratch clone of this change, put back to the state before #139: the installed files from `91b2009^`
(git-vendored 0.7.7) and `git-cicd/tests/test_install.py` from `abdb2af^` (before gcd-b9e3), with the
marker added to its two tests that read the installed tools. As then, its own suite does not show it:

```
$ cat .vendored/manifests/git-vendored.version
0.7.7
$ python -m pytest tests/test_install.py -v -n 2 -m installed_tools
PASSED tests/test_install.py::test_allowed_covers_every_per_trigger_workflow
PASSED tests/test_install.py::test_add_installs_the_package_with_the_files_of_a_root_install
2 passed in 7.64s
```

The new step fails with that test's name, and with #139's error:

```
$ bash ci/check-installed-tools.sh; echo "exit $?"
ci/check-installed-tools.sh: install git-vendored git-semver git-cicd from the commit under test 4305acbe6d900b63e988a9bca1a913d83d1d0c97 into a scratch copy
...
E       AssertionError: ::error::mangimangi/git-cicd is the root of mangimangi/git-cicd, which is installed only by package. Nothing was changed. ...
FAILED tests/test_install.py::test_add_installs_the_package_with_the_files_of_a_root_install
1 failed, 150 passed in 24.86s
...
ci/check-installed-tools.sh: tests that use the installed tools fail with the commit under test installed (named above)
exit 1
```

Without the marker added, the old file fails earlier still: the guard fails its
`test_allowed_covers_every_per_trigger_workflow` in the suite `git-cicd`.

## It passes on the commit under test

This change (the implementation commit 244bcb4 and this record), in this repository:

```
$ bash ci/check-installed-tools.sh; echo "exit $?"
ci/check-installed-tools.sh: install git-vendored git-semver git-cicd from the commit under test 4b716274c3f2963e0f89af4e022d64513b871e41 into a scratch copy
ci/check-installed-tools.sh: ci: no test is marked installed_tools
ci/check-installed-tools.sh: git-cicd: the tests marked installed_tools
151 passed in 15.25s
ci/check-installed-tools.sh: git-semver: the tests marked installed_tools
11 passed in 1.86s
ci/check-installed-tools.sh: git-vendored: the tests marked installed_tools
56 passed in 3.99s
ci/check-installed-tools.sh: the tests that use the installed tools pass with the commit under test installed
exit 0
```

## The job's time

On a 4-core machine, `ci/check-upgrade` with `--local`, each part run alone. The host's own figures are the
pull request's run, not measured here.

| | Before | After |
|---|---|---|
| setup | none | 9.6 s (packages in pip's cache; a fresh machine downloads them) |
| `ci/check-upgrade` | 60.3 s | 60.3 s (unchanged) |
| `ci/check-installed-tools.sh` | none | 20.4 s |
| the job | **60 s** | **90 s** |

## The suites, the version, the rest

`ci/test.sh` was run once per suite, two at a time, before the commit. git-cicd (1956 pytest tests, 100%;
72 bats), git-semver (557, 100%; 63 bats) and ci (186, 100%; the site built) passed. git-vendored failed
one of 1522: `test_token_guard.py` runs a copy of `conftest.py` elsewhere, where the plugin was not
found. That test now names the plugin's directory. Its pytest suite, run again on the commit, passes
(1522, 99%). Of its 380 bats tests, which that fix does not touch, none failed in the first run (2 skipped); the second was
stopped by a time limit while they ran.

No version bump: `git-semver check-bump --no-fix --base origin/plan/git-dev-f30c` says "no configured
file changed" for all three packages. `.vendored/check` reports no violation; under `.vendored/` only
`configs/git-cicd.json` changes (the job's setup and second step, and `ci/pytest-plugins/**` in the
`paths` of the three package suites, which load it). The generated workflows do not change.
