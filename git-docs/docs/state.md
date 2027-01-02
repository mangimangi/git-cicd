# The state of a repository

The site of `git-docs build` says what each tool is. `git-docs build-state` writes a second one, "Repository state": how
**this** repository uses its tools. It has a section for each tool, with the values in the tool's config beside their
meaning, its records as a list, and whatever else the tool knows about the repository.

It is a site of its own, because it tells more than the other: publish it only where everything on it may be read.
[`git-docs publish-state`](publishing.md) does that, to a branch, [a bucket](publishing.md#to-a-bucket) or both, and `publish` does not touch it. git-docs knows no tool: each one has a command that writes its state, and your own software
can have one too.

## A complete example

A tool has its config in `my-tool/config.json`:

```json
{"level": "high", "jobs": {"test": {"steps": ["make test"]}}}
```

and the schema of it in `my-tool/config.schema`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "my-tool",
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "level": {"description": "How much it prints.", "enum": ["low", "high"], "default": "low"},
    "color": {"description": "Whether it prints in color.", "type": "boolean", "default": true},
    "jobs": {
      "description": "What it runs, by name.",
      "type": "object",
      "additionalProperties": {"$ref": "#/$defs/job"}
    }
  },
  "$defs": {
    "job": {
      "type": "object",
      "properties": {
        "steps": {"description": "The commands of the job.", "type": "array", "items": {"type": "string"}}
      }
    }
  }
}
```

Its state command is the executable file `my-tool/state.sh`:

```bash
#!/bin/bash
# my-tool/state.sh <directory>
set -euo pipefail
cp my-tool/config.json my-tool/config.schema "$1/"
{ printf -- '---\nname: Last changes\ndescription: The newest commits.\n---\n\n'
  git log -5 --format='- %h, %as'; } > "$1/changes.md"
```

`.vendored/configs/git-docs.json` names it, beside the `title` and `packages` it has:

```json
"state": {
  "tools": [{"name": "my-tool", "command": ["my-tool/state.sh"]}]
}
```

`git-docs build-state` then writes `_state/`: open `_state/index.html`. Add `/_state/` to `.gitignore`.

## Records: an example

The tool above also keeps a list of its runs, one JSON object per line, in `my-tool/runs.jsonl`:

```jsonl
{"id": "1", "job": "test", "result": "passed", "seconds": 41, "tests": {"unit": {"passed": 90, "skipped": 2}, "web": {"passed": 12}}}
{"id": "2", "job": "test", "result": "failed", "seconds": 12, "again": "1", "log": "`make test` ended with **2**."}
```

What each field is, in `my-tool/runs.schema`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["id", "job", "result"],
  "properties": {
    "id": {"type": "string"},
    "job": {"title": "Job", "type": "string"},
    "result": {"title": "Result", "enum": ["passed", "failed"]},
    "seconds": {"title": "Seconds", "type": "number", "description": "How long it took."},
    "tests": {
      "title": "Tests",
      "description": "How many tests ended in each way, by suite.",
      "type": "object",
      "additionalProperties": {"type": "object", "additionalProperties": {"type": "integer"}}
    },
    "again": {"title": "Repeats", "type": "string", "description": "The run it repeats."},
    "log": {"title": "Log", "type": "string", "contentMediaType": "text/markdown"}
  }
}
```

How they are shown, in `my-tool/runs.view.json`; [its schema](../templates/view.schema) says what each key is:

```json
{
  "id": "id",
  "columns": ["id", "job", "result", "seconds", "tests.*.passed"],
  "filters": ["result"],
  "sort": {"field": "seconds", "direction": "descending"},
  "totals": ["seconds", "tests.*.*"],
  "links": [{"field": "again", "to": "runs"}]
}
```

`tests.*.passed` is a path into the object `tests`: the sum of `passed` over every suite. `tests.*.*` gives a total for
each way a test ended, here `passed` and `skipped`, by name. When a run first has a test that `failed`, its total is there
without a change to the view. Only `columns` and `totals` take a path; `id`, `title`, `filters`, `sort`, `group` and
`links` take a field at the top level. [The view's schema](../templates/view.schema) has the whole form.

And these lines at the end of `my-tool/state.sh` hand them over:

```bash
mkdir "$1/runs.records"
cp my-tool/runs.jsonl "$1/runs.records/"
cp my-tool/runs.schema my-tool/runs.view.json "$1/"
```

The section now has a page `runs`: the list, and each run in full at an address of its own, `runs.records.html#2`. The
page reads its data from the site, which a browser does not do from disk: run `python3 -m http.server -d _state` and
open the address it prints.

A record's title is above it and is not said again: the title's field is not among the others, and a Markdown text that
begins with the title as a heading is shown without that heading.

## What a command writes

It is run as [the commands of a package](site.md#what-a-command-does) are, with an empty directory of its own as its
last argument. It may write there:

- **Documents**, `<slug>.md`, each in the form those commands write, with its `name` and `description` on top. Each is a
  page.
- **`config.json` and `config.schema`**: the tool's settings in this repository, as JSON, and their JSON Schema, of
  [the words git-docs knows](site.md#a-schema-on-the-site). Both or neither. They become the section's first page. A
  tool whose config is YAML writes it as JSON.
- **Records of a kind**, named by their files, where `<kind>` is a slug other than `config`. All three, or none:
  - **`<kind>.records/`**: files `*.jsonl`, each line a record. Together they are one list, and they are published as
    they are.
  - **`<kind>.schema`**: the JSON Schema of one record, of the same words. Each field at its top level may also have a
    `title`, its name on the page, and `"contentMediaType": "text/markdown"`, by which its text is shown as Markdown.
  - **`<kind>.view.json`**: [how they are shown](../templates/view.schema).

  A view links to the records of any tool of the site by their kind, so neither tool names the other. Without that kind
  on the site, the value is plain text.

**Values are shown as they are, and git-docs looks for no secret in them.** A command must not write one: it leaves the
value out, or puts a word in its place.

## The command of a package of this repository

git-cicd, git-vendored, git-semver and git-docs each have the command `state <directory>`, and none writes the files
itself: `write_state` in [shared/common.py](../../shared/common.py) does, from the config, the directory with the
package's schemas and views, and a list of records for each kind. A new kind takes three things:

1. `templates/<kind>.schema` and `templates/<kind>.view.json` in the package, which its `install.json` installs beside
   `config.schema`;
2. a function that makes the records, as a list of objects, from what the tool has already read;
3. its name in the call: `common.write_state(directory, config, templates, <kind>=records)`.

The command reads files of the repository only, without a token or the network.

## What the settings page shows

A row for each setting: its value, its description, and where the value is from.

| From | Meaning |
|---|---|
| set here | the config has it; "as the default" when the value is the same |
| default | the config does not have it, and the schema has a default |
| not set | neither has a value |
| missing | the schema requires it and the config does not have it |

An object has a table of its own, linked from its row. The settings in an object the config does not have are not
listed: only the tool knows whether their defaults hold without it.

**A config that does not fit its schema fails the build, and the site is still written**: the page lists what is wrong
and marks each such setting. A key the schema does not describe is wrong unless the schema allows other keys.

## What the build refuses

Each fails the build, with a line that names the tool, and nothing is written:

- a command that fails or writes nothing; what it printed is shown;
- any other file: HTML, a stylesheet, a script, an image, another directory. All sections have one look, which is git-docs's;
- a document without `name` and `description`, or one named `index.md`, which is the section's own page;
- one of `config.json` and `config.schema` without the other, or one that is not JSON;
- a schema git-docs cannot show whole;
- one or two of the three of a kind of record, or a kind that another tool writes too;
- a record that is not JSON or does not fit its schema, with its file and line, and two records with one id;
- a view that names a field or a path the schema does not describe;
- a total that is no number by the schema, or a column of such a path with a `*` before its end. A `*` is
  every key the schema allows, so each object it stands for the keys of needs `additionalProperties`: `false`, or a schema
  by which the path ends in a number.
