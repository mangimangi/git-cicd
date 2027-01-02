# The state of a repository

The site of `git-docs build` says what each tool is. `git-docs build-state` writes a second one, "Repository state": how
**this** repository uses its tools. It has a section for each tool, with the values in the tool's config beside their
meaning, and whatever else the tool knows about the repository.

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

## What a command writes

It is run as [the commands of a package](site.md#what-a-command-does) are, with an empty directory of its own as its
last argument. It may write there:

- **Documents**, `<slug>.md`, each in the form those commands write, with its `name` and `description` on top. Each is a
  page.
- **`config.json` and `config.schema`**: the tool's settings in this repository, as JSON, and their JSON Schema, of
  [the words git-docs knows](site.md#a-schema-on-the-site). Both or neither. They become the section's first page. A
  tool whose config is YAML writes it as JSON.

**Values are shown as they are, and git-docs looks for no secret in them.** A command must not write one: it leaves the
value out, or puts a word in its place.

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
- any other file: HTML, a stylesheet, a script, an image, a directory. All sections have one look, which is git-docs's;
- a document without `name` and `description`, or one named `index.md`, which is the section's own page;
- one of `config.json` and `config.schema` without the other, or one that is not JSON;
- a schema git-docs cannot show whole.
