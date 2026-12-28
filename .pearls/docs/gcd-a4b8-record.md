# gcd-a4b8: a vendor is installed from a manifest, not by a script

The record of gcd-a4b8. Versions: git-vendored 0.16.0, git-cicd 0.29.0, git-semver 0.15.0, git-docs 0.5.0 (a breaking
change raises the minor number, as before). "Before" is the target branch, 607bcd0.

## The format

`git-vendored/templates/install.schema` is its reference; this is a list of the fields, not a copy.

| Field | Required | What |
|---|---|---|
| `files[]` | yes | `from`, `to`, `executable` (false) |
| `config` | no | `template`, `schema`: files at the vendor |
| `registry` | no | `install_branch`, `protected`, `allowed`, each with a default |
| `generates` | no | `paths`, `command` |

What the brief left open, and what was taken:

- **`../` in `from` reaches the repository outside the package.** The path is from the package's directory, so nothing
  new has to be learnt; it may not leave the repository, by a symlink either. No package here uses it yet: a stand-in
  proves it.
- **`{vendor}` in any text is the vendor's name in the repository.** `--name` lets a repository choose another than the
  package's, and `to` has to be under that name. The defaults of `registry` use it. The four manifests write their names
  out, because each tool reads its config by its own name.
- **`to` is never under `.vendored/` but in the vendor's own directory**, whatever `allowed` says, nor under `.git/`. The
  one exception is git-vendored's four commands, for the vendor named `git-vendored`. They are not in its `allowed`: that
  would let any pull request edit them, and what `allowed` means was not to change.
- **A config's schema that is no JSON Schema refuses the install.** It was a warning, for vendors in the older format;
  every vendor is rewritten for this version anyway.
- **A refused vendor is like one that cannot be read**: `all` goes on with the others, the pull request names it, the run
  exits 1. A failed `install.sh` ended the whole run. A repository with one vendor that is not yet rewritten could
  otherwise update nothing.

## The hook

`generates` runs in a **copy of the repository**, with the vendor's changes made in it; only changes to files within
`paths` and `allowed` are taken from there, and then everything is written at once. So the repository is never touched
by the command: there is nothing to restore after a failure, and what it did wrong is seen whichever file it was, one git
ignores among them. The alternative, running it in place and restoring, needs the content of every ignored file
beforehand.

- The copy holds every file git does not ignore and has a git directory of its own with the list of tracked files and the
  address of `origin` (without credentials): `git-cicd generate` reads both. It has no history.
- Its environment is a list of seven names that may pass (path, home, locale, temporary directory, time zone), not a list
  of tokens that may not. A secret under any name, and git's `GIT_CONFIG_*` with an authorization header, stay out. What
  is on the disk under the home directory is not hidden from it.
- The cost is a copy of the working tree on an install that generates.

**After another vendor's install, and after a removal**, git-vendored has always run `git-cicd generate` again, since
the vendor may ship jobs. It still does, and it is the one place that names git-cicd. It now goes through the same copy,
the same limits and without a token. What stayed as it was: when this second run fails, the vendors stay updated and the
pull request says so.

## The four manifests

| | git-cicd | git-semver | git-docs | git-vendored |
|---|---|---|---|---|
| `files` | the tool, `runners`, `hosts`, `jobs.json`, `git-host.requires.json` | the tool, `jobs.json`, `git-host.requires.json` | the tool, the fonts, `jobs.json`, `setup-docs.sh` | the four commands, `install.schema`, `jobs.json`, three step programs, `git-host.requires.json` |
| `config` | template, schema | template, schema | template, schema | none: `{}` |
| `allowed` beside its config | `.github/workflows/git-cicd-*.yml` | | | |
| `generates` | `git-cicd generate` | | | |

`git-vendored/templates/audit install-doc <package>/install.json <directory>` prints each. The site has them:
`.vendored/configs/git-docs.json` lists the command once per package, and the schema under git-vendored.

## Sizes

| File | Before | After |
|---|---|---|
| `git-vendored/templates/install` | 3478 | 3335 |
| `git-vendored/templates/check` | 727 | 609 |
| `git-vendored/templates/remove` | 575 | 493 |
| `git-vendored/check-vendor-contract` | 426 | 244 |
| `git-vendored/templates/audit` (with `install-doc`) | 353 | 429 |
| `git-cicd/install.sh` | 183 | gone |
| `git-semver/install.sh` | 124 | gone |
| `git-docs/install.sh` | 31 | gone |
| `git-vendored/install.sh` | 298 | gone |
| `git-vendored/templates/lib/vendor-helpers.sh` | 147 | gone |
| the four `install.json` and `install.schema` | | 297 |
| **together** | **6342** | **5407** |

Also deleted: `docs/refused-install.md` (44), and 3047 lines of test files that tested only the scripts, the helper
library, the refusals or the repair. The whole change is about 3400 lines added and 8400 deleted, most of both in tests.

**The installer did not shrink clearly: 143 lines.** The premise that legacy handling and script plumbing were a
large part of it does not hold. Counted by function, 26 of its functions are gone, 562 lines: the refusals (68 in
`refused_source`, `refuse_unsupported`, `config_json_vendors`), running `install.sh` and checking what it left (75, 19
and 8), and the `_vendor` block with what took it out and restored the config, the adding of a vendor around it, and the
schema (the rest). `install_existing_vendor` lost 39 more. In their place are 31 functions, 462 lines: reading and
checking `install.json` (190), the copy a generator runs in and its limits (139), the install itself and writing it all
or nothing (101), the path patterns, which moved here from `check` (24), and small ones. That is the work the four
scripts and the library did (783 lines), and checks they did not make. What is left is what an install is about and was
not in this unit: addresses, tokens, labels, overrides, choosing a version, the handover, the pull request and the host
adapter. A clear reduction has to come from those.

## Gone, and whether anything of it was still real

| What | Was it needed? |
|---|---|
| every `install.sh` | no: the installed 0.15.0 runs `templates/install` of the new version, not its script (below) |
| the helper library, `.vendored/lib/` | no: an update deletes it, as any file no longer shipped |
| the `_vendor` block, in the templates and in what `install`, `check`, `remove` and `audit` read | no: no registry is read from one since 0.9.0, and an install always took it out of the config. The three tools no longer let the key pass either |
| the `VENDOR_*` variables | no: nothing runs that would read them |
| the refusals of installs from before the packages and of retired repositories | no. Such an install is not recognised any more: 0.15.0 is the way through, as the changelog says |
| the repair of `protected` | no: an update takes the whole registry from `install.json`, git-vendored's too, which has the same effect |

`check` read `.vendored/config.json` as a last resort, and so did `remove`; both are gone with the refusal that named it.

## What is kept for the update from 0.15.0

What 0.15.0 does, read in its `handover()`: it resolves the new version's tag, clones it, looks for
**`git-vendored/templates/install`**, runs it with the Python that runs it, from the repository's root, with the same
arguments and `GIT_VENDORED_HANDOVER=<version>`, and exits with its code. It does nothing else of the update.

So **nothing old is kept**: no `install.sh`, not the smallest one. What the update needs is that the new installer

1. is at that path in the repository and runs from a checkout outside the repository it installs into (it finds
   `install.schema` beside itself there, under `.vendored/pkg/git-vendored/` when installed);
2. does the whole run when `GIT_VENDORED_HANDOVER` is set, and ignores an option it does not know.

Both are the handover's lasting contract, written in the installer's section "Handover", and not something to remove one
release later. They bind the next unit: when git-vendored becomes one program, 0.16.0 still looks for
`git-vendored/templates/install`.

One thing in CI is kept for the older release: `ci/check-upgrade` and `git-vendored/ci/check-install.sh` start scratch
repositories at released versions, and bootstrap one with its `install.sh` when its tag has it. In `check-upgrade` that
can go when the release before the newest is 0.16.0; in `check-install` when the case `regenerate`, which starts at
0.7.2, starts later.

**What does not work from 0.15.0**: updating another vendor before git-vendored, such as
`.vendored/install git-semver`. 0.15.0 looks for `git-semver/install.sh` and stops, with nothing changed. `all` and
`git-vendored` hand over first.

## The proofs

Each test runs in `ci/test.sh`, in the suite of its directory.

### A first install on an empty repository, by one documented command

`ci/tests/test_install_and_update.py::test_a_first_install_into_an_empty_repository_as_the_readme_says` runs the lines
of the README's "Install" word for word: a clone, then the one command
`python3 "$tmp/git-vendored/templates/install" mangimangi/git-cicd:git-vendored`. It goes on with the README's next
section: it adds git-cicd, takes the README's config, generates, and `verify` passes.

### An update from 0.15.0, and one of this repository

In the same file, with the real releases read from this repository's tags and the working tree's packages tagged 99.0.0:

- `test_an_update_from_the_release_before_install_json`: 0.15.0 installed by its own `install.sh`, git-cicd 0.28.0,
  git-docs 0.4.0 and git-semver 0.14.0 by 0.15.0. `.vendored/install all` hands over and ends with all four at the new
  release, `.vendored/lib` gone, `automerge` kept, the vendor check and `git-cicd verify` passing, and a second `all`
  changing nothing;
- `test_git_vendored_alone_can_be_updated_first`: the workflows are regenerated with the older git-cicd;
- `test_an_update_of_this_repository`: a clone of it, with whatever it has installed and one workflow made stale. The
  update's `generates` writes that workflow anew.

```text
$ python -m pytest tests/test_install_and_update.py -v        (in ci/)
test_a_first_install_into_an_empty_repository_as_the_readme_says PASSED
test_an_update_from_the_release_before_install_json PASSED
test_git_vendored_alone_can_be_updated_first PASSED
test_an_update_of_this_repository PASSED
4 passed in 20.80s
```

`git-vendored/tests/test_handover.py::TestBetweenReleases` has the handover alone, from 0.15.0 to this source and from
this source to a later one.

### The hook's limits

`git-vendored/tests/test_install_json.py`. Every one compares the whole repository before and after, the ignored files
and `git status` too:

| Test | What fails |
|---|---|
| `test_a_command_that_fails_or_goes_outside` | a command that exits 3, with and without output, after it wrote; one that changes, deletes, makes executable or adds files outside `paths`, ignored ones too; one that edits the vendor's own files; one that writes a symlink. Each on a first install and on an update |
| `test_paths_outside_allowed` | `paths` not within `allowed`: refused before the command runs |
| `test_a_command_that_needs_a_token_fails_the_install` | a command that looks for the installer's token |
| `test_the_command_sees_no_token` | (it succeeds) the program writes down its environment and its git config: none of six variables holding a token, one with an unknown name, is there |
| `test_a_file_that_cannot_be_written_undoes_the_others` | a write that fails half way |

git-cicd through it: `git-cicd/tests/test_install.py`, where a config `generate` refuses fails the install with the
repository as it was.

### A vendor of another repository

`test_install_json.py::test_a_vendor_of_another_repository_is_read_with_todays_token`, private and public: a stand-in
with its own `install.json`. git gets the header of `CICD_READ_TOKEN` for the private one and of `GITHUB_TOKEN` for the
public one, and neither is anywhere in the repository afterwards.

```text
$ python -m pytest tests/test_install_json.py tests/test_handover.py tests/test_check_vendor_contract.py \
    tests/test_docs.py tests/test_regenerate_workflows.py -v        (in git-vendored/)
293 passed in 30.39s
```

### `check-upgrade` and `check-install`

```text
$ python3 ci/check-upgrade --local
baseline released: passed
baseline previous: passed
check-upgrade: every baseline passed (2)

$ bash ci/check-installed-tools.sh
ci/check-installed-tools.sh: the tests that use the installed tools pass with the commit under test installed

$ env -u PYTHONUNBUFFERED GIT_CONFIG_GLOBAL=/dev/null bash git-vendored/ci/check-install.sh
check-install: all from git-vendored 0.7.2 to 8977378a312a9fd2e242edebe378ee73a49fafbd regenerated .github/workflows/git-cicd-manual-update-vendored.yml in the update's commit; git-cicd verify and the vendor check pass
check-install: the release git-vendored 0.15.0 handed over to 8977378a312a9fd2e242edebe378ee73a49fafbd
check-install: anonymous run passed
check-install: time: anonymous run: 61s
check-install: passed
```

`check-install` ran against GitHub at the pushed commit it names, without a token: the run with `CICD_WRITE_TOKEN` is the
job's. `GIT_CONFIG_GLOBAL=/dev/null` is for the machine it ran on, whose global credential helper answers before the
one the case `refused-header` sets; that case fails there on the target branch as well.

What changed in them: `check-install` cannot install a released git-semver any more, since none has an `install.json`
yet. It builds one copy of the source in which the commit under test is tagged as released, with two later releases of
git-semver, and reads that where it read releases; the updates to the commit under test still read GitHub.

### The whole suite

`ci/test.sh`, in two runs at once (git-vendored, and the other four suites): both exit 0.

| Suite | pytest | bats | Coverage |
|---|---|---|---|
| git-cicd | 2186 passed | all pass | 99.97% |
| git-vendored | 1271 passed | 214 pass | 99%, each file at 99% or more |
| git-semver | 535 passed | all pass | 100% |
| git-docs | 322 passed | | 99.79% |
| ci | 217 passed | | 100% |

## What a vendor outside this repository changes

*This section can be sent as it is.*

> git-vendored 0.16.0 installs a vendor from a file, `install.json`, and no longer runs its `install.sh`. A version
> without an `install.json` is refused; what is installed stays, and the other vendors update. Releases tagged before
> the change cannot be installed by 0.16.0, nor a release after it by 0.15.0 or older, so tag the new version close to
> the update of git-vendored.
>
> 1. **Write `install.json`** at the repository's root (or `<package>/install.json`):
>
>    ```json
>    {
>      "files": [
>        {"from": "src/tool.py", "to": ".vendored/pkg/tool/tool", "executable": true},
>        {"from": "templates/hooks", "to": ".vendored/pkg/tool/hooks"}
>      ],
>      "config": {"template": "templates/config.json", "schema": "templates/config.schema"},
>      "registry": {
>        "install_branch": "chore/install-tool",
>        "protected": [".vendored/pkg/tool/**"],
>        "allowed": [".vendored/configs/tool.json"]
>      }
>    }
>    ```
>
>    - Each `fetch_file` and `fetch_dir` of the script is an entry of `files`; `+x` is `"executable": true`.
>    - The config the script made when there was none is `config.template`. `templates/config.schema` was found by its
>      name and now has to be named. It has to be a JSON Schema, with `$schema`.
>    - `registry` is the `_vendor` block without `repo` and `package`. The values above are the defaults, so a vendor
>      with these leaves it out.
>    - A file outside `.vendored/`, such as a workflow, needs a pattern in `allowed` that matches it.
> 2. **Take `_vendor` out of the config template.**
> 3. **Delete `install.sh`.** What else it did has no replacement, but for one thing: files your own program generates
>    from the repository, named in `generates` with the command. It runs in a copy of the repository, without a token.
> 4. **Check it**: `git-vendored/check-vendor-contract <repo>[:<package>]` in a clone of `mangimangi/git-cicd`, once a
>    version is tagged.
> 5. **Tag a version.** Raise it as a breaking one: a repository needs git-vendored 0.16.0 to install it.

medici's `toolchain-contract` is the one known vendor this is for.

## For the next units

- `audit install-doc`, `check-vendor-contract` and the four commands keep their places until git-vendored is one program.
- `from: "../…"` is ready for files the packages share. A package's `files` in `.vendored/configs/git-semver.json` then
  has to name the shared file too, or a change to it releases nothing.
