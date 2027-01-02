# gt-b37e: a site may be published to a bucket

git-docs 0.14.0.

**No real store was used.** All below was run against a stand-in on the same machine. The first proof against a real
store is the owner's, after the release.

## The three cases of secrets

| The site goes to | Job | Works |
|---|---|---|
| a branch | the shipped `publish-docs` / `publish-state`, unchanged | yes, with `CICD_WRITE_TOKEN` alone |
| a bucket | a job of the repository's own, in `publishing.md` | yes, with the bucket's two secrets alone |
| both | the same, with the write token added | yes |

**The two shipped jobs cannot cover all three with the git-cicd there is.** What was read and tried:

- A declared secret that is not set does not stop a job on the runner: the job goes on and its report has a note. Only a
  local `check` leaves the job out. So this is not what is in the way.
- An include line must grant every secret the job declares (`_limit_errors` in `git-cicd/git-cicd`). With the two secrets
  added to the shipped jobs, `validate` refuses a config whose line is today's, and so the update of every repository
  that has one:

  ```text
  .vendored/configs/git-cicd.json: include .vendored/pkg/git-docs/jobs.json: job publish-docs: secret DOCS_BUCKET_KEY_ID
  is not in the include line's limit (allowed: CICD_WRITE_TOKEN); widening it is an edit to the include line
  ```

  A branch-only repository would have to grant the bucket's key, and a bucket-only one the write token.
- Shipping a job more for a bucket would be a new public name, which the brief rules out.

**What is missing in git-cicd**: a way for a shipped job to say that a secret is optional, so that an include line that
does not grant it takes the job without it, in place of the refusal. With that the shipped jobs would declare all three,
each repository would grant what it uses, and the job of one's own would go.

`test_a_job_of_the_repositorys_own_publishes_to_a_bucket` runs that job through `git-cicd run-job`, for a
bucket and for both.

## Choices the brief left open

- **The bucket is named in the path**, `<endpoint>/<bucket>/<key>`. The `endpoint` is then the host that is called, as
  written; no name has to resolve below it and no certificate has to cover one, which a self-hosted store and a bucket
  with a dot in its name would need. DigitalOcean's page "Spaces Limits" says path-style requests are supported. A
  third-party guide says they are not reliable there, so this is the first thing to look at if the owner's proof fails.
- **The region.** Cloudflare's R2 documentation says `us-east-1` is an alias of its region `auto`; DigitalOcean's SDK
  pages use `us-east-1` in their examples, though its API reference shows the region's own name in the signature's
  scope. Left out: AWS elsewhere, a MinIO server set to another region. Backblaze B2 and Wasabi are named as "reported":
  only forum posts and guides were found, no page of theirs. All these pages were read as search
  results, since the sandbox's proxy refuses the sites themselves.
- **GET in place of the listing.** The brief counts put, list and delete, and has the old list read from the bucket:
  that is a GET of one object. Nothing needs a listing.
- **The list is put after the files and before the deletions, as the brief has it, and names the files still to be
  deleted until they are.** With the new list alone there, a publish that fails among the deletions would leave files no
  list names, which no later publish removes. It costs one more PUT, only when a page goes.
- **What stays after a failure**: a page put by a publish that failed before its list, and that the next site has not
  got. No list names it. `publishing.md` says so.
- **What the list of a site further down names is not deleted**, as in a branch (gt-258c): one GET for each directory
  that has a file to delete.
- **Every file is put each time.** Knowing that a site is unchanged needs a listing and trust in what a store's `ETag`
  is. The state site changes each time anyway.
- **Only the files on the built site's list are put**, so the empty files a host needs in the branch do not reach the
  bucket.
- **The content types are the standard library's own table**, not the machine's, plus `.woff2`, which an older Python
  lacks. Texts are sent with `charset=utf-8`.
- **A 404 to the GET or to a DELETE is no error**: there is no old list, or the file is gone already.
- **A store's error is shown as its status and its `Code`**, never its text, which quotes the key.
- **A destination that is refused before the build (exit 2) does not keep the other from being tried.** The command ends
  with the higher of the two codes. Every such line begins with `the branch <name>:` or `the bucket s3://...:`, also when
  there is one destination. `refuse_docs_branch` no longer needs the command's name.
- **A prefix has letters, digits, `.`, `_`, `-`**, and no slash at the end. An endpoint has no path and no credentials.
- **The same bucket at two endpoints is two places** in the check for an overlap.
- `setup-docs.sh` keeps the two secrets from pip, as it does the tokens.

## The stand-in and `https`

The stand-in is the standard library's server behind TLS, with a certificate that `openssl` makes for the test run. The
tool is told to trust it by `SSL_CERT_FILE`, a variable of OpenSSL's own. So git-docs has no exception: the schema's
pattern refuses every endpoint but `https://`, also `http://127.0.0.1`, and a test shows that a certificate the machine
does not trust ends the publish before any request. The stand-in refuses a request whose signature is not right.

## What each new part is for

- `bucket`, `endpoint`, `DOCS_BUCKET_KEY_ID`, `DOCS_BUCKET_SECRET`: the brief's names. There are no others.
- `bucket_place`: where in the bucket a site sits; the overlap check and the publish would else compute it twice.
- `_places`: a site's places by store; without it the overlap rule is written once for a branch and once for a bucket.
- `content_type`: without it a browser is given pages it downloads instead of showing.
- `bucket_authorization`: the signature; separate, so that AWS's published examples can be put to it.
- `bucket_request`: the one way to ask the store; without it signing and errors are written for each call.
- `bucket_destination`: the second function of the shape of `branch_destination`. Inside it, `send` has the site's place
  and `listed` reads a list, the site's own or that of one further down.
- `attempt` in `_publish`: without it the first failure would end the command and the other place would get nothing.

## The requests, as the stand-in saw them

Two sites below `s3://sites/p`, the state site in `state`. Each is published; then the page `guide` is taken from the
reference site and it is published again.

```text
$ git-docs publish
published the site of 4b9786b to s3://sites/p
GET /sites/p/.git-docs
PUT /sites/p/fonts/OFL-bricolage-grotesque.txt
PUT /sites/p/fonts/OFL-ibm-plex-mono.txt
PUT /sites/p/fonts/OFL-ibm-plex-sans.txt
PUT /sites/p/fonts/bricolage-grotesque-latin-opsz-normal.woff2
PUT /sites/p/fonts/ibm-plex-mono-latin-400-normal.woff2
PUT /sites/p/fonts/ibm-plex-mono-latin-500-normal.woff2
PUT /sites/p/fonts/ibm-plex-mono-latin-600-normal.woff2
PUT /sites/p/fonts/ibm-plex-sans-latin-400-normal.woff2
PUT /sites/p/fonts/ibm-plex-sans-latin-600-normal.woff2
PUT /sites/p/index.html
PUT /sites/p/style.css
PUT /sites/p/tool/README.html
PUT /sites/p/tool/docs/guide.html
PUT /sites/p/tool/index.html
PUT /sites/p/.git-docs
$ git-docs publish-state
published the site of 4b9786b to s3://sites/p
GET /sites/p/state/.git-docs
PUT /sites/p/state/fonts/OFL-bricolage-grotesque.txt
PUT /sites/p/state/fonts/OFL-ibm-plex-mono.txt
PUT /sites/p/state/fonts/OFL-ibm-plex-sans.txt
PUT /sites/p/state/fonts/bricolage-grotesque-latin-opsz-normal.woff2
PUT /sites/p/state/fonts/ibm-plex-mono-latin-400-normal.woff2
PUT /sites/p/state/fonts/ibm-plex-mono-latin-500-normal.woff2
PUT /sites/p/state/fonts/ibm-plex-mono-latin-600-normal.woff2
PUT /sites/p/state/fonts/ibm-plex-sans-latin-400-normal.woff2
PUT /sites/p/state/fonts/ibm-plex-sans-latin-600-normal.woff2
PUT /sites/p/state/index.html
PUT /sites/p/state/style.css
PUT /sites/p/state/t/a.html
PUT /sites/p/state/t/b.html
PUT /sites/p/state/t/index.html
PUT /sites/p/state/.git-docs
$ git-docs publish
published the site of 4b9786b to s3://sites/p
GET /sites/p/.git-docs
GET /sites/p/tool/docs/.git-docs
GET /sites/p/tool/.git-docs
PUT /sites/p/fonts/OFL-bricolage-grotesque.txt
PUT /sites/p/fonts/OFL-ibm-plex-mono.txt
PUT /sites/p/fonts/OFL-ibm-plex-sans.txt
PUT /sites/p/fonts/bricolage-grotesque-latin-opsz-normal.woff2
PUT /sites/p/fonts/ibm-plex-mono-latin-400-normal.woff2
PUT /sites/p/fonts/ibm-plex-mono-latin-500-normal.woff2
PUT /sites/p/fonts/ibm-plex-mono-latin-600-normal.woff2
PUT /sites/p/fonts/ibm-plex-sans-latin-400-normal.woff2
PUT /sites/p/fonts/ibm-plex-sans-latin-600-normal.woff2
PUT /sites/p/index.html
PUT /sites/p/style.css
PUT /sites/p/tool/README.html
PUT /sites/p/tool/index.html
PUT /sites/p/.git-docs
DELETE /sites/p/tool/docs/guide.html
PUT /sites/p/.git-docs
```
