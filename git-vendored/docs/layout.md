# What is installed

```text
.vendored/
  install, check, remove            the commands
  configs/<vendor>.json             the vendor's settings: yours to edit
  pkg/<vendor>/                     the vendor's files
  manifests/<vendor>.files          the files it installed, one path per line
  manifests/<vendor>.version        the installed version
  manifests/<vendor>.commit         the commit of that version
  manifests/<vendor>.registry       where it comes from
```

git-vendored's own files under `pkg/git-vendored/` are [the jobs it ships](jobs.md) with their scripts,
`install.schema`, the format of a vendor's `install.json`, `config.schema`, the format of git-vendored's own config,
`vendors.schema` and `vendors.view.json`, by which [the state site](../../git-docs/docs/state.md) shows what
`.vendored/install state <directory>` writes of each vendor here, `LICENSE`, its license, `git-host.requires.json`, what it [requires of the
host](tokens.md#what-the-host-must-provide), and what the commands load: `common.py`, helpers, and `hosts/` and `runners/`,
[what is particular to GitHub](tokens.md#where-github-is-assumed). A command that misses one says so in one line; run the
installer from a checkout of its repository to repair it. git-cicd, git-semver and git-docs each have files of the same
names of their own beside the tool, from the release that is installed.
Everything but `configs/` is [protected](protection.md).

git-vendored installs nothing outside `.vendored/`. What runs an update or the check is [a job](jobs.md) of git-cicd, or
your own, calling the commands.

Data a tool keeps, such as an issue tracker's records, is not under `.vendored/`; it stays where the tool puts it.

Each tool checks its own config. git-cicd, git-semver and git-docs read its schema for that, `templates/config.schema`
beside the tool.
