# git-vendored

git-vendored installs tools into a repository and keeps them there: a tool's files are copied into `.vendored/` and
committed, so a checkout has everything it runs. Updates arrive as pull requests, and a check fails any other pull
request that changes an installed file.

A tool installed this way is a *vendor*: a git repository, or a package of one, with version tags and an `install.sh`.
git-vendored reads it with git, so any host works. It is itself a vendor, and updates itself like the others.

## Install

It is the package `git-vendored` of `mangimangi/git-cicd`. From the root of your repository, on a branch, this installs
the newest release:

```bash
git switch -c chore/install-vendors
url=https://github.com/mangimangi/git-cicd.git
tag="$(git ls-remote --refs --tags --sort=-version:refname "$url" 'git-vendored/v*' | head -n 1 | sed 's|.*refs/tags/||')"
tmp="$(mktemp -d)"
git clone --quiet --depth 1 --branch "$tag" "$url" "$tmp"
VENDOR_CHECKOUT="$tmp" bash "$tmp/git-vendored/install.sh" "$tag"
```

This is needed once; from then on git-vendored updates itself. [What is installed](docs/layout.md) lists the files.

## The smallest config

There is none to write: each vendor's origin is recorded when you add it. To have updates arrive as pull requests, take
the job `update-vendored` that git-vendored ships. It runs through [git-cicd](../git-cicd/README.md), a vendor too:

```bash
.vendored/install mangimangi/git-cicd:git-cicd
```

with this in `.vendored/configs/git-cicd.json`:

```json
{
  "include": [{
    "path": ".vendored/pkg/git-vendored/jobs.json",
    "jobs": {"update-vendored": {"secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]}}
  }],
  "jobs": {
    "check-vendored": {
      "on": ["open"], "branches": ["**"],
      "paths": [".vendored/**", ".github/workflows/**"],
      "steps": [".vendored/check"]
    }
  }
}
```

Add the secret `CICD_WRITE_TOKEN` to the repository ([which token does what](docs/tokens.md)). These two jobs do the
work of the two workflows the install added, so delete `.github/workflows/install-vendored.yml` and `check-vendor.yml`.

## The first run

```bash
.vendored/pkg/git-cicd/git-cicd generate          # writes the workflows of the two jobs
git add -A && git commit -m "install git-vendored and git-cicd"
git push -u origin chore/install-vendors          # then open the pull request and merge it
.vendored/pkg/git-cicd/git-cicd start update-vendored
```

The last line starts the update; so does the workflow **Update Vendored / git-vendored:update-vendored** in the
*Actions* tab. It opens a pull request when a vendor has a newer release. Without git-cicd,
`python3 .vendored/install all` updates every vendor in the working tree.

## Reference

| Page | What it says |
|---|---|
| [Adding a vendor](docs/adding.md) | addresses, packages, names |
| [Updating](docs/updating.md) | what an update does, and its pull request |
| [Removing a vendor](docs/removing.md) | the command, the branch, the pull request |
| [The jobs it ships](docs/jobs.md) | `update-vendored`, `remove-vendored`, `update-vendored-workspace` |
| [Tokens](docs/tokens.md) | which token does what, and the permissions it needs |
| [Labels](docs/labels.md) | released versions a publisher ruled out |
| [Overrides](docs/overrides.md) | installing an unreleased commit, for a test |
| [Protection](docs/protection.md) | what `.vendored/check` allows and refuses |
| [The registry](docs/registry.md) | where a vendor comes from, `private` and `automerge` |
| [What is installed](docs/layout.md) | the files under `.vendored/`, and `.vendored/audit` |
| [Writing a vendor](docs/writing-a-vendor.md) | the contract of a vendor's repository |
| [An install that is refused](docs/refused-install.md) | the messages, and the remedy |
| [Commands](docs/cli.md) | the `--help` of every command |

The same pages are on the documentation site, on the branch [`docs`](https://github.com/mangimangi/git-cicd/tree/docs).
Releases are in [CHANGELOG.md](CHANGELOG.md). [AGENTS.md](../AGENTS.md) says how to work on git-vendored itself.

## An install that is refused

A run that stops with a message naming this section met an install it does not update. Nothing was changed.
[The remedy](docs/refused-install.md) is to remove the registration it names and install again as above.
