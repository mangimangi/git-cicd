# The jobs it ships

`.vendored/pkg/git-vendored/jobs.json` holds three [git-cicd](../../git-cicd/README.md) jobs. A repository takes the
ones it wants with an include line in `.vendored/configs/git-cicd.json`:

```json
"include": [{
  "path": ".vendored/pkg/git-vendored/jobs.json",
  "jobs": {
    "update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]},
    "remove-vendored": {"secrets": ["CICD_WRITE_TOKEN"]}
  }
}]
```

and then [regenerates its workflows](../../git-cicd/docs/config.md#regenerate). The secrets named are the most each job
may ask for ([Taking jobs from a file](../../git-cicd/docs/include.md)). A repository without git-cicd ignores the
file.

| Job | When | Inputs | What it runs |
|---|---|---|---|
| `update-vendored` | started, never scheduled | `vendor` (`all`), `version` (`latest`), `private` (`false`) | [`.vendored/install`](updating.md) with `--pr` |
| `remove-vendored` | started, never scheduled | `vendor` | [`.vendored/remove`](removing.md) with `--pr` |
| `update-vendored-workspace` | daily, 07:23 UTC; by hand | `vendor` (`all`), `mode` (`outdated`) | below |

All run on `main`. A job is started from its workflow in the *Actions* tab, named
`Update Vendored / git-vendored:update-vendored`, or with `git-cicd start update-vendored`, also from
[another repository](../../git-cicd/docs/start.md#from-a-script).

- `private` is needed once, to add a private vendor.
- `update-vendored` never installs a version a [label](labels.md) rules out.
- `CICD_READ_TOKEN` need not be set; private vendors are then read with `CICD_WRITE_TOKEN`.

## A schedule of your own

State it in the include line. Weekly, on Mondays, and still by hand:

```json
"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"], "on": ["cron"], "cron": "17 6 * * 1"}
```

## update-vendored-workspace

For a [workspace](../../git-cicd/docs/workspace.md): it starts `update-vendored` in every repository of
`git-cicd.workspace.json` that has a vendor behind its newest version, and in the workspace itself. It decides "behind"
as `.vendored/install` does, labels included. A repository it cannot read is started, with the reason printed.

The workspace needs git-cicd and git-vendored installed, and takes the job with:

```json
"update-vendored-workspace": {"secrets": ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"]}
```

`CICD_READ_TOKEN` reads the repositories and the vendors; `CICD_WRITE_TOKEN` starts the runs. Add `"on": []` to start
it by hand only, where runner minutes are paid for.

| Input | Meaning |
|---|---|
| `vendor` | the vendor to look at, or `all`. A repository without it is not started |
| `mode` | `outdated` starts only repositories that are behind; `everywhere` starts all without looking |

It exits 0 when every start succeeded, 1 when one failed, and 2 for a wrong `mode` or a workspace it cannot read.
