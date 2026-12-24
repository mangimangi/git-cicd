# The registry

Where a vendor comes from is recorded in one place, `.vendored/manifests/<vendor>.registry`:

```json
{
  "repo": "owner/suite",
  "package": "my-tool",
  "install_branch": "chore/install-my-tool",
  "protected": [".vendored/pkg/my-tool/**"],
  "allowed": [".vendored/configs/my-tool.json"],
  "automerge": true
}
```

| Field | Whose | Meaning |
|---|---|---|
| `repo` | the vendor's | its repository: a git URL, or `owner/name` on github.com |
| `package` | the vendor's | its package, when it is one |
| `install_branch` | the vendor's | the start of the names of branches its files may change on |
| `allowed` | the vendor's | [patterns](protection.md#path-patterns) of its files the repository may edit |
| `protected` | the vendor's | patterns of its files; [the check](protection.md) uses them only when the vendor has no manifest |
| `private` | the repository's | `true`: read with the private tokens ([Tokens](tokens.md)) |
| `automerge` | the repository's | `true`: its updates may [merge by themselves](updating.md#auto-merge) |

**To change `private` or `automerge`**, edit the file in an ordinary pull request. An update keeps both. The other
fields are replaced on every update by what the installed version ships, and the check refuses an edit.

`.vendored/configs/<vendor>.json` is something else: the vendor's own settings, which are yours. An update keeps your
values.

A vendor hands its registry over as a `_vendor` block in that config. The install moves the block to the `.registry`
file, so you never see it ([Writing a vendor](writing-a-vendor.md#the-registry)).
