# gt-f145: a shipped job may call a secret optional

git-cicd 0.38.0, git-docs 0.15.0.

## How `secrets_optional` and `secrets_optional_locally` combine

The first is about the include line, the second about a local check. The line is applied first: a secret it does not
grant is no longer the job's, so the local check never asks for it.

| The secret is in | Not granted by the line | Granted, and not set in a local check |
|---|---|---|
| neither | refused | the job is not run there |
| `secrets_optional` only | taken without it; nothing says it is unset | the job is not run there |
| `secrets_optional_locally` only | refused | the job runs, and the report says without which secret |
| both | taken without it; nothing says it is unset | the job runs, and the report says without which secret |

Tests: `test_optional_for_a_line_and_optional_locally`, `test_the_limit_still_bounds_a_secret_that_is_optional_locally`
and `test_a_secret_that_is_not_optional_is_refused_beside_one_that_is` in `git-cicd/tests/test_include_on.py`.

## Choices the brief left open

- **The secret is taken out of the job where the include line is read**, so the decision, the run, the report and the
  workflows see a job that does not declare it. None of them has a branch for it, and the runner's adapter is unchanged.
- **Its name still counts as one the config knows.** git-cicd removes from a script's environment the secrets that the
  config names and the job does not declare. Without this, a key set in a person's shell would reach the job in a local
  check although the line did not grant it, and `publish` would use it. Its value is hidden in what git-cicd prints, too.
- **All three are optional for git-docs, so a line may grant none.** Before, `{}` was refused for the lack of the write
  token. Now the job is taken and `publish` fails with the name of what is missing. The brief asks for all three to be
  optional, and only git-docs's config knows which one is needed.
- **The message of `publish`** is one text for both kinds of destination. It names the include line and, for a job of
  one's own, the job. It names no file of git-cicd's.
- **`jobs-doc` has a row** "Secrets an include line may leave out", beside the one for a local check.

## What each new part is for

- `secrets_optional`: the name the owner decided; there is no other. Without it a shipped job cannot tell a secret it
  always needs from one that only some repositories have.
- `JOB_SECRETS` in git-docs: the end of the two messages on a secret that is not set; without it the text is there twice.

There is no new function, option or environment variable.

## The three include lines

A scratch repository with the two releases as they would be tagged, installed by git-vendored 0.25.3 from a local copy
of the source. Its config has no job of its own and the line below; `generate`, then `validate`. What is shown of the
workflow is the `env` of the step that runs the job, in `git-cicd-merge.yml`; `git-cicd-manual-publish-docs.yml` has the
same secrets, and there is no other `secrets.` in either file.

A branch:

```text
"publish-docs": {"secrets": ["CICD_WRITE_TOKEN"]}
$ git-cicd validate
config ok: 1 job
          CICD_WRITE_TOKEN: ${{ secrets.CICD_WRITE_TOKEN }}
```

A bucket:

```text
"publish-docs": {"secrets": ["DOCS_BUCKET_KEY_ID", "DOCS_BUCKET_SECRET"]}
$ git-cicd validate
config ok: 1 job
          DOCS_BUCKET_KEY_ID: ${{ secrets.DOCS_BUCKET_KEY_ID }}
          DOCS_BUCKET_SECRET: ${{ secrets.DOCS_BUCKET_SECRET }}
```

Both:

```text
"publish-docs": {"secrets": ["CICD_WRITE_TOKEN", "DOCS_BUCKET_KEY_ID", "DOCS_BUCKET_SECRET"]}
$ git-cicd validate
config ok: 1 job
          CICD_WRITE_TOKEN: ${{ secrets.CICD_WRITE_TOKEN }}
          DOCS_BUCKET_KEY_ID: ${{ secrets.DOCS_BUCKET_KEY_ID }}
          DOCS_BUCKET_SECRET: ${{ secrets.DOCS_BUCKET_SECRET }}
```

The runner job of the first one, whole. The other two differ from it in the lines above only:

```yaml
  run-publish-docs:
    name: "Publish Docs / git-docs:publish-docs"
    needs: decide
    if: contains(needs.decide.outputs.own, '"publish-docs"')
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Check out the commit
        uses: actions/checkout@v4
        with:
          fetch-depth: 0
          fetch-tags: true

      - name: Run publish-docs (its own log group)
        env:
          BRANCH: ${{ github.ref_name }}
          BASE: ${{ github.event.before }}
          HEAD_SHA: ${{ github.sha }}
          GITHUB_TOKEN: ${{ github.token }}
          CICD_WRITE_TOKEN: ${{ secrets.CICD_WRITE_TOKEN }}
        run: |
          mkdir -p "$RUNNER_TEMP/git-cicd"
          python3 .vendored/pkg/git-cicd/git-cicd run-job publish-docs --trigger=merge --target="$BRANCH" \
            --source="$BRANCH" --base="$BASE" --head="$HEAD_SHA" \
            --setup --log-groups --result="$RUNNER_TEMP/git-cicd/result.json"

      - name: Upload its result
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: git-cicd-result-publish-docs
          path: ${{ runner.temp }}/git-cicd/result.json
          if-no-files-found: ignore
```

`test_a_line_grants_what_the_destinations_need` in `git-docs/tests/test_install.py` runs both jobs with each of the three
lines through `git-cicd run-job`, and looks at what was published. The bucket is a stand-in on the same machine. **No
real store was used**, and no run on a real runner was made.

## The update from the current releases

The same repository, started with git-cicd 0.37.0, git-docs 0.14.0 and the line for a branch, which stays as it is.

**`.vendored/install all`** brings both. The config is unchanged and the workflows are the same, byte for byte:

```text
git-cicd: 0.37.0 -> 0.38.0
git-docs: 0.14.0 -> 0.15.0
git-cicd: generated again, no file changed
$ git-cicd validate
config ok: 1 job
$ git-cicd verify
workflows match config
```

`ci/check-upgrade --local` passes from both baselines (the newest releases and those before them). Its config takes
`publish-docs` with `{"secrets": ["CICD_WRITE_TOKEN"]}`, and it was not changed.

**`.vendored/install git-docs` alone** ends with exit status 1, and so does any later command of the old git-cicd (2):

```text
git-docs: 0.14.0 -> 0.15.0
error: What the vendors generate could not be written again: .vendored/pkg/git-cicd/git-cicd generate failed:
.vendored/configs/git-cicd.json: include .vendored/pkg/git-docs/jobs.json: job publish-docs: unknown field
secrets_optional (allowed: name, on, branches, paths, setup, steps, cron, manual, blocking, inputs, secrets,
secrets_optional_locally, local)
```

The files of git-docs are then in the working tree, not committed. Updating git-cicd, or `all`, puts it right. git-docs's
changelog entry says which git-cicd its jobs file needs.

## This repository

Its include line stays. In a clone with the new git-cicd and the new `jobs.json` in place of the installed ones,
`generate` changes none of its 8 workflow files.
