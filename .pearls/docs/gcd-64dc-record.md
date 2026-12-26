# gcd-64dc: the host facts `site.served` and `site.source_branch`

The record of gcd-64dc. Version: git-cicd 0.28.0.

**No real answer of GitHub's Pages endpoint was read.** The session's access to `GET /repos/{owner}/{repo}/pages` is
refused, so it was not asked. Every answer of it below is a stand-in in the shape GitHub documents.

## The value in each case

| GitHub's answer for the site | The repository's `has_pages` | `site.served` | `site.source_branch` |
|---|---|---|---|
| 200, `build_type` `legacy`, `null` or absent, a `source` with a branch | not asked | `true` | the branch |
| 200, `build_type` `workflow` | not asked | `true` | `other` |
| 200, without a source, or with a `build_type` GitHub does not document | not asked | `true` | unknown |
| 200, the branch is itself named `none` or `other` | not asked | `true` | unknown |
| 404 | `false` | `false` | `none` |
| 404 | `true`, absent, not a boolean, or not readable | unknown | unknown |
| 401, 403 | not asked | unknown | unknown |
| unreachable, another status, not JSON, not an object | not asked | unknown | unknown |

- **`none` and `other`** are the words of `repository.license`: there is none, or there is one that the fact cannot
  name. A statement naming a branch is then not met, with the word as what was found.
- **A branch can be named `none`**, which no license can. Handed on, it would meet a statement that no site is served
  while one is. So the reader reports a branch of either name as unknown, with that reason. The schema says so.
- **A workflow's site is `other` even when the answer has a `source`**: the build does not use it.
- **`served` is about there being a site**, not about its last build (`status`) or who may see it (`public`): a site
  that is configured and not built, or shown to the repository's readers only, is `true`. For a private repository that
  is the careful side.

## "Not served" and "may not read"

**Decided: a 404 of the Pages endpoint is "not served" only when the repository's own answer has `has_pages: false`.**
Any other 404 is unknown, and the reason names `Pages: read`. A 401 or 403 is unknown whatever `has_pages` says.

The evidence is GitHub's documentation, read on 2026-12-26. The proxy refuses `docs.github.com`, so it was read in the
public sources of those pages: `github/rest-api-description` (`api.github.com.2022-11-28.json`) and `github/docs`.

1. The endpoint documents two answers, 200 and 404 "Resource not found". Nothing says what a 404 means, and no message
   is documented that would tell the cases apart (as "Branch not protected" does for a branch).
2. "Troubleshooting the REST API" says of a 404 for a resource that exists: check that a fine-grained token "has the
   permissions that are required to use the endpoint". So a 404 can be a missing permission. The same page has "Resource
   not accessible by personal access token" for insufficient permissions. **So the 404 alone decides nothing.**
3. The permission data for fine-grained tokens lists the endpoint under `pages`, read, and
   `GET /repos/{owner}/{repo}` under `metadata`, read.
4. The schema of that second answer (`full-repository`) has `has_pages`, a boolean, **required**. The endpoint's
   description names what a token may lack the permission to see (`security_and_analysis`, the merge settings);
   `has_pages` is not among it. So a token without `Pages: read` still gets it.

**What this rests on, and what is not proved.** GitHub gives `has_pages` no description: that `false` means "no site"
is its name and type, not a sentence of the documentation. That it is `false` for no repository with a site, a private
one or one a workflow builds included, was not seen on a real repository. The one real answer the session could read is
the repository's own, for `mangimangi/git-cicd`: `has_pages` is `true` there. That is no value of these facts.
A run of `workspace check` in the owner's workspace, with a token that has `Pages: read`, on a private repository with a
site and on one without, is what would prove it. A token with the permission gets a 200 where there is a site, and
`has_pages` is then not asked.

## The lines of `workspace check`

The real reader and report, with stand-in answers.

A site from the branch `docs`; both statements met, exit 0:

```text
  met       site.served: true
  met       site.source_branch: "docs"
```

The same site, against `false` and `main`, exit 1:

```text
  differs   site.served
      expected: false
      found:    true
      source:   git-cicd.workspace.json
      why:      decided by the owner
  differs   site.source_branch
      expected: "main"
      found:    "docs"
      source:   git-cicd.workspace.json
      why:      decided by the owner
```

A site a workflow builds, against `true` and `docs`, exit 1:

```text
  met       site.served: true
  differs   site.source_branch
      expected: "docs"
      found:    "other"
      source:   git-cicd.workspace.json
      why:      decided by the owner
```

No site, against `false` and `none`, exit 0:

```text
  met       site.served: false
  met       site.source_branch: "none"
```

No site, against `true` and `docs`, exit 1:

```text
  differs   site.served
      expected: true
      found:    false
      source:   git-cicd.workspace.json
      why:      decided by the owner
  differs   site.source_branch
      expected: "docs"
      found:    "none"
      source:   git-cicd.workspace.json
      why:      decided by the owner
```

A 404 while the repository says there is a site, against `false` and `none`, exit 3:

```text
  unknown   site.served: the token may not read the site served from the repository (HTTP 404): it needs Pages: read; the repository's own answer says there is a site
      source:   git-cicd.workspace.json
  unknown   site.source_branch: the token may not read the site served from the repository (HTTP 404): it needs Pages: read; the repository's own answer says there is a site
      source:   git-cicd.workspace.json
```

A 403 while the repository says there is none, against `false` and `none`, exit 3:

```text
  unknown   site.served: the token may not read the site served from the repository (HTTP 403): it needs Pages: read
      source:   git-cicd.workspace.json
  unknown   site.source_branch: the token may not read the site served from the repository (HTTP 403): it needs Pages: read
      source:   git-cicd.workspace.json
```

## The generated facts rows

Of `git-cicd-facts-github-com.md`, as `git-cicd docs` writes it:

```text
| `site.served` | the host serves a site from the repository | The repository's GitHub Pages site: true when there is one, built or not, whoever may see it. False only when GitHub answers 404 for the site and the repository's `has_pages` is false; a 404 alone may be a token without the permission, and is unknown. | Pages: read |
| `site.source_branch` | the branch the site is served from; none when no site is served, other when it is not served from a branch | The repository's GitHub Pages site: the branch of its source. No site, told as for `site.served`, is `none`; one a workflow builds (`build_type`) is `other`, whatever its source says. A branch that is itself named `none` or `other` is unknown. | Pages: read |
```

No requirements file names either fact. No page under `docs/` counts or lists the facts, so none changed. The tests of
git-vendored's and git-semver's requirements files hold the vocabulary: eighteen now. Tests raise no version.

## `ci/tests/test_own_site.py`

- It builds the site with the **source** `git-docs/git-docs`, in a scratch copy of the four packages and
  `.vendored/configs/git-docs.json`. The skip, the comparison of the two schemas and the marker `installed_tools` are
  gone.
- **Why a copy**: the guard of `ci/pytest-plugins/installed_tools.py` counts any command started at the repository's root
  as reading the installed tools, since it cannot see what the command reads. In the copy there are none to read.
- **What `check-upgrade` covers now.** Its step `ci/check-installed-tools.sh` ran this very test with the commit
  installed, through the marker, so that run is gone with it. What is left there is the install and upgrade of git-docs
  itself (`ci/check-upgrade`). No other test builds this repository's site with an installed git-docs; an installed
  copy's own build is in `git-docs/tests/test_install.py`.
- **Nothing else in `ci/tests/` has the dependency**: no other test there skips, reads `.vendored/` outside `configs/` or
  carries the marker. `test_installed_tools.py` names it only in the scratch projects it writes. The comments of
  `ci/test.sh` and `ci/setup.sh` that said "installed" are corrected.
