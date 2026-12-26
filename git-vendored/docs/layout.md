# What is installed

```text
.vendored/
  install, check, remove, audit     the commands
  configs/<vendor>.json             the vendor's settings: yours to edit
  pkg/<vendor>/                     the vendor's files
  manifests/<vendor>.files          the files it installed, one path per line
  manifests/<vendor>.version        the installed version
  manifests/<vendor>.commit         the commit of that version
  manifests/<vendor>.registry       where it comes from
  manifests/<vendor>.schema         its config's schema, when it ships one
```

git-vendored's own files under `pkg/git-vendored/` are [the jobs it ships](jobs.md) with their scripts,
`install.schema`, the format of a vendor's `install.json`, `git-host.requires.json`, what it [requires of the
host](tokens.md#what-the-host-must-provide), and what the commands load: `common.py`, helpers, and `hosts/` and `runners/`,
[what is particular to GitHub](tokens.md#where-github-is-assumed). A command that misses one says so in one line; run the
installer from a checkout of its repository to repair it. git-cicd, git-semver and git-docs each have files of the same
names of their own beside the tool, from the release that is installed.
Everything but `configs/` is [protected](protection.md).

git-vendored installs nothing outside `.vendored/`. What runs an update or the check is [a job](jobs.md) of git-cicd, or
your own, calling the commands.

Data a tool keeps, such as an issue tracker's records, is not under `.vendored/`; it stays where the tool puts it.

## Checking the configs

```bash
python3 .vendored/audit
```

compares the top level of every config with its vendor's schema. A missing required field or a wrong type is an error
(exit 1); an unknown field, or one that belongs to another vendor, is a warning. A field whose type the schema leaves to
`anyOf` or `oneOf` is not type-checked. What is inside a field is the vendor's own tool's to check.

A schema that is no JSON Schema is an error too, since the config was not checked: update the vendor, or ask who
publishes it ([the format](writing-a-vendor.md#the-configs-schema)).
