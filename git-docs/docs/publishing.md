# Publishing the site

`git-docs publish` builds the site and pushes it to the config's `branch` on `origin`, as one commit on that branch's
history. It pushes nothing when the branch already holds this site, and it never forces. Your checkout and `out` stay
as they are.

It needs `CICD_WRITE_TOKEN`, which must be able to write the repository's contents. The token is offered to an
`https://` origin only. It refuses to publish to the default branch or to the branch it runs on.

After the first publish, set the host to serve the branch. On GitHub: *Settings*, *Pages*, *Deploy from a branch*.

**On GitHub's free plans a site published from a private repository is public.** Publish only what anyone may read.

## In CI

git-docs ships one [git-cicd](../../git-cicd/README.md) job in `.vendored/pkg/git-docs/jobs.json`:

| Job | When | Secret | What it runs |
|---|---|---|---|
| `publish-docs` | a change lands on `main`; by hand | `CICD_WRITE_TOKEN` | `git-docs publish`, after a setup that installs `markdown` |

Take it in `.vendored/configs/git-cicd.json`:

```json
"include": [{
  "path": ".vendored/pkg/git-docs/jobs.json",
  "jobs": {"publish-docs": {
    "secrets": ["CICD_WRITE_TOKEN"],
    "paths": [
      ".vendored/configs/git-docs.json", ".vendored/pkg/git-docs/**",
      "tool-a/contract.json", "tool-a/VERSION", "tool-a/README.md",
      "tool-a/docs/**", "tool-a/templates/**", "tool-a/git-host.requires.json",
      "ci/docs-pages.sh"
    ]
  }}
}]
```

and [regenerate the workflows](../../git-cicd/docs/config.md#regenerate).

1. **`paths`** is what the site is built from: the config, git-docs itself, each contract with the files it names and
   the `VERSION` beside it, and what the steps read. Without it any change needs the job, which does no harm.
2. Where the default branch is not `main`, name it in the line's `branches`.

Any other CI can run the same command, with `markdown` installed and the token in `CICD_WRITE_TOKEN`.

## What is particular to a host

Publishing is git: a commit pushed to a branch. Two things around it differ from host to host. They are in one marked
section of the file `git-docs`, the host adapter, registered in the table `HOSTS` by the host's name; a test fails when
GitHub is named outside it.

| Function | What it gives | On GitHub |
|---|---|---|
| `credentials` | the `user:password` git sends for a token | any token is the password of `x-access-token` |
| `branch_files` | empty files the branch holds beside the site, for the host to serve it as it is | `.nojekyll` |

A repository on a host without an adapter gets GitHub's form of both.
