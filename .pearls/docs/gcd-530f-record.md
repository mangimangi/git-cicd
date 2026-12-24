# gcd-530f: legacy, dead code and lanes out of git-cicd

The record of gcd-530f. Version 0.17.0. `git-cicd/git-cicd`: **7,682 lines before, 7,578 after**
(the header's new list adds about 40). Line numbers are those of the file before, at `0e9f3b0`.

## One conflict in the brief, for the owner

The brief wants every trace of lanes gone *and* this repository's generated workflows byte-identical. The
paragraph about lanes is comment text of the `per-job` templates, so it is part of those workflows: both
cannot hold. The byte-identity is the acceptance criterion, so **the files under
`git-cicd/templates/workflows/` are untouched and still hold a comment that is now false**:

- `open.yml` and `merge.yml`, the `__PER_JOB__` text: "With `max_parallel` N in the config the jobs are
  dealt ... into N lanes ... Without `max_parallel` nothing bounds them."
- `open.yml`, the overlap rule: "with `max_parallel` in the config, one per pull request and lane".

Deleting them is a comment-only change of the generated files, for the next unit that changes a template.
The templates had no lane markers: `_lane_text` replaced ordinary lines.

## Removed

| What | Lines before |
|---|---|
| `OLD_MANUAL_WORKFLOW_PATH`, and its removal in `stale_paths` | 67-70, 2692-2696 |
| `LEGACY_WORKFLOW_PATH`, and its removal in `stale_paths` | 72-74, 2697-2700 |
| `LANE_TRIGGERS` and the lane comment above `DEFAULT_MAX_PARALLEL` | 85-89 |
| the stale comment above `INPUT_NAME_RE` | 164-167 |
| `OLD_FORM_JOB_FIELD` and its exception in `manual_input_values` | 184-188, 451-452, 462 |
| `job_lanes` | 782-795 |
| `max_parallel_set` | 1157 |
| `_article` (one caller, inlined) | 1596-1597 |
| `manual_job_key` and its calls in `decide` and `run_job` | 2305-2315, 1616, 1950-1951 |
| `template_trigger` (`render_workflow` now requires its trigger) | 2395-2397, 2516 |
| `_lane_text` and its use in `own_jobs_block` | 2406-2422, 2464, 2482-2483 |
| guards for a trigger that is none, in `own_jobs_block` and `render_workflow` | 2458, 2523-2524 |
| `has_cron_jobs`, `has_manual_jobs`, `has_trigger_jobs`, `has_merge_jobs`, `has_open_jobs` (inlined in `rendered_triggers`) | 2548-2565 |
| the `templates=` parameter of `render_workflows` | 2635, 2647-2649 |
| the fallbacks for a result without a step's `file` or the setup's `script` (`run_job` always writes both) | 2985, 2993-2998 |
| `default_target` | 3347-3350 |
| `STATEMENT_KEYS` (read by nothing) | 3798 |
| "0.4.2 or earlier" in `start`'s 404 message | 4836-4838 |
| parameters only tests passed: `env` of `start_run` and `platform_token`, `text` of `load_policy`, `token` of `scrub`, `cwd` of `repo_root` | 3665, 4741, 4097, 4192, 275 |
| parameters never read: `config` of `manual_input_values` and `check_trigger` | 446, 1370 |
| history told in comments and docstrings, now the contract: `runner_job_id`, `write_github_output`, `open_branches_block`, `own_jobs_block`, `render_workflow`, `stale_paths`, the workspace header | 777, 1723, 2265, 2446, 2496, 2669, 3711 |

Their tests went with them, and the sentences about them in `README.md`, `AGENTS.md`, `install.sh` and
`config.schema`.

## Corrected

- The header of "platform adapter: GitHub" claims only that the API is reached there, and lists by name where
  else GitHub is assumed and what outside reads a token's variable. The `platform_token` docstring and two
  comments that sent the reader there for everything platform-specific say the same. A test
  (`test_the_header_names_what_exists`) fails when a listed name is gone; it cannot find a missing one.
- The module docstring lists `run-jobs` and `docs publish`.

## The generated workflows, before and after

Rendered by the tool and templates of `0e9f3b0` and by this commit's; the texts were compared whole
(`==`), the first 16 digits of each sha256 are shown, before then after:

```
this repository's config (per-job, no max_parallel)
   2a56420b5c219b0a 2a56420b5c219b0a .github/workflows/git-cicd-open.yml
   e64c5f150cc55cc4 e64c5f150cc55cc4 .github/workflows/git-cicd-merge.yml
   4679a61809cf9fd3 4679a61809cf9fd3 .github/workflows/git-cicd-manual-check-vendor-contract.yml
   2809a0ed81e032dc 2809a0ed81e032dc .github/workflows/git-cicd-manual-check-upgrade.yml
   6b946a88d9f23672 6b946a88d9f23672 .github/workflows/git-cicd-manual-update-vendored.yml
   0f6aa944d9bbe110 0f6aa944d9bbe110 .github/workflows/git-cicd-manual-remove-vendored.yml
   a35767507beed6de a35767507beed6de .github/workflows/git-cicd-manual-release.yml
   9384c2ed718ae692 9384c2ed718ae692 .github/workflows/git-cicd-manual-publish-docs.yml
the same jobs, runner_jobs absent (single, the default)
   3586af47dc8c94b0 3586af47dc8c94b0 .github/workflows/git-cicd-open.yml
   180c9036cac37f1d 180c9036cac37f1d .github/workflows/git-cicd-merge.yml
   a05d11aef81513c1 a05d11aef81513c1 .github/workflows/git-cicd-manual-check-vendor-contract.yml
   8b503b21a69ba92c 8b503b21a69ba92c .github/workflows/git-cicd-manual-check-upgrade.yml
   b44220bbfb6b7a41 b44220bbfb6b7a41 .github/workflows/git-cicd-manual-update-vendored.yml
   d61a12dda1990486 d61a12dda1990486 .github/workflows/git-cicd-manual-remove-vendored.yml
   07b0167534408bac 07b0167534408bac .github/workflows/git-cicd-manual-release.yml
   fed847ef49dc5bb4 fed847ef49dc5bb4 .github/workflows/git-cicd-manual-publish-docs.yml
```

Tests that stay: `test_runner_jobs.py` compares `single` with the recorded output of 0.13.2 byte for byte,
and `test_max_parallel_changes_no_generated_workflow` holds that the field changes no file in either mode.

## Kept, and why

- Secret-job grouping, the two runner modes, the docs generator, the workspace check: not in this unit.
- Functions called by name nowhere: the `github_*` fact readers (registered in `ADAPTERS` by their
  decorator) and `extendMarkdown` (called by the package markdown).
- `workflow=` and `out=` of `report`, `tool=` of `verify_workflow`, `argv` of `main`: only tests pass
  them, as the way to run the function without the installed layout or the real output.
- Single-caller helpers that name a step of a longer function (`manual_config`, `branches_block`, ...).

## Found and left

- The wait step in `merge.yml` and `manual.yml` still names `git-cicd-manual.yml` (0.4.2 and earlier) in
  its filter and comment, and `manual.yml` says `generate` removes that file: false now, left for the same
  byte-identity.
- `install.sh` still removes `templates/workflow.yml` and handles the tags of git-vendored before 0.4.0:
  legacy of the installer, not the tool.
- `README.md` keeps its other "Upgrading to 0.x" sections, and `AGENTS.md` still says everything only the
  platform knows is in the adapter section: for the unit that rewrites the documents.
