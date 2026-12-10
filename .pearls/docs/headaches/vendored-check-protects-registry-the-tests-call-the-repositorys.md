# git-vendored 0.4.0 protects the registry that a test calls the repository's own

> Captured: 2026-12-10

## What was happening

Solo session for gcd-47f5 (no test pins text copied from another package's
shipped jobs). The reproduction step on `origin/chore/install-vendors`
(git-vendored 0.4.0, PR #68) ran `ci/test.sh`. Two tests failed there, not the one
the issue described:

- `tests/test_own_jobs.py::test_each_manual_job_has_its_own_workflow_and_form`
  (the copied "Vendor to update, or all" description, fixed by gcd-47f5)
- `tests/test_own_jobs.py::test_the_vendor_check_does_not_protect_a_registry`:

```
AssertionError: ('git-dev', '.vendored/manifests/git-dev.registry')
assert not True
 +  where True = matches_any_pattern('.vendored/manifests/git-dev.registry', [... '.vendored/manifests/git-dev.registry', '.vendored/manifests/git-dev.deps', '.vendored/manifests/git-dev.post-installed'])
```

## Headache

git-vendored 0.4.0's `.vendored/check` now protects each vendor's `.registry`,
`.deps` and `.post-installed` manifests "so a branch cannot widen its own
exemptions" (install_branch, allowed). This repository's test says a registry is
the repository's own file (it holds `automerge`, a repository-owned field) and
must never be protected. Neither the test nor 0.4.0 is plainly wrong. Which one
holds is a decision for the owner. Until it is made, #68 fails `test` even with
gcd-47f5's fix, and gcd-47f5's criterion "the same tests pass on
chore/install-vendors" cannot be met without loosening that test.

The test also loads `.vendored/check` and calls its functions
(`get_protected_files`, `matches_any_pattern`). That reads another package's
internals, which rule 4 does not allow, so it breaks whenever those internals
change.

The issue said "see this one test fail", so the second failure was not expected
when it was written. A brief that names the expected failures should come from a
full run of the suite on the target branch.
