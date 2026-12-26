# The site

`git-docs build` writes a static site from data packages already have. Each package states what it reads, writes and
offers in a `contract.json` at its root: its config files with their schemas, its jobs file, its commands' `--help`, the
files and variables it uses, what it requires of the host, and its documents. The reference of its fields is the schema,
[contract.schema](../templates/contract.schema).

## The config

`.vendored/configs/git-docs.json` says what to render:

```json
{
  "title": "my tools",
  "intro": "Two programs that live in a repository under `.vendored/`.",
  "flow": [
    {"label": "Change", "text": "A pull request opens."},
    {"label": "Verdict", "text": "One status says whether it may merge."}
  ],
  "contracts": ["tool-a/contract.json", "tool-b/contract.json"],
  "steps": [["ci/docs-pages.sh", "--all"]],
  "out": "_site",
  "branch": "gh-pages"
}
```

**The reference is the schema, [config.schema](../templates/config.schema)**: each field with its type, default and
meaning. The [documentation site](https://github.com/mangimangi/git-cicd/tree/docs) shows both schemas as tables, on
git-docs's page.

A contract that is not valid, or names a file that is not there, fails the build with one line per problem.

## What it writes

- **A front page**: the title, `intro`, `flow`, and each package with its summary and its version, read from the
  `VERSION` beside its contract.
- **A page per package**: the [schemas](#a-schema-on-the-site) of its config files, its jobs, commands, files, variables,
  host requirements and documents.
- **A page per document** the contract's `docs` names, and one for the files and variables packages share.
- **A page per file a step wrote.**

It is plain HTML with one stylesheet and its own fonts, without scripts, and opens from disk. A page fetches nothing
from another host, so a link to one, or to a file that is not a page of the site, is shown as its text. The same inputs
give the same bytes.

`out` is refused when it is not empty and holds no earlier site.

## A schema on the site

The schema a contract names for a config file is a JSON Schema, and the package's page shows all of it: a table of fields
for the file and for each object in it, and a section for each definition of `$defs`, linked where it is used. So one
description, in the schema, serves the reader of the site and the tools that read the schema.

- A document's link to the schema becomes a link to that section of the page. `config.schema#/$defs/job` or
  `config.schema#/properties/jobs`, a JSON pointer, reaches a definition or a field; one that names nothing fails the
  build.
- Values that need a meaning each are a `oneOf` of `const` with a `description`.
- **A word git-docs does not know fails the build**, naming it and where it is, as does a definition nothing refers to:
  the site never leaves out a part of a schema unseen. It knows `type`, `properties`, `required`,
  `additionalProperties`, `propertyNames`, `items`, `enum`, `const`, `oneOf`, `anyOf`, `$ref` into `$defs`, `default`,
  `examples`, `title`, `description`, `pattern`, `uniqueItems` and the `min` and `max` words.

## Looking at it locally

```bash
python3 -m pip install markdown
.vendored/pkg/git-docs/git-docs build
```

Then open `_site/index.html`. `--out DIR` writes elsewhere, and `--config PATH` reads another config. The Python
package [markdown](https://pypi.org/project/Markdown/) is git-docs's one dependency; without it `build` and `publish`
say so and exit 2.

## Pages of your own

Each of `steps` is run before rendering, from the repository's root, with a temporary directory as its last argument.
It writes Markdown files `<slug>.md` there, each starting with:

```text
---
name: <page name>
description: <a few words>
---
```

A step that fails, or a page without these lines, fails the build.

**A tool can write its own reference**, from its own source, so nothing about it is written twice. The four tools here each
have a command `pages <directory>` that writes their commands in this form, and `git-cicd jobs-page <jobs file>
<directory>` writes the jobs of a file:

```json
"steps": [
  [".vendored/pkg/git-cicd/git-cicd", "pages"],
  [".vendored/pkg/git-cicd/git-cicd", "jobs-page", "my-tool/jobs.json"]
]
```

## The fonts

The site carries Bricolage Grotesque, IBM Plex Sans and IBM Plex Mono, each with its licence (SIL Open Font License
1.1). [SOURCES.md](../templates/fonts/SOURCES.md) says where each file is from.
