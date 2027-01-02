# git-semver

git-semver keeps a repository's version. You name the files that make up a release: a pull request that changes one of
them must raise the version, and the merge tags it. No commit convention is needed, and nothing is ever pushed to the
branch you release from.

- **In a pull request**, `git-semver check-bump` fails when a named file changed and the version did not go up. It can
  push the missing patch bump itself; a minor or major one is the author's decision.
- **On the merge**, `git-semver release` tags the landed commit and creates its GitHub release.
- **Several components** of one repository can each have a version, a changelog and tags of their own.

It is one Python script and needs [Python and git](https://github.com/mangimangi/git-tools#requirements).

## Install

git-semver is installed and updated by [git-vendored](../git-vendored/README.md), from the address
`mangimangi/git-tools:git-semver`. In a repository that has git-vendored
([its README](../git-vendored/README.md#install) has the lines), from the root:

```bash
git switch -c chore/install-git-semver
.vendored/install mangimangi/git-tools:git-semver
```

This adds `git-semver`, what it loads (`common.py`, `hosts/`, `runners/`, `templates/`), its jobs file and its license under `.vendored/pkg/git-semver/` and, when
there is none, the config
`.vendored/configs/git-semver.json`.

## The smallest config

In `.vendored/configs/git-semver.json`:

```json
{
  "files": ["src/**"]
}
```

The version is in the file `VERSION`. Two of its commands run as jobs of [git-cicd](../git-cicd/README.md) that
git-semver ships. Take them in `.vendored/configs/git-cicd.json`, beside the jobs you have:

```json
{
  "include": [{
    "path": ".vendored/pkg/git-semver/jobs.json",
    "jobs": {"check-version": {"secrets": ["CICD_WRITE_TOKEN"]}, "release": {"secrets": ["CICD_WRITE_TOKEN"]}}
  }],
  "jobs": {}
}
```

## The first run

```bash
echo "0.1.0" > VERSION
.vendored/pkg/git-cicd/git-cicd generate                       # the workflows of the two jobs
git add -A && git commit -m "version 0.1.0"                    # its merge into main releases v0.1.0
```

From then on, on a branch that changes a file under `src/`:

```bash
.vendored/pkg/git-semver/git-semver bump patch                 # raises VERSION, writes CHANGELOG.md
git commit -am "raise the version"
```

`check-version` passes, and the merge into `main` tags `v0.1.1`. A changelog entry is written only when `CHANGELOG.md`
exists.

## Reference

| Page | What it says |
|---|---|
| [The config](docs/config.md) | an example, where the reference of its keys is, and several components in one repository |
| [Raising the version](docs/bumping.md) | `bump`, `check-bump` and the bump it pushes itself |
| [Releasing](docs/releasing.md) | what `release` does, which commits may be released, what the host must provide |
| [The jobs it ships](docs/jobs.md) | `check-version` and `release`, taken into git-cicd |
| [Publishing](docs/publishing.md) | your own step after a release, and builds before it |
| [Labels](docs/labels.md) | saying that a released version should not be used |
| [Comparison](docs/comparison.md) | beside semantic-release and release-please |
| The state of this repository | `git-semver state <directory>` writes its settings and versions for [the state site](../git-docs/docs/state.md) of git-docs |
| Commands | `--help` of each; `git-semver docs <directory>` writes them as a document, which the [documentation site](https://github.com/mangimangi/git-tools#documentation) has |

The config's keys are in one place, [its schema](templates/config.schema). It is shown as tables, with the same pages,
on the [documentation site](https://github.com/mangimangi/git-tools#documentation),
which [git-docs](../git-docs/README.md) makes.
Releases are in [CHANGELOG.md](CHANGELOG.md). [AGENTS.md](../AGENTS.md) says how to work on git-semver itself. The
license is [MIT](../LICENSE).
