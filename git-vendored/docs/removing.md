# Removing a vendor

Start the job [`remove-vendored`](jobs.md) with the vendor's name, or, from a clean checkout of the branch it goes into:

```bash
CICD_WRITE_TOKEN=<token> python3 .vendored/remove my-tool --pr
```

Either commits the removal on `chore/remove-my-tool`, pushes it, opens the pull request and prints its URL. A person
merges it: auto-merge is never requested.

It deletes the files the vendor's manifest lists, its files under `.vendored/manifests/` and its config. A file another
vendor lists stays. What the other vendors generate, such as git-cicd its workflows, is written again; if that
fails, because git-cicd's config still takes the vendor's jobs, the pull request says so and the command fails.

`--pr` refuses, with nothing changed, when:

- the vendor is not installed, or has no manifest (install it again first);
- the working tree is not clean, or no branch is checked out;
- `chore/remove-<vendor>` exists, here or on `origin`;
- there is no write token, or an [override](overrides.md) is set.

Without `--pr` only the working tree changes. Commit that on `chore/remove-<vendor>` yourself: the
[vendor check](protection.md#removals) accepts a removal only there, and only a complete one.
