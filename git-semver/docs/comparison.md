# Comparison

| | git-semver | semantic-release | release-please |
|---|---|---|---|
| Needs | Python and git | Node.js | GitHub, as a service or an action |
| What makes a release | a change to a file you named | a commit message | a commit message |
| Commit messages | any | Conventional Commits | Conventional Commits |
| Patch, minor or major | chosen in the pull request | from the commit's type | from the commit's type |
| Changelog | optional, from commit messages or your text | by a plugin | yes |
| Hosts | tags anywhere git runs; release pages on GitHub | several | GitHub |

The difference is what decides. With git-semver it is the files that changed, so you adopt no commit convention, and
how much a release means is a person's decision, made and reviewed in the pull request.
