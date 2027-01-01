# gcd-c131: the host facts `access.write` and `ci.contributors_requiring_run_approval`

The record of gcd-c131. Version: git-cicd 0.36.0.

## For the owner to decide

1. **`access.write` is never `met` for a repository of a personal account, such as `mangimangi/git-tools`.** GitHub has
   no call that shows a token which apps are installed there, and an app with Contents: write can push. A `met` that had
   not looked at the apps would be false, so the fact is unknown (exit 3). The reason names everyone else who can write,
   so an extra account is seen there, but as unknown and not as `differs`. The example of the issue,
   `["user:mangimangi"]` with `exactly`, therefore does not pass today. The other way is to leave the apps out for a
   personal account and say so in the document only; it was not taken, since the report would then say `met`.
2. **The same for an organization's repository when an app with Contents: write is installed on selected repositories.**
   GitHub shows that it is selected, not which repositories. The reason names the app.
3. **GitHub has a setting between `new` and `none`.** It is reported as `new-to-host`, which no statement can ask for.
   Whether it becomes a fourth value is open.

## What was read, and how sure it is

Read on 2027-01-01 in the public sources of GitHub's documentation: `github/rest-api-description`
(`api.github.com.json`) and `github/docs` (the pages on approving runs and the Actions settings, and the permission data
for fine-grained tokens). `docs.github.com` itself was refused by the session's proxy.

Of real answers, the session could read two for `mangimangi/git-tools`: the repository, and `/teams`, which is 200 with
an empty list for a personal account and names `administration=read` as its permission. The proxy refused the
collaborators, the keys and the approval setting. **Those answers in the tests are stand-ins in the documented shape**;
a run of `workspace check` with the owner's token is what would prove them.

## The calls and their permissions

| Fact | Call | Permission of a fine-grained token |
|---|---|---|
| `access.write` | `GET /repos/{owner}/{repo}` (is the owner a user or an organization) | Metadata: read |
| | `GET /repos/{owner}/{repo}/collaborators` | Metadata: read, and the token's owner must have write access |
| | `GET /repos/{owner}/{repo}/teams` | Administration: read |
| | `GET /repos/{owner}/{repo}/keys` | Administration: read |
| | `GET /orgs/{org}/installations`, for an organization's repository | the organization permission Administration: read, and the token's owner must own the organization |
| `ci.contributors_requiring_run_approval` | `GET /repos/{owner}/{repo}` (public or private) | Metadata: read |
| | `GET .../actions/permissions/fork-pr-contributor-approval`, public | Administration: read |
| | `GET .../actions/permissions/fork-pr-workflows-private-repos`, private | Administration: read |

The calls that would list an account's installed apps take something else than such a token:
`GET /repos/{owner}/{repo}/installation` and `GET /users/{username}/installation` the key of the app itself,
`GET /user/installations` and `.../installations/{id}/repositories` a user's token made by an app.

`git-cicd docs` prints the permissions, from `GITHUB_NEEDS`, where those of the other facts are.

## Who is listed in `access.write`

- A collaborator or a team is listed when `permissions.push` is true, which it is for write, maintain and admin. Triage
  and read are left out. An answer without it makes the fact unknown.
- GitHub's list of collaborators holds everyone who can write, also through a team or as an owner of the organization.
  Such a person is listed as a user beside the team.
- The owner is added when it is a user, since the documentation does not say that the list of collaborators holds it.
- **A deploy key that can write is `app:deploy-key`**, the word `branch.bypass` has for it. It is no account, team or
  app in GitHub's words, but it can push, which is what the fact is about.
- An app is listed when it has Contents: write, is not suspended and is installed on all repositories.
- GitHub lists a team of a public repository only when the team was given it explicitly. The people of a team it leaves
  out are still among the collaborators.

## GitHub's settings and the three values

| Repository | GitHub's setting | Value |
|---|---|---|
| public | `all_external_contributors`: "Require approval for all external contributors" | `external` |
| public | `first_time_contributors`: "Require approval for first-time contributors" (GitHub's default) | `new` |
| public | `first_time_contributors_new_to_github`: "... who are new to GitHub" | `new-to-host`: weaker than `new`, and none of the three |
| public | any other word | unknown |
| private | workflows run for forks' pull requests, approval required | `external` |
| private | workflows run for forks' pull requests, no approval required | `none` |
| private | no workflow runs for forks' pull requests | `external`: nobody's code from outside runs without a person |

- GitHub has no setting that means `none` for a public repository.
- "First-time" is GitHub's word for who has had no commit or pull request merged into the repository.
- Workflows on `pull_request_target` never wait for an approval. They run the base branch's files, not the author's.

## What is new in the program, and what breaks without it

- The form `WRITERS`: `access.write` is a list of names with a kind, as `branch.bypass`, that may say `exactly`, as
  `branch.required_statuses`; neither form had both.
- The form `RUN_APPROVAL`: without it a statement with a misspelt value is accepted and never met.
- `CHOICES`, in place of `VISIBILITIES`: the two forms of a few words share one check.
- `AT_LEAST_FORMS`: the two forms with `exactly` share the comparison, the conflict rule and the JSON that statuses had.
- In the facts file, a reader for each fact, `GITHUB_RUN_APPROVAL` (the mapping above) and `_can_push` (collaborators
  and teams say it in the same words). `GitHub.get` takes a path below `/orgs/`, without which the apps cannot be read.

No requirements file and no workspace file names either fact. The tests of git-vendored's and git-semver's requirements
files hold the vocabulary: twenty now. Tests raise no version.
