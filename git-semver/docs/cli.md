# git-semver commands

Generated from each command's `--help` by `tests/test_cli_md.py`; do not edit. Regenerate from the package directory on Python 3.11: `CLI_MD_WRITE=1 python3 -m pytest tests/test_cli_md.py`.

## git-semver

```text
usage: git-semver [-h] [--config CONFIG]
                  {version,check,bump,release,released,releasable,build-name,label,unlabel,labels,check-bump}
                  ...

Config-driven semantic versioning for git repos

positional arguments:
  {version,check,bump,release,released,releasable,build-name,label,unlabel,labels,check-bump}
    version             Print current version
    check               Check if bump is needed
    bump                Raise the version, in files only
    release             Tag and release what the landed commit raised
    released            Print the version tags released at a commit
    releasable          Exit 0 when a commit is on the default branch (may be
                        tagged)
    build-name          Print the name of a build of an unreleased commit
    label               Label a released version in release-labels.json
    unlabel             Remove a label from a version in release-labels.json
    labels              List the labels in release-labels.json
    check-bump          Fail when configured files changed but the version was
                        not raised

options:
  -h, --help            show this help message and exit
  --config CONFIG       Config file path (default: .vendored/configs/git-
                        semver.json)

FILES
  .vendored/configs/git-semver.json
      the config: the root component and one per subdirectory (--config
      names another)
  <version_file>
      a component's version, X.Y.Z (default VERSION), read and raised
  <changelog file>
      written on a bump when changelog is enabled (default CHANGELOG.md,
      <subdir>/CHANGELOG.md)
  <updates files>
      the files the component's updates names, rewritten with the new
      version
  release-labels.json
      the labels on released versions, at the root of the working tree
      (format 1, templates/labels.schema)

EXIT STATUS
  0  the command did what it was asked
  1  an error, or what it checked failed (check: no bump is needed;
     check-bump: a version was not raised; releasable: not on the default
     branch); also with no command
  2  the command line is wrong
```

## git-semver version

```text
usage: git-semver version [-h] [--subdir SUBDIR]

Print current version

options:
  -h, --help       show this help message and exit
  --subdir SUBDIR  Subdirectory name

FILES
  .vendored/configs/git-semver.json
      the config: the root component and one per subdirectory (--config
      names another)
  <version_file>
      a component's version, X.Y.Z (default VERSION, <subdir>/VERSION for a
      subdirectory)

EXIT STATUS
  0  the version was printed
  1  an error, said on stderr as error: ... (in a CI run, as an annotation)
  2  the command line is wrong
```

## git-semver check

```text
usage: git-semver check [-h] [--since SINCE] [--subdir SUBDIR]

Check if bump is needed

options:
  -h, --help       show this help message and exit
  --since SINCE    Commit ref to diff since
  --subdir SUBDIR  Subdirectory name

FILES
  .vendored/configs/git-semver.json
      the config: the root component and one per subdirectory (--config
      names another)

EXIT STATUS
  0  a bump is needed
  1  no bump is needed, or an error
  2  the command line is wrong
```

## git-semver bump

```text
usage: git-semver bump [-h] [--subdir SUBDIR] [--description DESCRIPTION]
                       [{patch,minor,major}]

Raise the version in the files that hold it and add a changelog entry. Files
only: commit them in the pull request; release tags the version after the
merge.

positional arguments:
  {patch,minor,major}   Bump type (default: patch)

options:
  -h, --help            show this help message and exit
  --subdir SUBDIR       Subdirectory name
  --description DESCRIPTION
                        Changelog description override

FILES
  .vendored/configs/git-semver.json
      the config: the root component and one per subdirectory (--config
      names another)
  <version_file>
      a component's version, X.Y.Z (default VERSION), read and raised
  <changelog file>
      written on a bump when changelog is enabled (default CHANGELOG.md,
      <subdir>/CHANGELOG.md)
  <updates files>
      the files the component's updates names, rewritten with the new
      version

EXIT STATUS
  0  the version was raised
  1  an error, said on stderr as error: ... (in a CI run, as an annotation)
  2  the command line is wrong
```

## git-semver release

```text
usage: git-semver release [-h]

Tag the landed commit with each version that has no tag yet, push the tags by
name, then make the host's release page of each version tag of the commit that
has none (release_page: false in the config: no pages). A step of a git-cicd
job on a merge or by hand: reads CICD_TRIGGER, CICD_HEAD and CICD_BASE.

options:
  -h, --help  show this help message and exit

FILES
  .vendored/configs/git-semver.json
      the config: the root component and one per subdirectory (--config
      names another)
  <version_file>
      each component's version (default VERSION), read through git at the
      landed commit

EXIT STATUS
  0  the landed commit's versions are tagged and have their release pages
     (or there was nothing to release)
  1  refused, with nothing tagged: a trigger other than merge or manual, a
     manual input, an override active, a commit not on the default branch, a
     version already tagged at another commit; or a tag, push or release
     page failed (a pushed tag stays)
  2  the command line is wrong
```

## git-semver released

```text
usage: git-semver released [-h] [ref]

Print the version tags released at a commit

positional arguments:
  ref         Commit to ask about (default: HEAD)

options:
  -h, --help  show this help message and exit

FILES
  (none)
      reads no file: the answer comes from git (the commit and its tags)

EXIT STATUS
  0  the version tags at the commit were printed (none is no error)
  1  an error, said on stderr as error: ... (in a CI run, as an annotation)
  2  the command line is wrong
```

## git-semver releasable

```text
usage: git-semver releasable [-h] [ref]

Exit 0 when a commit is on the default branch (may be tagged)

positional arguments:
  ref         Commit to ask about (default: HEAD)

options:
  -h, --help  show this help message and exit

FILES
  .vendored/configs/git-semver.json
      read when it exists, for default_branch (else the remote's HEAD)

EXIT STATUS
  0  the commit is on the default branch
  1  it is not, or an error
  2  the command line is wrong
```

## git-semver build-name

```text
usage: git-semver build-name [-h] [--semver] [ref]

Print the name of a build of an unreleased commit

positional arguments:
  ref         Commit to name (default: HEAD)

options:
  -h, --help  show this help message and exit
  --semver    Print the version-shaped form 0.0.0-dev.<12 hex>

FILES
  (none)
      reads no file: the answer comes from git (the commit and its tags)

EXIT STATUS
  0  the name was printed
  1  the commit is released, or an error
  2  the command line is wrong
```

## git-semver label

```text
usage: git-semver label [-h] [--reason REASON] [--fixed-in FIXED_IN]
                        [--subdir SUBDIR]
                        version name

Label a released version in release-labels.json

positional arguments:
  version              Released version (X.Y.Z or vX.Y.Z)
  name                 Label name (only 'defect')

options:
  -h, --help           show this help message and exit
  --reason REASON      Why, in one line (required)
  --fixed-in FIXED_IN  Tagged, higher version that fixes it
  --subdir SUBDIR      Subdirectory name

FILES
  release-labels.json
      the labels on released versions, at the root of the working tree
      (format 1, templates/labels.schema)

EXIT STATUS
  0  the label was written
  1  an error, said on stderr as error: ... (in a CI run, as an annotation)
  2  the command line is wrong
```

## git-semver unlabel

```text
usage: git-semver unlabel [-h] [--subdir SUBDIR] version name

Remove a label from a version in release-labels.json

positional arguments:
  version          Version (X.Y.Z or vX.Y.Z)
  name             Label name

options:
  -h, --help       show this help message and exit
  --subdir SUBDIR  Subdirectory name

FILES
  release-labels.json
      the labels on released versions, at the root of the working tree
      (format 1, templates/labels.schema)

EXIT STATUS
  0  the label was removed, or was not there
  1  an error, said on stderr as error: ... (in a CI run, as an annotation)
  2  the command line is wrong
```

## git-semver labels

```text
usage: git-semver labels [-h] [--subdir SUBDIR] [--json] [version]

List the labels in release-labels.json

positional arguments:
  version          Only this version (X.Y.Z or vX.Y.Z)

options:
  -h, --help       show this help message and exit
  --subdir SUBDIR  Subdirectory name
  --json           Print JSON

FILES
  release-labels.json
      the labels on released versions, at the root of the working tree
      (format 1, templates/labels.schema)

EXIT STATUS
  0  the labels were listed
  1  an error, said on stderr as error: ... (in a CI run, as an annotation)
  2  the command line is wrong
```

## git-semver check-bump

```text
usage: git-semver check-bump [-h] [--base BASE] [--head HEAD]
                             [--fix | --no-fix]
                             [--source-branch SOURCE_BRANCH]
                             [--target-branch TARGET_BRANCH]

Fail when configured files changed but the version was not raised

options:
  -h, --help            show this help message and exit
  --base BASE           Commit to compare with (default: $CICD_BASE)
  --head HEAD           Commit under test (default: $CICD_HEAD, else HEAD)
  --fix                 Raise a missing version by a patch and commit it, even
                        when it cannot be pushed (default: push_bump, on
                        unless set to false, which commits only a bump it can
                        push)
  --no-fix              Check only: never commit a bump
  --source-branch SOURCE_BRANCH
                        Pull request branch the fix is pushed to (default:
                        $CICD_SOURCE_BRANCH)
  --target-branch TARGET_BRANCH
                        Branch the pull request goes into (default:
                        $CICD_TARGET_BRANCH)

FILES
  .vendored/configs/git-semver.json
      the config: the root component and one per subdirectory (--config
      names another)
  <version_file>
      a component's version, X.Y.Z (default VERSION), read and raised
  <changelog file>
      written on a bump when changelog is enabled (default CHANGELOG.md,
      <subdir>/CHANGELOG.md)
  <updates files>
      the files the component's updates names, rewritten with the new
      version

EXIT STATUS
  0  every component passes
  1  a component changed without raising its version (also when a fix commit
     was made), or an error
  2  the command line is wrong
```
