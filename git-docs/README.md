# git-docs

git-docs makes the documentation site of a repository that holds one or more packages. Its config says what to show of
each: the JSON Schemas of its config files, the commands that write its reference, and its hand-written documents.
git-docs renders them, runs the commands, and lays it all out as one static site.

- **`git-docs build`** writes the site to a directory: plain HTML that opens from disk and loads nothing from another
  host, so it can be served from anywhere. The same inputs give the same bytes.
- **`git-docs publish`** builds it and pushes it to a branch, which your host can serve, or puts it in a bucket.
- **`git-docs build-state`** writes a second site: [how this repository is set up](docs/state.md), as its tools tell it.
- **`git-docs publish-state`** builds that one and publishes it, to the same place or another.
- **`git-docs state`** writes [what that site shows](docs/state.md#what-a-command-writes) of git-docs itself: its settings.
- **`git-docs check-config`** [checks a config](docs/site.md#checking-a-config) against its schema.

It is one Python script and needs [Python, git and the package markdown](https://github.com/mangimangi/git-tools#requirements).
It works without git-cicd.

## Install

git-docs is installed and updated by [git-vendored](../git-vendored/README.md), from the address
`mangimangi/git-tools:git-docs`. In a repository that has git-vendored
([its README](../git-vendored/README.md#install) has the lines), from the root:

```bash
git switch -c chore/install-git-docs
.vendored/install mangimangi/git-tools:git-docs
python3 -m pip install markdown
```

This adds the tool, with what it loads (`common.py`, `hosts/`, `templates/`) and its license, under `.vendored/pkg/git-docs/` and, when there is none, the config
`.vendored/configs/git-docs.json`.

## The smallest config

In `.vendored/configs/git-docs.json`:

```json
{
  "title": "my tools",
  "packages": [{
    "name": "my-tool",
    "summary": "Does one thing.",
    "documents": ["my-tool/README.md"]
  }]
}
```

## The first run

```bash
.vendored/pkg/git-docs/git-docs build             # writes _site/; open _site/index.html
CICD_WRITE_TOKEN=<token> .vendored/pkg/git-docs/git-docs publish    # pushes it to the branch docs
```

With [git-cicd](../git-cicd/README.md), the [job it ships](docs/publishing.md#in-ci) publishes the site on each merge.

## Reference

| Page | What it says |
|---|---|
| [Composing a site](docs/site.md) | a worked config, what a command does, adding another tool's renderer |
| [Publishing](docs/publishing.md) | to a branch, to a bucket, two sites in one place, the jobs for git-cicd, delivering it elsewhere, what is particular to a host |
| [The state of a repository](docs/state.md) | the second site: how to write a tool's state command, and what the build refuses |
| Commands | `--help` of each; `git-docs docs <directory>` writes them as a document, which the [documentation site](https://github.com/mangimangi/git-tools#documentation) has |

The fields of the config are in one place, [config.schema](templates/config.schema); the
[documentation site](https://github.com/mangimangi/git-tools#documentation) shows them as tables. Releases are in [CHANGELOG.md](CHANGELOG.md). [AGENTS.md](../AGENTS.md) says how to work on git-docs itself. The license
is [MIT](../LICENSE); the fonts in a site have [their own](docs/site.md#the-fonts).
