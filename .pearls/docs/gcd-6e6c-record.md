# gcd-6e6c: the schema is the one reference for a config

The record of gcd-6e6c. Versions: git-cicd 0.24.0, git-vendored 0.13.0, git-semver 0.12.0, git-docs 0.2.0. "Before" is
bbb78a7.

## Fields in each schema

A field is an entry of a `properties`, at any depth; a definition used in several places counts once.

| Config | Before | After |
|---|---|---|
| `git-cicd/templates/config.schema` | 8 at the top, 4 of a job's 14; the rest in prose | 39 (9 at the top, 14 of a job, 4 of an input, 2 of an include line, 6 of its limit, 4 permissions) |
| `git-semver/templates/config.schema` | 7 | 15 (8 at the top, 4 of a component, 3 of a changelog) |
| `git-docs/templates/config.schema` | 7 | 10 (8 at the top, 2 of a step of the strip) |

The one new key at each top is `_vendor`, which each tool accepted and no schema said. `workspace.schema` (78),
`requires.schema` (61), `contract.schema` (29) and `labels.schema` (7) were JSON Schema already: they have the same
fields and accept the same files, and each field now has a meaning.

## The pages cut

Lines before and after. No page was only a table, so none is gone and the site's navigation is the same.

| Page | Before | After | What went |
|---|---|---|---|
| `git-cicd/docs/config.md` | 100 | 60 | the tables of the top level, of a job and of the patterns |
| `git-cicd/docs/workspace.md` | 208 | 157 | the tables of keys, statements and facts |
| `git-cicd/docs/inputs.md` | 48 | 34 | the table of an input, the form's limits |
| `git-cicd/docs/include.md` | 108 | 98 | the fields of a line, the table of the limit |
| `git-cicd/docs/check-locally.md` | 254 | 249 | the table of two fields |
| `git-cicd/docs/secrets-and-permissions.md` | 61 | 58 | what each secret is for, scopes and levels |
| `git-cicd/docs/workflows.md` | 107 | 105 | a label's characters, `max_parallel`, the default of `runner_jobs` |
| `git-cicd/docs/when-a-job-runs.md` | 78 | 80 | what each trigger is (the lines are a link more) |
| `git-cicd/docs/start.md`, `what-a-run-costs.md` | 124 | 124 | values and defaults |
| `git-semver/docs/config.md` | 74 | 55 | the tables of the top level, `updates` and the changelog |
| `git-semver/docs/labels.md` | 70 | 61 | the table of a label |
| `git-semver/docs/releasing.md` | 70 | 70 | where the default branch comes from |
| `git-docs/docs/site.md` | 84 | 91 | the table; new is a section on schemas on the site |

`git-vendored/docs/writing-a-vendor.md` (111, 119) and `layout.md` (32, 36) describe the new format and what `audit`
does. The table in `docs/registry.md` stays: the registry is no config and has no schema.

## The site's section for a job

`git-docs build` of this commit, the page `git-cicd/index.html`, as text; a list in a cell starts with ` - `. The names
in the column Type are links. The definitions `trigger` and `pattern` follow it.

**A job**

What to run, and when. Its setup and steps run in order on one machine and stop at the first failure.
Any other key is refused.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `name` | shown text |  | The display name, shown exactly as written. Without it, the job's name in title case: unit-tests shows as Unit Tests. |
| `on` | array of trigger | `[]` | What starts the job. None means by hand only. No two the same. |
| `branches` | array of pattern | required | The target branches the job runs for. With cron in on, literal names only; with open or merge, no ${{ and no control character. At least 1 item; each item: at least 1 character. |
| `paths` | array of pattern |  | The files that affect the job. Without it, any change outside needs_nothing does. |
| `setup` | script |  | The setup script, run before the steps. |
| `steps` | array of step | required | What the job runs, in order. At least 1 item. |
| `cron` | cron |  | The schedule. Required when on holds cron, and refused when it does not. |
| `manual` | boolean | `true` | Whether the job can be started by hand, and has a workflow for it. |
| `blocking` | boolean | `true` | Whether its failure fails the verdict. A failure that does not is still reported. |
| `inputs` | object: input name → input | `{}` | What a manual run takes, by input name. At most 25 on a job that allows manual runs, which is GitHub's limit. |
| `secrets` | array of secret | `[]` | The secrets its scripts receive, as environment variables. An undeclared one is removed. No two the same. |
| `secrets_optional_locally` | array of secret | `[]` | Those of its secrets it can do without in a local check. Each must be in secrets. No two the same. |
| `local` | boolean | `true` | Whether a local check may run the job. false: it is the runner's, and check never runs it. |
| `permissions` | permissions | `{}` | What the workflow's own token may do beyond the trigger's default. No write with open in on. |

**A trigger**

- `open`: A pull request is opened or updated.
- `merge`: A change lands on a branch.
- `cron`: The job's schedule fires, once for each of its branches.

Type: string.

**A pattern**

Matches a whole path or branch name. * is any characters but /, ? is one character but /, ** is any characters, and **/ is any directories or none. Everything else is literal. So *.md is Markdown at the root only, **/*.md is Markdown anywhere, and docs/** is everything under docs.
For example `src/**`.
Type: string.

## The drift tests

git-cicd, git-semver and git-docs each have `tests/test_config_schema.py`. `ci/pytest-plugins/schema_cases.py` makes the
cases from the schema: it walks to every place a value can be in a config, so a new field has its cases without a change
to a test.

| Test | What it proves |
|---|---|
| `test_what_the_schema_allows_is_accepted` | every key, each allowed value, default and example is accepted |
| `test_a_key_the_schema_lacks_is_refused` | at each object, every word the tool's source holds as a string is tried as a key; none but the schema's is taken. So a key the tool learns and the schema lacks is found, and nobody lists it |
| `test_a_value_the_schema_lacks_is_refused` | the same for the values of each closed list (git-cicd, the one with such lists) |
| `test_a_declared_default_is_the_tools` | a key left out and the key at its default give the same, and another value does not |
| `test_what_the_schema_refuses_the_tool_refuses` | wrong types, empty lists, bad names, missing keys: the schema is nowhere stricter than the tool (git-cicd, git-docs) |

What is written by hand is what a schema cannot say, the function `complete` of git-cicd's: a schedule goes with `cron`
in `on` and literal branches, and a secret a check can do without is a declared one.

To see that they fail, 16 single changes were made to copies: a key, a limit's key, a trigger, a role and a setting
added to a tool, a key dropped, defaults changed in tool or schema, and a key, a value and a minimum changed in the
schema, over the three packages. Each failed at least one of these tests; the three unchanged copies passed.

## git-semver refuses unknown keys now

The issue asks for a test that each tool refuses a key its schema lacks, and says to list and leave wrong behaviour.
git-semver took any key: at the top level, in a component and in `changelog`. The criterion decides, so
`load_config` refuses them, naming each and what to do. Nothing else of the tool changed.

- **`_comment` keys were tolerated** (`get_subdirectories` skipped every key with a `_`). They are refused, as git-cicd
  does. The five known consumers have none, the issue says. A repository that kept the config a first install wrote has
  them until it deletes them; `ci/check-upgrade` starts from such a config and now deletes them, as the changelog says
  to.
- **`bump_on`** was ignored by 0.9.0 to 0.11.0 on purpose, and is refused with the rest.

## What a vendor with the older format sees

`.vendored/install` installs the vendor, does not write its schema to `.vendored/manifests/`, and warns (a vendor whose
own `install.sh` copies the file there still does; `audit` then says so):

```text
warning: templates/config.schema of the vendor is not a JSON Schema (it has no "$schema"), so it was not installed and .vendored/audit cannot check the config. The format with "fields" is no longer read. Fix: its publisher has to write it as a JSON Schema (git-vendored's docs/writing-a-vendor.md, "The config's schema")
```

`.vendored/audit` with a schema of that format from an earlier install exits 1:

```text
  my-tool.json
    [FAIL] .vendored/manifests/my-tool.schema is not a JSON Schema (it has no "$schema"), so this config was not checked. The format with "fields" is no longer read. Fix: update my-tool (.vendored/install my-tool); if its newest version still ships that format, its publisher has to write templates/config.schema as a JSON Schema (git-vendored's docs/writing-a-vendor.md, "The config's schema")

  Summary: 1 error
```

`git-docs build` fails with `not a JSON Schema (it has no "$schema")`.

## What audit does more

It checks the top level as before. Three things came with the format and need no validator: a type that is a definition's
(`$ref`), a list of types, and a key that `additionalProperties` allows, so a component of git-semver is no longer
warned of. It could check nested fields only by being a validator, so it does not; the tools check those. A field that
takes one of several forms (`anyOf`), as `runner` and `changelog`, is not type-checked.

It also ended with a traceback for a repository that sets `runner`, since the older schema gave that field a list of
types (`TypeError: unhashable type: 'list'`). The new reader takes one.

An `audit` before 0.13.0 with a new schema warns that every field is unknown and exits 0, until git-vendored is updated.

## Found and left

What each tool accepts that looks wrong. The schemas say what the code does; none of this is fixed here. The first column
is what a config holds.

| Tool | Config | What happens |
|---|---|---|
| git-cicd | a name with a newline at its end (`"runner": "ubuntu-latest\n"`, `repository`, a job's or an input's name) | `validate` says `config ok`: the patterns end with `$`, which in Python also matches before a last newline |
| git-cicd | `"cron": "a b c d e"` | `config ok`: only the number of fields is checked |
| git-cicd | `"paths": [""]` in a job, or `""` in `needs_nothing` | `config ok`, and the pattern matches nothing. In a limit's `paths` it is refused |
| git-cicd | `"on": [], "manual": false` in a job of the config's own | `config ok`, though it can never run. A limit that leaves a job so is refused |
| git-semver | a value of a wrong type: `"changelog": "x"`, `"version_file": 5` | a Python traceback (`AttributeError`, `TypeError`), exit 1 |
| git-semver | `"changelog": null` | taken as enabled; the schema does not offer it |
| git-semver | `"push_bump": "false"` | taken as true, as any text that is not empty |
| git-semver | `"updates": {"src/v.py": "files"}` (for `"file"`) | the file is left alone without a word |
| git-semver | a component without `version_file` | it uses the root's `VERSION`, not one of its own, unlike its changelog |
| git-semver | the pattern `src/**/x/*.js` | does not match `src/q/x/a.js`: what follows `**` is compared with the whole rest and with the file's name only. With two `**` in a pattern each is a `*`. The schema says to use one |
| git-semver | the pattern `src/[ab].js` | matches `src/a.js`; the pages named `*`, `**` and `?` only |

The defaults of the three tools are what the pages said.
