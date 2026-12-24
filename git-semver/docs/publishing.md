# Publishing

git-semver's release is a tag and a GitHub release page. Anything else, such as a package or a container image, is a
script of your own.

## After a release

Run it as a step after `release` in the same job. The job is then your own, in place of the shipped one:

```json
"release": {
  "on": ["merge"],
  "branches": ["main"],
  "steps": [[".vendored/pkg/git-semver/git-semver", "release"], "ci/publish-image.sh"]
}
```

The script asks which versions were released at this commit, and stops when none was:

```bash
#!/bin/bash
set -euo pipefail
for tag in $(.vendored/pkg/git-semver/git-semver released); do
    echo "publishing $tag"      # build and push the image for $tag
done
```

`git-semver released [<ref>]` prints the version tags at a commit, one per line, and nothing when there is none. It
reads local tags only: no config, no token, no network.

A workflow started by a tag would not run: GitHub starts none for a tag pushed with a workflow's own token.

## Before the merge

A branch carries the next version before it is released, but that number belongs to the release. Name a build of an
unreleased commit with `git-semver build-name`:

| Form | Example |
|---|---|
| the default | `dev-3f9a1c2b7e4d` |
| `--semver` | `0.0.0-dev.3f9a1c2b7e4d`, below every release, for a format that insists on a version |

The name comes from the commit alone. On a released commit it exits 1, so a release cannot get a build's name by
mistake. Give such builds a short life. A script for both cases:

```bash
semver=.vendored/pkg/git-semver/git-semver
names=$("$semver" released)
[ -n "$names" ] || names=$("$semver" build-name)
```
