# Labels

A label says something about a version that is already released. git-semver makes one, `defect`: the version should not
be used. The version's tag stays where it is; the label is beside it, in the file `release-labels.json` at the root of
the repository.

What counts is the file on the default branch. An installer reads it there before it installs a version;
[git-vendored](../../git-vendored/docs/labels.md) passes over a labelled version and refuses one asked for by number.

## Labelling a version

```bash
git switch -c label-v0.1.2
git-semver label 0.1.2 defect --reason "init fails on a fresh checkout" --fixed-in 0.1.3
git add release-labels.json && git commit -m "label v0.1.2 defect"
git push -u origin label-v0.1.2        # then open the pull request
```

- The version must be released: its tag must exist. `--subdir <component>` labels a component's.
- `--reason` is required, one line. `--fixed-in` names a higher released version of the same component.
- Labelling again updates the reason, and keeps the date and commit.
- `git-semver unlabel 0.1.2 defect` withdraws it.
- `git-semver labels` lists the labels, all or those of a version; `--json` prints them as JSON.

These commands change or read only the file in the working tree. They need no config, token or network. The file is not
one of your `files`, so labelling asks for no new version.

## The file

```json
{
  "format": 1,
  "versions": {
    "v0.1.2": [
      {
        "name": "defect",
        "reason": "init fails on a fresh checkout",
        "date": "2026-11-28",
        "commit": "455ee13c1f0e5d8b7a2f3e9c6d4b1a0f8e7d6c5b",
        "fixed_in": "0.1.3"
      }
    ],
    "backend/v2.3.0": [
      {
        "name": "defect",
        "reason": "migrations drop the sessions table",
        "date": "2026-11-28",
        "commit": "0123456789abcdef0123456789abcdef01234567"
      }
    ]
  }
}
```

| Field | Type | Meaning |
|---|---|---|
| `format` | `1`, required | the format of the file; a reader refuses a higher one |
| `versions` | object, required | the labels of each version, by its full tag: `vX.Y.Z`, or `<component>/vX.Y.Z` |
| `name` | string, required | the label. A reader ignores one it does not know |
| `date` | `YYYY-MM-DD`, required | the UTC date it was made |
| `commit` | 40 hex digits, required | the commit the tag pointed at then |
| `reason` | string | why, in one line |
| `fixed_in` | `X.Y.Z` | the version of the same component that fixes it |

[templates/labels.schema](../templates/labels.schema) is the same as a JSON Schema.

- A file that breaks these rules is refused, with what is wrong and where. No file means no labels.
- A label, a field or a top-level key git-semver does not know is kept and written back.
- It is written in one fixed form, sorted by component, then version, then name, so a change shows only the lines it
  touched.
