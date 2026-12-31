# The registry

Where a vendor comes from is recorded in one place, `.vendored/manifests/<vendor>.registry`:

```json
{
  "repo": "owner/suite",
  "package": "my-tool",
  "install_branch": "chore/install-my-tool",
  "allowed": [".vendored/configs/my-tool.json"],
  "generates": null,
  "automerge": true
}
```

| Field | Whose | Meaning |
|---|---|---|
| `repo` | the vendor's | its repository: a git URL, or `owner/name` on github.com |
| `package` | the vendor's | its package, when it is one |
| `install_branch` | the vendor's | the start of the names of branches its files may change on |
| `allowed` | the vendor's | [patterns](protection.md#what-allowed-is-for) of what the repository may edit, and of where the vendor may write |
| `generates` | the vendor's | the [files it generates](writing-a-vendor.md#files-the-tool-generates) and the command, `null` for none |
| `private` | the repository's | `true`: read with the private tokens ([Tokens](tokens.md)) |
| `automerge` | the repository's | `true`: its updates may [merge by themselves](updating.md#auto-merge) |

**To change `private` or `automerge`**, edit the file in an ordinary pull request. An update keeps both. The other
fields are replaced on every update by what the installed version ships, and the check refuses an edit. What is
protected is not among them: it is [the files the vendor's manifest lists](protection.md#what-it-refuses).

`.vendored/configs/<vendor>.json` is something else: the vendor's own settings, which are yours. An update keeps your
values.

The vendor's fields are the `registry` and the `generates` of its `install.json` ([Writing a
vendor](writing-a-vendor.md)), but for `repo` and `package`, which are what the vendor was installed from. A vendor that
[has moved](writing-a-vendor.md#when-the-vendor-moves) changes `repo`.
