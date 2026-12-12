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

## Old layouts found

Read through git at each repository's `main` on 2026-12-12 (`medici-dev` is private and could not be read without a token; not checked).

madreperla (git-vendored 0.0.31, no `.vendored/manifests/git-vendored.registry`, no `.commit`): `.vendored/configs/git-vendored.json`, verbatim:

```json
{
  "_vendor": {
    "repo": "mangimangi/git-vendored",
    "install_branch": "chore/install-git-vendored",
    "protected": [
      ".vendored/**",
      ".github/workflows/install-vendored.yml",
      ".github/workflows/check-vendor.yml"
    ],
    "allowed": [
      ".vendored/config.json"
    ]
  }
}
```

and `.vendored/config.json` is `{"vendors": {}}`.

pearls (git-vendored 0.3.3): `.vendored/manifests/git-vendored.registry` names `mangimangi/git-vendored` with the same `install_branch`, `protected` and `allowed`; `.vendored/configs/git-vendored.json` is `{}`; `.vendored/config.json` is `{}`.

medici (git-vendored 0.0.31): `.vendored/manifests/git-vendored.registry` is `{"repo": "mangimangi/git-vendored", "install_branch": "chore/install-git-vendored", "protected": [".github/**", ".vendored/**"]}`; `.vendored/configs/git-vendored.json` is `{}`; `.vendored/config.json` is `{"vendors": {}}`.

So the consumers use two forms: the registry file (pearls, medici; moved since 0.5.1) and the `_vendor` block with no registry file (madreperla; not moved). The top-level form and the `config.json` `vendors` entry are what the installer still reads (`_extract_vendor_registry`, `migrate_config`), and they are covered too.

Another finding: madreperla's downgrade went through `handover()` in `git-vendored/templates/install`. The installed 0.7.0 resolved `latest` in the registry's old repository (0.4.1) and handed over to 0.4.1's own installer. So the no-downgrade rule has to stop the handover as well as `install_existing_vendor`.

## Issues

| Issue | Scope | Covers |
|---|---|---|
| gcd-dd2d.1 | `git-vendored/install.sh`: the bootstrap moves every old registration form (registry file, `_vendor` block, top-level fields, `config.json` `vendors` entry, none); bats tests | What to build 1 |
| gcd-dd2d.2 | `git-vendored/templates/install`: `latest` never goes down, in both `handover()` and `install_existing_vendor`; pytest | What to build 2 |
| gcd-dd2d.3 | `git-vendored/install.sh`: the bootstrap writes `.vendored/manifests/git-vendored.commit`; bats tests | What to build 3 |
| gcd-dd2d.4 | `git-vendored/templates/install`: a failed vendor installer leaves its config, registry and `config.json` byte for byte, on the update and add paths; pytest | What to build 4 |
| gcd-dd2d.5 | `git-vendored/ci/check-install.sh` case `move-config-registry`; README sentence; release 0.7.1 (VERSION, CHANGELOG); proof in both states. Blocked by .1–.4 | Proof, Release |

## Refinement decisions

- **The bootstrap is the only place that moves; the installer's default is not changed** (gcd-dd2d.1). `GIT_VENDORED_REGISTRY` and `_HV_DEFAULT_REPO` in `templates/install` keep naming `mangimangi/git-vendored`. Reason: `unregistered_git_vendored` treats a vendor naming that repository with no package as git-vendored. Pointing the default at `mangimangi/git-cicd` would misread an old root git-cicd vendor as git-vendored. The doc asks for the move in the bootstrap.
- **A `_vendor` block or top-level registry fields are moved out of `configs/git-vendored.json`** (gcd-dd2d.1). The registry file is written from them, with `repo`/`package` rewritten and the other fields kept. Only the registry part is removed from the config; its other keys stay (madreperla's file becomes `{}`). Reason: a moved registry lives in the registry file (`save_vendor_config` strips the block in the same way), and the old form must stop naming the old repository.
- **A `config.json` `vendors["git-vendored"]` entry is rewritten in place while `configs/` holds no `.json` file** (gcd-dd2d.1). No registry file or `configs/git-vendored.json` is written. Reason: writing `configs/git-vendored.json` would turn off `_should_migrate_config` and stop every other vendor in `config.json` being read. When `configs/` already holds `.json` files, the entry is removed and becomes the registry file.
- **The handover does not hand over to a lower `latest`, and prints nothing; the installer proper prints the one line** (gcd-dd2d.2). Reason: an older release's installer has no such rule (this is the path madreperla took), and one line was asked for.
- **Going down is not an error, and `--force` does not lift the rule for `latest`** (gcd-dd2d.2). The vendor is reported unchanged and the exit code is not made non-zero. Only an explicitly named `--version` goes down. Reason: the doc says to carry on with the others and to install a named version as asked; `--force` means reinstalling the resolved version.
- **The bootstrap's commit comes from the checkout's HEAD when `VENDOR_CHECKOUT` is its own git work tree** (gcd-dd2d.3). Otherwise it comes from a commit-id `TAG`, otherwise from `git ls-remote` of the tag; with none, a stale `.commit` is removed and one line says so. Reason: it has to be the commit the files were copied from, and the framework already fetches the checkout at `resolved.commit`.
- **A failed install is undone in git-vendored, not in `git-cicd/install.sh`; no headache filed** (gcd-dd2d.4). Reason: writing `_vendor` is part of git-vendored's vendor contract (`_shipped_registry` needs it), and git-vendored already restores the file after a success. The fix covers every vendor, the release named is git-vendored 0.7.1 only, and the snapshot already exists, so the change is small.
- **The check-install case starts from the `MOVE_*` releases (0.4.1, 0.5.1, 0.6.1), not madreperla's 0.0.31, 0.1.2 and 0.2.0, with madreperla's registration written byte for byte** (gcd-dd2d.5). Reason: `case_move` already proves those releases install through git, while 0.0.31 predates the handover and the labelled history. The registration form is what broke.
- **The case's final `install all` runs against the real `$SOURCE_URL`, without the `as_released` stand-in** (gcd-dd2d.5). Reason: it meets the real newest release. While that release is below the candidate, the run proves gcd-dd2d.2 end to end; after release it is simply already at the version.
- **The CHANGELOG and VERSION bump are done once, in gcd-dd2d.5** (all). Reason: the epic is one release (0.7.1); one section with a bullet per issue avoids conflicting edits.
