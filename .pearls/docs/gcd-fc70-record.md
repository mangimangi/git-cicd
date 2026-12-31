# gcd-fc70: the four packages say they moved; the site's title is `git-tools`

Versions: git-cicd 0.35.2, git-vendored 0.25.1, git-semver 0.21.2, git-docs 0.10.0 (a title that has a hyphen looks
different on a consumer's site, so not a patch).

## 1. `moved_to`

- The four `install.json` have `"moved_to": "mangimangi/git-tools"`, and each changelog has an entry for it.
- When the field is dropped is said once, in `AGENTS.md`, "Old releases".

**What a consumer sees at its next update**, of `all`, which the job `update-vendored` does:

1. The installed git-vendored hands over to 0.25.1, which reads the field. No step comes before it.
2. For each package the run says "has moved from mangimangi/git-cicd to mangimangi/git-tools", and the registry's `repo`
   is the new address. The version has to be at both addresses, which the host's redirect gives.
3. The pull request says that auto-merge was not requested, because the packages moved. **A person merges it**, once.
   Later updates merge as the registry's `automerge` says.

A consumer whose registries already name `mangimangi/git-tools` sees an ordinary update. An update of git-cicd,
git-semver or git-docs by its name alone, with git-vendored 0.16.0 to 0.24.1 installed, is refused and changes nothing;
older ones ignore the field (the table in `gcd-1a84-record.md`). git-docs also redraws a title with a hyphen.

**What the field broke here, and the fix.** An install looks for the version at the new address too, so what gives git a
local copy in place of the source has to do it for both addresses:

- `ci/check-installed-tools.sh` (the job `check-upgrade`) replaced only the address in the registries, still the old
  one. It now also replaces the `moved_to` of the commit under test (the variable `MOVED_TO`). Without it the step fails
  until this repository has made its own update.
- `forget_the_move` in `ci/pytest-plugins/adapter_cases.py` takes the field out of the copy of a package that a test
  releases at a scratch `file://` address. Without it the tests of git-vendored and git-docs that install such a copy
  ask the real host. It does nothing once the field is dropped.

`ci/check-upgrade` is unchanged: it replaces the address of the checkout's origin, which on the runner is
`mangimangi/git-tools`. In a clone whose origin is still the old name, `--local` cannot find an unpushed commit at the new
address; set the origin to the new name first.

## 2. The site's title

- `.vendored/configs/git-docs.json` has the title `git-tools`.
- git-docs draws every hyphen of the title as the bar. The pattern with its conditions is gone from `_title`; the
  character stays in the text, and the page's `<title>` is plain. As before, the bar is drawn where the title stands
  as the site's name: the front page and the top bar of every page. The small path above a page's heading has it as text.
- The rule is in the docstring of `_title` and in the description of `title` in `git-docs/templates/config.schema`. That
  is the document: `AGENTS.md` has a setting described in its schema only, and the site shows it from there.
- This repository's site is built by the installed git-docs 0.9.1, so it shows `git-tools` with an ordinary hyphen until
  0.10.0 is installed here.
- The page was not looked at in a browser: this session has none. The stylesheet is unchanged.

## 3. The name with a space

`git grep -nI 'git- ' -- ':!.pearls' ':!*CHANGELOG.md'` had six lines and has three:

| Place | Why it stays |
|---|---|
| `git-cicd/tests/fixtures/workflows-0.13.2.json` | the config and the output of git-cicd 0.13.2, as they were |
| `git-cicd/tests/fixtures/workflows-0.17.1.json` | the same of git-cicd 0.17.1 |
| `.vendored/pkg/git-docs/git-docs` | the installed 0.9.1, a protected file; the update to 0.10.0 replaces it |

The tests' own title `my- tools` is `my-tools`.

## 4. `"repository"`

It is `git-tools`, and the workflows are generated again with the installed git-cicd. **`Verdict / git-cicd:verdict`
keeps its name**: it is a constant of git-cicd, as are `Checks / git-cicd:run` and `Report / git-cicd:report`.

These names changed. A host rule or a bookmark may still name the old one:

| Before | After | Where |
|---|---|---|
| `Test git-cicd / git-cicd:test-git-cicd` | `Test git-cicd / git-tools:test-git-cicd` | check |
| `Test git-vendored / git-cicd:test-git-vendored` | `Test git-vendored / git-tools:test-git-vendored` | check |
| `Test git-semver / git-cicd:test-git-semver` | `Test git-semver / git-tools:test-git-semver` | check |
| `Test git-docs / git-cicd:test-git-docs` | `Test git-docs / git-tools:test-git-docs` | check |
| `Test CI Scripts / git-cicd:test-ci` | `Test CI Scripts / git-tools:test-ci` | check |
| `Check Vendored / git-cicd:check-vendored` | `Check Vendored / git-tools:check-vendored` | check |
| `Check Install / git-cicd:check-install` | `Check Install / git-tools:check-install` | check |
| `Check Vendor Contract / git-cicd:check-vendor-contract` | `Check Vendor Contract / git-tools:check-vendor-contract` | check, and the manual workflow's name |
| `Check Upgrade / git-cicd:check-upgrade` | `Check Upgrade / git-tools:check-upgrade` | check, and the manual workflow's name |

The jobs that a package ships are named by the package and did not change (`Check Version / git-semver:check-version`,
`Release / git-semver:release`, `Publish Docs / git-docs:publish-docs`, `Update Vendored` and `Remove Vendored` of
git-vendored). No workflow file has another name.

## Proof

- `ci/test.sh` for all five suites: pass, with the coverage gates.
- In a clone with the origin `https://github.com/mangimangi/git-tools` and this change committed:
  `ci/check-upgrade --local` for the baselines `released` and `previous`, exit 0; `ci/check-installed-tools.sh`, exit 0.
  The last one updates a copy of this repository, whose registries name the old address.
- `git-vendored/ci/check-install.sh` fetches the commit under test from the host, so it runs on the pushed branch.
