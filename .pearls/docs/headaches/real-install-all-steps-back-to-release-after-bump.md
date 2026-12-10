# real-install: `all` steps back to the newest release once the package is bumped

> Captured: 2026-12-10

## What was happening

Implementing gcd-478d.1 (the `move` case in `git-vendored/ci/real-install.sh`). The case ends with a second `.vendored/install all` that must change nothing. It passed while `git-vendored/VERSION` was 0.5.0 (equal to the released `git-vendored/v0.5.0`). After `git-semver bump patch --subdir git-vendored` raised it to 0.5.1, the same run failed: `git-vendored 0.5.1 -> 0.5.0: handing the update over to git-vendored git-vendored/v0.5.0`, `changed_count=1`. The fix was a local stand-in for the repository as released (`as_released`: a bare copy with the tags of `$SOURCE_URL`, the checkout's HEAD as `main`, tagged `git-vendored/v<candidate>`), reached through `url.<copy>.insteadOf` passed in `GIT_CONFIG_COUNT/KEY_0/VALUE_0`, which the installer and its handover keep.

## Headache

real-install: after a package's version is bumped in the PR, any case ending with .vendored/install all steps git-vendored back to the newest released tag (the candidate is newer than every tag), so a 'second all changes nothing' check needs a local stand-in release (gcd-478d.1 case move: as_released with url.insteadOf through GIT_CONFIG_*). Found only after bumping, because before the bump the candidate equalled the release.
