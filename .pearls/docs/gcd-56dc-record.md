# gcd-56dc: one way to set up and run the tests of every package

No package's files changed, so nothing is released. No job of `.vendored/configs/git-cicd.json` changed either: none
named a deleted file. Their `paths` have `ci/*.sh`, `ci/pytest-plugins/**` and each package's directory, which is where
all that a suite reads after the change is.

## What each deleted script did, and where that is now

| Script | What it did | Now |
|---|---|---|
| `git-semver/ci/setup.sh`, `git-vendored/ci/setup.sh` | the floor from `requires-python`; that Python from `PATH`, the runner's tool cache or uv; a virtualenv | `ci/setup.sh`, which did the same for git-cicd |
| both | read the tool cache's place from `RUNNER_TOOL_CACHE` | `ci/setup.sh` reads it too; its tests need it to have a cache of their own |
| git-semver's | bats by a git clone, linked into the virtualenv | not needed: git-semver has no bats tests any more (below), and `ci/setup.sh` has the pinned npm tarball |
| git-vendored's | the same tarball, in a second cache | the copy of `ci/setup.sh` |
| git-vendored's | wrote the `.pth` hook for subprocesses | not needed: `patch` (below) |
| `git-semver/ci/test.sh`, `git-vendored/ci/test.sh` | pytest under `coverage run`, `combine`, `report` | `ci/test.sh`: pytest-cov does the three |
| git-semver's | 99% written in the script | `fail_under` in its `pyproject.toml`, which was there and is the same |
| git-vendored's | the gate for each file | `per_file_gate` in `ci/test.sh` |
| git-vendored's | listed the missing lines of a file below the floor | not needed: the report just above names them |
| git-vendored's | exported `COVERAGE_PROCESS_START` and `GIT_VENDORED_ROOT`; warned when the hook was missing and ran serially | not needed: there is no hook |
| both | failed locally without coverage or bats | the generic rule: locally a line says what was not measured or run, in CI it fails |
| git-semver's | `--no-parallelize-within-files` for its short bats files | not needed: it has none |

## One mechanism for subprocesses

`patch = ["subprocess"]` in every `pyproject.toml`. It measures what the `.pth` hook measured: the four scripts have
2,283 lines and none missing, before and after, `if __name__ == "__main__":` and what follows it included, which only a
child process runs.

What it needed was the right `include`. Two others were tried:

- Relative paths (`templates/install`): coverage hands them to a child as they are, so in a child started in a temporary
  directory they mean another file. 88 lines were lost, 50 of them in `update-vendored-workspace`.
- `*/git-vendored/templates/install`: this also counts every copy a test puts into a scratch repository, as a file each.

`${PWD}/templates/install` is filled in once, in the pytest process, and reaches each child as an absolute path. It is
what `GIT_VENDORED_ROOT` did, with a variable the shell sets already. git-semver's and `shared/`'s relative paths stay:
with `${PWD}` the same lines were missing.

`git-vendored/tests/conftest.py` wrapped `subprocess.Popen` to add the hook's variables to a test's own `env=`. Every
such `env` that starts one of the scripts is made from `os.environ`, so the wrapper did nothing for `patch`; it is gone.

## The gate for each file

`per_file = true` under `[tool.ci-test]` in a `pyproject.toml`. The floor is that file's `fail_under`, said once: 99, as
before. On for git-vendored only. Shown to work on the real path: with a part of the tests (`-k test_remove`) all four
scripts are named and the step exits 1.

## Virtualenvs

| Before | After |
|---|---|
| `git-cicd/venv-3.11`, `git-cicd/docs-venv-3.11`, `git-cicd/ci-venv-3.11`, `git-semver-ci/venv-3.11`, `git-vendored-ci/venv-3.11` (four on one machine: `ci-venv` was made by the job `test-ci` alone) | `git-cicd/venv-3.11` |

All floors are 3.11. A package that raises its own gets a virtualenv for that floor, with the same packages. The six
`ci/setup-*.sh` stay, since a job's `setup` is one file without arguments. The suite they name decides the floor, and
whether bats is needed.

## What moved into `ci/pytest-plugins/suite.py`

| Now | From |
|---|---|
| `pytest_plugins`, and the order in which the two guards load | all six `conftest.py` |
| `load_script` | `_import_extensionless` of git-cicd, git-semver and `ci/`; `_import_script` of git-docs |
| `git`, `Repo` | git-cicd and git-docs; each keeps a subclass with its config's path and its `run` |
| `no_network` | git-cicd and git-docs (git-cicd's form, which leaves local sockets alone) |
| `scratch_git`, `git_env`, `GIT_ISOLATION_ENV` | `git` and `GIT_ENV` of `ci/`, `source_git` of git-cicd, `VendorRepo.git` and `GIT_ISOLATION_ENV` of git-vendored; `shared/`'s fixture reads the last |

What stays: the line that puts `ci/pytest-plugins` on the path, which has to come before anything there is found; the
`repo` fixtures; `Source` and `VendorRepo`, whose methods differ. Of the bats helpers nothing moved.
`git-semver/tests/bats/helpers.bash` went with its tests, and `ci-helpers.bash` lost its fake Python, which only the
deleted scripts' tests used. What is left in it and in git-cicd's `helper.bash` under one name (`stub`, `logged`) writes
and reads another log; what they share, `ci/clean-environment.sh`, was one file already.

## What is new, and what breaks without it

- `floors` (`ci/setup.sh`): the distinct floors of the suites asked for. Without it a package that raises its floor is
  tested with the old Python.
- `per_file_gate` (`ci/test.sh`): coverage checks the total only.
- `bats_suite` (`ci/test.sh`): the lines that ran bats, as a function.
- `suite.py`: the table above.
- `floor_of` and `RUNNER_TOOL_CACHE` in git-cicd's `helper.bash`: the tests of the floors, and of the tool cache.
- `FAKE_UV`, `FAKE_TOO_OLD`, `FAKE_PIP_EXIT` and `FAKE_COVERAGE_JSON` there: the cases taken over from the deleted tests.

## Lines

| File | Before | After |
|---|---|---|
| `ci/test.sh` | 282 | 214 |
| `ci/setup.sh` | 172 | 129 |
| `ci/setup-check-upgrade.sh` | 5 | 5 |
| `ci/setup-ci.sh` | 4 | 4 |
| `ci/setup-git-cicd.sh` | 4 | 4 |
| `ci/setup-git-docs.sh` | 4 | 4 |
| `ci/setup-git-semver.sh` | 4 | 4 |
| `ci/setup-git-vendored.sh` | 4 | 4 |
| `git-semver/ci/setup.sh` | 84 | removed |
| `git-semver/ci/test.sh` | 85 | removed |
| `git-vendored/ci/setup.sh` | 91 | removed |
| `git-vendored/ci/test.sh` | 138 | removed |
| **Set-up and run, together** | **877** | **368** |
| `git-cicd/tests/conftest.py` | 348 | 258 |
| `git-vendored/tests/conftest.py` | 338 | 293 |
| `git-semver/tests/conftest.py` | 103 | 87 |
| `git-docs/tests/conftest.py` | 105 | 40 |
| `ci/tests/conftest.py` | 69 | 41 |
| `shared/tests/conftest.py` | 32 | 30 |
| `ci/pytest-plugins/suite.py` | new | 122 |
| **`conftest.py` and what they share, together** | **995** | **871** |
| `git-cicd/tests/bats/helper.bash` | 151 | 176 |
| `git-cicd/tests/bats/setup.bats` | 218 | 239 |
| `git-cicd/tests/bats/test.bats` | 386 | 351 |
| `git-semver/tests/bats/helpers.bash` | 99 | removed |
| `git-semver/tests/bats/guard.bats` | 64 | removed |
| `git-semver/tests/bats/setup.bats` | 181 | removed |
| `git-semver/tests/bats/test.bats` | 160 | removed |
| `git-vendored/tests/bats/ci-helpers.bash` | 149 | 48 |
| `git-vendored/tests/bats/ci-setup.bats` | 225 | removed |
| `git-vendored/tests/bats/ci-test.bats` | 235 | removed |
| **bats, together** | **1,868** | **814** |

## Tests, coverage and wall time

One machine (4 cores, no GNU parallel, so bats runs serially). For each suite the old and the new were run one after the
other, with nothing beside them.

| Suite | pytest | bats | Coverage, before and after | Wall time before | After |
|---|---|---|---|---|---|
| git-cicd | 2,226, 2,226 | 54, 54 | 3,115 lines, 1 missing, 99% (shown rounded down) | 230 s, 250 s | 239 s, 229 s |
| git-vendored | 1,314, 1,314 | 206, 161 | 2,283 lines, 0 missing, 100%; each of the four files 100% | 408 s, 464 s | 412 s, 457 s |
| git-semver | 587, 587 | 33, 0 | 871 lines, 3 missing, 99.7% | 29 s | 20 s |
| git-docs | 347, 347 | none | 846 lines, 0 missing, 100% | 33 s | 31 s |
| ci: `ci/` | 223, 223 | none | 814 lines, 0 missing, 100% | 124 s with `shared/` | 124 s |
| ci: `shared/` | 276, 276 | none | 656 lines, 1 missing, 99.8% | | |

The pytest and bats columns are before, after. The missing lines are the same ones before and after. git-cicd and
git-vendored were timed twice, the second time with the new one first, since the machine made whichever ran second
slower: on average git-cicd took 240 s before and 234 s after, git-vendored 436 s and 434.5 s.

No pytest test was added or removed.

`git-cicd check` was run for test-git-semver with `--setup`, without it, and without it on a `python3` that has pytest
alone: the suite passed each time, and the last named coverage and pytest-xdist as not there. test-git-docs and
check-vendored passed with `--setup`, and so did `ci/check-installed-tools.sh`. The check's own verdict says `workflows do
not match config`, as it does without this change; the installed tool's `verify` passes.

**The bats tests that went** are those of the four deleted scripts. The names, and where the case is tested now (all in
`git-cicd/tests/bats/`, whose `setup.bats` and `test.bats` test `ci/setup.sh` and `ci/test.sh`):

`git-semver/tests/bats/guard.bats` (4):

| Test | Now |
|---|---|
| sandbox unsets every token exported before it | `ci/tests/test_clean_environment.py` |
| sandbox hides the host's interpreters and tools | gone with the sandbox |
| sandbox points the runner tool cache at an empty directory of the test's own | gone with the sandbox |
| ci/setup.sh does not find the floor on a host that has every Python | in CI, a missing floor fails and installs nothing |

`git-semver/tests/bats/setup.bats` (14):

| Test | Now |
|---|---|
| fails naming requires-python when pyproject.toml has no floor | an unreadable requires-python is an error |
| uses python<floor> from PATH and builds the venv with the test deps, pytest-xdist among them | the floor comes from requires-python and is used when present |
| reads the floor from pyproject.toml rather than a fixed version | a package with a floor of its own gets a virtualenv for it |
| uses the runner tool cache when python<floor> is not on PATH | the runner's tool cache has the floor when PATH does not, ... |
| installs the floor with uv from PATH when no interpreter is found | uv on PATH installs a missing floor |
| installs uv into a tools venv when uv is missing too | without uv, it is installed into a virtualenv of its own and used |
| outside CI, falls back to a new enough python3 when the floor cannot be had | locally, a missing floor falls back to python3 |
| outside CI, refuses a python3 older than the floor | locally, a python3 older than the floor is not used |
| in CI, fails rather than use another Python | in CI, a missing floor fails and installs nothing |
| links the bats on PATH into the venv | bats on PATH is used, not downloaded |
| clones bats-core v1.11.1 into the cache when bats is missing | gone with the clone |
| reuses a cached bats-core without cloning again | a bats download that matches the pin is kept in the cache, ... |
| fails naming bats-core when it cannot be cloned | gone with the clone |
| fails when a clone leaves no bats executable | gone with the clone |

`git-semver/tests/bats/test.bats` (15):

| Test | Now |
|---|---|
| runs pytest under coverage, the report and bats | the setup virtualenv's python runs pytest with coverage, then bats |
| fails when pytest fails, and still reports coverage and runs bats | a failing pytest fails the step, and bats still runs |
| fails naming the gate when the coverage is below 99% | in parallel, a pytest failing the coverage gate still fails the step |
| with pytest-xdist, pytest runs in parallel, one worker per core | with pytest-xdist, pytest runs in parallel, one worker per core |
| without pytest-xdist, pytest runs serially with one line saying so, also in CI | without pytest-xdist, pytest runs serially ... |
| in parallel, the gate still fails the step | in parallel, a pytest failing the coverage gate still fails the step |
| with GNU parallel and more than one core, bats runs its files in parallel, each file's tests in turn | with GNU parallel and more than one core, ... |
| without GNU parallel, bats runs its files one after another with one line saying so, also in CI | without GNU parallel, ... |
| a parallel that is not GNU parallel is not used | without GNU parallel, ... |
| with one core, bats runs its files one after another with one line saying so | with one core, ... |
| in parallel, failing bats tests still fail the step | in parallel, a failing bats test still fails the step |
| fails when the bats tests fail | a failing bats test fails the step |
| without setup, uses a python3 that has the test deps and a bats on PATH | without the virtualenv, a python3 with pytest runs the suite |
| without setup, fails with the setup hint when python3 lacks the test deps | without pytest, the step fails and names setup |
| fails with the setup hint when there is no bats | locally without bats, ...; in CI without bats, the step fails |

`git-vendored/tests/bats/ci-setup.bats` (21):

| Test | Now |
|---|---|
| no requires-python in pyproject.toml: error, exit 1 | an unreadable requires-python is an error |
| python<floor> on PATH is used; venv built in XDG_CACHE_HOME with pytest, pyyaml, jsonschema, coverage, pytest-xdist | the floor comes from requires-python and is used when present |
| writes the coverage startup hook into the venv's site-packages | gone with the hook |
| the venv goes under HOME/.cache when XDG_CACHE_HOME is unset | the virtualenv goes under HOME/.cache when XDG_CACHE_HOME is unset |
| the floor comes from requires-python | a package with a floor of its own gets a virtualenv for it |
| the runner tool cache is used when python<floor> is not on PATH | the runner's tool cache has the floor when PATH does not, ... |
| the tool cache of another Python version is not used | the same |
| RUNNER_TOOL_CACHE unset: the tool cache is /opt/hostedtoolcache | not tested: it read the script's text |
| uv on PATH installs the floor when no interpreter is found | uv on PATH installs a missing floor |
| without uv, uv is installed into a tools venv in the cache and used | without uv, it is installed into a virtualenv of its own and used |
| uv that cannot install the floor: falls back to local python3 outside CI | locally, a missing floor falls back to python3 |
| uv cannot be installed: falls back to local python3 outside CI | locally, a missing floor falls back to python3 |
| floor not found in CI: error, exit 1 | in CI, a missing floor fails and installs nothing |
| floor not found and local python3 older than the floor: error, exit 1 | locally, a python3 older than the floor is not used |
| a failing pip install fails setup | a failing pip install fails setup |
| bats on PATH is used as is | bats on PATH is used, not downloaded |
| a cached bats is reused without downloading | a bats download that matches the pin is kept in the cache, ... |
| no bats: downloads the pinned release, checks its sha256, unpacks it into the cache | the same |
| a bats download that does not match the pinned sha256: error, exit 1, nothing kept | without bats, a download that does not match the pin is refused |
| a failed bats download fails setup | without bats, a failed download fails setup |
| the pinned bats version and sha256 in setup.sh are well formed | not tested: it read the script's text |

`git-vendored/tests/bats/ci-test.bats` (24):

| Test | Now |
|---|---|
| with the setup venv: runs coverage, pytest, report, the per-file check and bats | the setup virtualenv's python runs pytest with coverage, then bats; every file at fail_under passes |
| exports COVERAGE_PROCESS_START and GIT_VENDORED_ROOT for subprocess runs | gone with the hook |
| without the venv: falls back to a python3 that has pytest, pyyaml, jsonschema and coverage | without the virtualenv, a python3 with pytest runs the suite |
| without the venv or the modules: error pointing to --setup, exit 1 | without pytest, the step fails and names setup |
| a venv without coverage: error, exit 1 | in CI without pytest-cov, the step fails before the suite |
| no subprocess hook: warns that subprocess runs are not counted, then runs | gone with the hook |
| with pytest-xdist and the subprocess hook, pytest runs in parallel under coverage | with pytest-xdist, pytest runs in parallel, one worker per core |
| without pytest-xdist, pytest runs serially with one line saying so, also in CI | without pytest-xdist, pytest runs serially ... |
| no subprocess hook: pytest runs serially, since its workers would not be measured | gone with the hook |
| in parallel, the total below fail_under still fails the step | in parallel, a pytest failing the coverage gate still fails the step |
| in parallel, one file below the threshold still fails the step | a file below fail_under fails the step, named with its figure |
| failing tests fail the step, after the report and bats still run | a failing pytest fails the step, and bats still runs |
| total below fail_under (report exits non-zero) fails the step | in parallel, a pytest failing the coverage gate still fails the step |
| one file below the threshold fails, naming it, its figure and missing line ranges | a file below fail_under fails the step, named with its figure |
| the per-file threshold is fail_under from pyproject.toml | the same, with 95 as the floor |
| without fail_under the per-file threshold is 99 | gone: the floor is read, not guessed |
| the venv is found from requires-python | a suite runs with the virtualenv of its package's floor |
| with GNU parallel and more than one core, bats runs its tests in parallel, one per core | with GNU parallel and more than one core, ... |
| without GNU parallel, bats runs its tests one after another with one line saying so, also in CI | without GNU parallel, ... |
| with one core, bats runs its tests one after another with one line saying so | with one core, ... |
| in parallel, failing bats tests still fail the step | in parallel, a failing bats test still fails the step |
| failing bats tests fail the step | a failing bats test fails the step |
| bats from the setup cache when none is on PATH | bats from the setup cache is used when not on PATH |
| no bats at all: error pointing to --setup, exit 1 | locally without bats, ...; in CI without bats, the step fails |

`git-cicd/tests/bats/setup.bats`, 18 to 20. Went, with the hand-over to a package's own script and the separate virtualenvs: a package's own ci/setup.sh runs from its directory after the generic setup; a package without its own ci/setup.sh only gets the generic setup; a failing package ci/setup.sh fails setup; without a suite, setup makes git-cicd's virtualenv, which ci uses too, git-docs's, then the packages' own; the setup of git-cicd installs its virtualenv and bats, nothing of another suite; the setup of ci installs its own virtualenv, without jsonschema and bats; the setup of git-docs installs its own virtualenv, with markdown and without bats; the setup of git-vendored and of git-semver is the package's own alone.
New: a bats download that matches the pin is kept in the cache, and used by the next setup; the runner's tool cache has the floor when PATH does not, and another version there is not used; uv on PATH installs a missing floor; without uv, it is installed into a virtualenv of its own and used; locally, a python3 older than the floor is not used; a failing pip install fails setup; the virtualenv goes under HOME/.cache when XDG_CACHE_HOME is unset; without a suite, setup makes one virtualenv, which every suite uses; a package with a floor of its own gets a virtualenv for it; the setup of every suite makes that virtualenv, with bats where the suite has bats tests.

`git-cicd/tests/bats/test.bats`, 32 to 30. Went, with the hand-over to a package's own script and the separate virtualenvs: a package with its own ci/test.sh is handed to it, from its directory, with the sentinels; a failing package ci/test.sh fails the step, after the other packages ran; a listed package that is missing fails the step; the suite of ci/check-upgrade runs from ci/ after the packages, with coverage; a failing suite of ci/check-upgrade fails the step; without an argument every suite runs, in order; the suite git-cicd runs its pytest and bats alone; the suites git-vendored and git-semver are the package's own script alone, with its exit code; the suite ci runs the tests of ci/check-upgrade, with its own virtualenv; the suite git-docs runs its pytest alone, with its own virtualenv; a failing pytest fails the one suite run.
New: a missing suite's directory fails the step; a file below fail_under fails the step, named with its figure; every file at fail_under passes; a suite that does not ask for the gate is not held to it; without pytest-cov the gate for each file does not run; without an argument every suite runs, in order, each pytest with coverage of its own; one suite runs alone: ci with shared/, bats where there are bats tests; a suite runs with the virtualenv of its package's floor; a failing pytest fails each suite, and the suites after it still run.
