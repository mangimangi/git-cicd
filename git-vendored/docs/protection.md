# Protection

`.vendored/check` fails a change to an installed file, so an edit is made where the tool is developed and arrives as a
release. Run it on every pull request, as this git-cicd job:

```json
"check-vendored": {
  "on": ["open"], "branches": ["**"],
  "paths": [".vendored/**", ".github/workflows/**"],
  "steps": [".vendored/check"]
}
```

or, without git-cicd, by calling `.vendored/check` from whatever runs your jobs. Name in `paths` whatever else your
vendors install outside `.vendored/`.

## What it refuses

- A change to a file a vendor's manifest lists, or to the vendor's own files under `.vendored/manifests/`.
- In a vendor's `.registry`, a change to any field but `private` and `automerge`, which are
  [the repository's](registry.md).

## What it allows

- Files that match the vendor's `allowed` patterns, its config among them.
- Any change of a vendor on a branch whose name starts with its `install_branch` (`chore/install-<vendor>` as a rule),
  and of every vendor on `chore/install-vendors`.
- A complete removal, below.

`allowed` and `install_branch` are read from the registry at the pull request's base, so a branch cannot widen what it
is checked against.

## Removals

A vendor that is registered at the base and not on the branch is being removed. That passes only on
`chore/remove-<vendor>`, and only when every file it installed, its manifests and its config are gone. A file another
vendor lists stays.

## Path patterns

`protected` and `allowed` match a whole path from the repository's root. `*` is any characters but `/`, `?` one of
them, `**` any number of directories: `dir/**` is everything under `dir`, and `docs/**/*.md` matches `docs/a.md` too.

## What it compares

| Option | What is checked |
|---|---|
| none | the commits since `origin/$GITHUB_BASE_REF`, else `origin/main` |
| `--base <ref>` | the commits since `<ref>` |
| `--staged` | the index |

Uncommitted changes are not checked without `--staged`; a note counts them. The branch's name comes from
`CICD_SOURCE_BRANCH`, else `GITHUB_HEAD_REF`, else git.
