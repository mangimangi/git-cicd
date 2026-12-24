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

Data a tool keeps, such as an issue tracker's records, is not under `.vendored/`; it stays where the tool puts it.

## The two workflows

The first install adds two GitHub workflows, for a repository that does not use git-cicd:

| Workflow | What it does | The git-cicd job instead |
|---|---|---|
| `install-vendored.yml` | runs `.vendored/install all --pr` on Mondays at 09:00 UTC, and by hand | [`update-vendored`](jobs.md) |
| `check-vendor.yml` | runs `.vendored/check` on every pull request | [`check-vendored`](protection.md) |

It leaves out one whose job git-cicd's config already runs. Later installs never add them, so delete the ones you
replaced.

## Checking the configs

```bash
python3 .vendored/audit
```

compares every config with its vendor's schema. A missing required field or a wrong type is an error (exit 1); an
unknown field, or one that belongs to another vendor, is a warning.
