# Writing a vendor

A vendor is a git repository, on any host, that has an installer and version tags. Nothing else is needed.

- **The installer** is `install.sh` at its root.
- **Its versions** are the tags `vX.Y.Z` (or `X.Y.Z`). The newest is the highest number; other tags are ignored.

A repository can hold several vendors as **packages**. The package `<name>`, addressed `owner/repo:<name>`, has its
installer at `<name>/install.sh` and its own versions, the tags `<name>/vX.Y.Z`.

`git-vendored/check-vendor-contract <repo>[:<package>]`, in the repository of git-vendored, checks one without
installing it.

## An installer

```bash
#!/bin/bash
set -euo pipefail
source "$VENDOR_LIB"

fetch_file src/my-tool.py "$VENDOR_INSTALL_DIR/my-tool.py" +x
fetch_dir  src/templates  "$VENDOR_INSTALL_DIR/templates"

if [ ! -f .vendored/configs/my-tool.json ]; then
    mkdir -p .vendored/configs
    cat "$VENDOR_CHECKOUT/config.json" > .vendored/configs/my-tool.json
fi
```

It runs from the root of the repository it installs into.

- **It lists every file it installs** in `$VENDOR_MANIFEST`, one path per line. The helpers do it. The list is what is
  protected, updated and removed, so a file left out is none of these.
- **It installs under `$VENDOR_INSTALL_DIR`**, except a file that must be elsewhere, such as a GitHub workflow. List
  that one too.
- **It never overwrites a config** and does not list it: the config belongs to the repository.
- **It does not write** the version, commit or list under `.vendored/manifests/`; git-vendored does.

When it fails, the vendor's config and registry are put back as they were.

## The environment

| Variable | Value |
|---|---|
| `VENDOR_CHECKOUT` | the vendor's repository, checked out at the version; the root, also for a package |
| `VENDOR_REF` | the version's tag, `<name>/vX.Y.Z` for a package |
| `VENDOR_INSTALL_DIR` | `.vendored/pkg/<vendor>` |
| `VENDOR_MANIFEST` | where to write the list of files |
| `VENDOR_LIB` | the helper library |
| `VENDOR_REPO` | the repository's address, as registered |
| `VENDOR_PACKAGE` | the package's name; unset without one |
| `GH_TOKEN` | the token the vendor was read with |

The version is also the first argument.

## The helper library

```text
fetch_file <path in the vendor> <destination> [+x]
fetch_dir  <path in the vendor> <destination>
```

They copy from the checkout, create directories and add each file to the manifest. A package's paths are read under
`<name>/`. A file gets the default mode, whatever its mode in the vendor's repository; `+x` makes it executable.
`fetch_dir` skips symlinks and submodules. A path that is not there is an error.

They need the checkout and nothing else, neither the network nor a token. Without `VENDOR_CHECKOUT` they fail in one
line, so an installer run by hand is given one: a clone of the vendor at the version.

## The registry

The vendor says how it is updated and protected with a `_vendor` block in the config it writes:

```json
{
  "_vendor": {
    "repo": "owner/suite",
    "package": "my-tool",
    "install_branch": "chore/install-my-tool",
    "protected": [".vendored/pkg/my-tool/**"],
    "allowed": [".vendored/configs/my-tool.json", ".github/workflows/my-tool-*.yml"]
  }
}
```

git-vendored moves it into [the registry](registry.md) and takes it out of the config. Leave `private` and `automerge`
out: they are the repository's, and dropped. A vendor that ships no block keeps the registry it has.

## The config's schema

A `templates/config.schema` in the vendor (a package's own first) is installed for
[`.vendored/audit`](layout.md#checking-the-configs). It is a [JSON Schema](https://json-schema.org/) and describes the
config:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["prefix"],
  "additionalProperties": false,
  "properties": {
    "prefix": {"type": "string", "description": "What an id starts with"},
    "debug": {"type": "boolean", "default": false}
  }
}
```

`$schema` is required: a file without it is not installed, and a warning says so. That is also what happens to the format
before git-vendored 0.13.0, `{"fields": {...}}`. To move one, put each field under `properties`, and the names of those
with `"required": true` in the list `required`. [git-docs](../../git-docs/docs/site.md#a-schema-on-the-site) shows the
same file as the reference of your config.

A tool reads its settings from `.vendored/configs/<vendor>.json`, and keeps its data outside `.vendored/`.

## Jobs for git-cicd

A vendor can ship jobs a repository takes into [git-cicd](../../git-cicd/README.md) with an include line. Install them as
`$VENDOR_INSTALL_DIR/jobs.json`, with the scripts they run beside it. [Shipping a
job](../../git-cicd/docs/shipping-a-job.md) has the rules.
