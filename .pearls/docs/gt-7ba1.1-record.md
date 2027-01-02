# gt-7ba1.1: `git-docs state`, and what the four state commands share

git-docs 0.17.0, git-cicd 0.39.0, git-vendored 0.26.0, git-semver 0.23.0.

## What is new, and what breaks without it

| New | What for |
|---|---|
| `write_state` in `shared/common.py` | Makes the directory and writes the config pair and each kind's three files; without it four tools write the same files in four ways. |
| `own_templates` in `shared/common.py` | The directory `templates/` beside a tool, which `own_schema` worked out for itself and three state commands need as well. |
| `git-docs state <directory>`, `cmd_state` in `git-docs/git-docs` | The command the epic decides; without it the state site has no section for git-docs's own settings. |
| `ci/tests/test_package_states.py` | Runs each package's command through `build-state`; the `ci` suite reads all four packages already, so no job's `paths` change. |

No option, setting or environment variable is new.

## Choices

- **One function, not three.** Every caller needs the directory and the config pair, and the kinds are its keyword
  arguments: `write_state(directory, config, templates, jobs=[...])`. git-docs gives none.
- **The caller gives one directory, not a path for each file.** A package's `config.schema`, `<kind>.schema` and
  `<kind>.view.json` are always beside each other: in `templates/`, and in an installed git-vendored in
  `.vendored/pkg/git-vendored/`.
- **Nothing checks the directory before it is written.** What can be wrong with it (a file of that name, no permission)
  is the `OSError` of making it or writing to it, which each tool reports, as with `write_document`. Files of other
  names are left alone, as `docs` leaves them; `build-state` gives each command an empty directory.
- **The config is handed over as the file has it, and not validated**: a test hands over one the schema refuses.
- **Three packages have a minor version for a change only the next issues use.** They are released together with those
  issues, in one pull request, and a version between that is never tagged would leave a changelog entry for no release.
- The bumps of the other three moved a leftover `Unreleased` section of early releases into the new entry;
  that was undone by hand, and the sections are where they were.

## A real run

In a scratch repository whose config is `{"title":"scratch","packages":[{"name":"p","summary":"s"}]}`:

```text
$ git-docs state out     # exit 0, nothing printed
out/config.json          98 bytes: the config, indented
out/config.schema        10858 bytes: the same bytes as git-docs/templates/config.schema
```
