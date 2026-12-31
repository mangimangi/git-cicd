# Composing a site

git-docs is a composer. It renders two generic formats, JSON Schema and Markdown, runs the commands you name, and lays
the result out as a static site. It knows no tool's format: **whoever owns a format ships the command that writes it as
Markdown**. It looks for nothing: what is on the site is what `.vendored/configs/git-docs.json` says, package by package.

**The reference of the config is the schema, [config.schema](../templates/config.schema)**: each field with its type,
default and meaning. The [documentation site](https://github.com/mangimangi/git-tools#documentation) shows it as tables, on
git-docs's page.

## A worked config

A repository with one package, whose config has a schema and which ships jobs for git-cicd:

```json
{
  "title": "my tools",
  "intro": "One program that lives in a repository under `.vendored/`.",
  "packages": [
    {
      "name": "my-tool",
      "summary": "Counts the words of a change.",
      "version_file": "my-tool/VERSION",
      "schemas": ["my-tool/config.schema"],
      "commands": [
        ["my-tool/my-tool", "docs"],
        [".vendored/pkg/git-cicd/git-cicd", "jobs-doc", "my-tool/jobs.json"]
      ],
      "documents": ["my-tool/README.md", "my-tool/docs/counting.md"]
    }
  ]
}
```

`git-docs build` then writes a front page, and under `my-tool/`:

- **the package's page**: its version, the [whole of each schema](#a-schema-on-the-site), and links to the rest;
- **a page per file a command wrote**, `my-tool/<slug>.html`;
- **a page per document**, at its path: `my-tool/docs/counting.md` is `my-tool/docs/counting.html`. One outside the
  directory of the package's name keeps its whole path, under the package's.

So everything about a package is together. A file that is not there, or two documents that would be one page, fail the
build with one line per problem.

It is plain HTML with one stylesheet and its own fonts, without scripts, and opens from disk. A page fetches nothing
from another host, so a link to one, or to a file that is not a page of the site, is shown as its text. The same inputs
give the same bytes. `out` is refused when it is not empty and holds no earlier site.

## What a command does

It is run before rendering, from the repository's root and without a shell, with an empty directory of its own as its
last argument. It writes Markdown files `<slug>.md` there, each starting with:

```text
---
name: <the document's name>
description: <a few words>
---
```

That is the whole contract. A command that fails, writes nothing, or writes another kind of file fails the build.

- **A program with a slash is a file of the repository; one without is looked up on the path.** So a tool counts however
  it was installed: vendored, with a package manager, or your own script.
- **A tool can write its own reference**, from its own source, so nothing about it is written twice. The four tools here
  have a command `docs <directory>` that writes their commands (git-vendored's is `.vendored/install docs`).
- **A renderer of a format takes the file and the directory**, and reads that file and nothing else of the repository.
  git-cicd ships two, for the formats it owns: `git-cicd jobs-doc <jobs file> <directory>` and
  `git-cicd requires-doc <git-host.requires.json> <directory>`.

## Adding another tool's renderer

Say your package has an API described in `api/openapi.json`, and a tool `openapi-doc` turns such a file into Markdown.

1. **Name the command** in `.vendored/configs/git-docs.json`, among the package's `commands`:

   ```json
   ["openapi-doc", "api/openapi.json"]
   ```

   When the tool writes one file where you say, or no front matter, put a script of your own between:

   ```bash
   #!/bin/bash
   # ci/api-doc.sh <directory>
   set -euo pipefail
   { printf -- '---\nname: The API\ndescription: Every request it answers.\n---\n'
     openapi-doc api/openapi.json; } > "$1/api.md"
   ```

   and name `["ci/api-doc.sh"]`.

2. **Install the tool in CI.** The job [`publish-docs`](publishing.md#in-ci) installs what git-docs needs and knows
   nothing of your renderer. Its include line, in `.vendored/configs/git-cicd.json`, adds a setup script of yours:

   ```json
   "include": [{
     "path": ".vendored/pkg/git-docs/jobs.json",
     "jobs": {"publish-docs": {
       "secrets": ["CICD_WRITE_TOKEN"],
       "setup": "ci/setup-docs-tools.sh"
     }}
   }]
   ```

   ```bash
   #!/bin/bash
   # ci/setup-docs-tools.sh: what the commands of the site need
   set -euo pipefail
   python3 -m pip install --user --break-system-packages openapi-doc==1.4.0
   ```

   It runs after the job's own setup, on the same machine. [Only what is on disk reaches the
   step](../../git-cicd/docs/scripts.md): the program must land in a directory that is on the machine's path already, as
   `~/.local/bin` is on GitHub's, or be named by a file of the repository that finds it.

3. **When the line has `paths`**, add what the command reads, `api/openapi.json` here, so that a change to it publishes.

4. **Look at it**: run `ci/setup-docs-tools.sh` once, then `git-docs build`.

## A schema on the site

Each of `schemas` is a JSON Schema, and the package's page shows all of it, under its `title`: a table of fields for the
file and for each object in it, and a section for each definition of `$defs`, linked where it is used. So one
description, in the schema, serves the reader of the site and the tools that read the schema.

- A document's link to the schema becomes a link to that section of the page. `config.schema#/$defs/job` or
  `config.schema#/properties/jobs`, a JSON pointer, reaches a definition or a field; one that names nothing fails the
  build.
- Values that need a meaning each are a `oneOf` of `const` with a `description`.
- **A word git-docs does not know fails the build**, naming it and where it is, as does a definition nothing refers to:
  the site never leaves out a part of a schema unseen. It knows `type`, `properties`, `required`,
  `additionalProperties`, `propertyNames`, `items`, `enum`, `const`, `oneOf`, `anyOf`, `$ref` into `$defs`, `default`,
  `examples`, `title`, `description`, `pattern`, `uniqueItems` and the `min` and `max` words.

## Checking a config

`git-docs check-config <schema> <file>` checks a config, any tool's, against such a schema: what the site shows of it is
what is checked. `git-docs check-config --help` says the rest.

## Looking at it locally

```bash
python3 -m pip install markdown
.vendored/pkg/git-docs/git-docs build
```

Then open `_site/index.html`. `--out DIR` writes elsewhere, and `--config PATH` reads another config. The Python
package [markdown](https://pypi.org/project/Markdown/) is git-docs's one dependency; without it `build` and `publish`
say so and exit 2.

## The fonts

The site carries Bricolage Grotesque, IBM Plex Sans and IBM Plex Mono, each with its license (SIL Open Font License
1.1). [SOURCES.md](../templates/fonts/SOURCES.md) says where each file is from.
