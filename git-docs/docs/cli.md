# git-docs commands

Generated from each command's `--help` by `tests/test_cli_md.py`; do not edit. Regenerate from the package directory on Python 3.11: `CLI_MD_WRITE=1 python3 -m pytest tests/test_cli_md.py`.

## git-docs

```text
usage: git-docs [-h] COMMAND ...

The documentation site of a repository's packages: their contracts and the
pages build steps write.

positional arguments:
  COMMAND
    build     write the site
    publish   build the site and push it to a branch of origin

options:
  -h, --help  show this help message and exit

FILES
  .vendored/configs/git-docs.json
      the config, read and validated as a whole (--config names another)
  <contract.json>
      each contract the config names, and what it points at: config schemas,
      jobs file, docs/cli.md, git-host.requires.json, documents
  VERSION
      beside each contract, when there: the package's version, one line
  <steps>
      run in order before rendering, each with a temporary build directory
      as its last argument, into which it writes <slug>.md pages
  templates/fonts/
      the fonts and their licences beside the tool, copied to fonts/ of the
      site
  <out>
      build: emptied and rewritten (default: the config's out, _site); a
      non-empty directory without .git-docs is refused
  <branch> of origin
      publish: replaced by the site and the empty files the host needs to
      serve it as it is, in one commit on its history (the config's branch,
      default gh-pages); the checkout is left as it is

EXIT STATUS
  0  the site was written, or published (or nothing had changed)
  1  a step failed, or the site could not be published
  2  the config or a contract is invalid, a branch is refused, markdown is
     not installed, or the command line is wrong
```

## git-docs build

```text
usage: git-docs build [-h] [--out DIR] [--config CONFIG]

Run the config's steps, then write the site of its contracts and the steps'
pages: static HTML and one CSS file, relative links only, nothing fetched from
another host; the same inputs give the same bytes. Needs the Python package
markdown.

options:
  -h, --help       show this help message and exit
  --out DIR        the output directory (default: the config's out, _site, at
                   the repository root)
  --config CONFIG  config file (default: .vendored/configs/git-docs.json at
                   the repository root)

FILES
  .vendored/configs/git-docs.json
      the config, read and validated as a whole (--config names another)
  <contract.json>
      each contract the config names, and what it points at: config schemas,
      jobs file, docs/cli.md, git-host.requires.json, documents
  VERSION
      beside each contract, when there: the package's version, one line
  <steps>
      run in order before rendering, each with a temporary build directory
      as its last argument, into which it writes <slug>.md pages
  templates/fonts/
      the fonts and their licences beside the tool, copied to fonts/ of the
      site
  <out>
      build: emptied and rewritten (default: the config's out, _site); a
      non-empty directory without .git-docs is refused

EXIT STATUS
  0  the site was written
  1  a step failed, or wrote a page that is not <slug>.md with front matter
  2  the config or a contract is invalid (one error per line), markdown is
     not installed, or the command line is wrong
```

## git-docs publish

```text
usage: git-docs publish [-h] [--config CONFIG]

Build the site as build does, in a temporary directory, and push it to the
config's branch of origin as one commit on top of its history, never forced;
when the branch already holds the site nothing is pushed. Pushes with the
token in $CICD_WRITE_TOKEN, offered to an https:// origin only. Needs the
Python package markdown.

options:
  -h, --help       show this help message and exit
  --config CONFIG  config file (default: .vendored/configs/git-docs.json at
                   the repository root)

FILES
  .vendored/configs/git-docs.json
      the config, read and validated as a whole (--config names another)
  <contract.json>
      each contract the config names, and what it points at: config schemas,
      jobs file, docs/cli.md, git-host.requires.json, documents
  VERSION
      beside each contract, when there: the package's version, one line
  <steps>
      run in order before rendering, each with a temporary build directory
      as its last argument, into which it writes <slug>.md pages
  templates/fonts/
      the fonts and their licences beside the tool, copied to fonts/ of the
      site
  <branch> of origin
      publish: replaced by the site and the empty files the host needs to
      serve it as it is, in one commit on its history (the config's branch,
      default gh-pages); the checkout is left as it is

EXIT STATUS
  0  the site was published, or the branch already holds it
  1  a step failed or wrote a page that is not <slug>.md with front matter,
     CICD_WRITE_TOKEN is not set, or git could not read or push to origin
  2  the branch is refused (the default branch, the branch this runs on, or
     the default branch cannot be read), the config or a contract is invalid
     (one error per line), markdown is not installed, or the command line is
     wrong
```
