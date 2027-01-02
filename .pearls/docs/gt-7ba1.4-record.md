# gt-7ba1.4: `git-semver state`

git-semver 0.23.0.

## What is new, and what breaks without it

| New | What for |
|---|---|
| `git-semver state <directory>`, `cmd_state` | The command the epic decides; without it no page shows this repository's versions. |
| `component_records`, `ROOT_COMPONENT` | Each component as a record, and the id of the one that has no name; without them the kind `components` has nothing to show. |
| `templates/components.schema`, `components.view.json` | What each field is and how the list is shown; `build-state` refuses a kind without them. |

No option, setting or environment variable is new.

## Choices

- **The versions are read as `git-semver version` reads them**: `get_components`, `get_version_file` and `read_version`.
  A test compares each record with what `version` prints.
- **The root is a record when the config names its `version_file`, or when `VERSION` is there.** A file the config names
  and that is not there is the error `version` gives, and nothing is written.
- **The root's id is `_root`**: the config's schema refuses a component whose name starts with `_`.
- **`--config` holds for `state` too**, as it is an option of `git-semver` itself and not of a command.
- **`go_to_root` writes DIRECTORY anew as it does the config's path**: both are from where the command was typed, and the
  command works from the repository's root.
- **The record holds the version as the file has it**, also one that is no X.Y.Z: `version` prints it too, and
  `check-bump` is what refuses it.

## Real runs

This repository, with the source (`git-semver/git-semver state`): **4 records**, and no `_root`, since there is no version
at the root. Exit 0, nothing printed.

```jsonl
{"name": "git-cicd", "version": "0.39.0", "version_file": "git-cicd/VERSION"}
{"name": "git-vendored", "version": "0.26.0", "version_file": "git-vendored/VERSION"}
{"name": "git-semver", "version": "0.23.0", "version_file": "git-semver/VERSION"}
{"name": "git-docs", "version": "0.17.0", "version_file": "git-docs/VERSION"}
```

A scratch repository with `VERSION` and the component `app`, from a directory below its root: `config.json`,
`config.schema`, `components.schema`, `components.view.json` and `components.records/components.jsonl` with **2 records**:

```jsonl
{"name": "_root", "version": "1.4.0", "version_file": "VERSION"}
{"name": "app", "version": "0.2.0", "version_file": "app/VERSION"}
```
