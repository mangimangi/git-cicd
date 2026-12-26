# git-docs

git-docs makes the documentation site of a repository that holds one or more packages. Each package says what it reads,
writes and offers in a `contract.json`. git-docs turns those files, and the documents they name, into a static site.

- **`git-docs build`** writes the site to a directory: plain HTML that opens from disk and loads nothing from another
  host. The same inputs give the same bytes.
- **`git-docs publish`** builds it and pushes it to a branch, which your host can serve as pages.

It is one Python script that needs Python 3.11 or later, git, and the Python package
[markdown](https://pypi.org/project/Markdown/). It works without git-cicd.

## Install

git-docs is installed and updated by [git-vendored](../git-vendored/README.md), from the address
`mangimangi/git-cicd:git-docs`. In a repository that has git-vendored
([its README](../git-vendored/README.md#install) has the lines), from the root:

```bash
git switch -c chore/install-git-docs
.vendored/install mangimangi/git-cicd:git-docs
python3 -m pip install markdown
```

This adds the tool under `.vendored/pkg/git-docs/` and, when there is none, the config
`.vendored/configs/git-docs.json`.

## The smallest config

In `.vendored/configs/git-docs.json`:

```json
{
  "title": "my tools",
  "contracts": ["my-tool/contract.json"]
}
```

And the least a contract says, in `my-tool/contract.json`:

```json
{
  "format": 1,
  "name": "my-tool",
  "summary": "Does one thing.",
  "docs": ["README.md"]
}
```

## The first run

```bash
.vendored/pkg/git-docs/git-docs build             # writes _site/; open _site/index.html
CICD_WRITE_TOKEN=<token> .vendored/pkg/git-docs/git-docs publish    # pushes it to gh-pages
```

With [git-cicd](../git-cicd/README.md), the [job it ships](docs/publishing.md#in-ci) publishes the site on each merge.

## Reference

| Page | What it says |
|---|---|
| [The site](docs/site.md) | the config, the contracts, what is written, pages of your own |
| [Publishing](docs/publishing.md) | the branch, the token, the job for git-cicd, what is particular to a host |
| Commands | `--help` of each; `git-docs pages <directory>` writes them as a page, which the [documentation site](https://github.com/mangimangi/git-cicd/tree/docs) has |

The fields of the config and of a contract are in one place each, [config.schema](templates/config.schema) and
[contract.schema](templates/contract.schema); the [documentation site](https://github.com/mangimangi/git-cicd/tree/docs)
shows them as tables. Releases are in [CHANGELOG.md](CHANGELOG.md). [AGENTS.md](../AGENTS.md) says how to work on git-docs itself. The licence
is [MIT](../LICENSE); the fonts in a site have [their own](docs/site.md#the-fonts).
