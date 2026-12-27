# gcd-1417: a config is checked against its schema, by one reader

Versions: git-docs 0.8.0, git-semver 0.20.0, git-cicd 0.34.2, git-vendored 0.22.1.

## The reader and the list of words

`schema_findings(value, schema, name, hide)` in `shared/common.py`. The words are `SCHEMA_WORDS` beside it, each with what
its value must be: `title`, `description`, `$ref`, `pattern`, `default`, `const`, `examples`, `enum`, `oneOf`, `anyOf`,
`minLength`, `maxLength`, `minItems`, `maxItems`, `minProperties`, `maxProperties`, `minimum`, `maximum`, `type`,
`required`, `uniqueItems`, `properties`, `items`, `propertyNames`, `additionalProperties`; at the root also `$schema`,
`$id`, `$defs` (`SCHEMA_ROOT_WORDS`). The list was git-docs's and moved. `check_schema` in git-docs refuses any other word
from this list, for `build` and `check-config` alike.

`git-docs/tests/test_check_config.py::test_a_word_is_known_to_the_site_and_the_check_or_to_neither` runs the reader and
the renderer over every word with an object that notes the words it is asked for: both sets are the list. The reader asks
for neither `default` nor `examples`, which say nothing about a value; `title` and `description` it only quotes.
`test_each_word_is_shown_and_checked_as_json_schema_has_it` compares each with the package `jsonschema`.

**Chosen.**

- One form of a place: `jobs.test.steps[0]`, git-semver's dots and git-vendored's `[0]`, counted from 0.
- `$` in a pattern is the end of the text, as JSON Schema has it. Python's takes a newline after it, and the hand
  validators refused that newline.
- `3.0` is no integer, where JSON Schema takes it: a tool's code would be handed a float. The hand validator of
  `max_parallel` refused it too.
- Of a `oneOf` or `anyOf`: when one form alone takes the value's type, what is wrong with it as that form; else the forms.
- Beside known keys, an unknown key whose value is not of the type other keys hold is an unknown field. Without it
  git-semver's `"push_bum": false` would be told to be a component.

## The command

`git-docs check-config <schema> <file>`; 0 and nothing printed, 1 with the findings on stdout, 2 with the reason on stderr.
An example of each kind (`c.json` is the file; the values and lines are `WORD_CASES` in `ci/pytest-plugins/schema_cases.py`
and the cases in `shared/tests/test_schema.py`):

| Kind | Line |
|---|---|
| unknown key | `c.json: f: unknown field b (allowed: a)` |
| wrong type | `c.json: f: expected string or integer, got 1.5` |
| missing key | `c.json: f: a is missing` |
| `enum`, `const`, a `oneOf` of `const` | `c.json: f: expected "a" or "b", got "c"` |
| `pattern` | `c.json: f: expected text that matches ^\S+$ (A file), got "a b"` |
| a key's name | `c.json: f: a key: expected text that matches ^a, got "b"` |
| too few, too many | `c.json: f: expected at least 1 item, got []`, `c.json: f: expected at most 1, got 2` |
| repeated item | `c.json: f[2]: "a" is there already, at [0]` |
| `oneOf`, `anyOf` | `c.json: f: expected string (A file) or array, got 3` |
| several forms of a `oneOf` fit | `c.json: f: expected only one of object with a or object with b, got {"a": 1, "b": 2}` |
| a file, exit 2 | `c.json: not valid JSON: Expecting value: ...`, `c.json: cannot read it: No such file or directory` |
| the schema, exit 2 | `a.schema: the top level: git-docs does not know allOf, so it would be neither shown nor checked` |

## Per tool

Lines of the functions that validate, before and after; the whole file in brackets.

| Tool | Before | After |
|---|---|---|
| git-cicd | 615 (5279) | 276 (4906) |
| git-semver | 84 (1885) | 14 (1770) |
| git-docs | 159 (1880) | 68 (1758) |
| git-vendored | 32, `schema_errors` | 0 |

`shared/common.py` grew from 631 to 871 lines, about 60 of them moved from git-docs. The four programs lost 641.

Each tool reads `templates/config.schema` beside itself (`own_schema`), so the three `install.json` now copy it. When the
schema does not allow the config, its findings are all that is said; the code after it may rely on the schema.

### git-cicd

`_validate_job` and the others are done whole; nothing is left over.

- **Deleted, the schema has it**: unknown and missing fields and every type, in the config, a job, an input, an include
  line and a limit; the triggers; the words of `runner_jobs` and `manual_role`; `max_parallel` from 1; the patterns of a
  job's, an input's, a secret's and the repository's name, of a runner label and of a cron expression; white space in a
  script; empty lists, empty patterns, repeated entries. An included file's two keys go through the reader with a small
  schema in the code (`_read_included`): `config.schema` describes the config, and a definition nothing there refers to
  fails the site's build. A taken job is checked against `#/$defs/job` after its limit is laid over it.
- **Moved into the schema**: `repository` and `source` are not `.` or `..`.
- **Kept, in code**:
  - a script is there, executable, and its path stays in the repository (`_check_executable`): the file system's;
  - a name is one printable line, and so is an input's description: Unicode's idea of printable is in no pattern;
  - a secret's name that the tools, the host or the machine use (`_check_secrets`): the hosts' names are their adapters',
    and the code uses the others itself, so the schema would be a second list;
  - `cron` with and without its trigger, literal branches with `cron`, `secrets_optional_locally` within `secrets`, a job
    that can never run, an input's `default` against `required` and `choices`: between fields;
  - `host` names an adapter that is installed: the file system's;
  - a job's name is taken once, the file has the job, the job's secrets are within the limit: between files;
  - the runner's limits (`check_jobs`): its adapter's.

### git-semver

- **Deleted**: `unknown_keys`, `wrong_values`, their tables of keys and types, and `stated_default_branch`.
- **Moved into the schema**: `null` at `files`, `push_bump`, `default_branch`, `changelog.enabled` and
  `changelog.ignore_prefixes`, which the tool took and the schema did not say.
- **Kept**: `host` names an installed adapter. `RESERVED_KEYS` stays: it tells a component from a setting.
- The labels file (`parse_labels`) is not the config and is as it was.

### git-docs

- **Deleted**: the validators of `flow`, `packages`, lines of text and lists of files, and the lists of fields.
- **Moved into the schema**: nothing; it had all of it.
- **Kept**: files and programs are there and executable, `out` is not the root and stays in the repository, `host` is
  installed: the file system's; a branch name git takes: git's; no two packages of one name, and no file twice under two
  spellings (`a`, `./a`): `uniqueItems` compares whole items as they are written.

### git-vendored

`schema_errors` is gone; `read_install_json` calls the reader.

## New functions, and what breaks without them

- `schema_findings`: nothing checks a config. `own_schema`: the three tools have no schema to check against.
- `json_type`, `limit_text`, `SCHEMA_WORDS`, `SCHEMA_LIMITS`: moved from git-docs, which uses them too.
- `_schema_regex`, `_is_pattern`: a trailing newline passes a pattern, and a pattern Python cannot read is a traceback.
- `_comparable`: `true` is accepted where the schema says `1`.
- `cmd_check_config`: there is no command.
- `_check_secrets`, `_check_input`, `_load_job`, `_load_includes`, `_check_command`, `_check_package`: what is left of the
  validators they replace.

## The tests that kept schema and tool in step

True by construction now, and gone from `test_config_schema.py`: a key or a value the schema lacks is refused, and what the
schema refuses the tool refuses. Left: the tool's code refuses nothing the schema allows, a declared default is the tool's,
the template and the schema are valid. `git-vendored/tests/test_install_json.py` keeps its comparison with `jsonschema`,
which is now one of the reader.

The old and the new validators were also run side by side, once, on configs made from each schema (each place with 30
values, and 2500 pairs of those): git-cicd 4404, git-docs 3228, git-semver 3510. The same were accepted, with the same
result, but for the two of git-semver below. That script is not kept.

## What changes for a consumer

- The wording of findings, in all four tools. Exit codes of a refused config are the same.
- What a schema cannot say is said only after the schema allows the config, so a config with both kinds is corrected in
  two rounds.
- git-semver: a `default_branch` that is empty, has white space or starts with `refs/` is refused by every command that
  reads the config, not only by those that need the branch; and a component with the empty name is refused.
- git-docs: a schema with a `pattern` Python cannot read fails the build.
- An install of git-cicd, git-semver and git-docs has one more file, `templates/config.schema` under its directory.

`.vendored/configs/git-cicd.json`: the jobs `test-git-vendored` and `test-git-semver` name `git-cicd/templates/config.schema`,
which git-cicd now reads when their suites run it.
