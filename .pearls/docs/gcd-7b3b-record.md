# gcd-7b3b: an update that needs a config edit gets its pull request

## 1. Where the one rule lives

`regenerate` in `git-vendored/templates/install` is the one place that says a generating command failed, and
`regeneration_note` the one section about it, whichever vendor's command it was.

- `install_from` has one branch for `--pr`: on `CommandFailed` it keeps the reason and goes on, with nothing generated.
  The check for files that are not the vendor's (`not_its_own`) and the all-or-nothing write are the same lines for both.
- `run` gives the reasons to `regenerate`, which fails with them as with a failure of its own. From there on the error
  line, the section, exit 1 and the pull request are the code that was there.
- After such a failure `regenerate` runs no command, as it already took nothing when one failed. The failed command is not
  tried again after the other vendors of an `all` run: `not_its_own` can be asked only at the vendor's own install, before
  its new manifest is written, so a second try could replace a repository's file unseen. If another vendor's update was
  the cure, the named command succeeds on the branch.
- Auto-merge: `_pr_metadata` does not ask `_automerge_decision`, which is as it was, when the update is not complete.
  This also holds for another vendor's failure, where it was requested before. The function keeps its parameters because
  `test_owner_tools_automerge.py` calls it in the installed release and, in `check-upgrade`, in this source.

**One text or two.** The refusal and the error share their variable part, the reason ("<command> failed: <last line>"),
which is made once, in `generated`. The sentences around it stay two: one says that nothing was changed, the other that
the change is there without its generated files. The refusal has one more sentence, only for a command that failed.

**Deleted or joined.** No function went. The two places in `_pr_metadata` that made a branch name are one.

### What is new, and what breaks without it

- `CommandFailed`, a kind of `GenerateFailed`: without it a command that writes outside its `paths` would be proposed too.
- The parameter `failed` of `install_from`, `install_new_vendor`, `install_existing_vendor` and `regenerate`: it says that
  the run proposes, and carries the reasons. Without it the reason does not reach the pull request.
- `regen_failure` and `base` of `get_pr_metadata`: without them auto-merge is requested for an incomplete update, and the
  description of a second run says it was requested when it was not.
- `create_pull_request` started on the install branch neither makes the branch nor opens a pull request: without it the
  second run ended in git's "a branch named ... already exists".

No option, setting, variable or file name is new.

`git-vendored/templates/install`: 3516 lines before, 3559 after.

## 2. The real case

A scratch repository; this repository's tags as the vendor's source; the host's API replaced by `GitHubApi` of
`ci/pytest-plugins/adapter_cases.py`, so **no call was made to the real host**. git-cicd 0.33.2 was installed by the
released git-vendored 0.21.1, with this config and `"automerge": true` in its registry:

```json
{"jobs": {"test": {"on": ["open"], "branches": ["main"], "steps": ["ci/t.sh"], "permissions": {"packages": "read"}}}}
```

Then this source's `.vendored/install git-cicd --version 0.35.0`:

- **Without `--pr`**: exit 1, `git status` empty, and "git-cicd was not installed: .vendored/pkg/git-cicd/git-cicd generate
  failed: config: jobs.test: unknown field permissions (allowed: ...). The repository is as it was. The update job, or
  --pr, proposes it on a branch where the config can be edited."
- **With `--pr`**: exit 1, "Created PR". The branch `chore/install-git-cicd-v0.35.0` changes 14 files, all under
  `.vendored/pkg/git-cicd/` and `.vendored/manifests/`; both workflows are those of 0.33.2. No auto-merge request was
  sent. The pull request held:

  > Automated vendor update for **git-cicd**.
  >
  > **Version:** `0.33.2` → `0.35.0`
  >
  > **Auto-merge:** not requested: files that vendors generate could not be written again.
  >
  > ### Files not generated again
  >
  > (the sentence, then the reason:) `.vendored/pkg/git-cicd/git-cicd generate failed: config: jobs.test: unknown field
  > permissions (allowed: name, on, branches, ...)`
  >
  > Fix the cause, then run on this branch, and commit what changes: `.vendored/pkg/git-cicd/git-cicd generate`

- **On the branch, after `permissions` was removed**: the named command wrote both workflows, and `git-cicd verify` said
  "workflows match config" (exit 0).
- **Or, in a copy, the same update with `--force --pr`** on the branch: exit 0, a commit with the config and both
  workflows, the pull request's title and description updated without the section, and the same from `verify`.

## 3. The tests

`TestConfigEdit` in `git-vendored/tests/test_generated_again.py`: one vendor and `all`, each with its second run on the
branch; the named command; the list of vendors left out; the refusals without `--pr`, for a write outside `paths` and for
a file that is not the vendor's, also when the command fails; a first install; another vendor's failure.

## 4. What changes for a consumer

- The job `update-vendored` opens a pull request for such an update, and still fails.
- `all` has it with the first update to this release, since the target git-vendored does the run. The update of another
  vendor by its name is done by the installed git-vendored, so it has it once this release is installed.
- Auto-merge is no longer requested when another vendor's files could not be generated again.
- Versions: git-vendored 0.24.0.

## 5. For the owner

- **An update started again from the base branch replaces the branch**, and a config edit on it, since an install branch
  is pushed over. That was so for every edit on such a branch; `updating.md` now says not to do it.
- **Auto-merge that an earlier run requested stays requested.** When an open pull request with auto-merge gets a later
  update that is not complete, only the host could take the request back, and no adapter function does. The branch's
  required check has to stop it. A new adapter function is the owner's decision (rule 11).
- `AGENTS.md` had no place that says what a changelog entry holds. The sentence is under "Releasing".
