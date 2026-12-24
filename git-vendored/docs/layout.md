# What is installed

```text
.vendored/
  install, check, remove, audit     the commands
  lib/vendor-helpers.sh             helpers for the vendors' installers
  configs/<vendor>.json             the vendor's settings: yours to edit
  pkg/<vendor>/                     the vendor's files
  manifests/<vendor>.files          the files it installed, one path per line
  manifests/<vendor>.version        the installed version
  manifests/<vendor>.commit         the commit of that version
  manifests/<vendor>.registry       where it comes from
  manifests/<vendor>.schema         its config's schema, when it ships one
```

git-vendored's own files under `pkg/git-vendored/` are [the jobs it ships](jobs.md) with their scripts, and
`git-host.requires.json`, what it [requires of the host](tokens.md#what-the-host-must-provide). Everything but
`configs/` is [protected](protection.md).

git-vendored installs nothing outside `.vendored/`. What runs an update or the check is [a job](jobs.md) of git-cicd, or
your own, calling the commands.

Data a tool keeps, such as an issue tracker's records, is not under `.vendored/`; it stays where the tool puts it.

## Checking the configs

```bash
python3 .vendored/audit
```

compares every config with its vendor's schema. A missing required field or a wrong type is an error (exit 1); an
unknown field, or one that belongs to another vendor, is a warning.
