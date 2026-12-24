# Labels

A publisher can rule out a version it released, without touching its tag. The labels are in `release-labels.json`, at
the root of the publisher's default branch:

```json
{"format": 1, "versions": {"v1.2.0": [{"name": "defect", "reason": "crashes on start",
  "date": "2026-11-28", "commit": "<sha>", "fixed_in": "1.3.0"}]}}
```

A key is a version's full tag, `<package>/vX.Y.Z` for a package. `git-semver label` writes the file; its format is
[git-semver's](../../git-semver/docs/labels.md#the-file). git-vendored reads it through git on every install. The labels
`defect` and `eol` (past its end of life) rule a version out; other names do nothing.

| You ask for | A ruled-out version |
|---|---|
| the newest version | is passed over, and named with its label. When none is left the install fails |
| a version, with `--version` | is refused, with the label's reason, and nothing changes |
| the same with `--allow-labelled` | is installed, with a warning |

The jobs git-vendored ships never pass `--allow-labelled`.

A file that cannot be read, or is not of format 1, stops the install of that vendor: going on could install the very
version it rules out. A vendor without the file has no labels.
