# gcd-eabc: ci/check-upgrade: leftovers out

The record of gcd-eabc. No package file changes, so no version is raised and no changelog has an entry
(`ci/` is in no component of `.vendored/configs/git-semver.json`); no consumer can notice any of it.

The baselines when this was checked: `latest` is git-vendored 0.8.0, git-semver 0.7.6, git-cicd 0.16.0;
`previous` is 0.7.7, 0.7.5, 0.15.0.

## The four named, and the fifth

| What | Verdict | Why |
|---|---|---|
| `follow` | removed | It moved a baseline that names no package, or whose registry changes package, into another tag series. Every baseline names its package, and no registry names another. `package` is now required in the baselines file. |
| `register` | removed, with the baseline key `registered` | git-vendored's `install.sh` writes the registry on a bootstrap in both 0.7.7 and 0.8.0. Were it to stop, step 4 would fail: git-vendored would print no override line. |
| The loop in `write_configs` | removed | Both baselines' git-cicd take open, merge and cron jobs and an `include`. A config the installed git-cicd refuses now fails the baseline at `git-cicd generate`; before, it was weakened until it passed (`test_a_git_cicd_that_refuses_the_scratch_config_fails_the_baseline`). |
| "The caller is not the source" | removed | The only caller is this repository's job (and a person in a checkout of it). Such a run skipped steps 3 and 4 and still exited 0. It is now a usage error, exit 2, naming the origin and the source. |

Other paths that served only a baseline older than the two:

- **Named versions (`X.Y.Z`)** in the baselines file, and the result "could not be checked for a stated reason"
  (a named version that is labelled), which only they could give.
- **The root tag series** of a tool (`vX.Y.Z` without a package): the bootstrap, the tags and the install
  address without one.
- **A caller that is the source of some of the tools** (one repository per package, as before the packages).
- **`shipped_jobs`**, which left out a job or a jobs file the baseline's packages did not ship. Both ship all six.
  A job added to `SHIPPED_JOBS` must therefore be in both baselines' releases.
- **`GIT_DEPS_OVERRIDES`**, the old name of `VENDORED_OVERRIDES`: neither git-vendored reads it.

Their tests went with them, as did the stand-ins' knobs only those tests set (`no_registry`, `ships_package`,
`ships_jobs`, `triggers`) and two tests that only guarded old names
(`UPGRADE_CHECK_BASELINES`, the retired repositories).

The tests that ran from an unrelated caller now run from a checkout of the stand-in source, so they go
through step 4 too.

## Kept, and why

- **`install_target`** (`owner/repo` for a github.com URL). Its comment gave the oldest git-vendored as the
  reason; the use is current: it is what the READMEs tell a person to type and what the registries hold. The
  comment is corrected.
- **The handover's "chosen by" and "updated by"**: `previous` starts at 0.7.7 and is updated by 0.8.0.
- **"Only one release no label rules out"**: reached when labels rule out all but one release of a package,
  whatever its age.
- **A commit the caller does not have** (`$CICD_HEAD`): the copy is then fetched from the source.

## Does `previous` earn its place

Yes, but not for the reason the brief gives. It does **not** prove an upgrade that skips a release: it goes
from the previous releases to the newest, and only then to the commit under test. What only it proves:

- a real release-to-release update. In `released`, step 2 changes nothing (`no install commit to check`), so
  without `previous` the handover, the update commit's `.vendored/check` and the regenerated workflows are
  proved between two releases by nothing;
- the commit under test over a repository that holds what an earlier release installed.

It is left as it is. An upgrade that skips a release is proved by neither baseline.

## Found and left

- `ci/tests/test_install_together.py` starts from git-cicd 0.8.2, git-vendored 0.7.2 and git-semver 0.7.2, older
  than both baselines. It does not run `ci/check-upgrade`, and it also proves things that are current (the
  packages in any order, a scheduled job taken by hand only, `publish-docs`), so moving or removing it is a
  decision of its own.
- The stand-in release reads the root component of the git-semver config (`no VERSION` in its output): this
  repository has none, but git-semver's release reads one, and the rehearsal follows it.
- `git-cicd/README.md` ("Every pull request that changes a package or `ci/` runs the upgrade check") says
  nothing this change makes wrong, but does not name the step "as released". `AGENTS.md` and `README.md` name
  nothing removed, so neither is touched.

## The numbers

| | Before | After |
|---|---|---|
| `ci/check-upgrade`, lines | 1700 | 1510 |
| `ci/check-upgrade --local`, both baselines | 52 s | 56 s |
| `ci/check-installed-tools.sh` (the second step, not changed) | not measured | 38 s |

One run each, on the same 4-core machine; the times depend on the network, so they are the same within noise:
the change makes the check smaller, not faster. The job's time on the host was not read. Before is at `2938b95`.

Both baselines pass, and the second step passes, on the implementation commit. As in "before", the step "as
released" is skipped there, since the commit would release nothing; its path is proved by
`ci/tests/test_check_upgrade_as_released.py`.
