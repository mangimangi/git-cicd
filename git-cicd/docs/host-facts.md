# Reading GitHub's settings

[`git-cicd workspace check`](workspace.md) reads each fact from the host in the repository's URL. It has one reader,
for GitHub (`github.com`). The reader only reads: requests to the REST API, and one fixed GraphQL query for the merge
settings, which REST leaves out for a read-only token.

A fact the token may not read, or that GitHub does not answer, is *unknown*, with the reason and the permission needed.
It is never taken as met.

## Token permissions

What `CICD_READ_TOKEN` needs, as a fine-grained token's repository permissions. A classic token needs `repo`, and an
administrator's for the facts marked Administration.

| Fact | What is read | Permission the token needs |
|---|---|---|
| `repository.visibility` | the repository | Metadata: read |
| `merge.methods` | the merge settings | Metadata: read |
| `merge.delete_source_branch` | the merge settings | Metadata: read |
| `merge.auto_merge_allowed` | the merge settings | Metadata: read |
| `branch.change_request_required` | branch protection and rulesets | Administration: read |
| `branch.required_statuses` | branch protection and rulesets | Administration: read |
| `branch.up_to_date_before_merge` | branch protection and rulesets | Administration: read |
| `branch.required_approvals` | branch protection and rulesets | Administration: read |
| `branch.force_push` | branch protection and rulesets | Administration: read |
| `branch.deletion` | branch protection and rulesets | Administration: read |
| `branch.bypass` | branch protection and rulesets' bypass actors | Administration: read |
| `tag.protected` | tag rulesets | Metadata: read |
| `secret.present` | secret names of the repository and those its organization shares | Secrets: read |
| `ci.may_open_change_requests` | the workflow permissions | Administration: read |
| `ci.schedules_enabled` | the Actions settings and the workflows' states | Administration: read and Actions: read |

The merge settings need a token even for a public repository.

## Branch and tag rules

Every active rule GitHub has for the pattern counts: classic branch protection and rulesets, the organization's too. A
ruleset applies when its conditions name the pattern itself, all branches or the default branch, or match a plain name,
and do not exclude it. The strictest rule is reported:

| Fact | With several rules | With none |
|---|---|---|
| `branch.change_request_required`, `branch.up_to_date_before_merge` | required if any rule requires it | not required |
| `branch.required_statuses` | all of them together | none |
| `branch.required_approvals` | the highest number | 0 |
| `branch.force_push`, `branch.deletion` | allowed only if no rule forbids it | allowed |
| `branch.bypass` | everyone any rule lets bypass | nobody |
| `tag.protected` | an action is allowed only if no rule forbids it | all allowed |

## How names map

- **`branch.bypass`** from classic protection: `role:admin` unless administrators are included, and `user:<login>`,
  `team:<slug>`, `app:<slug>` for its allowances.
- **`branch.bypass`** from a ruleset: `role:admin`, `role:maintain`, `role:write`, `role:organization-admin`,
  `team:<id>`, `app:<id>`, `app:deploy-key`.
- **`tag.protected`**: the rule `creation` forbids create, `update` or `non_fast_forward` forbids move, `deletion`
  forbids delete.
- **`ci.may_open_change_requests`**: "Allow GitHub Actions to create and approve pull requests".
- **`ci.schedules_enabled`**: Actions is enabled and no workflow is disabled for inactivity.
- **`repository.visibility`**: GitHub's `internal` is reported as `private`.
