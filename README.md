# git-cicd

Three small programs that live in a repository under `.vendored/`. Together they decide which jobs a change needs, run
them, report one verdict, and release what merges. Each works without the others.

| Package | What it does |
|---|---|
| [git-cicd](git-cicd/README.md) | decides which of a repository's jobs a change needs, runs them, and reports one verdict |
| [git-vendored](git-vendored/README.md) | installs, updates, removes and protects the tools under `.vendored/` |
| [git-semver](git-semver/README.md) | makes a pull request raise the version when a release's files change, and tags the merge |

Each needs Python 3 and git. Each is a directory here with its own version, changelog and tags, `<package>/vX.Y.Z`.

## Install

[Install git-vendored](git-vendored/README.md#install) in your repository, then add the others:

```bash
.vendored/install mangimangi/git-cicd:git-cicd
.vendored/install mangimangi/git-cicd:git-semver
```

Each package's README gives its smallest config and its first run.

## Documentation

The READMEs link every reference page. The same pages, with the config keys, jobs and commands of each package, are a
static site on the branch [`docs`](https://github.com/mangimangi/git-cicd/tree/docs).

## Working on this repository

[AGENTS.md](AGENTS.md) says how it is laid out, checked and released. The licence is [MIT](LICENSE).
