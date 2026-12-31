# When a job runs

Every decision has a reason, and the report shows it. "Not needed" only happens on purpose: when git-cicd cannot tell
what changed, every job is needed.

**The rules are written by the tool that applies them.** `git-cicd docs <directory>` writes them, in the order they are
asked, to `git-cicd-rules.md`; the [documentation site](https://github.com/mangimangi/git-tools#documentation) shows the same page. This one
says why they are so, and what follows for a config.

## Why a job runs that did not seem concerned

- **A file no job claims makes every job needed.** Nothing says that it does not matter. Name it in a job's `paths`, or in
  `needs_nothing`.
- **A job's `paths` win over `needs_nothing`.** A file in both is a contradiction: one list says the job reads the file, the
  other that no job does. The job runs, since a check that was silently left out is worse than one too many, and
  [`validate` refuses such a config](config.md#files-that-need-no-job). For a job without `paths`, `needs_nothing` is the
  only statement: git-cicd cannot know what a script opens.
- **A job runs when its own script changed**, whatever its `paths` say, or a change to a check could merge unchecked.

## Keeping an update quiet

An update of a vendored tool changes files under `.vendored/`, among them its `jobs.json`, and perhaps the generated
workflows. It needs few jobs when some job's `paths` cover `.vendored/**` and `.github/workflows/git-cicd-*.yml`, as a
job that runs `.vendored/check` does, and every other job has `paths`. Without the first, those files are in no job's
`paths`, and every job is needed.

## Pushes that create or delete a branch

A push that deletes a branch runs nothing. For one that creates a branch there is nothing to compare with, so every
`merge` job of the branch is needed.
