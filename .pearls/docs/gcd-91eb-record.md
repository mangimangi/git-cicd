# gcd-91eb: `access.write` leaves installed apps out

The record of gcd-91eb. Version: git-cicd stays 0.36.0, which is not released; its changelog entry says what the fact is
now. This replaces what `gcd-c131-record.md` says of installed apps and of how a deploy key is written.

## For the owner to see

**A deploy key is now `key:deploy-key`; gcd-c131 wrote `app:deploy-key`.** The issue asks for no `app:` value and for
the keys to stay. The kind is therefore `key`, and the name is the word `branch.bypass` already has. `branch.bypass`
itself still says `app:deploy-key`: it is released. What gcd-c131 built is otherwise kept: the same call, and one entry
for any number of keys that can write, so a second key beside a first is not seen.

## What was removed

- The value form `app:<name>` of `access.write`, in both schemas and in the program. A statement with one is refused.
- The call `GET /orgs/{org}/installations`, and the paths below `/orgs/` that `GitHub.get` took for it.
- The two unknown results: for every repository of a personal account, and for an app installed on selected repositories.
- The organization permission Administration: read, and `read:org` of a classic token, in what the fact needs.
- The tests of these and the fixture `installations.json`.

## The value forms that remain

| Form | Who |
|---|---|
| `user:<login>` | the owner when it is a user, and each collaborator who can write |
| `team:<slug>` | each team that can write |
| `key:deploy-key` | at least one deploy key that can write |

## A personal account's repository

For the statement `["user:owner"]` with `exactly`:

| Repository and token | Found | Result |
|---|---|---|
| one owner | `user:owner` | `met` |
| a collaborator `added` who can write | `user:added`, `user:owner` | `differs` |
| a token that lacks the permission | nothing | `unknown` (exit 3): "the token may not read ... (HTTP 403): it needs Metadata: read and Administration: read" |

These come from the tests, whose answers are stand-ins in the shape GitHub documents. No real token was used.

## Where the limit is described

Once, in the docstring of the fact's reader in `git-cicd/facts/github.com.py`, which `git-cicd docs` prints. The place it
names, the repository's Settings, under Integrations, "GitHub Apps", was read on 2027-01-01 in `github/docs`, "Reviewing
and modifying installed GitHub Apps".

`ci.contributors_requiring_run_approval` is not changed. No function, option or setting is new in the program, which
is shorter.
