# An install that is refused

git-vendored, git-semver and git-cicd are installed only as packages of `mangimangi/git-cicd`. An install of them from
elsewhere is not updated: the run stops with exit status 1 and one line, before it changes anything.

| The line says | What it met |
|---|---|
| `... is registered to the retired repository ...` | a registry that names `mangimangi/git-vendored`, `mangimangi/git-semver` or `mangimangi/git-host` |
| `... is registered to the root of mangimangi/git-cicd ...` | a registry that names that repository without a package |
| `git-vendored is installed but not registered` | no `.vendored/manifests/git-vendored.registry` |
| `.vendored/config.json lists vendors` | vendors registered in one file, which is not read |

The first three stop a run for that vendor or for `all`; a run for another vendor goes on. The last stops every run. An
empty `.vendored/config.json` is ignored.

## The remedy

From the repository's root, on a branch named `chore/install-vendors`.

**git-vendored first.** Delete its registration, and a `.vendored/config.json` that lists vendors, then run the lines
of [Install](../README.md#install):

```bash
rm -f .vendored/manifests/git-vendored.registry .vendored/config.json
```

**Then git-semver and git-cicd**, each when it is refused. Remove the vendor, add the package, and restore your config,
which the removal deleted:

```bash
python3 .vendored/remove git-semver --force
python3 .vendored/install mangimangi/git-cicd:git-semver
git checkout -- .vendored/configs/git-semver.json
```

After git-cicd, also run `.vendored/pkg/git-cicd/git-cicd generate`. Delete a `_vendor` block the restored config
holds, and set `automerge` or `private` again in the new `.registry` file.

**git-host has no package.** Remove it: `python3 .vendored/remove git-host --force`. Its check is
[`git-cicd workspace check`](../../git-cicd/docs/workspace.md).

**A vendor that was only in `.vendored/config.json`** is added again by its address ([Adding a vendor](adding.md)).

Commit the result. A later `.vendored/install all` changes nothing.
