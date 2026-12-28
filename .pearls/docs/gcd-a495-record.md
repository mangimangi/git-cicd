# gcd-a495: a test names two config files that moved

The record of gcd-a495. Tests only: no version and no changelog entry.

## What changed

All in `git-vendored/tests/test_git_semver_config.py`:

- `pearls.yaml` and `madreperla.yaml` are now `.pearls/config.yaml` and `.madreperla/config.yaml`.
- The test of the user-facing files says that each example is a file of the repository, and fails for one that is gone.
- That check found a third stale example, `git-vendored/templates/config.json`, removed in #156. It is now
  `git-vendored/templates/config.schema`, which the package has.

## What the search found

`git grep -nE '(pearls|madreperla|medici)\.ya?ml' -- ':!.pearls' ':!*CHANGELOG.md'` found the two lines of this test
and nothing else. No file names `medici.yaml`. After the change it finds nothing.

## Are the examples real files?

- **User-facing files: yes, and the test checks it.** All are under `git-vendored/`, which is in the `paths` of the job
  `test-git-vendored`, so the pull request that removes one runs the test and sees the failure. It is one line.
- **Internal files: they exist today, but the test does not check it.** None is made up. But 8 of the 14 are outside the
  `paths` of `test-git-vendored`, among them the two configs of this issue. A change that removes such a file would not
  run this test; the failure would come later, in an unrelated change to git-vendored. Adding them to the `paths` is not
  possible for `.pearls/**`, `.madreperla/**` and `LICENSE`: they are in `needs_nothing`, and `validate` refuses a file
  in both lists. A comment in the test says this. So a config that moves again would still go unnoticed here; what the
  test proves, that no pattern matches such a path, holds with a stale name too.
