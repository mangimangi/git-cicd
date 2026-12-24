#!/usr/bin/env bats
# Tests for the real install.sh, run from a checkout of the package.

load stubs

HOST_REQUIRES=".vendored/pkg/git-vendored/git-host.requires.json"
# The git-cicd jobs git-vendored ships, with their step scripts (gv-2792;
# update-vendored-workspace, gcd-f993.1).
SHIPPED_SCRIPTS=(update-vendored.sh remove-vendored.sh update-vendored-workspace)
SHIPPED_FILES=(update-vendored.sh remove-vendored.sh update-vendored-workspace jobs.json)
REQUIRED=(install check remove audit lib/vendor-helpers.sh)
UNSORTED_MANIFEST=".vendored/install
.vendored/check
.vendored/remove
.vendored/audit
.vendored/lib/vendor-helpers.sh
.vendored/pkg/git-vendored/git-host.requires.json
.vendored/pkg/git-vendored/update-vendored.sh
.vendored/pkg/git-vendored/remove-vendored.sh
.vendored/pkg/git-vendored/update-vendored-workspace
.vendored/pkg/git-vendored/jobs.json
.github/workflows/install-vendored.yml
.github/workflows/check-vendor.yml"
SORTED_MANIFEST=".github/workflows/check-vendor.yml
.github/workflows/install-vendored.yml
.vendored/audit
.vendored/check
.vendored/install
.vendored/lib/vendor-helpers.sh
.vendored/pkg/git-vendored/git-host.requires.json
.vendored/pkg/git-vendored/jobs.json
.vendored/pkg/git-vendored/remove-vendored.sh
.vendored/pkg/git-vendored/update-vendored-workspace
.vendored/pkg/git-vendored/update-vendored.sh
.vendored/remove"

setup() {
    stubs_setup
    PROJ="$BATS_TEST_TMPDIR/proj"
    mkdir -p "$PROJ"
    cd "$PROJ"
    make_gv_checkout
    export VENDOR_CHECKOUT="$REPO_CO"
}

# A checkout of the repository holding git-vendored ($REPO_CO), its package
# this one's own templates ($CO, its git-vendored/), which is what
# `git clone --branch git-vendored/v<X.Y.Z>` of mangimangi/git-cicd gives.
make_gv_checkout() {
    REPO_CO="$BATS_TEST_TMPDIR/gv-checkout"
    CO="$REPO_CO/git-vendored"
    mkdir -p "$CO"
    cp -R "$REPO_ROOT/templates" "$CO/templates"
    cp "$REPO_ROOT/install.sh" "$CO/install.sh"
    cp "$REPO_ROOT/git-host.requires.json" "$CO/git-host.requires.json"
}

run_install() {
    run env PATH="$RUN_PATH" bash "$REPO_ROOT/install.sh" "$@"
}

# ── version / ref ───────────────────────────────────────────────────────

@test "no VENDOR_REF and no \$1: usage error, nonzero exit, nothing created" {
    run_install
    [ "$status" -ne 0 ]
    [[ "$output" == *"Usage: install.sh <version> [<repo>]"* ]]
    [ ! -e .vendored ]
    assert_no_network
}

@test "empty VENDOR_REF and no \$1: usage error" {
    export VENDOR_REF=""
    run_install
    [ "$status" -ne 0 ]
    [[ "$output" == *"Usage: install.sh <version> [<repo>]"* ]]
}

@test "\$1 gives the version; ref is the package tag git-vendored/v<version>" {
    run_install 1.2.3
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installing git-vendored v1.2.3"* ]]
    [ "$(cat .vendored/manifests/git-vendored.version)" = "1.2.3" ]
}

@test "\$1 with v prefix is stripped" {
    run_install v1.2.3
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installing git-vendored v1.2.3"* ]]
    [[ "$output" != *"vv1.2.3"* ]]
    [ "$(cat .vendored/manifests/git-vendored.version)" = "1.2.3" ]
}

@test "VENDOR_REF overrides \$1 and its v prefix is stripped" {
    export VENDOR_REF=v2.0.0
    run_install 1.2.3
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installing git-vendored v2.0.0"* ]]
    [ "$(cat .vendored/manifests/git-vendored.version)" = "2.0.0" ]
    [[ "$output" == *"Done! git-vendored v2.0.0 installed."* ]]
}

@test "VENDOR_REF without v prefix works with no \$1" {
    export VENDOR_REF=3.1.0
    run_install
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/manifests/git-vendored.version)" = "3.1.0" ]
}

@test "empty VENDOR_REF falls back to \$1" {
    export VENDOR_REF=""
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installing git-vendored v1.0.0"* ]]
}

# ── repo: the name a first install registers, never read from ────────────

@test "the repository registered: VENDOR_REPO, else \$2, else mangimangi/git-cicd" {
    names() { grep -qF "\"repo\": \"$1\"" .vendored/manifests/git-vendored.registry; }
    run_install 1.0.0
    [ "$status" -eq 0 ]
    names mangimangi/git-cicd
    rm -rf .vendored .github
    VENDOR_REPO="" run_install 1.0.0 alt/fork
    [ "$status" -eq 0 ]
    names alt/fork
    rm -rf .vendored .github
    VENDOR_REPO=env/repo run_install 1.0.0 alt/fork
    [ "$status" -eq 0 ]
    names env/repo
    assert_no_network
}

# ── no checkout ─────────────────────────────────────────────────────────

@test "without VENDOR_CHECKOUT, or with one that is no directory: refused in one line, nothing written" {
    export GH_TOKEN=tok
    for checkout in unset "" "$BATS_TEST_TMPDIR/nowhere"; do
        export VENDOR_CHECKOUT="$checkout"
        [ "$checkout" != unset ] || { unset VENDOR_CHECKOUT; checkout=""; }
        run_install 1.2.3
        [ "$status" -eq 1 ]
        [ "$output" = "Error: VENDOR_CHECKOUT is '$checkout', not a directory: install.sh copies from a checkout of its repository. Run it with: VENDOR_CHECKOUT=<clone of mangimangi/git-cicd> bash <clone>/git-vendored/install.sh <version> (git-vendored's README, \"Install\")" ]
        [ -z "$(ls -A)" ]
        assert_no_network
    done
}

# ── files written ───────────────────────────────────────────────────────

@test "creates the directory layout" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    for d in .vendored .vendored/manifests .vendored/configs .vendored/pkg .vendored/lib .github/workflows; do
        [ -d "$d" ]
    done
}

@test "each required file is installed, executable" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    for f in "${REQUIRED[@]}"; do
        [ -f ".vendored/$f" ]
        is_executable ".vendored/$f"
    done
}

@test "re-installing makes previously non-executable files executable again" {
    mkdir -p .vendored/lib
    for f in "${REQUIRED[@]}"; do echo old > ".vendored/$f"; chmod 644 ".vendored/$f"; done
    run_install 1.0.0
    [ "$status" -eq 0 ]
    for f in "${REQUIRED[@]}"; do
        is_executable ".vendored/$f"
        [ "$(cat ".vendored/$f")" != old ]
    done
}

# ── workflows ───────────────────────────────────────────────────────────

@test "workflows are installed" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installed .github/workflows/install-vendored.yml"* ]]
    [[ "$output" == *"Installed .github/workflows/check-vendor.yml"* ]]
    [ -f .github/workflows/install-vendored.yml ]
    [ -f .github/workflows/check-vendor.yml ]
    grep -qx .github/workflows/install-vendored.yml .vendored/manifests/git-vendored.files
    grep -qx .github/workflows/check-vendor.yml .vendored/manifests/git-vendored.files
}

@test "existing workflows are skipped, preserved, and still in the manifest" {
    mkdir -p .github/workflows
    echo mine1 > .github/workflows/install-vendored.yml
    echo mine2 > .github/workflows/check-vendor.yml
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Workflow .github/workflows/install-vendored.yml already exists, skipping"* ]]
    [[ "$output" == *"Workflow .github/workflows/check-vendor.yml already exists, skipping"* ]]
    [[ "$output" != *"Installed .github/workflows/"* ]]
    [ "$(cat .github/workflows/install-vendored.yml)" = mine1 ]
    [ "$(cat .github/workflows/check-vendor.yml)" = mine2 ]
    [ "$(cat .vendored/manifests/git-vendored.files)" = "$SORTED_MANIFEST" ]
}

@test "an installed install-vendored.yml loses --deps=install, and nothing else of it changes" {
    mkdir -p .github/workflows .vendored/manifests
    echo 0.9.0 > .vendored/manifests/git-vendored.version
    cat > .github/workflows/install-vendored.yml <<'YML'
            python3 .vendored/install "$VENDOR" --version "$VERSION" --pr --deps=install --private
            python3 .vendored/install "$VENDOR" --version "$VERSION" --pr --deps=install
            other-tool --deps=install
YML
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Removed --deps=install from .github/workflows/install-vendored.yml"* ]]
    [ "$(cat .github/workflows/install-vendored.yml)" = '            python3 .vendored/install "$VENDOR" --version "$VERSION" --pr --private
            python3 .vendored/install "$VENDOR" --version "$VERSION" --pr
            other-tool --deps=install' ]
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" != *"Removed --deps=install"* ]]
}

@test "one workflow present, one installed" {
    mkdir -p .github/workflows
    echo mine > .github/workflows/check-vendor.yml
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installed .github/workflows/install-vendored.yml"* ]]
    [[ "$output" == *"Workflow .github/workflows/check-vendor.yml already exists, skipping"* ]]
    [ "$(cat .vendored/manifests/git-vendored.files)" = "$SORTED_MANIFEST" ]
}

# ── bootstrap, upgrade, git-cicd ────────────────────────────────────────

@test "bootstrap (no earlier install): both workflows installed and listed" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [ -f .github/workflows/install-vendored.yml ]
    [ -f .github/workflows/check-vendor.yml ]
    [ "$(cat .vendored/manifests/git-vendored.files)" = "$SORTED_MANIFEST" ]
    [[ "$output" != *"Not installing"* ]]
}

@test "upgrade without the workflows: neither is written or listed" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    rm .github/workflows/install-vendored.yml .github/workflows/check-vendor.yml
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/out.files"
    run_install 1.1.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Not installing .github/workflows/install-vendored.yml: this is an upgrade (.vendored/manifests/git-vendored.version exists) and the repository has no such workflow"* ]]
    [[ "$output" == *"Not installing .github/workflows/check-vendor.yml: this is an upgrade"* ]]
    [[ "$output" != *"Installed .github/workflows/"* ]]
    [ ! -e .github/workflows/install-vendored.yml ]
    [ ! -e .github/workflows/check-vendor.yml ]
    ! grep -q workflows .vendored/manifests/git-vendored.files
    ! grep -q workflows "$VENDOR_MANIFEST"
    [ "$(cat .vendored/manifests/git-vendored.version)" = "1.1.0" ]
    [[ "$output" == *"Done! git-vendored v1.1.0 installed."* ]]
}

@test "upgrade keeps a workflow that is present and does not add the missing one" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    rm .github/workflows/check-vendor.yml
    echo mine > .github/workflows/install-vendored.yml
    run_install 1.1.0
    [ "$status" -eq 0 ]
    [ "$(cat .github/workflows/install-vendored.yml)" = mine ]
    [ ! -e .github/workflows/check-vendor.yml ]
    grep -qx .github/workflows/install-vendored.yml .vendored/manifests/git-vendored.files
    ! grep -q check-vendor.yml .vendored/manifests/git-vendored.files
}

@test "each earlier-install marker makes the run an upgrade" {
    for marker in .vendored/manifests/git-vendored.version \
            .vendored/manifests/git-vendored.files .vendored/install; do
        rm -rf .vendored .github
        mkdir -p "$(dirname "$marker")"
        echo old > "$marker"
        run_install 1.0.0
        [ "$status" -eq 0 ]
        [[ "$output" == *"this is an upgrade ($marker exists)"* ]]
        [ ! -e .github/workflows/check-vendor.yml ]
        [ ! -e .github/workflows/install-vendored.yml ]
    done
}

# install.sh reads the git-cicd config with python3.
write_git_cicd_config() {
    use_real_python3
    mkdir -p .vendored/configs ci
    cat > ci/check-vendored.sh <<'SH'
#!/bin/bash
exec python3 .vendored/check --base "$CICD_BASE"
SH
    cat > .vendored/configs/git-cicd.json <<'JSON'
{"jobs": {
  "test": {"on": ["open"], "steps": ["ci/test.sh"]},
  "check-vendored": {"on": ["open"], "steps": ["ci/check-vendored.sh"]},
  "update-vendored": {"on": ["cron"], "steps": [["python3", ".vendored/install", "all", "--pr"]]}
}}
JSON
}

@test "bootstrap on git-cicd: jobs that run .vendored/check and .vendored/install replace both workflows" {
    write_git_cicd_config
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Not installing .github/workflows/install-vendored.yml: git-cicd job 'update-vendored' in .vendored/configs/git-cicd.json already runs .vendored/install"* ]]
    [[ "$output" == *"Not installing .github/workflows/check-vendor.yml: git-cicd job 'check-vendored' in .vendored/configs/git-cicd.json already runs .vendored/check"* ]]
    [ ! -e .github/workflows/install-vendored.yml ]
    [ ! -e .github/workflows/check-vendor.yml ]
    ! grep -q workflows .vendored/manifests/git-vendored.files
}

@test "bootstrap on git-cicd: a step string naming the command counts; a job that runs neither does not" {
    use_real_python3
    mkdir -p .vendored/configs
    cat > .vendored/configs/git-cicd.json <<'JSON'
{"jobs": {
  "check-vendored": {"steps": ["python3 ./.vendored/check --base origin/main"]},
  "other": {"steps": ["ci/missing.sh", ".vendored/installer"]}
}}
JSON
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Not installing .github/workflows/check-vendor.yml: git-cicd job 'check-vendored'"* ]]
    [[ "$output" == *"Installed .github/workflows/install-vendored.yml"* ]]
    [ ! -e .github/workflows/check-vendor.yml ]
    grep -qx .github/workflows/install-vendored.yml .vendored/manifests/git-vendored.files
}

@test "bootstrap on git-cicd without python3 on PATH: the config is not read, both workflows installed" {
    write_git_cicd_config
    rm "$STUB_BIN/python3"
    use_system_tools
    run env PATH="$RUN_PATH" bash -c 'command -v python3'
    [ "$status" -ne 0 ]
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [ -f .github/workflows/install-vendored.yml ]
    [ -f .github/workflows/check-vendor.yml ]
    [[ "$output" != *"Not installing"* ]]
}

@test "bootstrap with an unreadable git-cicd config installs both workflows" {
    use_real_python3
    mkdir -p .vendored/configs
    echo 'not json' > .vendored/configs/git-cicd.json
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [ -f .github/workflows/install-vendored.yml ]
    [ -f .github/workflows/check-vendor.yml ]
}

# ── manifests ───────────────────────────────────────────────────────────

@test "VENDOR_MANIFEST set: written in install order (unsorted)" {
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/out/vendor.files"
    mkdir -p "$BATS_TEST_TMPDIR/out"
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [ "$(cat "$VENDOR_MANIFEST")" = "$UNSORTED_MANIFEST" ]
}

@test "VENDOR_MANIFEST is overwritten, not appended" {
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/vendor.files"
    echo stale > "$VENDOR_MANIFEST"
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [ "$(cat "$VENDOR_MANIFEST")" = "$UNSORTED_MANIFEST" ]
}

@test "VENDOR_MANIFEST unset or empty: no extra manifest written" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    # the manifest, and the registry the bootstrap writes (no registry was
    # installed)
    [ "$(ls -A .vendored/manifests)" = "git-vendored.files
git-vendored.registry
git-vendored.version" ]
    [ "$(ls -A "$BATS_TEST_TMPDIR" | sort | tr '\n' ' ')" = "cache gv-checkout home proj stub.log stubs " ]

    rm -rf .vendored .github
    export VENDOR_MANIFEST=""
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [ "$(ls -A "$BATS_TEST_TMPDIR" | sort | tr '\n' ' ')" = "cache gv-checkout home proj stub.log stubs " ]
}

@test ".vendored/manifests/git-vendored.files is sorted; .version holds the bare version" {
    run_install v4.5.6
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/manifests/git-vendored.files)" = "$SORTED_MANIFEST" ]
    [ "$(cat .vendored/manifests/git-vendored.version)" = "4.5.6" ]
}

@test "existing manifest files are overwritten (an upgrade: no workflows added)" {
    mkdir -p .vendored/manifests
    echo stale > .vendored/manifests/git-vendored.files
    echo 0.0.1 > .vendored/manifests/git-vendored.version
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/manifests/git-vendored.files)" = "$(grep -v workflows <<<"$SORTED_MANIFEST")" ]
    [ "$(cat .vendored/manifests/git-vendored.version)" = "1.0.0" ]
}

@test "output ends with a blank line and the Done message" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [ "${lines[${#lines[@]}-1]}" = "Done! git-vendored v1.0.0 installed." ]
    [[ "$output" == *$'\n\nDone! git-vendored v1.0.0 installed.' ]]
    [ "${lines[0]}" = "Installing git-vendored v1.0.0" ]
}

@test "stubs_setup removes token variables the outer environment holds" {
    export CICD_WRITE_TOKEN=outer-fake-write CICD_READ_TOKEN=outer-fake-read
    export VENDOR_PAT=outer-fake-pat GH_TOKEN=outer-fake-gh GITHUB_TOKEN=outer-fake-gt
    stubs_setup
    [ -z "${CICD_WRITE_TOKEN+set}" ]
    [ -z "${CICD_READ_TOKEN+set}" ]
    [ -z "${VENDOR_PAT+set}" ]
    [ -z "${GH_TOKEN+set}" ]
    [ -z "${GITHUB_TOKEN+set}" ]
}

# ── the checkout ────────────────────────────────────────────────────────

@test "checkout: every file is copied from VENDOR_CHECKOUT, no gh or curl even with GH_TOKEN" {
    export GH_TOKEN=tok GITHUB_TOKEN=gt
    run_install 1.2.3
    [ "$status" -eq 0 ]
    assert_no_network
    for f in "${REQUIRED[@]}"; do
        cmp "$CO/templates/$f" ".vendored/$f"
        is_executable ".vendored/$f"
    done
    cmp "$CO/git-host.requires.json" "$HOST_REQUIRES"
    [ ! -x "$HOST_REQUIRES" ]
    for w in install-vendored.yml check-vendor.yml; do
        cmp "$CO/templates/github/workflows/$w" ".github/workflows/$w"
    done
}

@test "checkout: installs with neither gh nor curl (nor git, nor python3) on PATH" {
    use_system_tools
    run_install 1.2.3
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/manifests/git-vendored.files)" = "$SORTED_MANIFEST" ]
    cmp "$CO/templates/install" .vendored/install
}

@test "checkout: any file missing from it fails the install, named, with no manifest" {
    for f in git-host.requires.json templates/jobs.json \
            "${REQUIRED[@]/#/templates/}" "${SHIPPED_SCRIPTS[@]/#/templates/}" \
            templates/github/workflows/check-vendor.yml; do
        rm -rf .vendored .github
        mv "$CO/$f" "$BATS_TEST_TMPDIR/aside"
        run_install 1.2.3
        [ "$status" -ne 0 ]
        [[ "$output" == *"Error: git-vendored/$f not found in the vendor checkout" ]]
        [ ! -e .vendored/manifests/git-vendored.files ]
        [ ! -e .vendored/manifests/git-vendored.version ]
        mv "$BATS_TEST_TMPDIR/aside" "$CO/$f"
    done
}

@test "git-host.requires.json: installed under .vendored/pkg/git-vendored/, directory created, listed in the manifest" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [ -f "$HOST_REQUIRES" ]
    grep -qx "$HOST_REQUIRES" .vendored/manifests/git-vendored.files
    [ ! -e .vendored/git-host.requires.json ]
}

# ── the git-cicd jobs git-vendored ships (gv-2792) ─────────────────────

# expect_shipped <checkout>: the four files are installed under
# .vendored/pkg/git-vendored/ with the checkout's content, the scripts
# executable and jobs.json not, and all four listed in the manifest.
expect_shipped() {
    for f in "${SHIPPED_FILES[@]}"; do
        cmp "$1/templates/$f" ".vendored/pkg/git-vendored/$f"
        grep -qx ".vendored/pkg/git-vendored/$f" .vendored/manifests/git-vendored.files
    done
    for f in "${SHIPPED_SCRIPTS[@]}"; do
        is_executable ".vendored/pkg/git-vendored/$f"
    done
    [ ! -x .vendored/pkg/git-vendored/jobs.json ]
}

@test "shipped jobs: a fresh install installs jobs.json and its step scripts, listed in the manifest" {
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/m.files"
    run_install 1.2.3
    [ "$status" -eq 0 ]
    for f in "${SHIPPED_FILES[@]}"; do
        grep -qx ".vendored/pkg/git-vendored/$f" "$VENDOR_MANIFEST"
    done
    expect_shipped "$CO"
}

@test "shipped jobs: an upgrade from 0.3.1 adds them; the 0.3.1 files are still installed" {
    local release
    release="$(released_commit 0.3.1)"
    [ -n "$release" ] \
        || skip "git-vendored's release 0.3.1 is not in this checkout's history (CI fetches it all)"
    OLD="$BATS_TEST_TMPDIR/gv-0.3.1"
    mkdir -p "$OLD"
    git -C "$REPO_ROOT" archive "$release" | tar -x -C "$OLD"
    run env PATH="$RUN_PATH" VENDOR_CHECKOUT="$OLD" bash "$OLD/install.sh" 0.3.1
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/manifests/git-vendored.version)" = "0.3.1" ]
    for f in "${SHIPPED_FILES[@]}"; do
        [ ! -e ".vendored/pkg/git-vendored/$f" ]
        ! grep -q "$f" .vendored/manifests/git-vendored.files
    done
    old_files="$(grep -v '^.github/' .vendored/manifests/git-vendored.files)"

    run_install 0.3.2
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/manifests/git-vendored.version)" = "0.3.2" ]
    expect_shipped "$CO"
    while read -r f; do
        [ -f "$f" ]
        grep -qx "$f" .vendored/manifests/git-vendored.files
    done <<<"$old_files"
}

@test "shipped jobs: an upgrade replaces changed copies and makes the scripts executable again" {
    mkdir -p .vendored/pkg/git-vendored
    for f in "${SHIPPED_FILES[@]}"; do
        echo old > ".vendored/pkg/git-vendored/$f"
        chmod 644 ".vendored/pkg/git-vendored/$f"
    done
    run_install 1.2.3
    [ "$status" -eq 0 ]
    expect_shipped "$CO"
}

# ── the package's installer (gcd-ab12.3) ────────────────────────────────

@test "package: git-vendored/vX.Y.Z, vX.Y.Z and X.Y.Z are accepted; the version recorded is X.Y.Z" {
    for given in git-vendored/v0.5.0 v0.5.0 0.5.0; do
        rm -rf .vendored .github
        run_install "$given"
        [ "$status" -eq 0 ]
        [[ "$output" == *"Installing git-vendored v0.5.0"* ]]
        [ "$(cat .vendored/manifests/git-vendored.version)" = "0.5.0" ]
    done
}

@test "package: the full tag in VENDOR_REF is accepted, as the framework passes it" {
    export VENDOR_REF=git-vendored/v0.5.1
    run_install 0.5.1
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/manifests/git-vendored.version)" = "0.5.1" ]
}

@test "package: a v glued onto the tag, another package's tag and garbage are refused, naming what was given" {
    for given in vgit-vendored/v0.5.0 git-cicd/v0.6.1 main 1.2 v1.2.3-rc1 "0.5.0; rm -rf ." git-vendored/0.5.0; do
        rm -rf .vendored .github
        run_install "$given"
        [ "$status" -ne 0 ]
        [[ "$output" == *"Error: install.sh was given '$given'"* ]]
        [ ! -e .vendored ]
        assert_no_network
    done
    run_install git-cicd/v0.6.1
    [[ "$output" == *"a tag of the package git-cicd, not of git-vendored"* ]]
}

@test "package: a commit id (an override) is accepted and recorded as given" {
    sha=0123456789abcdef0123456789abcdef01234567
    run_install "$sha"
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/manifests/git-vendored.version)" = "$sha" ]
}

@test "package: VENDOR_PACKAGE naming another package is refused" {
    export VENDOR_PACKAGE=git-semver
    run_install 0.5.0
    [ "$status" -ne 0 ]
    [[ "$output" == *"VENDOR_PACKAGE is 'git-semver'"* ]]
    [ ! -e .vendored ]
}

@test "package: a checkout holding the package is read from its git-vendored/, not its root" {
    SUITE="$BATS_TEST_TMPDIR/suite"
    mkdir -p "$SUITE"
    mv "$CO" "$SUITE/git-vendored"
    # a root of the repository that is not git-vendored's
    mkdir -p "$SUITE/templates"
    echo "not git-vendored" > "$SUITE/templates/install"
    echo "not git-vendored" > "$SUITE/install.sh"
    export VENDOR_CHECKOUT="$SUITE"
    run env PATH="$RUN_PATH" bash "$SUITE/git-vendored/install.sh" 0.5.0
    [ "$status" -eq 0 ]
    cmp "$SUITE/git-vendored/templates/install" .vendored/install
    assert_no_network
}

registry_of() { cat .vendored/manifests/git-vendored.registry; }

@test "registry: a bootstrap with no registry registers git-vendored as the package of the repository" {
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Registered git-vendored: .vendored/manifests/git-vendored.registry names mangimangi/git-cicd, package git-vendored"* ]]
    python3 - <<'PY'
import json
registry = json.load(open(".vendored/manifests/git-vendored.registry"))
assert registry == {
    "repo": "mangimangi/git-cicd", "package": "git-vendored",
    "install_branch": "chore/install-git-vendored",
    "protected": [".vendored/**", ".github/workflows/install-vendored.yml",
                  ".github/workflows/check-vendor.yml"]}, registry
assert json.load(open(".vendored/configs/git-vendored.json")) == {}
PY
    ! grep -q registry .vendored/manifests/git-vendored.files
    ! grep -q configs .vendored/manifests/git-vendored.files
}

@test "registry: the repository installed from is the one registered, quoted as JSON" {
    run_install 0.5.0 'file:///tmp/a "b"\c'
    [ "$status" -eq 0 ]
    [ "$(python3 -c 'import json; print(json.load(open(".vendored/manifests/git-vendored.registry"))["repo"])')" = 'file:///tmp/a "b"\c' ]
}

@test "registry: an existing registry file is never overwritten" {
    # Any registry but one from before the packages (refused: the tests
    # below): kept, but for its `protected`, which becomes what
    # git-vendored declares (gcd-2354.5). One that is not git-vendored's (not
    # an object, not JSON) is kept byte for byte.
    for registry in '{"repo": "someone/git-vendored", "automerge": true}' \
            '{"repo": "mangimangi/git-cicd", "package": "git-vendored"}'; do
        rm -rf .vendored .github
        mkdir -p .vendored/manifests
        echo "$registry" > .vendored/manifests/git-vendored.registry
        run_install 0.5.0
        [ "$status" -eq 0 ]
        python3 - "$registry" <<'PY'
import json, sys
registry = json.load(open(".vendored/manifests/git-vendored.registry"))
assert registry == dict(json.loads(sys.argv[1]), protected=[
    ".vendored/**", ".github/workflows/install-vendored.yml",
    ".github/workflows/check-vendor.yml"]), registry
PY
        [[ "$output" == *"git-vendored's registry: protected was null, is [\".vendored/**\", "* ]]
        [[ "$output" != *"Registered git-vendored"* ]]
        [ ! -e .vendored/configs/git-vendored.json ]
    done
    for registry in '["someone/git-vendored"]' 'not json'; do
        rm -rf .vendored .github
        mkdir -p .vendored/manifests
        echo "$registry" > .vendored/manifests/git-vendored.registry
        run_install 0.5.0
        [ "$status" -eq 0 ]
        [ "$(registry_of)" = "$registry" ]
        [[ "$output" != *"protected was"* ]]
        [[ "$output" != *"Registered git-vendored"* ]]
        [ ! -e .vendored/configs/git-vendored.json ]
    done
}

@test "registry: protected becomes what git-vendored declares, medici's .github/** replaced, once" {
    mkdir -p .vendored/manifests
    echo '{"repo": "mangimangi/git-cicd", "package": "git-vendored", "install_branch": "chore/install-git-vendored", "protected": [".github/**", ".vendored/**"]}' \
        > .vendored/manifests/git-vendored.registry
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"git-vendored's registry: protected was [\".github/**\", \".vendored/**\"], is [\".vendored/**\", \".github/workflows/install-vendored.yml\", \".github/workflows/check-vendor.yml\"]"* ]]
    python3 - <<'PY'
import json
registry = json.load(open(".vendored/manifests/git-vendored.registry"))
assert registry == {
    "repo": "mangimangi/git-cicd", "package": "git-vendored",
    "install_branch": "chore/install-git-vendored",
    "protected": [".vendored/**", ".github/workflows/install-vendored.yml",
                  ".github/workflows/check-vendor.yml"]}, registry
PY
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [[ "$output" != *"protected was"* ]]
}

@test "registry: only the registry file registers; a config is kept and gets the registry beside it" {
    for config in '{"mine": true}' '{"_vendor": {"repo": "someone/git-vendored"}}' \
            '{"repo": "someone/git-vendored"}' 'not json'; do
        rm -rf .vendored .github
        mkdir -p .vendored/configs
        echo "$config" > .vendored/configs/git-vendored.json
        run_install 0.5.0
        [ "$status" -eq 0 ]
        [ "$(cat .vendored/configs/git-vendored.json)" = "$config" ]
        grep -q '"repo": "mangimangi/git-cicd"' .vendored/manifests/git-vendored.registry
    done
}

# ── installs from before the packages are refused (gcd-4051) ──────────────

README_REFUSED="git-vendored's README, \"An install that is refused\""
# Every file of the repository, with its content.
state() { find . -type f | sort | while read -r f; do echo "== $f"; cat "$f"; done; find . -type d | sort; }

# expect_refused <why>: the bootstrap stops with the one line, writes nothing
# and reads nothing.
expect_refused() {
    local before
    before="$(state)"
    run_install 0.5.0
    [ "$status" -eq 1 ]
    [ "$output" = "Error: git-vendored is registered to $1. Nothing was changed. Remove the registration and bootstrap from mangimangi/git-cicd ($README_REFUSED)" ]
    [ "$(state)" = "$before" ]
    assert_no_network
}

@test "refused: git-vendored registered to a retired repository, in every spelling, with or without a package" {
    mkdir -p .vendored/manifests
    for repo in mangimangi/git-vendored https://github.com/mangimangi/git-vendored.git \
            https://github.com/Mangimangi/git-vendored/ git@github.com:mangimangi/git-vendored.git \
            ssh://git@github.com:22/mangimangi/git-vendored https://x:y@github.com/mangimangi/git-vendored \
            https://git.example.org/mangimangi/git-vendored; do
        printf '{"repo": "%s", "automerge": true}\n' "$repo" > .vendored/manifests/git-vendored.registry
        expect_refused "the retired repository mangimangi/git-vendored"
    done
    echo '{"repo": "mangimangi/git-vendored", "package": "git-vendored"}' > .vendored/manifests/git-vendored.registry
    expect_refused "the retired repository mangimangi/git-vendored"
    echo '{"repo": "mangimangi/git-semver"}' > .vendored/manifests/git-vendored.registry
    expect_refused "the retired repository mangimangi/git-semver"
    echo '{"repo": "mangimangi/git-host"}' > .vendored/manifests/git-vendored.registry
    expect_refused "the retired repository mangimangi/git-host"
}

@test "refused: git-vendored registered to the root of mangimangi/git-cicd" {
    mkdir -p .vendored/manifests
    echo '{"repo": "https://github.com/mangimangi/git-cicd.git"}' > .vendored/manifests/git-vendored.registry
    expect_refused "the root of mangimangi/git-cicd, which is installed only by package"
}

@test "refused: without python3 too" {
    use_system_tools  # no python3 on PATH
    mkdir -p .vendored/manifests
    echo '{"automerge": true, "repo": "mangimangi/git-vendored"}' > .vendored/manifests/git-vendored.registry
    expect_refused "the retired repository mangimangi/git-vendored"
    echo '{"repo": "mangimangi/git-cicd", "package": "git-vendored"}' > .vendored/manifests/git-vendored.registry
    run_install 0.5.0
    [ "$status" -eq 0 ]
}

@test "refused: a retired repository given to install from" {
    for repo in mangimangi/git-vendored https://github.com/mangimangi/git-vendored.git; do
        run_install 0.5.0 "$repo"
        [ "$status" -eq 1 ]
        [ "$output" = "Error: install.sh was given the retired repository mangimangi/git-vendored to install from. Nothing was changed. Bootstrap from mangimangi/git-cicd ($README_REFUSED)" ]
        [ ! -e .vendored ]
        assert_no_network
    done
}

@test "refused, then the remedy: with the registration removed, the bootstrap registers the package" {
    mkdir -p .vendored/manifests
    echo '{"repo": "mangimangi/git-vendored"}' > .vendored/manifests/git-vendored.registry
    expect_refused "the retired repository mangimangi/git-vendored"
    rm .vendored/manifests/git-vendored.registry
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Registered git-vendored: .vendored/manifests/git-vendored.registry names mangimangi/git-cicd, package git-vendored"* ]]
}

@test "refused: a config.json that lists vendors, in one line, with nothing written or read" {
    local before
    mkdir -p .vendored
    for json in '{"vendors": {"pearls": {"repo": "o/pearls"}}}' \
            $'{\n  "x": 1,\n  "vendors": {\n    "git-vendored": {}\n  }\n}'; do
        printf '%s\n' "$json" > .vendored/config.json
        before="$(state)"
        run_install 0.5.0
        [ "$status" -eq 1 ]
        [ "$output" = "Error: .vendored/config.json lists vendors, a registry no longer read. Nothing was changed. Remove them from it and bootstrap from mangimangi/git-cicd ($README_REFUSED)" ]
        [ "$(state)" = "$before" ]
        assert_no_network
    done
}

@test "a config.json that lists no vendor is ignored and kept; none is created" {
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [ ! -e .vendored/config.json ]
    for json in '{}' '{"vendors": {}}' $'{\n  "vendors": {}\n}' '{"mine": true}'; do
        printf '%s\n' "$json" > .vendored/config.json
        run_install 0.5.0
        [ "$status" -eq 0 ]
        [ "$(cat .vendored/config.json)" = "$json" ]
    done
}

# ── the commit installed (gcd-dd2d.3) ───────────────────────────────────

COMMIT_FILE=".vendored/manifests/git-vendored.commit"
OLD_COMMIT="0123456789abcdef0123456789abcdef01234567"

# make_git_checkout: the package in a scratch git repository of its own
# ($SUITE, laid out as mangimangi/git-cicd: its files under git-vendored/),
# committed; $HEAD_COMMIT is its HEAD.
make_git_checkout() {
    SUITE="$BATS_TEST_TMPDIR/suite"
    mkdir -p "$SUITE"
    mv "$CO" "$SUITE/git-vendored"
    git -C "$SUITE" init -q -b main
    git -C "$SUITE" add -A
    git -C "$SUITE" -c user.name=t -c user.email=t@t -c commit.gpgsign=false commit -q -m release
    HEAD_COMMIT="$(git -C "$SUITE" rev-parse HEAD)"
}

old_commit_left() {
    mkdir -p .vendored/manifests
    echo "$OLD_COMMIT" > "$COMMIT_FILE"
}

@test "commit: from a VENDOR_CHECKOUT that is a git work tree, .commit is its HEAD, replacing an older one" {
    make_git_checkout
    old_commit_left
    VENDOR_CHECKOUT="$SUITE" run_install 0.5.0
    [ "$status" -eq 0 ]
    [ "$(cat "$COMMIT_FILE")" = "$HEAD_COMMIT" ]
    assert_no_network
    [[ "$output" != *"Not recording the commit"* ]]
    ! grep -q commit .vendored/manifests/git-vendored.files || false
}

@test "commit: a VENDOR_CHECKOUT that is not a git work tree of its own records no commit of another repository" {
    make_git_checkout
    # a plain copy, and a directory inside another repository
    PLAIN="$BATS_TEST_TMPDIR/plain"
    cp -R "$SUITE" "$PLAIN"
    rm -rf "$PLAIN/.git"
    INNER="$SUITE/inner"
    cp -R "$PLAIN" "$INNER"
    for checkout in "$PLAIN" "$INNER"; do
        rm -rf .vendored .github
        old_commit_left
        VENDOR_CHECKOUT="$checkout" run_install 0.5.0
        [ "$status" -eq 0 ]
        [ ! -e "$COMMIT_FILE" ]
        [ "$(grep -c "Not recording the commit of git-vendored v0.5.0" <<<"$output")" -eq 1 ]
        assert_no_network
    done
}

@test "commit: without git on PATH, an old .commit is removed and one line says so" {
    make_git_checkout
    old_commit_left
    use_system_tools
    VENDOR_CHECKOUT="$SUITE" run_install 0.5.0
    [ "$status" -eq 0 ]
    [ ! -e "$COMMIT_FILE" ]
    [ "$(grep -c "Not recording the commit of git-vendored v0.5.0" <<<"$output")" -eq 1 ]
}

@test "commit: a commit id given as the version is the commit recorded" {
    old_commit_left
    commit="89abcdef0123456789abcdef0123456789abcdef"
    run_install "$commit"
    [ "$status" -eq 0 ]
    [ "$(cat "$COMMIT_FILE")" = "$commit" ]
    assert_no_network
}
