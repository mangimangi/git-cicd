# The bootstrap moves every old registration of git-vendored, and an update never goes down a version

Plan `git-dev-f30c`, fix found while rehearsing the consumer migration. Repository: `mangimangi/git-cicd`, package `git-vendored/`. Base: `plan/git-dev-f30c`.

## What happened

The consumers (madreperla, medici, pearls, medici-dev) move to the packages by the documented commands (git-vendored README, "Moving an install to the packages"). Rehearsed on a copy of `mangimangi/madreperla` at its `main` (git-vendored 0.0.31, git-semver 0.1.2, git-cicd 0.2.0):

1. `VENDOR_CHECKOUT=<clone of git-vendored/v0.7.0> bash <clone>/git-vendored/install.sh 0.7.0` installed 0.7.0.
2. `python3 .vendored/install mangimangi/git-cicd:git-semver` and `...:git-cicd` installed 0.7.1 and 0.8.0 and registered both at the packages.
3. `python3 .vendored/install all` then reported `git-vendored: old_version 0.7.0, new_version 0.4.1, changed true` and **installed git-vendored 0.4.1 from `mangimangi/git-vendored`**.

Why: that repository registers git-vendored the old way, as a `_vendor` block in `.vendored/configs/git-vendored.json` naming `mangimangi/git-vendored`, with no `.vendored/manifests/git-vendored.registry`. The bootstrap's move (0.5.1) rewrites only a registry *file* naming `mangimangi/git-vendored` with no package. With no registry file, nothing was moved; the next install turned the `_vendor` block into a registry file naming the old repository, resolved "latest" there (0.4.1) and installed it over 0.7.0.

Every consumer is in this state, so every migration would be undone by its first update. The old repository stays readable after it is archived, so archiving does not stop it.

## What to build

1. **The bootstrap moves every form of an old registration of git-vendored.** Whatever form names `mangimangi/git-vendored` with no package (a registry file, a `_vendor` block in `.vendored/configs/git-vendored.json`, the pre-`_vendor` top-level fields, an entry in `.vendored/config.json`'s `vendors`, or no registration at all with an existing install) ends as `.vendored/manifests/git-vendored.registry` naming the repository installed from and the package `git-vendored`, its other fields kept, and the old form no longer naming the old repository. It says so in one line, as today. Read `_extract_vendor_registry` and its callers for the forms that exist; cover each with a test built from a real old layout (madreperla's is above; `mangimangi/pearls` and `mangimangi/medici` at `main` may differ, read them through git if you can and say which forms you found).
2. **An update to "latest" never installs a lower version.** When the version resolved for `latest` is lower than the installed one, the installer installs nothing for that vendor, says why in one line (installed, resolved, the source it resolved from) and carries on with the others. A version named explicitly is still installed as asked. Test both.
3. **The bootstrap records the commit.** After a bootstrap, `.vendored/manifests/git-vendored.commit` is the commit of the tag installed, so the next install does not warn that the tag "now points at" another commit. (Seen on git-dev's move.)
4. **A failed git-cicd install leaves the config as it was.** When `git-cicd/install.sh` fails (seen: the include line's secret limit refused at generate), `.vendored/configs/git-cicd.json` is left byte for byte as before; today a `_vendor` block is written into it. Find where it is written and why; if this is not a small change, leave it and file a headache.

## Proof

- `check-install` gets a case that starts from the old layout above (old `_vendor` block, no registry file, old versions), runs the three documented commands, then `install all`, and shows: git-vendored registered at the package, still at the version installed, nothing changed by the second run.
- The package's tests pass in both states (the branch as it is, and a scratch copy with the package built from this branch installed).
- Run only the tests for what you change while working; the full `ci/test.sh` once before pushing.

## Release

git-vendored 0.7.1 (fixes). README: "Moving an install to the packages" says in one sentence that every old form of registration is moved.

No change to any other repository.
