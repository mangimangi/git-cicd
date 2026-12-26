# Writing a vendor

A vendor is a git repository, on any host, with two things: an `install.json` and version tags.

## 1. Write `install.json`

At the root of the repository:

```json
{
  "files": [
    {"from": "src/my-tool.py", "to": ".vendored/pkg/my-tool/my-tool", "executable": true},
    {"from": "src/templates", "to": ".vendored/pkg/my-tool/templates"}
  ],
  "config": {"template": "config.json", "schema": "config.schema"}
}
```

git-vendored copies the files, makes the config when the repository has none, and records what it installed. Nothing of
the vendor is run, and it is handed no token. [`install.schema`](../templates/install.schema) is the reference of every
field, also as a page of the [documentation site](https://github.com/mangimangi/git-cicd/tree/docs).

- **A file that must be elsewhere**, such as a GitHub workflow, needs a pattern in `registry.allowed` that matches it.
  The repository may then edit it ([Protection](protection.md)).
- **Leave `registry` out** when its defaults do: an install branch `chore/install-<vendor>`, and a repository that may
  edit the config alone. [The registry](registry.md) says what each field does.
- **A tool reads its settings** from `.vendored/configs/<vendor>.json`, and keeps its data outside `.vendored/`.

## 2. Tag a version

The versions are the tags `vX.Y.Z`. The newest is the highest number. Other tags are ignored, also `v1.2`,
`v1.2.3.4` and one with a leading zero, `v01.2.3`.

`git-vendored/check-vendor-contract <repo>`, in the repository of git-vendored, checks a tagged version without
installing it.

## Several vendors in one repository

Each is a **package**, addressed `owner/repo:<name>`. It has `<name>/install.json`, whose `from` paths start in
`<name>/`, and its own versions, the tags `<name>/vX.Y.Z`. A `from` that starts with `../` takes a file the packages
share: each installs a copy of its own, from the version installed, and none reads another's.

## The config's schema

`config.schema` names a [JSON Schema](https://json-schema.org/), with `$schema`, for
[`.vendored/audit`](layout.md#checking-the-configs). [git-docs](../../git-docs/docs/site.md#a-schema-on-the-site) shows
the same file as the reference of your config.

## Files the tool generates

A tool that writes files from the repository's own, as git-cicd writes workflows from its config, names them and the
command that writes them:

```json
"registry": {"allowed": [".vendored/configs/my-tool.json", ".github/workflows/my-tool-*.yml"]},
"generates": {
  "paths": [".github/workflows/my-tool-*.yml"],
  "command": [".vendored/pkg/my-tool/my-tool", "generate"]
}
```

It is the one program of a vendor that an install runs:

- in a copy of the repository, after the vendor's files are copied: every file git does not ignore, git's list of the
  tracked files and the address of `origin`, but no history;
- without a shell, and without the caller's environment but for the path, the home directory and the locale. A token is
  not in it, under any name.

The files it wrote are taken from the copy. When it fails, or changes a file outside `paths`, nothing is installed and
the repository is as it was.

## Jobs for git-cicd

A vendor can ship jobs a repository takes into [git-cicd](../../git-cicd/README.md) with an include line. Install them as
`.vendored/pkg/<vendor>/jobs.json`, with the scripts they run beside it. [Shipping a
job](../../git-cicd/docs/shipping-a-job.md) has the rules.
