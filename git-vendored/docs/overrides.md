# Overrides

To test a change across tools before either is released, install one at an unreleased commit with `VENDORED_OVERRIDES`:

```bash
VENDORED_OVERRIDES='git-vendored=<sha>' python3 .vendored/install git-vendored
```

The value is a comma-separated list of `<vendor or address>=<ref>`, or the path of a JSON file
`{"<vendor or address>": "<ref>"}`. A ref is a branch, a tag or a full 40-character commit id.

- A vendor's name, or an address with its package, covers that vendor. A repository's address covers every vendor
  installed from it.
- Each ref is looked up before anything changes. One that does not exist, or a malformed value, stops the run.
- [Labels](labels.md) are not consulted. A warning names each vendor installed this way, its ref and commit.
- The ref and the commit are recorded as the installed version, so a branch that moved is installed again.
- **`--pr` is refused while it is set**, and [git-semver](../../git-semver/docs/releasing.md#no-release-under-an-override)
  refuses to release: an unreleased commit is for a test.

The vendor's `install.sh` must install from the checkout it is given
([`VENDOR_CHECKOUT`](writing-a-vendor.md#the-environment)). For a package at a branch it receives the commit as its
version.
