# gt-7ba1.3: git-vendored's `state`

git-vendored 0.26.0.

## Where the command is, and why

`.vendored/install state <directory>`: an entry of `INSTALLS_NOTHING` in `git-vendored/templates/install`, beside `docs`
and `install-doc`. That table is where git-vendored's commands that write files and install nothing are, each with a
`--help` of its own; the readers of a registry and a manifest are in the same file. `check` and `remove` have neither.
A vendor that is registered as `state` is still updated by `.vendored/install state`, as `asked_command` has it for every
name of the table.

## What is new, and what breaks without it

| New | What for |
|---|---|
| `install state <directory>`, `write_own_state` | The command the epic decides; without it no page shows what is installed. |
| `vendor_record` | An installed vendor as a record, from the installer's own readers; without it the kind `vendors` has nothing to show. |
| `own_schemas` | The directory of the schemas, in a checkout or an install. It is the lookup `install_schema` had, which now calls it; without it there would be two. |
| `templates/vendors.schema`, `vendors.view.json` | What each field is and how the list is shown; `build-state` refuses a kind without them. |
| `config.schema` in `.vendored/pkg/git-vendored/` | It was not installed, so an installed `state` could not hand it over. |

No option, setting or environment variable is new.

## Choices

- **The command goes to the repository's root first.** The installer is run there and reads `.vendored/` from where it
  is; from a directory below, `state` would have said that nothing is installed.
- **Without `.vendored/configs/git-vendored.json` the config is `{}`**, as the installer takes a missing file.
- **`generates` is the paths only**, which is what the vendor may write. Its command is in the registry.
- **`private`, `automerge` and `install_branch` are left out**: they are how an update goes, not what is installed, where
  it is from or what it may write.
- **`repo` goes through `common.shown_url`**: a test registers `https://someone:s3cret@host.example/o/tool.git`, and the
  record has `https://host.example/o/tool.git`.
- **What is not known is left out**: a vendor without a recorded version or commit has neither field.

## Real runs

This repository, with the source (`git-vendored/templates/install state`): `config.json` (`{}`), `config.schema` and the
kind `vendors`, **4 records**. Exit 0, nothing printed. One of them:

```json
{"name": "git-cicd", "version": "0.38.0", "repo": "mangimangi/git-tools", "package": "git-cicd", "commit": "f490e88f7f26db7d047ef0868d4ecc63e23e5df5", "allowed": [".vendored/configs/git-cicd.json", ".github/workflows/git-cicd-*.yml"], "generates": [".github/workflows/git-cicd-*.yml"]}
```

A scratch repository into which the real installer put git-vendored and a tool with a generating command, and then the
installed `.vendored/install state` ran with git's network off, is
`git-vendored/tests/test_state.py::test_two_vendors_by_an_installed_copy`: **2 records**, `git-vendored` 1.0.0 and `tool`
2.1.0, `docs/made.md` in the `generates` of the second.
