# The site

`git-docs build` writes a static site from data packages already have. Each package states what it reads, writes and
offers in a `contract.json` at its root: its config files with their schemas, its jobs file, its commands' `--help`, the
files and variables it uses, what it requires of the host, and its documents. The format is
[templates/contract.schema](../templates/contract.schema).

A file or variable several packages use is defined by the one that owns it; the others name it with `owner`.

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

| Field | Default | Meaning |
|---|---|---|
| `title` | required | the site's title |
| `contracts` | required | the packages' contracts, one page each |
| `intro` | none | a paragraph on the front page, one line of Markdown |
| `flow` | none | a strip of steps on the front page, each a `label` and a `text` |
| `steps` | none | scripts that add pages, below |
| `out` | `_site` | the output directory |
| `branch` | `gh-pages` | the branch [`publish`](publishing.md) pushes to |

Any other key is refused. A contract that is not valid, or names a file that is not there, fails the build with one
line per problem.

## What it writes

- **A front page**: the title, `intro`, `flow`, and each package with its summary and its version, read from the
  `VERSION` beside its contract.
- **A page per package**: its config keys, jobs, commands, files, variables, host requirements and documents.
- **A page per document** the contract's `docs` names, and one for the files and variables packages share.
- **A page per file a step wrote.**

It is plain HTML with one stylesheet and its own fonts, without scripts, and opens from disk. A page fetches nothing
from another host, so a link to one, or to a file that is not a page of the site, is shown as its text. The same inputs
give the same bytes.

`out` is emptied on each build. A directory that is not empty and holds no earlier site is refused.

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

## The fonts

The site carries Bricolage Grotesque, IBM Plex Sans and IBM Plex Mono, each with its licence (SIL Open Font License
1.1). [SOURCES.md](../templates/fonts/SOURCES.md) says where each file is from.
