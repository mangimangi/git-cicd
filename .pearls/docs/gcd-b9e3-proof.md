# gcd-b9e3: what the installed installer is asked for, and the proof

The text of the pull request of gcd-b9e3, kept here so it can be read without the host.

## The claim no longer proved

`test_add_installs_the_package_with_the_files_of_a_root_install` (now `test_add_installs_the_package`)
no longer proves that **a package install of git-cicd has the same files as a root install of its last
root release, 0.5.2, plus those added since; nor that the root install itself works, registers without
a package and passes `verify`**. git-vendored 0.8.0 refuses that install, so the move is not supported.

Still proved: `.vendored/install <url>:git-cicd` installs the package, its manifest lists exactly the
files git-cicd ships (`MANIFEST_FILES`, now written out instead of derived from 0.5.2), each is on
disk, the registry names the package, and `git-cicd verify` passes.

## Every suite and check

Question: does its result depend on the installer installed in this repository (`.vendored/install`)
doing something 0.8.0 refuses (a root install of git-cicd, a retired repository, an unregistered
git-vendored)? "#139" is run 51408666168, with 0.8.0 installed. "Clone" is the proof below.

The issue says git-vendored's and ci's suites ran in #139. The run's report says otherwise:
git-cicd's, git-vendored's and **git-semver's** ran; **test-ci, check-install and check-upgrade were
"not needed"**.

| Suite or check | In #139 | Depends on a refused install? | How checked |
|---|---|---|---|
| `test-git-cicd` | failed, 1 of 1880 | It did, in that one test; not now | Searched the tests for `.vendored/`: only `test_install.py` runs the installed installer, once, for a package. `test_allowed_covers_every_per_trigger_workflow` runs the installed `check`. Clone: passes; the old test there fails with #139's error |
| `test-git-vendored` | passed | No | Only `test_owner_tools_automerge.py` loads the installed installer, for its registry and automerge functions; no install. The rest runs `git-vendored/templates/`. Clone: passes |
| `test-git-semver` | passed | No | `test_package_install.py` installs with this checkout's `git-vendored/install.sh`, by package. `test_cicd_jobs.py` runs the installed git-cicd, not the installer. Clone: passes |
| `test-ci` | not needed | No | `ci/tests/` use local stand-ins and files read at tags; the mentions of `mangimangi/git-semver` in `test_units.py` are URL strings. Clone: passes, site built |
| `check-install` | not needed | No | Bootstraps the checkout's git-vendored in scratch repositories; its root vendor is a local `vendor-suite`, not git-cicd. Run at 1ea75b5: passed, all 20 cases, anonymous run only (no `CICD_WRITE_TOKEN` here) |
| `check-upgrade` | not needed | No | Bootstraps released git-vendored in scratch repositories, all by package and registered. `python3 ci/check-upgrade --local` at 1ea75b5: "every baseline passed (2)", starting from 0.8.0 and 0.7.7 |
| `check-vendored` | passed | No | Runs `.vendored/check`, which installs nothing |
| `check-version` | passed | No | Runs the installed git-semver, not the installer |
| `check-vendor-contract` | manual only | No | Runs `git-vendored/check-vendor-contract` from source. Run by hand it passes for git-semver and git-vendored and **fails for git-cicd (3 of 8)**: it dry-runs `install.sh` outside a git repository. Not caused by the installer or by this change; recorded as the headache `check-vendor-contract-fails-git-cicd-package` |
| `update-vendored` | not an open job | No, by reading; not run | Runs `.vendored/install` on the registered vendors; the three registries name `mangimangi/git-cicd` and a package. The clone's `install all` took that path, without `--pr` |
| `remove-vendored`, `release` | not open jobs | No, by reading; not run | They run `.vendored/remove` and git-semver's `release`, not the installer |

## The proof in a scratch clone

`<sha>` is 1ea75b5a371743a09eaec00bad8afb13ffe7605b, the implementation commit; commits after it change
only `.pearls/` and `.madreperla/`. It was not pushed yet, so for the install a scratch
`GIT_CONFIG_GLOBAL` pointed `https://github.com/mangimangi/git-cicd` at the local repository
(`url.insteadOf`). The install was committed in the clone, as #139 commits it, before the suites ran.

```
$ git clone file:///root/workspace clone && cd clone
$ VENDORED_OVERRIDES="mangimangi/git-cicd=1ea75b5a371743a09eaec00bad8afb13ffe7605b" python3 .vendored/install all
...
changed_count=3
git-cicd generate: no workflow changed
$ cmp .vendored/install git-vendored/templates/install && echo same-installer
same-installer
$ git commit -am "install the commit under test"
```

Control, the test file from before the change, in that clone:

```
AssertionError: ::error::mangimangi/git-cicd is the root of mangimangi/git-cicd, which is installed only by package. Nothing was changed. ...
1 failed, 29 passed in 9.81s
```

The suites, in that clone:

```
$ ci/test.sh; echo "clone exit $?"
======================= 1880 passed in 136.47s (0:02:16) =======================   (git-cicd, 100%; bats 1..72)
======================= 1522 passed in 202.79s (0:03:22) =======================   (git-vendored, 99%; bats 1..380)
============================= 557 passed in 24.12s =============================   (git-semver, 100%; bats 1..63)
======================== 166 passed in 84.17s (0:01:24) ========================   (ci, 100%)
ci/test.sh: the documentation site (git-cicd/git-cicd docs build)
wrote the site to /tmp/tmp.RdU3aGIBXT
clone exit 0
```

515 bats tests ok, none failed; 2 of them were skipped: git-vendored 0.3.1 is not in this checkout's
history, and one needs a user who cannot read mode-000 files (this ran as root). `ci/test.sh` in this
repository itself, with 0.7.7 installed, gives the same counts and exits 0.

No version bump: `git-semver check-bump --no-fix --base origin/plan/git-dev-f30c` says "no configured
file changed" for all three packages.
