# gcd-9b26: the bar, written where agents and judges read it

Documents and eval rules; no program changed. Versions, because a README is among a package's files: git-vendored 0.21.1,
git-semver 0.18.4, git-docs 0.7.6. git-cicd's README and `docs/` are not among its files, so it stays at 0.33.2.

## What changed, where

| File | Change |
|---|---|
| `AGENTS.md` | the sections "The bar" and "Old releases"; rules 9 to 12; the lines on checking before a push, on the environment of a test, on releasing; which package has which schema test |
| `pearls.yaml` | the eval rules `one-way`, `said-once`, `justified`, `host-neutral`, beside the five |
| `README.md` | a section "Requirements": the one place with the Python and git the tools need |
| the four packages' `README.md`, `git-cicd/docs/platforms.md` | link that section; three READMEs and the page had the Python version themselves |

**The eval rules are in `pearls.yaml` at the root.** The issue and AC2 say `.pearls/pearls.yaml`; there is no such file.
The tracker reads the root's file and no other, and the five rules are there. A second file would be read by nobody.
`prl eval --list` prints all nine; there is no other test or schema for them.

The link is a whole address, as the links to the site are: git-docs turns a relative link to a file that is not on the
site into plain text, and the root's README is not on it.

## Approved sentences not written as given

Left out, because the code on this branch is otherwise:

| Sentence | Why |
|---|---|
| The bar, "A removal removes": "No code reads an old name, variable, file or format, with one exception" | the installer reads three old variables to refuse them (`FORMER_ENV`) and deletes the schema copy an install up to 0.19 made (`install_from`, `tidy_manifest`). The bullet keeps its rule and the link to "Old releases" |
| The bar, "Said once": "an adapter function in the adapter" | what each function is given and returns is also in `INTERFACE` of `git-cicd/git-cicd`, on purpose and tested. The eval rule `said-once` has the words as given: it judges a diff |
| Old releases: "One thing crosses versions" | the handover does too: its contract in `git-vendored/templates/install` "must stay as it is in every release" |
| Old releases: "The installer follows every manifest a release shipped" | it refuses six, git-vendored 0.16.0 to 0.19.0, which ship `.vendored/audit` (`REFUSED_UP_TO` in `ci/tests/test_released_manifests.py`) |
| Old releases: "Nothing else is kept for an old release" | the handover, `FORMER_ENV` and the deletion of the schema copy |

Changed:

| Sentence | Written as | Why |
|---|---|---|
| "no tool supports an older version of itself or of the others" | "no tool supports an older version of the others" | an installed git-vendored hands its update over to the newer one, which supports that |
| "One thing crosses versions: **a released `install.json`**." | "**A released `install.json`** crosses versions." | what is left without "one thing" |
| "A field it no longer uses" | "A field the installer no longer uses" | the sentence before, which named the installer, is out |
| "and what an old release left in a repository is removed ..." | a sentence of its own | its first half is out |
| Rule 10: "A program names no host and no runner and calls ..." | "..., but for what the scan tests list, and calls ..." | those lists have entries, such as `SHORTHAND_HOST = "github.com"` in the installer |
| Checking a change: "It is what the runner runs, with the same gates" | "After `--setup` it is ..." | without `pytest-cov` or bats, `ci/test.sh` passes over their gates on a machine that is not CI's |
| Writing tests: "A test reads nothing of the environment that it did not set; ..." | the same words, the first half in bold | the form of that list. It replaces the bullet that said the same |

All the others are word for word; lines are wrapped at the file's width.

**Rule 11** was "A new one goes to the owner first", which leaned on rule 10's sentence. On its own line it is "Anything new
that only a host or a runner knows goes to the owner first." **Rule 12** was deleted from `AGENTS.md` by gcd-0c92. It is
back, in the words the issue gives.

**The schema test.** git-cicd, git-semver and git-docs have `tests/test_config_schema.py`. git-vendored builds its cases for
`install.schema` in `tests/test_install_json.py`; nothing does so for its `config.schema`.

**Cut from `AGENTS.md`** (171 lines), since the new sections say it: that a host's name belongs in an adapter file, that each
program declares its functions and a test fails for a name ("What the tools share"); that a config's field is
described in its schema only ("Writing tests"); the older words on tokens and a run's variables.

## Python

3.11 or later: `requires-python` in the `pyproject.toml` of all four packages, and the version every suite runs on. The
newest thing found in the programs, by a search and not by a run on an older Python, is `str.removeprefix`, which is older
than that. 3.11 is what is promised and tested, so it is what is written.

## git

**No number was found**, so the README names the features. What the programs call was listed from the source.
`GIT_CONFIG_COUNT` (`shared/common.py`) and `git rev-parse --end-of-options` (`git-cicd/git-cicd`, `git-docs/git-docs`) were
taken as the ones an old git may lack. The documentation installed here does not say since when git has them:
`/usr/share/doc/git/RelNotes` is empty, the manual pages are removed from this image, and Debian's changelog names neither.
The git here is 2.43.0, which has both.

## The site's address

**Not found, so the links stay on the branch `docs`.** `.vendored/configs/git-docs.json` has the branch and no address, the
branch has no `CNAME`, and git-docs prints none. GitHub says the repository has a site (`has_pages` is true), but the
request that gives its address, `/pages`, is refused to this session. The workspace's policy is in the owner's private
repository, which was not read. The owner supplies the address.
