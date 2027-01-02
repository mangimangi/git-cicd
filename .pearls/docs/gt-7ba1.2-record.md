# gt-7ba1.2: `git-cicd state`

git-cicd 0.39.0.

## What is new, and what breaks without it

| New | What for |
|---|---|
| `git-cicd state <directory>`, `cmd_state` | The command the epic decides; without it the state site says nothing of git-cicd. |
| `job_record` | A job of the resolved config as a record; without it the kind `jobs` has nothing to show. |
| `policy_records` | The statements of the workspace file and of the requirement files here, as records; without it there is no kind `policy`. |
| `templates/jobs.schema`, `jobs.view.json`, `policy.schema`, `policy.view.json` | What each field is and how the list is shown; `build-state` refuses a kind without them. |

No option, setting or environment variable is new.

## Choices

- **The jobs are those of `load_config`**, which has applied each include line's limit: `secrets` are the granted ones.
  The file is read a second time only for `config.json`, which hands it over as it is written.
- **A record has what of the config decides about the job, beside the job's own fields**, so that a reader need not open
  the config: `needs_nothing` in a job without `paths`, since any other change needs it; `runner_branches`, when it is
  set, in a job on `open` or `merge`; `scripts` and `included_from`, since a change to one of those makes the job needed
  whatever its `paths`. A job that only runs on a schedule or by hand has neither of the first two: no rule asks them.
- **What a job does not have is left out**, not `null`. The description of `paths` says what its absence means.
- **The id of a policy record is its file, and its place in that file's list**: `git-cicd.workspace.json: policy[0]`,
  `<path>: requires[2]`. A file is there once and a place in it too, so it is unique; the same files give the same ids.
  These are the words an error about the statement begins with. A statement that moves in its list gets another id.
  The list shows the fact as a record's name.
- **The requirement files are the tracked ones of this checkout** that `requirements` matches, and the schema says that
  those of other repositories are not there.
- **A requirement file that is not one fails the command**, as the workspace file does: leaving it out would show a
  policy that is not whole.
- **A field of these schemas has no `title`**, which a kind's schema may have for the viewer: `.vendored/configs/git-docs.json`
  lists the schema for the documentation site too, and git-docs refuses a `title` there on anything but a definition.
  Allowing it would be a change of git-docs, which the job `publish-docs` runs as it is installed, so the site would fail
  until the next update. The pages show the names of the fields, which are those of the config.
- `test_semver_files_list_every_template` named two templates and now reads `install.json`, so a file that is installed
  and not in git-cicd's `files` fails it. That is how the four new files are held to be there.

## Real runs

This repository, with the source (`git-cicd/git-cicd state`): `config.json`, `config.schema` and the kind `jobs`, **14
records** (9 of its own, 5 taken); no workspace file, so no `policy`. Exit 0.

A scratch repository with a job of its own, `check-host` taken with `"on": []` from a copy of git-cicd's jobs file, and a
workspace file with two statements whose `requirements` matches a copy of git-cicd's `git-host.requires.json`:

```text
jobs     2 records   test (no paths, needs_nothing []), check-host (no trigger, its secret CICD_READ_TOKEN)
policy   4 records   git-cicd.workspace.json: policy[0], policy[1]
                     t/git-host.requires.json: requires[0], requires[1]
```
