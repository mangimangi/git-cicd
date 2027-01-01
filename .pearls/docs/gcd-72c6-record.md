# gcd-72c6: git-cicd's own manifest says `{workflows}`

The record of gcd-72c6. Version: git-cicd 0.35.4. It closes item 5 of `gcd-5304-record.md` by its option 1.

## What changed

- `git-cicd/install.json` has `{workflows}git-cicd-*.yml` in `allowed` and in `generates.paths`, and its line is gone from
  `STAYS` in `shared/tests/test_adapters.py`.
- No program changed, and no function, option or setting is new.
- Tests. `test_a_manifest_with_workflows_is_read_after_the_handover` made the manifest that is now the real one, so it is
  deleted; `test_an_update_from_the_oldest_release_in_use` checks the registry's paths instead.
  `test_the_released_installer_updates_one_package` checks that the registries stay the same.
  `git-cicd/tests/test_install.py` compares with the paths themselves, no longer with the manifest's text.

## What the search found

`git ls-files`, without documents, tests and dot directories, searched for `.github`, `.gitea`, `.forgejo` and `.gitlab`.
Outside the adapters no manifest and no shipped program names a runner's directory. What is left:

| Where | Why it stays |
|---|---|
| `git-vendored/templates/install.schema` | the description of `{workflows}`, which gives the directory as its example |
| `git-vendored/ci/check-install.sh` | this repository's own check, not shipped: files of its scratch repositories |
| `ci/test.sh` | comments on what the suites read |
| `ci/pytest-plugins/adapter_cases.py` | a line that the scan has to find |

All four are in `STAYS` with their reasons.

## The real runs

Each run is a new scratch repository. The installed releases come from this repository's tags through their own installers.
The update's source is a clone with this change put on top, committed there and tagged `git-cicd/v0.35.4`, which git reaches at
`mangimangi/git-tools` through `insteadOf`. The script is at the end.

### From git-vendored 0.25.2 and git-cicd 0.35.3

By `all` and by the name, each once with the workflows up to date and once with a stale one, so that `generate` has a file to
change. In all four the registry's paths are the same before and after, the registry is not among the changed files, and a
second run changes nothing.

```
### git-vendored 0.25.2, git-cicd 0.35.3: .vendored/install all
before
  allowed   ['.vendored/configs/git-cicd.json', '.github/workflows/git-cicd-*.yml']
  generates ['.github/workflows/git-cicd-*.yml']
  | git-vendored: already at git-vendored/v0.25.2, skipping
  | git-cicd: 0.35.3 -> 0.35.4
  | wrote .github/workflows/git-cicd-open.yml
  | wrote .github/workflows/git-cicd-manual-t.yml
  |   allowed: .vendored/configs/git-cicd.json, .github/workflows/git-cicd-*.yml
  | results=[{"vendor": "git-cicd", "old_version": "0.35.3", "new_version": "0.35.4", "changed": true, "install_branch": "chore/install-git-cicd"}]
  | changed_count=1
  | git-cicd: not generated again (its own install did, after every other vendor this run changed)
  exit 0
after: git-vendored 0.25.2, git-cicd 0.35.4
  allowed   ['.vendored/configs/git-cicd.json', '.github/workflows/git-cicd-*.yml']
  generates ['.github/workflows/git-cicd-*.yml']
  changed: .vendored/manifests/git-cicd.commit .vendored/manifests/git-cicd.version 
  verify: workflows match config
second run: exit 0, git status: ''
  | git-vendored: already at git-vendored/v0.25.2, skipping
  | git-cicd: already at git-cicd/v0.35.4, skipping
  | results=[]
  | changed_count=0
### git-vendored 0.25.2, git-cicd 0.35.3, a stale workflow: .vendored/install all
before
  allowed   ['.vendored/configs/git-cicd.json', '.github/workflows/git-cicd-*.yml']
  generates ['.github/workflows/git-cicd-*.yml']
  | git-vendored: already at git-vendored/v0.25.2, skipping
  | git-cicd: 0.35.3 -> 0.35.4
  | wrote .github/workflows/git-cicd-open.yml
  | wrote .github/workflows/git-cicd-manual-t.yml
  |   allowed: .vendored/configs/git-cicd.json, .github/workflows/git-cicd-*.yml
  | results=[{"vendor": "git-cicd", "old_version": "0.35.3", "new_version": "0.35.4", "changed": true, "install_branch": "chore/install-git-cicd"}]
  | changed_count=1
  | git-cicd: not generated again (its own install did, after every other vendor this run changed)
  exit 0
after: git-vendored 0.25.2, git-cicd 0.35.4
  allowed   ['.vendored/configs/git-cicd.json', '.github/workflows/git-cicd-*.yml']
  generates ['.github/workflows/git-cicd-*.yml']
  changed: .github/workflows/git-cicd-open.yml .vendored/manifests/git-cicd.commit .vendored/manifests/git-cicd.version 
  verify: workflows match config
second run: exit 0, git status: ''
  | git-vendored: already at git-vendored/v0.25.2, skipping
  | git-cicd: already at git-cicd/v0.35.4, skipping
  | results=[]
  | changed_count=0
### git-vendored 0.25.2, git-cicd 0.35.3: .vendored/install git-cicd
before
  allowed   ['.vendored/configs/git-cicd.json', '.github/workflows/git-cicd-*.yml']
  generates ['.github/workflows/git-cicd-*.yml']
  | git-cicd: 0.35.3 -> 0.35.4
  | wrote .github/workflows/git-cicd-open.yml
  | wrote .github/workflows/git-cicd-manual-t.yml
  |   allowed: .vendored/configs/git-cicd.json, .github/workflows/git-cicd-*.yml
  | vendor=git-cicd
  | old_version=0.35.3
  | new_version=0.35.4
  | changed=true
  | git-cicd: not generated again (its own install did, after every other vendor this run changed)
  exit 0
after: git-vendored 0.25.2, git-cicd 0.35.4
  allowed   ['.vendored/configs/git-cicd.json', '.github/workflows/git-cicd-*.yml']
  generates ['.github/workflows/git-cicd-*.yml']
  changed: .vendored/manifests/git-cicd.commit .vendored/manifests/git-cicd.version 
  verify: workflows match config
second run: exit 0, git status: ''
  | git-cicd: already at git-cicd/v0.35.4, skipping
  | vendor=git-cicd
  | old_version=0.35.4
  | new_version=0.35.4
  | changed=false
### git-vendored 0.25.2, git-cicd 0.35.3, a stale workflow: .vendored/install git-cicd
before
  allowed   ['.vendored/configs/git-cicd.json', '.github/workflows/git-cicd-*.yml']
  generates ['.github/workflows/git-cicd-*.yml']
  | git-cicd: 0.35.3 -> 0.35.4
  | wrote .github/workflows/git-cicd-open.yml
  | wrote .github/workflows/git-cicd-manual-t.yml
  |   allowed: .vendored/configs/git-cicd.json, .github/workflows/git-cicd-*.yml
  | vendor=git-cicd
  | old_version=0.35.3
  | new_version=0.35.4
  | changed=true
  | git-cicd: not generated again (its own install did, after every other vendor this run changed)
  exit 0
after: git-vendored 0.25.2, git-cicd 0.35.4
  allowed   ['.vendored/configs/git-cicd.json', '.github/workflows/git-cicd-*.yml']
  generates ['.github/workflows/git-cicd-*.yml']
  changed: .github/workflows/git-cicd-open.yml .vendored/manifests/git-cicd.commit .vendored/manifests/git-cicd.version 
  verify: workflows match config
second run: exit 0, git status: ''
  | git-cicd: already at git-cicd/v0.35.4, skipping
  | vendor=git-cicd
  | old_version=0.35.4
  | new_version=0.35.4
  | changed=false
```

### From older installers

- **0.12.2, the oldest supported, by `all`**: it hands over to git-vendored 0.25.2 before it reads a manifest, and the
  result is the same paths.
- **0.12.2, by the name `git-cicd`**: refused, nothing changed. This is not new: 0.12.2 wants an `install.sh`, which
  git-cicd no longer ships.
- **0.21.2, by the name**: refused when a workflow changes, nothing changed. This is why the changelog asks for 0.22.0. When
  no workflow changes it succeeds and writes the placeholder into the registry as text (`gcd-5304-record.md`, item 5; not
  run again here).

The lines of `verify` that print the stale workflow's difference, and the list of files changed from 0.12.2, are left out.

```
### git-vendored 0.12.2, git-cicd 0.20.0: .vendored/install all
before
  allowed   ['.vendored/configs/git-cicd.json', '.github/workflows/git-cicd-*.yml']
  generates None
  | git-vendored 0.12.2 -> 0.25.2: handing the update over to git-vendored git-vendored/v0.25.2
  | git-vendored: 0.12.2 -> 0.25.2
  | git-vendored: removed (no longer shipped): .vendored/audit, .vendored/lib/vendor-helpers.sh
  |   allowed: .vendored/configs/git-vendored.json
  | git-cicd: 0.20.0 -> 0.35.4
  | wrote .github/workflows/git-cicd-open.yml
  | wrote .github/workflows/git-cicd-manual-t.yml
  | git-cicd: removed (no longer shipped): .vendored/pkg/git-cicd/templates/workflows/cron.yml, .vendored/pkg/git-cicd/templates/workflows/manual.yml, .vendored/pkg/git-cicd/templates/workflows/merge.yml, .vendored/pkg/git-cicd/templates/workflows/open.yml
  |   allowed: .vendored/configs/git-cicd.json, .github/workflows/git-cicd-*.yml
  | results=[{"vendor": "git-vendored", "old_version": "0.12.2", "new_version": "0.25.2", "changed": true, "install_branch": "chore/install-git-vendored"}, {"vendor": "git-cicd", "old_version": "0.20.0", "new_version": "0.35.4", "changed": true, "install_branch": "chore/install-git-cicd"}]
  | changed_count=2
  | git-cicd: not generated again (its own install did, after every other vendor this run changed)
  exit 0
after: git-vendored 0.25.2, git-cicd 0.35.4
  allowed   ['.vendored/configs/git-cicd.json', '.github/workflows/git-cicd-*.yml']
  generates ['.github/workflows/git-cicd-*.yml']
  changed: (the files of both packages)
  verify: workflows match config
second run: exit 0, git status: ''
  | git-vendored: already at git-vendored/v0.25.2, skipping
  | git-cicd: already at git-cicd/v0.35.4, skipping
  | results=[]
  | changed_count=0
### git-vendored 0.12.2, git-cicd 0.20.0: .vendored/install git-cicd
before
  allowed   ['.vendored/configs/git-cicd.json', '.github/workflows/git-cicd-*.yml']
  generates None
  | error: Repo does not implement git-vendored: mangimangi/git-cicd:git-cicd
  | Expected git-cicd/install.sh for package git-cicd.
  exit 1
after: git-vendored 0.12.2, git-cicd 0.20.0
  allowed   ['.vendored/configs/git-cicd.json', '.github/workflows/git-cicd-*.yml']
  generates None
  changed: 
  verify: workflows match config
second run: exit 1, git status: ''
  | error: Repo does not implement git-vendored: mangimangi/git-cicd:git-cicd
  | Expected git-cicd/install.sh for package git-cicd.
### git-vendored 0.21.2, git-cicd 0.34.0, a stale workflow: .vendored/install git-cicd
before
  allowed   ['.vendored/configs/git-cicd.json', '.github/workflows/git-cicd-*.yml']
  generates None
  | wrote .github/workflows/git-cicd-open.yml
  | wrote .github/workflows/git-cicd-manual-t.yml
  | git-cicd: 0.34.0 -> 0.35.4
  | error: git-cicd was not installed: .vendored/pkg/git-cicd/git-cicd generate changed what it may not (`paths` of generates): .github/workflows/git-cicd-open.yml. The repository is as it was.
  exit 1
after: git-vendored 0.21.2, git-cicd 0.34.0
  allowed   ['.vendored/configs/git-cicd.json', '.github/workflows/git-cicd-*.yml']
  generates None
  changed: 
second run: exit 1, git status: ''
  | wrote .github/workflows/git-cicd-open.yml
  | wrote .github/workflows/git-cicd-manual-t.yml
  | git-cicd: 0.34.0 -> 0.35.4
  | error: git-cicd was not installed: .vendored/pkg/git-cicd/git-cicd generate changed what it may not (`paths` of generates): .github/workflows/git-cicd-open.yml. The repository is as it was.
```

## The script

`run.sh <git-vendored> <git-cicd> all|git-cicd`, with `STALE=1` for a stale workflow:

```bash
#!/bin/bash
# usage: run.sh <git-vendored version> <git-cicd version> <all|git-cicd>
set -uo pipefail
GV=$1 GC=$2 WHAT=$3 ROOT=/root/workspace
W=$(mktemp -d); export HOME=$W GIT_CONFIG_GLOBAL=$W/gitconfig GIT_ALLOW_PROTOCOL=file
unset $(env | grep -oE '^(GITHUB_|CICD_|VENDORED_|GH_)[A-Z_]*') 2>/dev/null
git config --global user.name T; git config --global user.email t@example.invalid
git config --global init.defaultBranch main; git config --global advice.detachedHead false
git clone -q --shared $ROOT $W/src
(cd $ROOT && git ls-files git-cicd shared) | (cd $ROOT && tar cf - -T -) | tar xf - -C $W/src
git -C $W/src add -A; git -C $W/src commit -qm "source under change"; git -C $W/src tag git-cicd/v0.35.4
for n in git-tools git-cicd; do git config --global --add url.file://$W/src.insteadOf https://github.com/mangimangi/$n.git; done
git clone -q --depth 1 --branch git-vendored/v$GV https://github.com/mangimangi/git-tools.git $W/gv
mkdir $W/repo; cd $W/repo; git init -q; git commit -q --allow-empty -m start
if [ -f $W/gv/git-vendored/install.sh ]; then VENDOR_CHECKOUT=$W/gv bash $W/gv/git-vendored/install.sh $GV
else python3 $W/gv/git-vendored/templates/install mangimangi/git-tools:git-vendored --version $GV; fi >/dev/null 2>$W/err || cat $W/err
python3 .vendored/install mangimangi/git-tools:git-cicd --version $GC >/dev/null 2>$W/err || cat $W/err
mkdir -p ci; printf '#!/bin/sh\n' > ci/t.sh; chmod +x ci/t.sh
echo '{"jobs": {"t": {"branches": ["main"], "on": ["open"], "steps": ["ci/t.sh"]}}}' > .vendored/configs/git-cicd.json
.vendored/pkg/git-cicd/git-cicd generate >/dev/null
[ "${STALE:-}" ] && echo stale > .github/workflows/git-cicd-open.yml
git add -A; git commit -qm before; R=.vendored/manifests/git-cicd.registry
paths() { python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print("  allowed  ", r["allowed"]); print("  generates", (r.get("generates") or {}).get("paths"))' $R; }
echo "### git-vendored $(cat .vendored/manifests/git-vendored.version), git-cicd $(cat .vendored/manifests/git-cicd.version)${STALE:+, a stale workflow}: .vendored/install $WHAT"
echo before; paths
python3 .vendored/install $WHAT 2>&1 | sed "s#$W#<tmp>#g; s/^/  | /"; echo "  exit ${PIPESTATUS[0]}"
echo "after: git-vendored $(cat .vendored/manifests/git-vendored.version), git-cicd $(cat .vendored/manifests/git-cicd.version)"; paths
echo "  changed: $(git status --porcelain | awk '{print $2}' | tr '\n' ' ')"
.vendored/pkg/git-cicd/git-cicd verify 2>&1 | sed 's/^/  verify: /'
git add -A; git commit -q --allow-empty -m after
python3 .vendored/install $WHAT >$W/out 2>&1; echo "second run: exit $?, git status: '$(git status --porcelain)'"; sed "s#$W#<tmp>#g; s/^/  | /" $W/out
cd /; rm -rf $W
```

## The tests

- `ci/test.sh`, all five suites: passes (pytest: 2226 in git-cicd, 1342 in git-vendored, 587 in git-semver, 347 in git-docs, 202 in `ci/` and 276
  in `shared/`; and the bats tests), with the coverage gates.
- `python3 ci/check-upgrade --local`: both baselines pass.
- `bash ci/check-installed-tools.sh`: passes.
- `python3 .vendored/check --base origin/git-dev-f30c/int`: no violation.
