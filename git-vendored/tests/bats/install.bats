#!/usr/bin/env bats
# Tests for the real install.sh (repo root), with curl and gh stubbed.

load stubs

RAW="https://raw.githubusercontent.com"
HOST_REQUIRES=".vendored/pkg/git-vendored/git-host.requires.json"
# The git-cicd jobs git-vendored ships, with their step scripts (gv-2792;
# update-vendored-workspace, gcd-f993.1).
SHIPPED_SCRIPTS=(update-vendored.sh remove-vendored.sh update-vendored-workspace)
SHIPPED_FILES=(update-vendored.sh remove-vendored.sh update-vendored-workspace jobs.json)
DEFAULT_REPO="mangimangi/git-cicd"
# The package's tag and its directory in the repository (gcd-ab12.3).
PKG="git-vendored"
REQUIRED=(install check remove feedback audit lib/vendor-helpers.sh)
UNSORTED_MANIFEST=".vendored/install
.vendored/check
.vendored/remove
.vendored/feedback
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
.vendored/feedback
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
    [ "$(stub_calls curl)" -eq 0 ]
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
    [[ "$output" == *"Installing git-vendored v1.2.3 from $DEFAULT_REPO"* ]]
    assert_logged "curl [-fsSL] [$RAW/$DEFAULT_REPO/refs/tags/$PKG/v1.2.3/$PKG/templates/install] [-o] [.vendored/install]"
    [ "$(cat .vendored/manifests/git-vendored.version)" = "1.2.3" ]
}

@test "\$1 with v prefix is stripped" {
    run_install v1.2.3
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installing git-vendored v1.2.3 from"* ]]
    [[ "$output" != *"vv1.2.3"* ]]
    assert_logged "curl [-fsSL] [$RAW/$DEFAULT_REPO/refs/tags/$PKG/v1.2.3/$PKG/templates/install] [-o] [.vendored/install]"
    [ "$(cat .vendored/manifests/git-vendored.version)" = "1.2.3" ]
}

@test "VENDOR_REF overrides \$1 and its v prefix is stripped" {
    export VENDOR_REF=v2.0.0
    run_install 1.2.3
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installing git-vendored v2.0.0 from"* ]]
    assert_logged "curl [-fsSL] [$RAW/$DEFAULT_REPO/refs/tags/$PKG/v2.0.0/$PKG/templates/install] [-o] [.vendored/install]"
    refute_logged_match "v1.2.3"
    [ "$(cat .vendored/manifests/git-vendored.version)" = "2.0.0" ]
    [[ "$output" == *"Done! git-vendored v2.0.0 installed."* ]]
}

@test "VENDOR_REF without v prefix works with no \$1" {
    export VENDOR_REF=3.1.0
    run_install
    [ "$status" -eq 0 ]
    assert_logged "curl [-fsSL] [$RAW/$DEFAULT_REPO/refs/tags/$PKG/v3.1.0/$PKG/templates/check] [-o] [.vendored/check]"
    [ "$(cat .vendored/manifests/git-vendored.version)" = "3.1.0" ]
}

@test "empty VENDOR_REF falls back to \$1" {
    export VENDOR_REF=""
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installing git-vendored v1.0.0"* ]]
}

# ── repo ────────────────────────────────────────────────────────────────

@test "default repo is mangimangi/git-cicd, the repository holding the package" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"from mangimangi/git-cicd"* ]]
    assert_logged "curl [-fsSL] [$RAW/mangimangi/git-cicd/refs/tags/$PKG/v1.0.0/$PKG/templates/remove] [-o] [.vendored/remove]"
}

@test "\$2 sets the repo" {
    run_install 1.0.0 alt/fork
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installing git-vendored v1.0.0 from alt/fork"* ]]
    assert_logged "curl [-fsSL] [$RAW/alt/fork/refs/tags/$PKG/v1.0.0/$PKG/templates/install] [-o] [.vendored/install]"
    refute_logged_match "mangimangi"
}

@test "VENDOR_REPO overrides \$2" {
    export VENDOR_REPO=env/repo
    run_install 1.0.0 alt/fork
    [ "$status" -eq 0 ]
    [[ "$output" == *"from env/repo"* ]]
    assert_logged "curl [-fsSL] [$RAW/env/repo/refs/tags/$PKG/v1.0.0/$PKG/templates/install] [-o] [.vendored/install]"
    refute_logged_match "alt/fork"
}

@test "VENDOR_REPO overrides the default" {
    export VENDOR_REPO=env/repo
    run_install 1.0.0
    [ "$status" -eq 0 ]
    assert_logged "curl [-fsSL] [$RAW/env/repo/refs/tags/$PKG/v1.0.0/$PKG/templates/audit] [-o] [.vendored/audit]"
}

@test "empty VENDOR_REPO falls back to \$2" {
    export VENDOR_REPO=""
    run_install 1.0.0 alt/fork
    [ "$status" -eq 0 ]
    [[ "$output" == *"from alt/fork"* ]]
}

# ── download path selection ─────────────────────────────────────────────

@test "curl path (no GH_TOKEN, gh on PATH): every file fetched with curl from raw URLs, gh unused" {
    run_install 1.2.3 o/r
    [ "$status" -eq 0 ]
    [ "$(stub_calls gh)" -eq 0 ]
    for f in "${REQUIRED[@]}"; do
        assert_logged "curl [-fsSL] [$RAW/o/r/refs/tags/$PKG/v1.2.3/$PKG/templates/$f] [-o] [.vendored/$f]"
        [ "$(cat ".vendored/$f")" = "curl:$RAW/o/r/refs/tags/$PKG/v1.2.3/$PKG/templates/$f" ]
    done
    assert_logged "curl [-fsSL] [$RAW/o/r/refs/tags/$PKG/v1.2.3/$PKG/templates/config.json] [-o] [.vendored/config.json]"
    assert_logged "curl [-fsSL] [$RAW/o/r/refs/tags/$PKG/v1.2.3/$PKG/git-host.requires.json] [-o] [$HOST_REQUIRES]"
    for w in install-vendored.yml check-vendor.yml; do
        assert_logged "curl [-fsSL] [$RAW/o/r/refs/tags/$PKG/v1.2.3/$PKG/templates/github/workflows/$w] [-o] [.github/workflows/$w]"
    done
    [ "$(stub_calls curl)" -eq 14 ]
}

@test "empty GH_TOKEN takes the curl path" {
    export GH_TOKEN=""
    run_install 1.2.3 o/r
    [ "$status" -eq 0 ]
    [ "$(stub_calls gh)" -eq 0 ]
    [ "$(stub_calls curl)" -eq 14 ]
}

@test "GH_TOKEN set but gh not on PATH takes the curl path" {
    export GH_TOKEN=tok
    use_no_gh
    run_install 1.2.3 o/r
    [ "$status" -eq 0 ]
    [ "$(stub_calls curl)" -eq 14 ]
    [ "$(stub_calls gh)" -eq 0 ]
    [ "$(cat .vendored/install)" = "curl:$RAW/o/r/refs/tags/$PKG/v1.2.3/$PKG/templates/install" ]
    # curl in install.sh never sends an auth header
    refute_logged_match "[-H]"
}

@test "token order: GITHUB_TOKEN, then GH_TOKEN, is the token gh is handed (the installer's order)" {
    export GITHUB_TOKEN=gt GH_TOKEN=tok
    run_install 1.2.3 o/r
    [ "$status" -eq 0 ]
    [ "$(stub_calls curl)" -eq 0 ]
    [ "$(sort -u "$STUB_LOG.gh-token")" = "gt" ]
    rm -f "$STUB_LOG.gh-token"
    unset GITHUB_TOKEN
    run_install 1.2.3 o/r
    [ "$status" -eq 0 ]
    [ "$(sort -u "$STUB_LOG.gh-token")" = "tok" ]
}

@test "GITHUB_TOKEN alone takes the gh path" {
    export GITHUB_TOKEN=gt
    run_install 1.2.3 o/r
    [ "$status" -eq 0 ]
    [ "$(stub_calls curl)" -eq 0 ]
    [ "$(stub_calls gh)" -gt 0 ]
}

@test "gh path (GH_TOKEN set, gh on PATH): gh api contents with ref, base64-decoded, curl unused" {
    export GH_TOKEN=tok
    run_install 1.2.3 o/r
    [ "$status" -eq 0 ]
    [ "$(stub_calls curl)" -eq 0 ]
    for f in "${REQUIRED[@]}"; do
        assert_logged "gh [api] [repos/o/r/contents/$PKG/templates/$f?ref=$PKG/v1.2.3] [--jq] [.content]"
        [ "$(cat ".vendored/$f")" = "gh:$PKG/templates/$f@$PKG/v1.2.3" ]
    done
    assert_logged "gh [api] [repos/o/r/contents/$PKG/templates/config.json?ref=$PKG/v1.2.3] [--jq] [.content]"
    assert_logged "gh [api] [repos/o/r/contents/$PKG/git-host.requires.json?ref=$PKG/v1.2.3] [--jq] [.content]"
    [ "$(cat "$HOST_REQUIRES")" = "gh:$PKG/git-host.requires.json@$PKG/v1.2.3" ]
    for w in install-vendored.yml check-vendor.yml; do
        assert_logged "gh [api] [repos/o/r/contents/$PKG/templates/github/workflows/$w?ref=$PKG/v1.2.3] [--jq] [.content]"
        [ "$(cat ".github/workflows/$w")" = "gh:$PKG/templates/github/workflows/$w@$PKG/v1.2.3" ]
    done
    [ "$(stub_calls gh)" -eq 14 ]
}

@test "gh path decodes multi-line base64 content byte for byte" {
    export GH_TOKEN=tok
    mkdir -p "$GH_CONTENT/templates"
    for i in $(seq 1 40); do echo "line $i of a long file that wraps base64 output"; done \
        > "$GH_CONTENT/templates/install"
    mkdir -p "$GH_CONTENT/$PKG"
    mv "$GH_CONTENT/templates" "$GH_CONTENT/$PKG/templates"
    run_install 1.2.3 o/r
    [ "$status" -eq 0 ]
    cmp "$GH_CONTENT/$PKG/templates/install" .vendored/install
}

# ── files written ───────────────────────────────────────────────────────

@test "creates the directory layout" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    for d in .vendored .vendored/manifests .vendored/configs .vendored/pkg .vendored/lib .github/workflows; do
        [ -d "$d" ]
    done
}

@test "each required file is downloaded, made executable, and announced" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    for f in "${REQUIRED[@]}"; do
        [ -f ".vendored/$f" ]
        is_executable ".vendored/$f"
        [[ "$output" == *"Downloading .vendored/$f..."* ]]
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

@test "removes legacy .vendored/add, .vendored/update and .vendored/.version" {
    mkdir -p .vendored
    echo x > .vendored/add
    echo x > .vendored/update
    echo 0.1 > .vendored/.version
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [ ! -e .vendored/add ]
    [ ! -e .vendored/update ]
    [ ! -e .vendored/.version ]
}

@test "absent legacy files are not an error" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [ ! -e .vendored/add ]
    [ ! -e .vendored/update ]
    [ ! -e .vendored/.version ]
}

@test "config.json is created when missing, not executable, not in the manifest" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Created .vendored/config.json"* ]]
    [ "$(cat .vendored/config.json)" = "curl:$RAW/$DEFAULT_REPO/refs/tags/$PKG/v1.0.0/$PKG/templates/config.json" ]
    [ ! -x .vendored/config.json ]
    ! grep -q config.json .vendored/manifests/git-vendored.files
}

@test "existing config.json is preserved and not fetched" {
    mkdir -p .vendored
    echo '{"mine": true}' > .vendored/config.json
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [ "$(cat .vendored/config.json)" = '{"mine": true}' ]
    [[ "$output" != *"Created .vendored/config.json"* ]]
    refute_logged_match "templates/config.json"
    [ "$(stub_calls curl)" -eq 13 ]
}

@test "config.json download failure exits nonzero (set -e)" {
    export CURL_FAIL="*templates/config.json"
    run_install 1.0.0
    [ "$status" -ne 0 ]
    [[ "$output" != *"Done!"* ]]
    [ ! -e .vendored/manifests/git-vendored.files ]
}

# ── workflows ───────────────────────────────────────────────────────────

@test "workflows are installed when the fetch succeeds" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Installed .github/workflows/install-vendored.yml"* ]]
    [[ "$output" == *"Installed .github/workflows/check-vendor.yml"* ]]
    [ -f .github/workflows/install-vendored.yml ]
    [ -f .github/workflows/check-vendor.yml ]
    grep -qx .github/workflows/install-vendored.yml .vendored/manifests/git-vendored.files
    grep -qx .github/workflows/check-vendor.yml .vendored/manifests/git-vendored.files
}

@test "existing workflows are skipped, preserved, not fetched, and still in the manifest" {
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
    refute_logged_match "templates/github/workflows"
    [ "$(cat .vendored/manifests/git-vendored.files)" = "$SORTED_MANIFEST" ]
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

@test "curl path: failed workflow fetch is silent, not fatal, and omitted from the manifest" {
    export CURL_FAIL="*/check-vendor.yml"
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/out.files"
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" != *"check-vendor.yml"* ]]
    [[ "$output" != *"curl: (22)"* ]]
    [[ "$output" == *"Installed .github/workflows/install-vendored.yml"* ]]
    [ ! -e .github/workflows/check-vendor.yml ]
    ! grep -q check-vendor.yml .vendored/manifests/git-vendored.files
    ! grep -q check-vendor.yml "$VENDOR_MANIFEST"
    grep -qx .github/workflows/install-vendored.yml "$VENDOR_MANIFEST"
    [[ "$output" == *"Done! git-vendored v1.0.0 installed."* ]]
}

@test "gh path: failed workflow fetch is silent, omitted from the manifest, and leaves no empty file" {
    export GH_TOKEN=tok
    export GH_FAIL="*workflows/*"
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" != *"Bad credentials"* ]]
    [[ "$output" != *"Installed .github/workflows/"* ]]
    [ ! -e .github/workflows/install-vendored.yml ]
    [ ! -e .github/workflows/check-vendor.yml ]
    ! grep -q workflows .vendored/manifests/git-vendored.files
    [[ "$output" == *"Done!"* ]]
}

@test "gh path: a workflow whose bootstrap fetch failed is not added by the next install (an upgrade)" {
    export GH_TOKEN=tok
    export GH_FAIL="*check-vendor.yml*"
    run_install 1.0.0
    [ "$status" -eq 0 ]
    unset GH_FAIL
    run_install 1.0.1
    [ "$status" -eq 0 ]
    [[ "$output" == *"Not installing .github/workflows/check-vendor.yml: this is an upgrade"* ]]
    [ ! -e .github/workflows/check-vendor.yml ]
    ! grep -q check-vendor.yml .vendored/manifests/git-vendored.files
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

@test "upgrade without the workflows: neither is fetched, written or listed" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    rm .github/workflows/install-vendored.yml .github/workflows/check-vendor.yml
    : > "$STUB_LOG"
    export VENDOR_MANIFEST="$BATS_TEST_TMPDIR/out.files"
    run_install 1.1.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Not installing .github/workflows/install-vendored.yml: this is an upgrade (.vendored/manifests/git-vendored.version exists) and the repository has no such workflow"* ]]
    [[ "$output" == *"Not installing .github/workflows/check-vendor.yml: this is an upgrade"* ]]
    [[ "$output" != *"Installed .github/workflows/"* ]]
    refute_logged_match "templates/github/workflows"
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
            .vendored/manifests/git-vendored.files .vendored/.version .vendored/install; do
        rm -rf .vendored .github
        : > "$STUB_LOG"
        mkdir -p "$(dirname "$marker")"
        echo old > "$marker"
        run_install 1.0.0
        [ "$status" -eq 0 ]
        [[ "$output" == *"this is an upgrade ($marker exists)"* ]]
        refute_logged_match "templates/github/workflows"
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
    refute_logged_match "templates/github/workflows"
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

# ── required download failures ──────────────────────────────────────────

@test "curl path: a required file download failure exits nonzero and stops" {
    export CURL_FAIL="*templates/check"
    run_install 1.0.0
    [ "$status" -ne 0 ]
    [[ "$output" == *"Downloading .vendored/check..."* ]]
    [[ "$output" != *"Downloading .vendored/remove..."* ]]
    [[ "$output" != *"Done!"* ]]
    [ -f .vendored/install ]
    [ ! -e .vendored/remove ]
    [ ! -e .vendored/manifests/git-vendored.files ]
    [ ! -e .vendored/manifests/git-vendored.version ]
}

@test "gh path: a required file download failure exits nonzero (pipefail)" {
    export GH_TOKEN=tok
    export GH_FAIL="*templates/lib/vendor-helpers.sh*"
    run_install 1.0.0
    [ "$status" -ne 0 ]
    [[ "$output" == *"Bad credentials"* ]]
    [[ "$output" != *"Done!"* ]]
    [ ! -e .vendored/manifests/git-vendored.files ]
    refute_logged_match "templates/config.json"
}

@test "each required file's download failure is fatal" {
    for f in "${REQUIRED[@]}"; do
        rm -rf .vendored .github
        : > "$STUB_LOG"
        export CURL_FAIL="*/templates/$f"
        run_install 1.0.0
        [ "$status" -ne 0 ]
        [[ "$output" != *"Done!"* ]]
    done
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
    [ "$(ls -A "$BATS_TEST_TMPDIR" | sort | tr '\n' ' ')" = "cache gh-content gh-listings home proj stub.log stubs " ]

    rm -rf .vendored .github
    export VENDOR_MANIFEST=""
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [ "$(ls -A "$BATS_TEST_TMPDIR" | sort | tr '\n' ' ')" = "cache gh-content gh-listings home proj stub.log stubs " ]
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
    [ "${lines[0]}" = "Installing git-vendored v1.0.0 from $DEFAULT_REPO" ]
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

# ── checkout mode (VENDOR_CHECKOUT): bootstrap with git ─────────────────

# A git-vendored checkout: this repository's own templates, which is what
# `git clone --branch v<X.Y.Z>` of git-vendored gives.
make_gv_checkout() {
    CO="$BATS_TEST_TMPDIR/gv-checkout"
    mkdir -p "$CO"
    cp -R "$REPO_ROOT/templates" "$CO/templates"
    cp "$REPO_ROOT/install.sh" "$CO/install.sh"
    cp "$REPO_ROOT/git-host.requires.json" "$CO/git-host.requires.json"
}

@test "checkout: every file is copied from VENDOR_CHECKOUT, no gh or curl even with GH_TOKEN" {
    make_gv_checkout
    export GH_TOKEN=tok VENDOR_CHECKOUT="$CO"
    run_install 1.2.3 o/r
    [ "$status" -eq 0 ]
    [ "$(stub_calls gh)" -eq 0 ]
    [ "$(stub_calls curl)" -eq 0 ]
    for f in "${REQUIRED[@]}"; do
        cmp "$CO/templates/$f" ".vendored/$f"
        is_executable ".vendored/$f"
    done
    cmp "$CO/templates/config.json" .vendored/config.json
    cmp "$CO/git-host.requires.json" "$HOST_REQUIRES"
    [ ! -x "$HOST_REQUIRES" ]
    for w in install-vendored.yml check-vendor.yml; do
        cmp "$CO/templates/github/workflows/$w" ".github/workflows/$w"
    done
}

@test "checkout: works with gh absent from PATH (git bootstrap)" {
    make_gv_checkout
    use_no_gh
    run env PATH="$RUN_PATH" VENDOR_CHECKOUT="$CO" bash "$CO/install.sh" 1.2.3
    [ "$status" -eq 0 ]
    [ "$(stub_calls curl)" -eq 0 ]
    cmp "$CO/templates/install" .vendored/install
}

@test "checkout: config.json gets content only, not the checkout's mode" {
    make_gv_checkout
    chmod +x "$CO/templates/config.json"
    export VENDOR_CHECKOUT="$CO"
    run_install 1.2.3 o/r
    [ "$status" -eq 0 ]
    [ ! -x .vendored/config.json ]
}

@test "checkout: a file missing from the checkout fails the install" {
    make_gv_checkout
    rm "$CO/templates/check"
    export VENDOR_CHECKOUT="$CO"
    run_install 1.2.3 o/r
    [ "$status" -ne 0 ]
    [[ "$output" == *"templates/check not found in the git-vendored checkout"* ]]
    [ "$(stub_calls curl)" -eq 0 ]
}

@test "checkout: git-host.requires.json missing from the checkout fails the install" {
    make_gv_checkout
    rm "$CO/git-host.requires.json"
    export VENDOR_CHECKOUT="$CO"
    run_install 1.2.3 o/r
    [ "$status" -ne 0 ]
    [[ "$output" == *"git-host.requires.json not found in the git-vendored checkout"* ]]
    [ ! -e .vendored/manifests/git-vendored.files ]
}

@test "git-host.requires.json: installed under .vendored/pkg/git-vendored/, directory created, listed in the manifest" {
    run_install 1.0.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Downloading $HOST_REQUIRES..."* ]]
    [ -f "$HOST_REQUIRES" ]
    grep -qx "$HOST_REQUIRES" .vendored/manifests/git-vendored.files
    [ ! -e .vendored/git-host.requires.json ]
}

@test "git-host.requires.json download failure is fatal" {
    export CURL_FAIL="*/git-host.requires.json"
    run_install 1.0.0
    [ "$status" -ne 0 ]
    [[ "$output" != *"Done!"* ]]
}

@test "checkout: a workflow missing from the checkout is skipped, not fatal" {
    make_gv_checkout
    rm "$CO/templates/github/workflows/check-vendor.yml"
    export VENDOR_CHECKOUT="$CO" VENDOR_MANIFEST="$BATS_TEST_TMPDIR/m.files"
    run_install 1.2.3 o/r
    [ "$status" -eq 0 ]
    [ ! -e .github/workflows/check-vendor.yml ]
    [ -f .github/workflows/install-vendored.yml ]
    ! grep -q check-vendor.yml "$VENDOR_MANIFEST"
}

@test "checkout: empty VENDOR_CHECKOUT takes the download path" {
    export VENDOR_CHECKOUT=""
    run_install 1.2.3 o/r
    [ "$status" -eq 0 ]
    [ "$(stub_calls curl)" -eq 14 ]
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
    make_gv_checkout
    export VENDOR_CHECKOUT="$CO" VENDOR_MANIFEST="$BATS_TEST_TMPDIR/m.files"
    run_install 1.2.3 o/r
    [ "$status" -eq 0 ]
    for f in "${SHIPPED_FILES[@]}"; do
        [[ "$output" == *"Downloading .vendored/pkg/git-vendored/$f..."* ]]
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

    make_gv_checkout
    export VENDOR_CHECKOUT="$CO"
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
    make_gv_checkout
    mkdir -p .vendored/pkg/git-vendored
    for f in "${SHIPPED_FILES[@]}"; do
        echo old > ".vendored/pkg/git-vendored/$f"
        chmod 644 ".vendored/pkg/git-vendored/$f"
    done
    export VENDOR_CHECKOUT="$CO"
    run_install 1.2.3
    [ "$status" -eq 0 ]
    expect_shipped "$CO"
}

@test "shipped jobs: each file's download failure is fatal" {
    for f in "${SHIPPED_FILES[@]}"; do
        rm -rf .vendored .github
        export CURL_FAIL="*/templates/$f"
        run_install 1.0.0
        [ "$status" -ne 0 ]
        [[ "$output" != *"Done!"* ]]
    done
}

@test "shipped jobs: a file missing from the checkout fails the install" {
    for f in "${SHIPPED_FILES[@]}"; do
        make_gv_checkout
        rm "$CO/templates/$f"
        rm -rf .vendored .github
        export VENDOR_CHECKOUT="$CO"
        run_install 1.2.3
        [ "$status" -ne 0 ]
        [[ "$output" == *"templates/$f not found in the git-vendored checkout"* ]]
        rm -rf "$CO"
    done
}

# ── the package's installer (gcd-ab12.3) ────────────────────────────────

@test "package: git-vendored/vX.Y.Z, vX.Y.Z and X.Y.Z are accepted; the tag read is the package's" {
    for given in git-vendored/v0.5.0 v0.5.0 0.5.0; do
        rm -rf .vendored .github
        : > "$STUB_LOG"
        run_install "$given"
        [ "$status" -eq 0 ]
        [[ "$output" == *"Installing git-vendored v0.5.0 from $DEFAULT_REPO"* ]]
        assert_logged "curl [-fsSL] [$RAW/$DEFAULT_REPO/refs/tags/git-vendored/v0.5.0/git-vendored/templates/install] [-o] [.vendored/install]"
        [ "$(cat .vendored/manifests/git-vendored.version)" = "0.5.0" ]
    done
}

@test "package: the full tag in VENDOR_REF is accepted, as the framework passes it" {
    export VENDOR_REF=git-vendored/v0.5.1
    run_install 0.5.1
    [ "$status" -eq 0 ]
    assert_logged "curl [-fsSL] [$RAW/$DEFAULT_REPO/refs/tags/git-vendored/v0.5.1/git-vendored/templates/check] [-o] [.vendored/check]"
    [ "$(cat .vendored/manifests/git-vendored.version)" = "0.5.1" ]
}

@test "package: a v glued onto the tag, another package's tag and garbage are refused, naming what was given" {
    for given in vgit-vendored/v0.5.0 git-cicd/v0.6.1 main 1.2 v1.2.3-rc1 "0.5.0; rm -rf ." git-vendored/0.5.0; do
        rm -rf .vendored .github
        : > "$STUB_LOG"
        run_install "$given"
        [ "$status" -ne 0 ]
        [[ "$output" == *"Error: install.sh was given '$given'"* ]]
        [ ! -e .vendored ]
        [ "$(stub_calls curl)" -eq 0 ]
    done
    run_install git-cicd/v0.6.1
    [[ "$output" == *"a tag of the package git-cicd, not of git-vendored"* ]]
}

@test "package: a commit id (an override) is read at that commit and recorded as given" {
    sha=0123456789abcdef0123456789abcdef01234567
    run_install "$sha" o/r
    [ "$status" -eq 0 ]
    assert_logged "curl [-fsSL] [$RAW/o/r/$sha/git-vendored/templates/install] [-o] [.vendored/install]"
    [ "$(cat .vendored/manifests/git-vendored.version)" = "$sha" ]
}

@test "package: before 0.4.0's VENDOR_REF=v<tag> with the tag as \$1 is the tag" {
    export VENDOR_REF=vgit-vendored/v0.5.0
    run_install git-vendored/v0.5.0
    [ "$status" -eq 0 ]
    assert_logged "curl [-fsSL] [$RAW/$DEFAULT_REPO/refs/tags/git-vendored/v0.5.0/git-vendored/templates/install] [-o] [.vendored/install]"
}

@test "package: VENDOR_PACKAGE naming another package is refused" {
    export VENDOR_PACKAGE=git-semver
    run_install 0.5.0
    [ "$status" -ne 0 ]
    [[ "$output" == *"VENDOR_PACKAGE is 'git-semver'"* ]]
    [ ! -e .vendored ]
}

@test "package: VENDOR_PACKAGE=git-vendored reads the checkout's git-vendored/" {
    make_gv_checkout
    mkdir -p "$BATS_TEST_TMPDIR/suite"
    mv "$CO" "$BATS_TEST_TMPDIR/suite/git-vendored"
    export VENDOR_CHECKOUT="$BATS_TEST_TMPDIR/suite" VENDOR_PACKAGE=git-vendored
    run_install 0.5.0
    [ "$status" -eq 0 ]
    cmp "$BATS_TEST_TMPDIR/suite/git-vendored/templates/install" .vendored/install
}

@test "package: a checkout holding the package is read from its git-vendored/, not its root" {
    make_gv_checkout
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
    [ "$(stub_calls curl)" -eq 0 ]
}

@test "package: a checkout missing a file of the package fails" {
    make_gv_checkout
    SUITE="$BATS_TEST_TMPDIR/suite"
    mkdir -p "$SUITE"
    mv "$CO" "$SUITE/git-vendored"
    rm "$SUITE/git-vendored/templates/check"
    export VENDOR_CHECKOUT="$SUITE"
    run_install 0.5.0
    [ "$status" -ne 0 ]
    [[ "$output" == *"git-vendored/templates/check not found in the git-vendored checkout"* ]]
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
                  ".github/workflows/check-vendor.yml"],
    "allowed": [".vendored/config.json"]}, registry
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
    # Any registry but one naming the old repository with no package (moved:
    # the tests below): kept, but for its `protected`, which becomes what
    # git-vendored declares (gcd-2354.5). One that is not git-vendored's (not
    # an object, not JSON) is kept byte for byte.
    for registry in '{"repo": "someone/git-vendored", "automerge": true}' \
            '{"repo": "mangimangi/git-vendored", "package": "git-vendored", "automerge": true}' \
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
        [[ "$output" != *"Moved git-vendored"* ]]
        [ ! -e .vendored/configs/git-vendored.json ]
    done
    for registry in '["mangimangi/git-vendored"]' 'not json'; do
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

@test "registry: a registry naming the old repository and no package is moved to the package, its other fields kept" {
    for repo in mangimangi/git-vendored https://github.com/mangimangi/git-vendored.git \
            https://github.com/Mangimangi/git-vendored/ git@github.com:mangimangi/git-vendored.git; do
        rm -rf .vendored .github
        mkdir -p .vendored/manifests
        printf '{"repo": "%s", "install_branch": "chore/install-git-vendored", "protected": [".vendored/**"], "automerge": true}\n' "$repo" \
            > .vendored/manifests/git-vendored.registry
        run_install 0.5.0
        [ "$status" -eq 0 ]
        [[ "$output" == *"Moved git-vendored to the package: .vendored/manifests/git-vendored.registry names mangimangi/git-cicd, package git-vendored (was $repo)"* ]]
        [[ "$output" != *"Registered git-vendored"* ]]
        python3 - <<'PY'
import json
registry = json.load(open(".vendored/manifests/git-vendored.registry"))
assert registry == {
    "repo": "mangimangi/git-cicd", "package": "git-vendored",
    "install_branch": "chore/install-git-vendored",
    "protected": [".vendored/**", ".github/workflows/install-vendored.yml",
                  ".github/workflows/check-vendor.yml"],
    "automerge": True}, registry
assert list(registry)[:2] == ["repo", "package"], registry
PY
        [ ! -e .vendored/configs/git-vendored.json ]
        ! grep -q registry .vendored/manifests/git-vendored.files
    done
}

@test "registry: the moved registry names the repository installed from; a rerun changes nothing" {
    mkdir -p .vendored/manifests
    echo '{"repo": "mangimangi/git-vendored"}' > .vendored/manifests/git-vendored.registry
    run_install 0.5.0 file:///tmp/tools
    [ "$status" -eq 0 ]
    [ "$(python3 -c 'import json; print(json.load(open(".vendored/manifests/git-vendored.registry"))["repo"])')" = file:///tmp/tools ]
    before="$(registry_of)"
    run_install 0.5.0 file:///tmp/tools
    [ "$status" -eq 0 ]
    [[ "$output" != *"Moved git-vendored"* ]]
    [ "$(registry_of)" = "$before" ]
}

@test "registry: installing from the old repository itself leaves its registry as it is" {
    mkdir -p .vendored/manifests
    echo '{"repo": "mangimangi/git-vendored"}' > .vendored/manifests/git-vendored.registry
    run_install 0.5.0 https://github.com/mangimangi/git-vendored.git
    [ "$status" -eq 0 ]
    [ "$(registry_of)" = '{"repo": "mangimangi/git-vendored"}' ]
    [[ "$output" != *"Moved git-vendored"* ]]
}

@test "registry: a checkout laid out as the old repository leaves its registry as it is" {
    make_gv_checkout  # laid out as the old repository: its files at the root
    mkdir -p .vendored/manifests
    echo '{"repo": "mangimangi/git-vendored"}' > .vendored/manifests/git-vendored.registry
    VENDOR_CHECKOUT="$CO" run_install 0.5.0
    [ "$status" -eq 0 ]
    [ "$(registry_of)" = '{"repo": "mangimangi/git-vendored"}' ]
    [[ "$output" != *"Moved git-vendored"* ]]
}

@test "registry: without python3 a registry naming the old repository is left as it is" {
    mkdir -p .vendored/manifests
    echo '{"repo": "mangimangi/git-vendored"}' > .vendored/manifests/git-vendored.registry
    use_system_tools  # no python3 on PATH
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [ "$(registry_of)" = '{"repo": "mangimangi/git-vendored"}' ]
}

@test "registry: a config naming a repo (in _vendor or at its top) is a registry; nothing is written" {
    # Another repository than the old one (that one is moved: the tests below)
    for config in '{"_vendor": {"repo": "someone/git-vendored"}}' '{"repo": "someone/git-vendored"}' \
            '{"_vendor": {"repo": "mangimangi/git-vendored", "package": "git-vendored"}}'; do
        rm -rf .vendored .github
        mkdir -p .vendored/configs
        echo "$config" > .vendored/configs/git-vendored.json
        run_install 0.5.0
        [ "$status" -eq 0 ]
        [ ! -e .vendored/manifests/git-vendored.registry ]
        [ "$(cat .vendored/configs/git-vendored.json)" = "$config" ]
    done
}

@test "registry: a config naming no repo gets the registry beside it and is kept" {
    for config in '{"mine": true}' '{"_vendor": {"private": true}}' '[]' 'not json'; do
        rm -rf .vendored .github
        mkdir -p .vendored/configs
        echo "$config" > .vendored/configs/git-vendored.json
        run_install 0.5.0
        [ "$status" -eq 0 ]
        [ "$(cat .vendored/configs/git-vendored.json)" = "$config" ]
        case "$config" in
            '[]'|'not json') [ ! -e .vendored/manifests/git-vendored.registry ] ;;
            *) grep -q '"package": "git-vendored"' .vendored/manifests/git-vendored.registry ;;
        esac
    done
}

@test "registry: without python3 a config file is left as the registry in force" {
    mkdir -p .vendored/configs
    echo '{}' > .vendored/configs/git-vendored.json
    use_system_tools  # no python3 on PATH
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [ ! -e .vendored/manifests/git-vendored.registry ]
}

# ── every old registration moved (gcd-dd2d.1) ───────────────────────────

# madreperla's .vendored/configs/git-vendored.json at its main (git-vendored
# 0.0.31: no registry file, no .commit; .vendored/config.json {"vendors": {}}),
# verbatim (.pearls/docs/epics/gcd-dd2d.md, "Old layouts found").
MADREPERLA_CONFIG='{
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
}'
# A snapshot of every file under .vendored/ that names a registration.
registration_state() {
    local f
    for f in .vendored/manifests/git-vendored.registry .vendored/configs/*.json .vendored/config.json; do
        [ -e "$f" ] && { echo "== $f"; cat "$f"; }
    done
    return 0
}
refute_grep_manifest() { ! grep -q -e registry -e configs .vendored/manifests/git-vendored.files; }
# No file under .vendored/ (but the installed files) names the old repository.
refute_old_repo() {
    ! grep -rl 'mangimangi/git-vendored' .vendored/manifests .vendored/configs .vendored/config.json
}

@test "move: madreperla's _vendor block becomes the registry file at the package; the config becomes {}; a rerun changes nothing" {
    mkdir -p .vendored/configs
    printf '%s\n' "$MADREPERLA_CONFIG" > .vendored/configs/git-vendored.json
    echo '{"vendors": {}}' > .vendored/config.json
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Moved git-vendored to the package: .vendored/manifests/git-vendored.registry names mangimangi/git-cicd, package git-vendored (was mangimangi/git-vendored)"* ]]
    [[ "$output" != *"Registered git-vendored"* ]]
    python3 - <<'PY'
import json
registry = json.load(open(".vendored/manifests/git-vendored.registry"))
assert registry == {
    "repo": "mangimangi/git-cicd", "package": "git-vendored",
    "install_branch": "chore/install-git-vendored",
    "protected": [".vendored/**", ".github/workflows/install-vendored.yml",
                  ".github/workflows/check-vendor.yml"],
    "allowed": [".vendored/config.json"]}, registry
assert list(registry)[:2] == ["repo", "package"], registry
assert json.load(open(".vendored/configs/git-vendored.json")) == {}
assert json.load(open(".vendored/config.json")) == {"vendors": {}}
PY
    refute_old_repo
    refute_grep_manifest
    before="$(registration_state)"
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [[ "$output" != *"Moved git-vendored"* ]]
    [[ "$output" != *"Registered git-vendored"* ]]
    [ "$(registration_state)" = "$before" ]
}

@test "move: a _vendor block naming the old repository beside a registry file: both end naming the package" {
    # pearls' registry file, and a stale block in the config
    mkdir -p .vendored/manifests .vendored/configs
    echo '{"repo": "mangimangi/git-vendored", "install_branch": "chore/install-git-vendored", "protected": [".vendored/**"], "allowed": [".vendored/config.json"]}' \
        > .vendored/manifests/git-vendored.registry
    echo '{"_vendor": {"repo": "https://github.com/mangimangi/git-vendored.git", "automerge": true}, "mine": 1}' \
        > .vendored/configs/git-vendored.json
    echo '{}' > .vendored/config.json
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Moved git-vendored to the package: .vendored/manifests/git-vendored.registry names mangimangi/git-cicd, package git-vendored (was mangimangi/git-vendored)"* ]]
    [[ "$output" == *"Moved git-vendored to the package: .vendored/configs/git-vendored.json no longer names https://github.com/mangimangi/git-vendored.git (.vendored/manifests/git-vendored.registry is the registry)"* ]]
    python3 - <<'PY'
import json
registry = json.load(open(".vendored/manifests/git-vendored.registry"))
assert registry == {
    "repo": "mangimangi/git-cicd", "package": "git-vendored",
    "install_branch": "chore/install-git-vendored",
    # protected: what git-vendored declares (gcd-2354.5)
    "protected": [".vendored/**", ".github/workflows/install-vendored.yml",
                  ".github/workflows/check-vendor.yml"],
    "allowed": [".vendored/config.json"]}, registry
assert json.load(open(".vendored/configs/git-vendored.json")) == {"mine": 1}
PY
    refute_old_repo
    before="$(registration_state)"
    run_install 0.5.0
    [[ "$output" != *"Moved git-vendored"* ]]
    [ "$(registration_state)" = "$before" ]
}

@test "move: the pre-_vendor top-level fields move into the registry file; other keys stay in the config" {
    mkdir -p .vendored/configs
    echo '{"repo": "mangimangi/git-vendored", "install_branch": "chore/install-git-vendored", "private": false, "automerge": true, "tool_option": "x"}' \
        > .vendored/configs/git-vendored.json
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Moved git-vendored to the package: .vendored/manifests/git-vendored.registry names mangimangi/git-cicd, package git-vendored (was mangimangi/git-vendored)"* ]]
    python3 - <<'PY'
import json
registry = json.load(open(".vendored/manifests/git-vendored.registry"))
assert registry == {
    "repo": "mangimangi/git-cicd", "package": "git-vendored",
    "install_branch": "chore/install-git-vendored",
    "private": False, "automerge": True,
    # what git-vendored declares (gcd-2354.5)
    "protected": [".vendored/**", ".github/workflows/install-vendored.yml",
                  ".github/workflows/check-vendor.yml"]}, registry
assert list(registry)[:2] == ["repo", "package"], registry
assert json.load(open(".vendored/configs/git-vendored.json")) == {"tool_option": "x"}
PY
    refute_old_repo
    before="$(registration_state)"
    run_install 0.5.0
    [[ "$output" != *"Moved git-vendored"* ]]
    [ "$(registration_state)" = "$before" ]
}

@test "move: a config.json vendors entry with configs/ holding no .json is rewritten in place; nothing else is written" {
    mkdir -p .vendored
    cat > .vendored/config.json <<'JSON'
{"other": 1, "vendors": {
  "git-vendored": {"repo": "mangimangi/git-vendored", "install_branch": "chore/install-git-vendored", "protected": [".vendored/**"], "automerge": true},
  "pearls": {"repo": "mangimangi/pearls", "install_branch": "chore/install-pearls"}}}
JSON
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Moved git-vendored to the package: .vendored/config.json names mangimangi/git-cicd, package git-vendored (was mangimangi/git-vendored)"* ]]
    [[ "$output" != *"Registered git-vendored"* ]]
    [ ! -e .vendored/manifests/git-vendored.registry ]
    [ -z "$(ls -A .vendored/configs)" ]
    python3 - <<'PY'
import json
raw = json.load(open(".vendored/config.json"))
assert raw == {"other": 1, "vendors": {
    "git-vendored": {"repo": "mangimangi/git-cicd", "package": "git-vendored",
                     "install_branch": "chore/install-git-vendored",
                     "protected": [".vendored/**"], "automerge": True},
    "pearls": {"repo": "mangimangi/pearls", "install_branch": "chore/install-pearls"}}}, raw
assert list(raw["vendors"]["git-vendored"])[:2] == ["repo", "package"]
PY
    refute_old_repo
    before="$(registration_state)"
    run_install 0.5.0
    [[ "$output" != *"Moved git-vendored"* ]]
    [[ "$output" != *"Registered git-vendored"* ]]
    [ "$(registration_state)" = "$before" ]
}

@test "move: a config.json vendors entry with configs/ holding .json files is removed and becomes the registry file" {
    mkdir -p .vendored/configs
    echo '{"_vendor": {"repo": "mangimangi/pearls"}}' > .vendored/configs/pearls.json
    echo '{"vendors": {"git-vendored": {"repo": "mangimangi/git-vendored", "protected": [".vendored/**"], "tool_option": "y"}, "pearls": {"repo": "mangimangi/pearls"}}}' \
        > .vendored/config.json
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Moved git-vendored to the package: .vendored/manifests/git-vendored.registry names mangimangi/git-cicd, package git-vendored (was mangimangi/git-vendored)"* ]]
    [[ "$output" != *"Registered git-vendored"* ]]
    python3 - <<'PY'
import json
assert json.load(open(".vendored/manifests/git-vendored.registry")) == {
    "repo": "mangimangi/git-cicd", "package": "git-vendored",
    "protected": [".vendored/**", ".github/workflows/install-vendored.yml",
                  ".github/workflows/check-vendor.yml"]}
assert json.load(open(".vendored/configs/git-vendored.json")) == {"tool_option": "y"}
assert json.load(open(".vendored/config.json")) == {
    "vendors": {"pearls": {"repo": "mangimangi/pearls"}}}
assert json.load(open(".vendored/configs/pearls.json")) == {"_vendor": {"repo": "mangimangi/pearls"}}
PY
    refute_old_repo
    before="$(registration_state)"
    run_install 0.5.0
    [[ "$output" != *"Moved git-vendored"* ]]
    [ "$(registration_state)" = "$before" ]
}

@test "move: a config.json vendors entry beside an installed registry is removed; the registry stays the one read" {
    mkdir -p .vendored/manifests .vendored/configs
    echo '{"repo": "mangimangi/git-cicd", "package": "git-vendored"}' > .vendored/manifests/git-vendored.registry
    echo '{}' > .vendored/configs/git-vendored.json
    echo '{"vendors": {"git-vendored": {"repo": "mangimangi/git-vendored"}}}' > .vendored/config.json
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [[ "$output" == *"Moved git-vendored to the package: .vendored/config.json no longer names mangimangi/git-vendored (.vendored/manifests/git-vendored.registry is the registry)"* ]]
    python3 - <<'PY'
import json
assert json.load(open(".vendored/manifests/git-vendored.registry")) == {
    "repo": "mangimangi/git-cicd", "package": "git-vendored",
    "protected": [".vendored/**", ".github/workflows/install-vendored.yml",
                  ".github/workflows/check-vendor.yml"]}
PY
    [ "$(cat .vendored/configs/git-vendored.json)" = '{}' ]
    python3 -c 'import json; assert json.load(open(".vendored/config.json")) == {"vendors": {}}'
}

@test "move: a form naming another repository, or a package, is left byte for byte" {
    for form in config:'{"_vendor": {"repo": "someone/git-vendored"}}' \
            config:'{"_vendor": {"repo": "mangimangi/git-vendored", "package": "git-vendored"}}' \
            config:'{"repo": "someone/git-vendored", "x": 1}' \
            config:'{"repo": "mangimangi/git-vendored", "package": "git-vendored", "x": 1}' \
            config:'{"_vendor": "mangimangi/git-vendored"}' \
            json:'{"vendors": {"git-vendored": {"repo": "someone/git-vendored"}}}' \
            json:'{"vendors": {"git-vendored": {"repo": "mangimangi/git-vendored", "package": "git-vendored"}}}' \
            json:'{"vendors": {"pearls": {"repo": "mangimangi/git-vendored"}}}' \
            json:'{"vendors": ["git-vendored"]}'; do
        rm -rf .vendored .github
        mkdir -p .vendored/configs
        case "$form" in
            config:*) printf '%s\n' "${form#config:}" > .vendored/configs/git-vendored.json ;;
            json:*) printf '%s\n' "${form#json:}" > .vendored/config.json ;;
        esac
        before="$(registration_state)"
        run_install 0.5.0
        [ "$status" -eq 0 ]
        [[ "$output" != *"Moved git-vendored"* ]]
        case "$form" in
            config:*) [ "$(cat .vendored/configs/git-vendored.json)" = "${form#config:}" ] ;;
            json:*) [ "$(cat .vendored/config.json)" = "${form#json:}" ] ;;
        esac
    done
}

@test "move: without python3, every old form is left as it is" {
    mkdir -p .vendored/configs
    printf '%s\n' "$MADREPERLA_CONFIG" > .vendored/configs/git-vendored.json
    echo '{"vendors": {"git-vendored": {"repo": "mangimangi/git-vendored"}}}' > .vendored/config.json
    before="$(registration_state)"
    use_system_tools  # no python3 on PATH
    run_install 0.5.0
    [ "$status" -eq 0 ]
    [ "$(registration_state)" = "$before" ]
    [ ! -e .vendored/manifests/git-vendored.registry ]
}

@test "move: installing from the old repository, or a checkout laid out as it, leaves every form as it is" {
    for how in old-repo old-checkout; do
        rm -rf .vendored .github
        mkdir -p .vendored/configs
        printf '%s\n' "$MADREPERLA_CONFIG" > .vendored/configs/git-vendored.json
        echo '{"vendors": {"git-vendored": {"repo": "mangimangi/git-vendored"}}}' > .vendored/config.json
        before="$(registration_state)"
        if [ "$how" = old-repo ]; then
            run_install 0.5.0 mangimangi/git-vendored
        else
            make_gv_checkout  # laid out as the old repository
            VENDOR_CHECKOUT="$CO" run_install 0.5.0
        fi
        [ "$status" -eq 0 ]
        [[ "$output" != *"Moved git-vendored"* ]]
        [ "$(registration_state)" = "$before" ]
        [ ! -e .vendored/manifests/git-vendored.registry ]
    done
}

# ── the commit installed (gcd-dd2d.3) ───────────────────────────────────

COMMIT_FILE=".vendored/manifests/git-vendored.commit"
OLD_COMMIT="0123456789abcdef0123456789abcdef01234567"

# make_git_checkout: the package in a scratch git repository of its own
# ($SUITE, laid out as mangimangi/git-cicd: its files under git-vendored/),
# committed; $HEAD_COMMIT is its HEAD.
make_git_checkout() {
    make_gv_checkout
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
    [ "$(stub_calls git)" -eq 0 ]  # no ls-remote
    [[ "$output" != *"Not recording the commit"* ]]
    ! grep -q commit .vendored/manifests/git-vendored.files || false
}

@test "commit: a VENDOR_CHECKOUT that is not a git work tree of its own falls to the tag's commit" {
    make_git_checkout
    # a plain copy, and a directory inside another repository
    PLAIN="$BATS_TEST_TMPDIR/plain"
    cp -R "$SUITE" "$PLAIN"
    rm -rf "$PLAIN/.git"
    INNER="$SUITE/inner"
    cp -R "$PLAIN" "$INNER"
    printf '%s\trefs/tags/git-vendored/v0.5.0\n' "$OLD_COMMIT" > "$BATS_TEST_TMPDIR/ls-remote"
    for checkout in "$PLAIN" "$INNER"; do
        rm -rf .vendored .github
        old_commit_left
        GIT_LS_REMOTE="$BATS_TEST_TMPDIR/ls-remote" VENDOR_CHECKOUT="$checkout" run_install 0.5.0
        [ "$status" -eq 0 ]
        [ "$(cat "$COMMIT_FILE")" = "$OLD_COMMIT" ]
        [ "$(cat "$COMMIT_FILE")" != "$HEAD_COMMIT" ]
    done
}

@test "commit: with nothing readable, an old .commit is removed and one line says so" {
    make_git_checkout
    PLAIN="$BATS_TEST_TMPDIR/plain"
    cp -R "$SUITE" "$PLAIN"
    rm -rf "$PLAIN/.git"
    for how in plain-checkout download no-git; do
        rm -rf .vendored .github
        old_commit_left
        case "$how" in
            plain-checkout) VENDOR_CHECKOUT="$PLAIN" run_install 0.5.0 ;;
            download) run_install 0.5.0 ;;  # ls-remote fails (stub: no network)
            no-git) use_system_tools; run_install 0.5.0 ;;
        esac
        [ "$status" -eq 0 ]
        [ ! -e "$COMMIT_FILE" ]
        [ "$(grep -c "Not recording the commit of git-vendored/v0.5.0" <<<"$output")" -eq 1 ]
    done
}

@test "commit: a commit id given as the version is the commit recorded" {
    old_commit_left
    commit="89abcdef0123456789abcdef0123456789abcdef"
    run_install "$commit"
    [ "$status" -eq 0 ]
    [ "$(cat "$COMMIT_FILE")" = "$commit" ]
    [ "$(stub_calls git)" -eq 0 ]
}

@test "commit: on the download path, the tag's commit by git ls-remote, the peeled line preferred" {
    tag_sha="1111111111111111111111111111111111111111"
    peeled="2222222222222222222222222222222222222222"
    printf '%s\trefs/tags/git-vendored/v0.5.0\n%s\trefs/tags/git-vendored/v0.5.0^{}\n' "$tag_sha" "$peeled" \
        > "$BATS_TEST_TMPDIR/ls-remote"
    GIT_LS_REMOTE="$BATS_TEST_TMPDIR/ls-remote" run_install 0.5.0
    [ "$status" -eq 0 ]
    [ "$(cat "$COMMIT_FILE")" = "$peeled" ]
    assert_logged "git [ls-remote] [https://github.com/mangimangi/git-cicd] [refs/tags/git-vendored/v0.5.0] [refs/tags/git-vendored/v0.5.0^{}]"

    # a lightweight tag: only its own line
    rm -rf .vendored .github
    printf '%s\trefs/tags/git-vendored/v0.5.0\n' "$tag_sha" > "$BATS_TEST_TMPDIR/ls-remote"
    GIT_LS_REMOTE="$BATS_TEST_TMPDIR/ls-remote" run_install 0.5.0 file:///tmp/tools
    [ "$status" -eq 0 ]
    [ "$(cat "$COMMIT_FILE")" = "$tag_sha" ]
    assert_logged "git [ls-remote] [file:///tmp/tools] [refs/tags/git-vendored/v0.5.0] [refs/tags/git-vendored/v0.5.0^{}]"
}
