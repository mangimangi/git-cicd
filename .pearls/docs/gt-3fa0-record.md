# gt-3fa0: the license goes with every copy, and the site shows it

git-cicd 0.36.1, git-vendored 0.25.3, git-semver 0.22.1, git-docs 0.11.0.

## For the owner: the publish job fails until git-docs is updated here

The issue expected the installed git-docs to leave the new setting unused until the update. It refuses it instead. With
this repository's config, the installed 0.10.1 says:

```text
config: unknown field license (allowed: title, intro, flow, packages, out, branch, host)
```

and exits 2. So from the merge until git-docs 0.11.0 is installed here, `publish-docs` fails and the published site stays
as it was. The pull request of `update-vendored` changes `.vendored/pkg/git-docs/**`, which is in the job's `paths`, so
its merge publishes the site with the license. To have no red run, take the line `"license": "LICENSE"` out of
`.vendored/configs/git-docs.json` before the merge and add it after the update. It is in because the issue and its
criteria ask for it. The changelog tells consumers to update first.

## The install

Each `install.json` copies `../LICENSE` to `.vendored/pkg/<tool>/LICENSE`. The installer needed no change: it already
copies `../shared/common.py` that way.

Run in scratch repositories with the real commands. git read `mangimangi/git-tools` from a local clone of this branch
with the four tags the merge would make (`url.<clone>.insteadOf`); the older releases are the real tags. "LICENSE,
recorded" means: the file is there, is byte for byte the repository's, and is listed in `manifests/<tool>.files`.

A first install, as the READMEs say:

```text
git-vendored 0.25.3: LICENSE, recorded
git-cicd 0.36.1: LICENSE, recorded
git-semver 0.22.1: LICENSE, recorded
git-docs 0.11.0: LICENSE, recorded
```

An update from the current releases, `.vendored/install all`:

```text
git-vendored 0.25.2: no LICENSE
git-cicd 0.36.0: no LICENSE
git-semver 0.22.0: no LICENSE
git-docs 0.10.1: no LICENSE
-- .vendored/install all
git-vendored 0.25.2 -> 0.25.3: handing the update over to git-vendored git-vendored/v0.25.3
git-vendored: 0.25.2 -> 0.25.3
git-cicd: 0.36.0 -> 0.36.1
git-docs: 0.10.1 -> 0.11.0
git-semver: 0.22.0 -> 0.22.1
-- git diff --cached --name-status
A	.vendored/pkg/git-cicd/LICENSE
A	.vendored/pkg/git-docs/LICENSE
A	.vendored/pkg/git-semver/LICENSE
A	.vendored/pkg/git-vendored/LICENSE
-- second run
git-vendored: already at git-vendored/v0.25.3, skipping
git-cicd: already at git-cicd/v0.36.1, skipping
git-docs: already at git-docs/v0.11.0, skipping
git-semver: already at git-semver/v0.22.1, skipping
results=[]
changed_count=0
-- git status --porcelain
(nothing)
```

The second run after the first install gave the same. So did an update from git-vendored 0.12.2 (with git-cicd 0.20.0,
git-semver 0.10.0 and git-docs 0.1.0): it hands over to 0.25.3, which follows the new manifests, and a second run
changes nothing. **Neither 0.12.2 nor the bootstrap needs anything for it.** `ci/tests/test_install_and_update.py` now
asks for the license in each of these cases.

## The site

Built from this repository's config with the source git-docs. The footer of the front page, and of `git-docs/docs/site.html`:

```html
<footer><span>Built by git-docs build</span><span><a href="license.html">MIT License</a></span><span>git-tools</span></footer>
<footer><span>Built by git-docs build</span><span><a href="../../license.html">MIT License</a></span><span>git-docs 0.11.0</span></footer>
```

The page, `license.html`, between the top bar and the footer:

```html
<article class="doc">
<p class="crumb"><a href="index.html">git-tools</a> / license</p>
<pre>
MIT License

Copyright (c) 2026 mangi
...
SOFTWARE.
</pre>
</article>
```

A license file that is blank or not UTF-8 fails the build with one line, since it has no name to show.

## The links of the documents

- `git-docs/README.md` and `git-semver/README.md` link to `../LICENSE`. On the site the link was the text `MIT`; it is
  now `<a href="../license.html">MIT</a>`. The READMEs of git-cicd and git-vendored do not link to it.
- Documents also link to files the site does not have. They stay text, as before, and nothing was built for them:

| From | To |
|---|---|
| the four READMEs | the package's `CHANGELOG.md`; `AGENTS.md` |
| `git-cicd/docs/installing.md` | `git-cicd/install.json` |
| `git-cicd/docs/platforms.md` | `shared/hosts/github.com.py`, `shared/tests/stand_ins`, `git-cicd/tests/stand_ins` |
| `git-cicd/docs/shipping-a-job.md` | `git-docs/tests/test_install.py` |
| `git-docs/docs/site.md` | `git-docs/templates/fonts/SOURCES.md` |

## What the longer program is for

- The setting `license`: says which file is the license. Without it nothing on the site can name one.
- `read_license`: reads the file's name and text, and refuses a file without either. Without it a blank file would give a
  footer link with no text.
- `license_page`: writes the page. Without it the footer and the documents have nothing to link to.
- `LICENSE_PAGE`: the page's path, used by the page, the footer and the documents' links. Without it the three could
  differ.

## This repository's configs

- `git-cicd.json`: `LICENSE` was in `needs_nothing`. It is now a file every suite installs or shows, so it is in the
  `paths` of the five test jobs, `check-install`, `check-upgrade` and `publish-docs`. `generate` left the workflows as
  they were.
- `git-semver.json`: `LICENSE` is among the `files` of all four packages, like `shared/common.py`, so that a change to it
  is released.

## The changelogs

git-cicd, git-semver and git-vendored still have an old `## [Unreleased]` far down
(`.pearls/docs/headaches/old-unreleased-sections-in-our-own-changelogs.md`), which the installed git-semver would move
into the new version. The entries were written under a new Unreleased heading on top, which `bump` takes first, and the
emptied heading was removed. The old sections are untouched, so the next bump meets them again.
