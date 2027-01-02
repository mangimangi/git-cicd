# Publishing the site

`git-docs build` writes a directory of plain files that link to each other by relative paths. It can be served from
anywhere: any web server, any path of one, or a disk. **`git-docs publish` delivers it** to a branch of `origin`, to a
[bucket](#to-a-bucket), or to both. For any other way, [deliver the directory yourself](#delivering-it-elsewhere).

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

## To a bucket

A bucket is a place in a store that speaks the S3 protocol. Two settings name it, at the top level for `git-docs publish`
and inside `state` for `git-docs publish-state`: [`bucket`](../templates/config.schema#/properties/bucket) and
[`endpoint`](../templates/config.schema#/properties/endpoint). The site is put at the bucket's prefix and, inside it, in
the site's `directory`.

- **With `bucket` and no `branch` written, the site goes to the bucket alone**: the default of the top-level `branch`
  holds only without a bucket. With both written it goes to both. Each is tried, and when one fails the command fails and
  names it.
- **The access key is `DOCS_BUCKET_KEY_ID` and `DOCS_BUCKET_SECRET`.** It must be able to read, write and delete objects
  in the bucket, and on AWS to list it, since a store may answer "forbidden" for a missing file otherwise. Neither is
  printed. A bucket alone needs no `CICD_WRITE_TOKEN` and no `origin`.

### An example: DigitalOcean Spaces

The reference site stays in the branch `docs`; the state site goes to the Space `my-sites` in `nyc3`, below `my-tool`. In
`.vendored/configs/git-docs.json`, beside the `title` and `packages` it has:

```json
"branch": "docs",
"state": {
  "tools": [{"name": "my-tool", "command": ["my-tool/state.sh"]}],
  "bucket": "s3://my-sites/my-tool",
  "endpoint": "https://nyc3.digitaloceanspaces.com"
}
```

The endpoint is that of the region, without the Space's name. Make an access key for the Space that may read, write and
delete, then, from a shell:

```bash
DOCS_BUCKET_KEY_ID=<key> DOCS_BUCKET_SECRET=<secret> .vendored/pkg/git-docs/git-docs publish-state
```

The front page is then the object `my-tool/index.html` of the Space. On each merge [a job](#a-job-for-a-bucket) does it.

Two sites can share a bucket as they share [a branch](#two-sites-in-one-branch): each in its own prefix or `directory`,
where neither has files of the other.

### Who may read it

**git-docs says nothing about it**: it sends no access rule with a file. A bucket stores; its own policy and what stands
in front of it decide who reads. Check both before the first publish of a site that is not for everyone. What serves the
bucket must also answer a directory's address with its `index.html`, if such addresses are to work.

### What differs from a branch

| | A branch | A bucket |
|---|---|---|
| What a publish removes | what the site's `.git-docs` there lists and the new site has not | the same |
| A reader sees | the old site or the new one | for a moment, files of both |
| History | a commit for each publish | none: an old site is built again from its commit |
| An unchanged site | nothing is pushed | every file is put again |
| Two publishes of one site at once | the later one is made on top of the other | their files mix; publish again |

**A publish to a bucket that fails half way leaves a mix, and the next one repairs it.** The files are put first and the
list, `.git-docs`, after them; only then is deleted what the old list named and the new site has not. Until that is done
the list names those files too, so the next publish deletes what is left. One thing it cannot know: a new page that was
put by a publish that failed before the list, and that the next site no longer has, stays. Delete it by hand.

Nothing else is ever deleted. An object that no list names stays, so a prefix shared by mistake loses only what the site
writes over.

### Which stores

A request is signed for the region `us-east-1`, wherever the bucket is, and names the bucket in the path. DigitalOcean
Spaces, Cloudflare R2 and a MinIO server with its default region take that. It leaves out:

- **AWS S3 in any region but `us-east-1`**;
- a MinIO server that is set to another region;
- any other store that checks the region against its own, as Backblaze B2 and Wasabi are reported to, for their other
  regions.

Such a store answers with an error, often `AuthorizationHeaderMalformed` or `SignatureDoesNotMatch`. There is no setting
for the region yet.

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

Any other CI can run the same command, with `markdown` installed and the secrets in its environment.

### A job for a bucket

| The site goes to | The job | Its secrets |
|---|---|---|
| a branch | the shipped one, as above | `CICD_WRITE_TOKEN` |
| a bucket | one of your own | `DOCS_BUCKET_KEY_ID`, `DOCS_BUCKET_SECRET` |
| both | one of your own | all three |

The shipped jobs declare the write token alone. An include line must grant all that a job declares, so with the bucket's
key in them every repository would have to grant it, also one without a bucket. A job of your own in
`.vendored/configs/git-cicd.json` takes the place of the include line and declares what it needs:

```json
"publish-state": {
  "name": "Publish State",
  "on": ["merge"], "branches": ["main"],
  "secrets": ["DOCS_BUCKET_KEY_ID", "DOCS_BUCKET_SECRET"],
  "setup": ".vendored/pkg/git-docs/setup-docs.sh",
  "steps": [[".vendored/pkg/git-docs/git-docs", "publish-state"]]
}
```

For both destinations add `CICD_WRITE_TOKEN` to its `secrets`; for the reference site the step is `publish`. Add the
secrets [in the repository's settings](../../git-cicd/docs/secrets.md).

## Delivering it elsewhere

A server and a hosting service each have their own tool and credential. A job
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

Publishing to a branch is git: a commit pushed to it. Two things around it differ from host to host. They are in a file
by the host's name, `hosts/github.com.py` beside the tool, which
[the four packages share](../../git-cicd/docs/platforms.md#adding-a-runner-or-a-host); a test fails when GitHub is named
in the tool.

git-docs asks it for the form a token takes in git, for the tokens to keep out of what is printed, and for the empty
files the branch holds beside the site. The docstrings of that file say how each is given.

`publish` in a repository on a host without such a file is refused, with the name of the file that is missing. When the
host is an instance of a known platform, say so in [`host`](../templates/config.schema#/properties/host). An `origin` that
is a path has no host: the site is pushed there as it is, without a token.
