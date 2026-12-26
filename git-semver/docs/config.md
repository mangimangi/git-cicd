# The config

`.vendored/configs/git-semver.json` is yours: the installer writes it only when it is missing.

```json
{
  "version_file": "VERSION",
  "files": ["src/**/*.py", "lib/*.js"],
  "updates": {"src/version.py": ["VERSION = "]},
  "changelog": {"file": "CHANGELOG.md", "ignore_prefixes": ["chore:", "docs:"]}
}
```

**The reference is the schema, [config.schema](../templates/config.schema)**: each key with its type, default and
meaning. The [documentation site](https://github.com/mangimangi/git-cicd/tree/docs) shows it as tables, on
git-semver's page. The installed copy is `.vendored/manifests/git-semver.schema`; `.vendored/audit` checks the config
against it. A key the schema does not have is refused.

Every command works from any directory of the repository. It reads the config at the root, and the paths in the config
start there. A relative path on the command line, as in `--config ../other.json`, starts in the directory the command is
typed in.

## Other files that hold the version

`updates` names each file and [how it is updated](../templates/config.schema#/$defs/update). Two examples, a file that
is only the version and one that holds it:

```json
"updates": {"docs/version.txt": "file", "package.json": ["\"version\": \""]}
```

The second text ends with a quote because the version in a `package.json` is in quotes and the text holds no `=`.

## The changelog

An entry is headed `## [X.Y.Z] - <date>` and lists the commit messages since the last tag, or the text given with
`--description`. [Its settings](../templates/config.schema#/$defs/changelog) can leave messages out.
`"changelog": {"enabled": false}` turns it off.

## Several components

A [component](../templates/config.schema#/$defs/component) is an object under a name of its own at the top level:

```json
{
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
- `check-bump` checks every component. `--subdir <component>` makes a command work on one.
