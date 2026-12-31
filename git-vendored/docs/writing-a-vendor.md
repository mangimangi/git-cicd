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

git-vendored copies the files, makes the config when the repository has none, and records what it installed. [`install.schema`](../templates/install.schema) is the reference of every
field, also as a page of the [documentation site](https://github.com/mangimangi/git-tools#documentation).

- **A file that must be elsewhere**, such as a workflow, needs a pattern in `registry.allowed` that matches it
  ([what `allowed` is for](protection.md#what-allowed-is-for)). Give it a name no repository has already: an install
  that would replace a file of the repository is refused.
- **Leave `registry` out** when its defaults do: an install branch `chore/install-<vendor>`, and a repository that may
  edit the config alone. [The registry](registry.md) says what each field does.
- **A tool reads its settings** from `.vendored/configs/<vendor>.json`, and keeps its data outside `.vendored/`.

## 2. Tag a version

The versions are the tags `vX.Y.Z`. The newest is the highest number. Other tags are ignored, also `v1.2`,
`v1.2.3.4` and one with a leading zero, `v01.2.3`.

## 3. Check it

```bash
.vendored/install check-vendor-contract owner/my-tool                    # the newest version
.vendored/install check-vendor-contract owner/my-tool --version 1.2.0    # one version
.vendored/install check-vendor-contract owner/suite:my-tool              # a package
```

It reads the vendor as an install does, any address an install takes, and stops before the first thing an install would
write. No program of the vendor is run. Each line of its output is one check:

| Check | What it asks |
|---|---|
| Repo exists | git can read the repository |
| Version resolvable | it has a version tag, or one for the version named |
| `install.json` exists | at that tag, at the root or in the package's directory |
| `install.json` matches its schema | [`install.schema`](../templates/install.schema) allows all of it, and `moved_to` is an address without a package |
| Every `from` exists | each is a file or a directory with files, not reached through a symlink |
| Every `to` is permitted | the vendor may write there, and no two entries write one file |
| Its config is valid | `template` and `schema` are JSON objects, `schema` a JSON Schema |
| What it generates is within the limits | `command` is an executable of `files`, `paths` are within `allowed` |

The last two are asked of a vendor that has the field. The exit code is 0 when every check passed, 1 when one failed and
2 for a wrong command line.

It works from anywhere, also before you have a repository with git-vendored: from a clone of git-vendored's, run
`git-vendored/templates/install check-vendor-contract <address>`. In a job, run it after the tag is pushed, with
`CICD_READ_TOKEN` for a private vendor ([Tokens](tokens.md)). It is not `.vendored/check`, which tells whether a branch
of your repository changed an installed file ([Protection](protection.md)).

## Several vendors in one repository

Each is a **package**, addressed `owner/repo:<name>`. It has `<name>/install.json`, whose `from` paths start in
`<name>/`, and its own versions, the tags `<name>/vX.Y.Z`. A `from` that starts with `../` takes a file the packages
share: each installs a copy of its own, from the version installed, and none reads another's.

## When the vendor moves

A repository updates a vendor from the address it was installed from. When yours is renamed, transferred or moved to
another host, release a version whose `install.json` has `moved_to`, the new address
([`install.schema`](../templates/install.schema)):

1. Move the repository, with its tags. The version that carries `moved_to` must be at both addresses under the same tag:
   consumers find it at the old one, and an install refuses it when it is not at the new one.
2. Keep the field in every release while consumers still update from the old address.
3. Drop it afterwards. A registry keeps the address it last recorded. A mirror or fork that ships the field sends its
   consumers to the address in it.

An update that moves a vendor [waits for a person](updating.md#auto-merge). Consumers need git-vendored 0.25.0
first: most older versions refuse an `install.json` with `moved_to`.

## The config's schema

`config.schema` names a [JSON Schema](https://json-schema.org/), with `$schema`. An install does not copy it, and checks
no config with it: that is your tool's to do, or [`git-docs check-config`](../../git-docs/docs/site.md#checking-a-config)'s. It is refused when it is no JSON Schema, and named in the document
`.vendored/install install-doc <install.json> <directory>` writes of what you install.
[git-docs](../../git-docs/docs/site.md#a-schema-on-the-site) shows the file as the reference of your config.

## Files the tool generates

A tool that writes files from the repository's own, as git-cicd writes workflows from its config, names them and the
command that writes them:

```json
"registry": {"allowed": [".vendored/configs/my-tool.json", "{workflows}my-tool-*.yml"]},
"generates": {
  "paths": ["{workflows}my-tool-*.yml"],
  "command": [".vendored/pkg/my-tool/my-tool", "generate"]
}
```

`{workflows}` is the directory of the runner's workflows; [`install.schema`](../templates/install.schema) says what it
stands for. git-vendored before 0.22.0 does not know it.

The command is the one program of a vendor that an install runs:

- in a copy of the repository, after the vendor's files are copied: every file git does not ignore, git's list of the
  tracked files and the address of `origin`, but no history;
- without a shell, and without the caller's environment but for the path, the home directory and the locale. A token is
  not in it, under any name.

The files it wrote are taken from the copy. When it changes a file outside `paths`, nothing is installed and the
repository is as it was. The same when it fails, except with `--pr`: then the vendor is proposed [without
them](updating.md#config-edit).

It runs again, in the same way, after a run that installed, updated or removed another vendor, since what it generates
may depend on that vendor's files. When that fails nothing it wrote is taken, the other vendor stays as the run left it,
and the run fails.

## What installing a vendor means

Installing a vendor runs its code, with the rights of the user who runs the install: its `generates` command at the
install and at later ones, its other programs when the repository's jobs call them. git-vendored guards the repository's
files and the tokens, not the machine: the `generates` command is given a copy of the repository, from which nothing
outside its `paths` is taken, and no token. It is no sandbox: a program that means harm reaches every file that user can.
Install a vendor you would run.

## Jobs for git-cicd

A vendor can ship jobs a repository takes into [git-cicd](../../git-cicd/README.md) with an include line. Install them as
`.vendored/pkg/<vendor>/jobs.json`, with the scripts they run beside it. [Shipping a
job](../../git-cicd/docs/shipping-a-job.md) has the rules.
