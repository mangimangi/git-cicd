# A workspace

A workspace is a repository an owner keeps for the repositories they manage. Its file `git-cicd.workspace.json`, at its
root, names them, and optionally the owner's own policy for them.

Where a repository is hosted holds settings git does not: which statuses must pass before a merge, whether a tag may
move, which secrets CI has. Tools rely on them. A tool states what it needs in a file `git-host.requires.json`;
`git-cicd workspace check` gathers those files from each repository, adds the policy, reads the facts from the host and
reports what is met and what differs. It only reads: changing a setting is left to the owner.

The smallest file names the repositories, which is all `workspace list` needs:

```json
{
  "format": 1,
  "repositories": {
    "git-semver": {"url": "https://example.org/someone/git-semver"}
  }
}
```

**Keep a workspace private**, and the output of the check with it: the report names missing secrets and who may bypass
a branch's rules.

## Running the check

Take the job `check-host` that git-cicd ships ([its include line](include.md#the-job-git-cicd-ships)); it runs weekly
and by hand. Give the workspace the secret `CICD_READ_TOKEN`, a token that can read the repositories and
[what each fact needs](host-facts.md#token-permissions). By hand, from the workspace's checkout:

```bash
CICD_READ_TOKEN=... .vendored/pkg/git-cicd/git-cicd workspace check
```

## The formats

Two files, both JSON with `"format": 1`:

- `git-host.requires.json`: what one tool needs of the place a repository using it is hosted. The tool ships it.
- `git-cicd.workspace.json`: which repositories the workspace covers, where in each the installed tools' requirement
  files are, and the owner's policy.

Both hold **statements**. A statement names a fact in neutral words, what it must be, and `why` in one sentence. An
invalid file is an error (exit status 2) that names the file, the statement and the problem; an unknown key is one too.
The schemas are `templates/requires.schema` and `templates/workspace.schema` of the package.

### git-host.requires.json

```json
{
  "format": 1,
  "tool": "git-semver",
  "requires": [
    {"fact": "tag.protected", "pattern": "v*", "move": false, "delete": false,
     "why": "a released version's tag must never point at another commit"},
    {"fact": "branch.up_to_date_before_merge", "pattern": "main", "is": true,
     "why": "two pull requests can otherwise bump to the same version"}
  ]
}
```

| Key | Value |
|---|---|
| `format` | `1` |
| `tool` | the tool's name, a non-empty string |
| `requires` | a list of statements |

### git-cicd.workspace.json

With something for `workspace check` to check:

```json
{
  "format": 1,
  "repositories": {
    "git-semver": {"url": "https://example.org/someone/git-semver"}
  },
  "requirements": [".vendored/pkg/*/git-host.requires.json"],
  "policy": [
    {"fact": "merge.methods", "is": ["squash"], "why": "one commit per pull request on main"},
    {"fact": "branch.required_approvals", "pattern": "main", "is": 0,
     "repositories": ["git-semver"], "why": "the owner merges; there is no second reviewer"}
  ]
}
```

| Key | Value |
|---|---|
| `format` | `1` |
| `repositories` | an object: name → `{"url": "..."}`; the URL is any URL git can fetch, a local path and a `file://` URL included |
| `requirements` | a list of path globs relative to a repository's root, where its installed tools' requirement files are found; `*` matches within one path segment. Optional: absent means `[]` |
| `policy` | a list of statements, the owner's own. Optional: absent means `[]` |

### Statements

| Key | Value |
|---|---|
| `fact` | a fact of the vocabulary below |
| `why` | required: one sentence, a non-empty string |
| `pattern` | branch and tag facts only, and required for them: a glob on the branch or tag name |
| `name` | `secret.present` only, required: the secret's name |
| `is` | what the fact must be, in the fact's value form (every fact but `tag.protected`) |
| `exactly` | `branch.required_statuses` only: `true` means no statuses other than those listed (default `false`) |
| `create`, `move`, `delete` | `tag.protected` only, at least one: `true` or `false`, whether that is allowed; a key left out is not constrained |
| `repositories` | policy statements only: a list of names from the top-level `repositories`; the statement applies only to them (without it, to every covered repository) |

### The vocabulary of format 1

| Fact | Scope | Value |
|---|---|---|
| `repository.visibility` | repository | `"public"` or `"private"` |
| `merge.methods` | repository | the set allowed, a list of `"merge"`, `"squash"`, `"rebase"`, each at most once |
| `merge.delete_source_branch` | repository | `true` or `false` |
| `merge.auto_merge_allowed` | repository | `true` or `false` |
| `branch.change_request_required` | a branch pattern | `true` or `false` (changes arrive only by a reviewed request, not a direct push) |
| `branch.required_statuses` | a branch pattern | a list of status names; `"exactly": true` means no others |
| `branch.up_to_date_before_merge` | a branch pattern | `true` or `false` |
| `branch.required_approvals` | a branch pattern | a non-negative whole number |
| `branch.force_push` | a branch pattern | `true` or `false` (allowed) |
| `branch.deletion` | a branch pattern | `true` or `false` (allowed) |
| `branch.bypass` | a branch pattern | a list of who may bypass the rules, each `<kind>:<name>` with kind `user`, `team`, `role` or `app` (e.g. `"role:admin"`), compared as a set; `[]` means nobody |
| `tag.protected` | a tag pattern | `create`, `move`, `delete`: each `true` or `false` (allowed) |
| `secret.present` | repository, and a `name` | `true` or `false`. A secret's value is never read, stored or printed |
| `ci.may_open_change_requests` | repository | `true` or `false` (the CI runner's own token may open change requests) |
| `ci.schedules_enabled` | repository | `true` or `false` |

A repository-scoped fact must not carry `pattern`. An unknown fact makes a
file invalid.

Within one `format`, facts are only added: a fact never changes its meaning or value and is never removed.

## git-cicd workspace check

```text
git-cicd workspace check [--file PATH] [--json]
```

`--file` names another workspace file; the default is the one at the checkout's root. For each repository the check:

1. **Gathers** the requirement files on its default branch, with a shallow fetch into a temporary directory. A file is
   read when one of the workspace's `requirements` globs matches it.
2. **Joins** their statements with the policy's statements for that repository.
3. **Reads** each stated fact from the host, once per fact and scope. A host git-cicd has no reader for makes every
   fact unknown.
4. **Reports** each statement:

| Outcome | Meaning |
|---|---|
| `met` | the host's fact is what the statement says |
| `differs` | it is not; the report gives what was expected, what was found, who stated it and why |
| `unknown` | the fact could not be read, and why |
| `conflict` | statements that cannot all hold; each is named, and the host is not asked |

- Two statements are about the same thing when they name the same fact with the same `pattern` text and `name`.
  Identical ones are compared once, with every source listed.
- Lists are compared as sets. `branch.required_statuses` is met when every listed status is required; with
  `"exactly": true`, no other may be. For `tag.protected`, each stated key must equal what was found.
- Two different values conflict. Two status lists do not, unless one is exact and lacks a status the other asks for.
- An invalid requirements file is an error for its repository; the rest is still checked. A repository that cannot be
  fetched has its statements unknown, with git's reason.
- With no requirement files named and no policy there is nothing to check: it says so and exits 0.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | everything met, or nothing to check |
| 1 | a difference or a conflict, whatever else is unknown |
| 2 | a file or the command line is wrong, or [an adapter cannot be used](platforms.md#how-one-is-found) |
| 3 | facts were unknown and nothing else was found |

### The JSON report

With `--json` it prints one object. Within one format, keys are only added.

```text
{"format": 1,
 "repositories": [
   {"name": "...", "url": "...",
    "results": [
      {"fact": "...", "scope": "<pattern, secret name or null>",
       "outcome": "met | differs | unknown | conflict",
       "expected": ..., "found": ...,
       "sources": [{"source": "...", "why": "..."}],
       "reason": "<why unknown, or null>"}],
    "notes": ["..."], "errors": ["..."]}],
 "exit": 0}
```

- `found` is `null` when unknown or in conflict. In a conflict, `expected` lists each value and each source has its own
  `expected`.
- A top-level `notes` is there when `requirements` or `policy` is empty.
- When the workspace file or the command line is wrong: `{"format": 1, "repositories": [], "error": "...", "exit": 2}`.

### The token

`CICD_READ_TOKEN`, when set, reads private repositories and the host. It is given to git through its environment, never
on a command line or in a file, and replaced by `***` in anything printed. For `secret.present` only a secret's name is
read, never its value.

## git-cicd workspace list

```text
git-cicd workspace list [--file PATH] [--json]
```

Prints each repository's name and URL on a line, or with `--json` the file's `repositories` object. It reads only the
file. It exits 0, or 2 when the file or the command line is wrong.
