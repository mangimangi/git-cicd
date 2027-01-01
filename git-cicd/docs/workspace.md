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

**Keep a workspace private**, and the output of the check with it: the report names missing secrets, who can write
and who may bypass a branch's rules.

## Running the check

Take the job `check-host` that git-cicd ships ([its include line](include.md#the-job-git-cicd-ships)); it runs weekly
and by hand. Give the workspace the secret `CICD_READ_TOKEN` ([what it needs](#the-token)). By hand, from the workspace's checkout:

```bash
CICD_READ_TOKEN=... .vendored/pkg/git-cicd/git-cicd workspace check
```

## The formats

Two files, each with a schema that is its reference: every key, and every fact with the value it takes. The
[documentation site](https://github.com/mangimangi/git-tools#documentation) shows both on git-cicd's page.
`git-cicd requires-doc <file> <directory>` writes a tool's file as Markdown, for a site.

- `git-host.requires.json`, which a tool ships: [requires.schema](../templates/requires.schema).
- `git-cicd.workspace.json`, which the owner writes: [workspace.schema](../templates/workspace.schema).

Both hold **statements** ([in a tool's file](../templates/requires.schema#/$defs/statement),
[in a workspace's](../templates/workspace.schema#/$defs/statement)). A statement names a fact in neutral words, what it
must be, and why. An invalid file is an error (exit status 2) that names the file, the statement and the problem.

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

## git-cicd workspace check

For each repository of the workspace file the check:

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
- `branch.required_statuses` and `access.write` are met when everything listed is found, in any order, and with
  `exactly` nothing else; for `tag.protected`, each stated key must equal what was found.
- Two different values conflict. Two lists of those two facts do not, unless one is exact and lacks what the other asks
  for.
- An invalid requirements file is an error for its repository; the rest is still checked. A repository that cannot be
  fetched has its statements unknown, with git's reason.
- With no requirement files named and no policy there is nothing to check: it says so and exits 0.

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
on a command line or in a file, and replaced by `***` in anything printed.

What it needs differs by fact. `git-cicd docs <directory>` writes, for each host git-cicd has a reader for, what is read
of every fact and the permission that takes: `git-cicd-facts-github-com.md` for GitHub, also a page of the
[documentation site](https://github.com/mangimangi/git-tools#documentation). A fact the token may not read is *unknown*, with the permission it
lacks. It is never taken as met.

## git-cicd workspace list

It prints each repository's name and URL, for a script that goes over them. It reads only the file.
