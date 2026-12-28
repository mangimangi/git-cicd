# gcd-0394: the `previous` baseline goes back, and the tracker says what is done

No package's files and no version change.

## The baseline `previous`

By the tags, on `f43aeb2`; the source has no `release-labels.json`, so no release is ruled out:

| Package | Newest | `previous` now means | Entry before | Entry after |
|---|---|---|---|---|
| git-vendored | 0.20.1 | 0.20.0 | `previous` | `previous` |
| git-semver | 0.18.2 | 0.18.1 | `previous` | `previous` |
| git-cicd | 0.33.1 | 0.33.0 | `latest` | `previous` |
| git-docs | 0.7.4 | 0.7.3 | `none` | `previous` |

git-docs works at `previous`: it has twelve releases, and the released git-vendored 0.20.0 installs 0.7.3. Both baselines
now start with every package, so no real run adds a missing one on the way. The version `none` stays in `ci/check-upgrade`,
and its stand-in tests (`ci/tests/standin.py`: `LATEST`, `PREVIOUS`) still start without git-docs and add it.

The file `ci/check-upgrade.baselines.json`, before and after:

```diff
-    "previous": {"git-vendored": "previous", "git-semver": "previous", "git-cicd": "latest", "git-docs": "none"}
+    "previous": {"git-vendored": "previous", "git-semver": "previous", "git-cicd": "previous", "git-docs": "previous"}
```

Out of its `description`: the temporary sentences about git-cicd, from "For now git-cicd is latest in previous" to "does not
ship it", and "git-docs is none in previous until it has two releases". `test_the_shipped_baselines_file_loads` in
`ci/tests/test_units.py` pins the entries.

## Proofs

On `8164a65`; the commits after it change the tracker, this record and the session log only.

| Proof | Result |
|---|---|
| `ci/check-upgrade --local --baseline released` | passed |
| `ci/check-upgrade --local --baseline previous` | passed |
| `ci/test.sh ci` | 220 and 189 tests passed, coverage 100% of `ci/check-upgrade` and of `shared/` |

The two baselines ran side by side, one command each. An earlier run of both in one command, on `d0314ac` with the same
entries given by `--baselines`, passed too. From the output of `previous`:

```
[previous] start: install git-vendored 0.20.0, git-semver 0.18.1, git-cicd 0.33.0, git-docs 0.7.3
[previous] to the releases: every tool is at the expected version: git-vendored 0.20.1 (git-vendored/), git-semver 0.18.2 (git-semver/), git-cicd 0.33.1 (git-cicd/), git-docs 0.7.4 (git-docs/)
[previous] to the commit under test: every tool is at the expected version: git-vendored at 8164a65..., git-semver at 8164a65..., git-cicd at 8164a65..., git-docs at 8164a65...
baseline previous: passed
check-upgrade: every baseline passed (1)
```

## The tracker

Every issue that was not `closed`, besides this one. The commits the tracker records for them are not in a clone of `main`,
since their branches were squashed; the commit on `main` is named instead.

| Issue | Was | Evidence on `main` | Done |
|---|---|---|---|
| gcd-47f5 | `implemented`, evaluated 87.2 | `3329989` (#71): `git-cicd/tests/test_own_jobs.py` reads the included jobs from the installed file (`shipped`, `included`) and holds no copy of their text | closed |
| gcd-fc2e | `implemented`, last evaluation **not passed**, 75.0 | `cb2e7ae` (#145): `"branch": "docs"`, today in `.vendored/configs/git-docs.json`; the branch `docs` on origin holds the site of `3ba0424` | closed, see below |
| gcd-478d.1 | `implemented`, not evaluated | `a0c0089` (#84): git-vendored 0.5.1, whose entry in `git-vendored/CHANGELOG.md` names the issue and the three commands | closed with `--unevaluated` |
| gcd-478d.2 | `implemented`, not evaluated | `760867b` (#85): `.vendored/manifests/*.registry` name `mangimangi/git-cicd` and the package | closed with `--unevaluated` |
| gcd-478d.3 | `implemented`, not evaluated | `a0c0089` (#84): no `install.sh` or `VERSION` at the root, no root component in `.vendored/configs/git-semver.json` | closed with `--unevaluated` |
| gcd-478d | `open`, epic | its three children above | closed after them, then archived |

- **gcd-fc2e's evaluation did not pass**, and is left as it is. What was not met is half of AC2 and of AC3: what the pull
  request says, which that judge could not read. Read now, #144 says that no workflow changed, that `gh-pages` is left for
  the owner to delete and that the Pages setting is to point at `docs`. `prl close` accepts an issue with an evaluation,
  passed or not. `gh-pages` is no longer on origin; the Pages setting was not checked.
- **gcd-478d.1 to .3 were closed without an evaluation.** They have no acceptance criteria in the tracker's field, which
  `prl eval` requires, and their recorded commits are gone, so there was nothing to evaluate against. #84 says it was
  delivered without one by the owner's decision. `prl close --unevaluated` is the tracker's command for this, and the
  reason is kept on each issue.
- **gcd-478d was archived** because the 25 other closed epics are: its four records are in `.pearls/archive/gcd-478d.jsonl`
  and its document in `.pearls/docs/epics/.archive/`. Compared field by field with the records before, only `status`,
  `closed_at`, `closed_unevaluated` and `archived_at` differ. `prl unarchive` reverses it.
- Every change to `.pearls/issues.jsonl` was made by `prl`, one commit for each close and for the archive.
- Nothing was left open.
