# gcd-bfb5: git-docs composes; it knows no tool's format

The record of gcd-bfb5. Versions: git-docs 0.4.0, git-cicd 0.27.0, git-vendored 0.15.0, git-semver 0.14.0. "Before" is
the target branch, a13dbc3.

## Names

| Before | Now |
|---|---|
| `git-cicd pages`, `git-semver pages`, `git-docs pages`, `audit pages` | `docs`, in all four |
| `git-cicd jobs-page <file> <directory>` | `git-cicd jobs-doc <file> <directory>` |
| git-docs' own reading of `git-host.requires.json` | `git-cicd requires-doc <file> <directory>` |

No alias. `audit` ignored every argument it did not know, so `audit pages` would have run the check and exited 0 or 1;
it now refuses any other argument with 2.

## The docs config's shape, and why

`git-docs/templates/config.schema` is its reference. `packages` replaces `contracts` and `steps`; `title`, `intro`,
`flow`, `out` and `branch` are as they were. A package is:

| Field | What | Why it is there |
|---|---|---|
| `name`, `summary` | required | its directory on the site, and the line about it |
| `version_file` | optional | the brief does not name it. The version was found beside the contract; nothing is discovered now, and without the field a reader would lose the version |
| `schemas` | paths | the section's title is the schema's own `title`, so the config repeats no name |
| `commands` | argument lists | the last argument is added: a directory of the command's own |
| `documents` | paths | |

Choices the brief left open:

- **Paths are from the repository's root**, as every path of the three configs is. A package has no `root` field: the
  four packages here need none.
- **A document's page is at its path, without the package's name in front when it starts with it**, so
  `git-cicd/docs/config.md` is still `git-cicd/docs/config.html`. No address of a hand-written document changed.
- **A first word with a slash is a file of the repository, one without is looked up on the path**: a shell's rule, so
  one word never means two things. The brief's "a file of the repository or a command on the path" is each of the two.
- **A directory per command**, not one for all: a file of a second command would have replaced one of the first unseen.
  Two documents that would be one page are an error, as is a command that writes nothing.
- **Schemas are read before any command runs**, so a broken one fails at once.

## What git-docs lost

`git-docs/git-docs`: **2531 lines before, 2026 after** (505 fewer, a fifth), with the validation of `packages` added.

- jobs files: `read_jobs_file`, `job_pills`, `render_jobs`, the icons of pills;
- requirements files: `read_requires`, `render_requires`;
- help files: `read_cli_md`, `read_commands`, `subcommand_descriptions`, `render_commands`, `count_commands`;
- contracts: `check_contract` and its tables, `load_contracts`, `contract_page`, the tree of files, the table of
  variables, `shared_entries` and `shared_page`, and the styles of all of these;
- `templates/contract.schema` (280 lines) and `tests/test_contracts.py` (163).

What it still knows is JSON Schema, Markdown, and the two lines of front matter. The host adapter is untouched.

## The readers of the contract files

| Reader | Where looked | Reads `contract.json`? |
|---|---|---|
| `git-docs build` before 0.4.0 | this repository | yes: all of it. It no longer does |
| `git-cicd/tests/test_documents.py`, `git-docs/tests/test_contracts.py`, `git-docs/tests/test_build.py`, `ci/tests/test_own_site.py` | this repository | as the site's input: the first and the last two now read `.vendored/configs/git-docs.json`, the second went with the schema |
| `git-vendored/check-vendor-contract` | its source | no: it runs a vendor's `install.sh` in a sandbox. "Contract" there is the installer's interface |
| `toolchain-contract` | `mangimangi/medici-dev` at 684e999, and the installed copies in the next three | no: it runs medici-dev's tests across pearls, madreperla and medici. Only the name is alike |
| pearls 6ed75ed, madreperla 04c49d5, medici c5a7397 | fresh clones, searched for `contract.json` and `contract.schema` | no code. One idea in pearls (`prl-view-docs-generated-from-each-tools-contract-data.md`) proposed the file; git-docs was built from it |

No reader is left, so **nothing is left in them: the four files and their schema are deleted**. The entries for them in
`.vendored/configs/git-semver.json` and in the `paths` of `.vendored/configs/git-cicd.json` went too. The file was never
installed in a consumer.

## The site, before and after

58 pages before, 60 after: three requirements documents more, `shared.html` less. Every hand-written document has the
address it had.

| A reader found | Before | Now |
|---|---|---|
| a config's fields | the package's page | the same place |
| the reference of `contract.json` | `git-docs/index.html` | gone with the format |
| every `--help` | `pages/<package>-commands.html` | `<package>/<package>-commands.html` |
| the rules, the report, the host's facts | `pages/git-cicd-*.html` | `git-cicd/git-cicd-*.html` |
| a package's jobs | twice: cards on its page, and `pages/<package>-jobs.html` | `<package>/<package>-jobs.html`, linked from its page |
| what it requires of the host | a section of its page: fact, scope and why | `<package>/<package>-requires.html`, which also says what the fact must be and what it means |
| where a config file lives (the path at the right of a heading) | the package's page | the file's name is the heading; its path is in `FILES` of the commands' document, and in the package's guides |
| git-vendored's `.vendored/config.json`, the list of older installs | a section without a schema | `git-vendored/README.md`, "An install that is refused", and `docs/refused-install.md` |
| the files a package reads and writes | a tree on its page | `FILES` of each command in the commands' document; git-vendored's also in `docs/layout.md`, git-cicd's adapters in `docs/platforms.md`, its workflows in `docs/workflows.md` |
| the `CICD_*` variables | a list on each page | `git-cicd/docs/scripts.md`, `start.md` and `secrets-and-permissions.md` |
| the variables of a run on GitHub | a list on each page | `git-cicd/docs/platforms.md`, "Outside the tool" (the four it lacked are added there), and `--help` of git-cicd's commands that read one |
| `VENDORED_*`, `GIT_CICD`, `GIT_VENDORED_HANDOVER` | git-vendored's page | `docs/updating.md` (the last is added there), `docs/overrides.md`, `--help` |
| which packages share a file or a variable | `shared.html` | no page of its own: the variable is described once, by the package that owns it, and the others' documents link there |
| the version, the counts | the package's page and the front page | the same places; the counts are of schemas, references and guides |

The front page has no "Shared" part any more: each of its links belongs to a package.

The site was built from this commit and looked at (front page, package page, a requirements document, and a package page
at the width of a phone), with WebKit.

## A setup script an include line adds

`setup` in a job's limit. It fits the bound: the limit's `secrets` and `permissions` are checked as before, against what
the *file* asks for. The script is the including repository's own, as any step it writes itself, and gets the secrets
the job declares within the limit, no more.

- **Schema**: `$defs/limit/properties/setup`. **validate**: the checks of a job's own `setup` (one path, no whitespace,
  a file of the repository, executable), and that git tracks it. A job's own `setup` is checked for all but the last,
  contrary to what the brief supposes; that is left as it is.
- **run-job**: after the job's own setup, before the steps, same environment; a failure is *could not run*, with its
  output. The report has a row for it. Without `--setup` neither runs.
- **decide**: the rule for a job's scripts holds for it, and says so in the rules' document.
- **The workflow lines it generates: none that differ.** Every workflow runs its jobs with these lines, whatever setups
  they have, and `run-job` reads them from the config of the commit it runs at:

  ```yaml
  python3 .vendored/pkg/git-cicd/git-cicd run-job publish-docs --trigger=manual --target="$BRANCH" \
    --source="$BRANCH" --base="$HEAD_SHA" --head="$HEAD_SHA" \
    --setup --log-groups --result="$RUNNER_TEMP/git-cicd/result.json"
  ```

  So a script's name is not in a workflow, and adding one needs no `generate`. A test holds the workflows with and
  without it to be the same bytes, in both layouts of `runner_jobs`.
- `git-docs/tests/test_install.py` runs the documented example from end to end: the shipped `publish-docs`, taken with
  `setup`, publishes a page a program wrote that only that script installs, and fails without it.

## What a repository that uses git-docs must change

The changelog of git-docs 0.4.0 has it field by field: `contracts` and `steps` become `packages`; `jobs` and `requires`
of a contract become commands of git-cicd; `pages` and `jobs-page` become `docs` and `jobs-doc`; `contract.json` can be
deleted; addresses under `pages/` and `shared.html` move or go.

**This repository is the first to need it, between two merges.** `.vendored/configs/git-docs.json` has the new shape,
and the git-docs installed here is 0.3.0, which refuses it. So from the merge into `main` until the update that installs
0.4.0 is merged, `publish-docs` fails and the site stays as last published. git-docs 0.3.0 and 0.4.0 share no config
that both accept, and the brief asks for no alias. For the same span the one test that builds this site with the
*installed* git-docs (`ci/tests/test_own_site.py`) is skipped, with that reason, while the installed schema is behind
the source; the job `check-upgrade` runs it with this commit installed.
