# Publishing the site

`git-docs build` writes a directory of plain files that link to each other by relative paths. It can be served from
anywhere: any web server, any path of one, or a disk. **`git-docs publish` is one way to deliver it**, to a branch of
`origin`. For any other, [deliver the directory yourself](#delivering-it-elsewhere).

## To a branch

`git-docs publish` builds the site and pushes it to the config's `branch` on `origin`, as one commit on that branch's
history. It pushes nothing when the branch already holds this site, and it never forces. Your checkout and `out` stay
as they are. `git-docs publish-state` does the same with [the state site](state.md), to the `branch` in `state`.

It needs `CICD_WRITE_TOKEN`, which must be able to write the repository's contents. The token is offered to an
`https://` origin only. It refuses to publish to the default branch or to the branch it runs on, which `CICD_TARGET_BRANCH`
names in a job.

After the first publish, set the host to serve the branch. On GitHub: *Settings*, *Pages*, *Deploy from a branch*.

**On GitHub's free plans a site published from a private repository is public.** Publish only what anyone may read.

### Two sites in one branch

A host serves one branch, so both sites can live in one, each in its
[`directory`](../templates/config.schema#/properties/directory):

```json
"links": [{"label": "Repository state", "url": "state/index.html"}],
"state": {
  "tools": [{"name": "my-tool", "command": ["my-tool/state.sh"]}],
  "branch": "docs",
  "directory": "state",
  "links": [{"label": "Documentation", "url": "../index.html"}]
}
```

A publish touches only the files of its own site. It knows them by the list in `.git-docs`, a file at the top of each
site: what is listed there and is no longer written goes, and all else in the branch stays. That list belongs to the
place, so a site that is given another `directory` or `branch` leaves its files at the old place. Remove them by hand,
`.git-docs` too.

## In CI

git-docs ships two [git-cicd](../../git-cicd/README.md) jobs in `.vendored/pkg/git-docs/jobs.json`. `publish-docs` runs
`git-docs publish` when a change lands on `main`, after a setup that installs `markdown`; `publish-state` does the same
with `git-docs publish-state`. Both may push to one branch at the same time: the later one adds its commit to the other's.

Take it in `.vendored/configs/git-cicd.json`:

```json
"include": [{
  "path": ".vendored/pkg/git-docs/jobs.json",
  "jobs": {"publish-docs": {
    "secrets": ["CICD_WRITE_TOKEN"],
    "paths": [
      ".vendored/configs/git-docs.json", ".vendored/pkg/git-docs/**",
      "my-tool/VERSION", "my-tool/README.md", "my-tool/docs/**",
      "my-tool/config.schema", "my-tool/jobs.json", "my-tool/my-tool"
    ]
  }}
}]
```

and [regenerate the workflows](../../git-cicd/docs/config.md#regenerate).

1. **`paths`** is what the site is built from: the config, git-docs itself, the files the config names, and what the
   commands are and read. Without it any change needs the job, which does no harm. `publish-state` is best without it:
   its pages name the commit they were built from.
2. Where the default branch is not `main`, name it in the line's `branches`.
3. **`setup`** names a script of yours that installs what your commands need, when they need more than git-docs does
   ([an example from end to end](site.md#adding-another-tools-renderer)).

Any other CI can run the same command, with `markdown` installed and the token in `CICD_WRITE_TOKEN`.

## Delivering it elsewhere

git-docs uploads nothing itself: a server, a bucket and a hosting service each have their own tool and credential. A job
of your own builds the site and hands the directory to that tool. In `.vendored/configs/git-cicd.json`:

```json
"deliver-docs": {
  "on": ["merge"], "branches": ["main"],
  "setup": ".vendored/pkg/git-docs/setup-docs.sh",
  "steps": ["ci/deliver-docs.sh"]
}
```

and in `ci/deliver-docs.sh`:

```bash
#!/bin/bash
set -euo pipefail
SITE="$(mktemp -d)"
.vendored/pkg/git-docs/git-docs build --out "$SITE"
rsync -a --delete "$SITE/" docs@docs.example.com:/srv/docs/
```

The credential of the upload is a secret of your own that the job declares
([Secrets](../../git-cicd/docs/secrets.md)), or one the machine has already, as a runner of your own can.

## What is particular to a host

Publishing is git: a commit pushed to a branch. Two things around it differ from host to host. They are in a file by the
host's name, `hosts/github.com.py` beside the tool, which
[the four packages share](../../git-cicd/docs/platforms.md#adding-a-runner-or-a-host); a test fails when GitHub is named
in the tool.

git-docs asks it for the form a token takes in git, for the tokens to keep out of what is printed, and for the empty
files the branch holds beside the site. The docstrings of that file say how each is given.

`publish` in a repository on a host without such a file is refused, with the name of the file that is missing. When the
host is an instance of a known platform, say so in [`host`](../templates/config.schema#/properties/host). An `origin` that
is a path has no host: the site is pushed there as it is, without a token.
