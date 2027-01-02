# gt-258c: two sites in one branch, publish-state, links

git-docs 0.13.0.

## Choices the brief left open

- **The list is in `.git-docs`, at the top of each site.** `build` wrote that file already. Its first line is as before;
  below it is a path for each file, itself among them. The list belongs to a place, and two sites in one place are
  refused, so no list is ever shared.
- **A site that is given another place leaves its files at the old one**, as a changed `branch` always did. The schema
  and `publishing.md` say so. Following a move would need a list outside the site, which both sites write.
- **What a site further down lists is never removed**, also when the list of the outer site names it. This happens when a
  package named `state` is taken away and the state site takes its directory: both lists then name `state/index.html`.
- **A branch of an older version**: its `.git-docs` has no list, and the old publish replaced the whole branch. So all in
  the site's directory is the old site's and goes, except what a `.git-docs` further down lists. One further down without
  a list (a site put there by hand) keeps its whole directory. Either site may be published first.
- **A branch without `.git-docs`** was published by no git-docs: nothing is removed, only written over.
- **Overlap**: the same directory of one branch, or a directory whose first segment, seen from the other site, is a name
  that site has at its top: a package or tool, `fonts`, `index.html`, `style.css`, `license.html`, `.git-docs`. All below
  a package's name is refused, since which documents its commands write is not known when the config is read.
- **The host's empty files (`.nojekyll`) are the branch's**: at its top, on no list, written by both commands.
- **A push that another one overtakes is made again** on what the branch holds then. The jobs `publish-docs` and
  `publish-state` start on the same merge, so with one branch they do meet, and one of them would be red. It ends when
  the push fails and the branch has not moved. Nothing is forced.
- **A state whose settings are wrong is not published**: `build-state` exits 1 for it. Its last line named the directory
  written to, which is a temporary one here, so the line names none now.
- **Every `publish-state` of another minute is a commit**, since each page says when it was built.
- **A relative `url` gets a `../` for each directory the page is in, and is not changed otherwise**: `state/` keeps its
  slash. Absolute is what starts with a scheme or `/`. A `url` has no blanks.
- **A directory with a `.git` segment is refused**: git leaves such files out without an error.
- `ci/check-upgrade` does not take the job `publish-state`: it starts from releases that do not ship it.
- This repository's configs are unchanged; no document is new.

## What each new part is for

- `directory`, `links`, `state.branch`, `publish-state` and the job: the brief's public names. There are no others.
- `_check_place`: the rules of `branch` and `directory`, the same for both sites; without it they are written twice.
- `_check_overlap`: without it two sites in one place replace each other's files.
- `ABSOLUTE_RE`: tells which `url` needs the `../`; without it a link is wrong from a page in a subdirectory.
- `kept_entries`: what a publish leaves in the branch; without it a publish removes the other site.
- `read_head` in `publish_site`: the branch's commit is now read at two places, before the first try and after a push
  that failed.
- `branch_destination`: all that is particular to a branch. Its checks run before the build, and it returns the function
  that publishes. A bucket is a second such function.
- `_publish`: the one implementation of both commands. `cmd_publish` and `cmd_publish_state` only hand over their part of
  the config and their build.

## A real run

Two sites in the branch `docs` of a scratch repository, whose origin is a local path: the reference site at the top, the
state site in `state`. Both are published; then `my-tool/docs/guide.md` is taken from the one and the page `jobs` from
the other, and each is published again.

```text
$ git-docs publish
published the site of 1ca18b7 to docs (df661c260ecb)
$ git-docs publish-state
published the site of 1ca18b7 to docs (8bfaf7a92c95)
$ git-docs publish
published the site of 742c312 to docs (865ae0665e31)
$ git-docs publish-state
published the site of f5a9b25 to docs (b29a927b4d66)
b29a927 docs: the site of f5a9b25
865ae06 docs: the site of 742c312
8bfaf7a docs: the site of 1ca18b7
df661c2 docs: the site of 1ca18b7
 .git-docs               |  1 -
 index.html              |  2 +-
 my-tool/docs/guide.html | 26 --------------------------
 my-tool/index.html      |  5 ++---
 4 files changed, 3 insertions(+), 31 deletions(-)
M	state/.git-docs
M	state/index.html
M	state/my-tool/changes.html
M	state/my-tool/index.html
D	state/my-tool/jobs.html
```

The last lines are `git diff` of the third commit (`publish`) and of the fourth (`publish-state`). The tree after them
(`git ls-tree -r --name-only docs`); `my-tool/docs/guide.html` and `state/my-tool/jobs.html` are gone:

```text
.git-docs
fonts/OFL-bricolage-grotesque.txt
fonts/OFL-ibm-plex-mono.txt
fonts/OFL-ibm-plex-sans.txt
fonts/bricolage-grotesque-latin-opsz-normal.woff2
fonts/ibm-plex-mono-latin-400-normal.woff2
fonts/ibm-plex-mono-latin-500-normal.woff2
fonts/ibm-plex-mono-latin-600-normal.woff2
fonts/ibm-plex-sans-latin-400-normal.woff2
fonts/ibm-plex-sans-latin-600-normal.woff2
index.html
my-tool/README.html
my-tool/index.html
state/.git-docs
state/fonts/OFL-bricolage-grotesque.txt
state/fonts/OFL-ibm-plex-mono.txt
state/fonts/OFL-ibm-plex-sans.txt
state/fonts/bricolage-grotesque-latin-opsz-normal.woff2
state/fonts/ibm-plex-mono-latin-400-normal.woff2
state/fonts/ibm-plex-mono-latin-500-normal.woff2
state/fonts/ibm-plex-mono-latin-600-normal.woff2
state/fonts/ibm-plex-sans-latin-400-normal.woff2
state/fonts/ibm-plex-sans-latin-600-normal.woff2
state/index.html
state/my-tool/changes.html
state/my-tool/index.html
state/style.css
style.css
```

An origin that is a path has no host, so there is no `.nojekyll` here.

## The footer with two links

`index.html`:

```html
<footer><span>Built by git-docs build</span><span><a href="state/index.html">Repository state</a> · <a href="https://example.com/src">Source</a></span><span>my tools</span></footer>
```

`my-tool/README.html`, a page in a subdirectory:

```html
<footer><span>Built by git-docs build</span><span><a href="../state/index.html">Repository state</a> · <a href="https://example.com/src">Source</a></span><span>my-tool</span></footer>
```

`state/my-tool/changes.html`, with the one link of the state site, `../index.html`:

```html
<footer><span>Built by git-docs build-state from commit f5a9b25 on 2027-01-02 02:08 UTC</span><span><a href="../../index.html">Documentation</a></span><span>my-tool</span></footer>
```
