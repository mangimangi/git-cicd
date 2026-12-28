# Adding a vendor

```bash
python3 .vendored/install owner/tool                             # a repository on github.com
python3 .vendored/install https://git.example.com/team/tool.git  # any URL git can fetch
python3 .vendored/install owner/suite:tool                       # the package `tool` of a repository
```

Do it on a branch named `chore/install-<vendor>`, or `chore/install-vendors` for several: the vendor check accepts a
vendor's files only there ([Protection](protection.md)). Or start the job [`update-vendored`](jobs.md) with the address
as its `vendor`.

The install:

1. finds the newest version among the repository's tags that no [label](labels.md) rules out, or takes `--version`;
2. fetches the repository once at that tag, into a temporary directory;
3. copies the files its `install.json` names, and makes its config when there is none;
4. records the list of files, the version, the commit and [the registry](registry.md) under `.vendored/manifests/`;
5. writes again what the other vendors [generate](writing-a-vendor.md#files-the-tool-generates), such as git-cicd its
   workflows, since the vendor may ship jobs.

An install changes all it has to or nothing: when a step fails, the repository is as it was. The one exception is
[an update that needs a config edit](updating.md#config-edit). No program of the vendor is run, except the command of its
[generated files](writing-a-vendor.md#files-the-tool-generates), if it has any.

A vendor without an `install.json` is refused. Its publisher [writes one](writing-a-vendor.md); a run for `all` goes on
with the other vendors, and an installed version stays as it is.

## Addresses

- `owner/repo` means that repository on github.com. Anything else is a URL git can fetch: `https://`, `ssh://`,
  `git@host:path` or `file://`.
- **A package** is named by `:<package>` after the address. It is what follows a colon after the last `/`, so
  `git@github.com:owner/repo` is a repository and `git@github.com:owner/repo:tool` its package `tool`.
- A repository that has only packages installs nothing without one: the error lists them.

## Names

A vendor's name is the last part of its URL without `.git`, or its package's name. `--name` gives another. The name is
what the other commands take, and names its files under `.vendored/`: letters, digits, `.`, `_` and `-`, the first a
letter or a digit. Any other is refused.

Adding an address that is registered already updates that vendor. A name that is taken by another address is refused,
naming both.

## A private repository

Add it with `--private`, which records `"private": true`. It is then read with `CICD_READ_TOKEN`
([Tokens](tokens.md)).

## A tag that moved

Installing a version that is installed already changes nothing. When its tag points at another commit than the one
recorded, the install warns, naming both; `--force` installs the new commit.
