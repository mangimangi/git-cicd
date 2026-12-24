# The config

`.vendored/configs/git-semver.json` is yours: the installer writes it only when it is missing.

```json
{
  "version_file": "VERSION",
  "bump_on": "pull_request",
  "files": ["src/**/*.py", "lib/*.js"],
  "updates": {"src/version.py": ["VERSION = "]},
  "changelog": {"file": "CHANGELOG.md", "ignore_prefixes": ["chore:", "docs:"]}
}
```

| Key | Default | Meaning |
|---|---|---|
| `bump_on` | required | `"pull_request"`, the only value: the pull request raises the version. `release` and `check-bump` refuse a config without it |
| `version_file` | `VERSION` | the file that holds the version |
| `files` | none | patterns (`*`, `**`, `?`) of the files whose change needs a higher version |
| `updates` | none | other files to write the version into, below |
| `changelog` | enabled | the changelog, below |
| `push_bump` | `true` | whether `check-bump` may [push a missing patch bump](bumping.md#the-bump-it-pushes-itself) |
| `default_branch` | the remote's | the branch [whose commits may be released](releasing.md#only-the-default-branch) |

The installed schema is `.vendored/manifests/git-semver.schema`; `.vendored/audit` checks the config against it.

## Other files that hold the version

`updates` maps a file to how the version is written into it:

| Value | What happens | Example |
|---|---|---|
| `"file"` | the whole file becomes the version | `"docs/version.txt": "file"` |
| a list of patterns | the version after each pattern is replaced | `"src/version.py": ["VERSION = "]` |

A pattern is plain text, followed in the file by the version. After a pattern that holds a `=` the version may be in
quotes, which are kept; after any other it is bare, so the pattern ends with the quote, as `"\"version\": \""` does for a
`package.json`. The version file itself needs no entry.

## The changelog

| Key | Default | Meaning |
|---|---|---|
| `enabled` | `true` | whether a bump writes an entry |
| `file` | `CHANGELOG.md` | the file; when it does not exist, no entry is written |
| `ignore_prefixes` | `[]` | commit messages that start with one of these are left out |

An entry is headed `## [X.Y.Z] - <date>` and lists the commit messages since the last tag, or the text given with
`--description`. `true` or `false` in place of the object only turns the changelog on or off.

## Several components

Any other top-level key whose value is an object is a component with a version of its own. It takes `version_file`,
`files`, `updates` and `changelog`, and its tags are `<component>/vX.Y.Z`:

```json
{
  "bump_on": "pull_request",
  "changelog": {"ignore_prefixes": ["chore:"]},
  "frontend": {
    "version_file": "frontend/VERSION",
    "files": ["frontend/src/**", "frontend/package.json"],
    "updates": {"frontend/package.json": ["\"version\": \""]}
  },
  "backend": {
    "version_file": "backend/VERSION",
    "files": ["backend/**/*.py"]
  }
}
```

- The top level may have `files` too, tagged `vX.Y.Z`, or none, as here.
- A component without `changelog` takes `enabled` and `ignore_prefixes` from the top level. Its file is
  `<component>/CHANGELOG.md`.
- `check-bump` checks every component. `--subdir <component>` makes a command work on one.
- `install` and keys that start with `_` are never components.
