#!/usr/bin/env bats
# git-cicd/install.sh: what it writes where, on a first install and on an upgrade.
# fetch_file is replaced by a copy from this checkout (a local mirror), as
# tests/test_install.py's stub_install_sh does; nothing is downloaded.

load helper

INSTALL_DIR=.vendored/pkg/git-cicd

setup() {
    common_setup
    python3 - "$ROOT/install.sh" "$BATS_TEST_TMPDIR/install.sh" "$ROOT" <<'PY'
import re, sys
source, dest, mirror = sys.argv[1:]
text = open(source).read()
stub = ('fetch_file() {\n    local repo_path="$1"\n    local dest="$2"\n'
        f'    echo "fetch $TAG $repo_path" >> "$LOG"\n'
        f'    cp "{mirror}/$repo_path" "$dest"\n}}')
modified = re.sub(r"^fetch_file\(\) \{.*?^\}", lambda m: stub, text,
                  flags=re.MULTILINE | re.DOTALL)
assert modified != text
open(dest, "w").write(modified)
PY
    INSTALL="$BATS_TEST_TMPDIR/install.sh"
    # the version an install says: git-cicd's at the commit (its VERSION)
    VERSION="$(cat "$ROOT/VERSION")"
    MANIFEST="$BATS_TEST_TMPDIR/manifest"
    export VENDOR_INSTALL_DIR="$INSTALL_DIR" VENDOR_MANIFEST="$MANIFEST"
}

install() {
    run bash "$INSTALL" "$@"
}

@test "a first install writes the tool, templates, config, schema and workflows" {
    install v1.2.3
    [ "$status" -eq 0 ]
    [[ "$output" == "Installing git-cicd v$VERSION from mangimangi/git-cicd"* ]]
    [[ "$output" == *"Created .vendored/configs/git-cicd.json (declare your jobs, then run $INSTALL_DIR/git-cicd generate)"* ]]
    [[ "$output" == *"Done! git-cicd v$VERSION installed." ]]
    [ -x "$INSTALL_DIR/git-cicd" ]
    cmp "$ROOT/git-cicd" "$INSTALL_DIR/git-cicd"
    cmp "$ROOT/git-host.requires.json" "$INSTALL_DIR/git-host.requires.json"
    cmp "$ROOT/templates/jobs.json" "$INSTALL_DIR/jobs.json"
    cmp "$ROOT/templates/setup-docs.sh" "$INSTALL_DIR/setup-docs.sh"
    [ -x "$INSTALL_DIR/setup-docs.sh" ]
    for trigger in open merge cron manual; do
        cmp "$ROOT/templates/workflows/$trigger.yml" \
            "$INSTALL_DIR/templates/workflows/$trigger.yml"
    done
    diff -r "$ROOT/templates/fonts" "$INSTALL_DIR/templates/fonts"
    cmp "$ROOT/templates/config.json" .vendored/configs/git-cicd.json
    cmp "$ROOT/templates/config.schema" .vendored/manifests/git-cicd.schema
    [ ! -e .github/workflows/git-cicd-open.yml ]   # no job has open
    [ ! -e .github/workflows/git-cicd-merge.yml ]  # no job has merge
    [ ! -e .github/workflows/git-cicd-cron.yml ]   # no job has cron
    # no job allows manual runs: no manual workflow at all
    [ -z "$(find .github/workflows -name 'git-cicd-manual*.yml')" ]
    [ "$(cat "$MANIFEST")" = "$(printf '%s\n' \
        "$INSTALL_DIR/git-cicd" \
        "$INSTALL_DIR/git-host.requires.json" \
        "$INSTALL_DIR/jobs.json" \
        "$INSTALL_DIR/setup-docs.sh" \
        "$INSTALL_DIR/templates/workflows/open.yml" \
        "$INSTALL_DIR/templates/workflows/merge.yml" \
        "$INSTALL_DIR/templates/workflows/cron.yml" \
        "$INSTALL_DIR/templates/workflows/manual.yml" \
        "$INSTALL_DIR/templates/fonts/bricolage-grotesque-latin-opsz-normal.woff2" \
        "$INSTALL_DIR/templates/fonts/ibm-plex-sans-latin-400-normal.woff2" \
        "$INSTALL_DIR/templates/fonts/ibm-plex-sans-latin-600-normal.woff2" \
        "$INSTALL_DIR/templates/fonts/ibm-plex-mono-latin-400-normal.woff2" \
        "$INSTALL_DIR/templates/fonts/ibm-plex-mono-latin-500-normal.woff2" \
        "$INSTALL_DIR/templates/fonts/ibm-plex-mono-latin-600-normal.woff2" \
        "$INSTALL_DIR/templates/fonts/OFL-bricolage-grotesque.txt" \
        "$INSTALL_DIR/templates/fonts/OFL-ibm-plex-sans.txt" \
        "$INSTALL_DIR/templates/fonts/OFL-ibm-plex-mono.txt" \
        "$INSTALL_DIR/templates/fonts/SOURCES.md" \
        .vendored/manifests/git-cicd.schema)" ]
    # the generated workflows are the repository's to commit, never protected
    ! grep -q '^\.github/workflows/' "$MANIFEST"
}

@test "VENDOR_REF names the tag over the argument" {
    VENDOR_REF=v2.0.0 install 1.0.0
    [ "$status" -eq 0 ]
    grep -qx "fetch v2.0.0 git-cicd" "$LOG"
    ! grep -q "fetch v1.0.0" "$LOG"
    [[ "$output" == "Installing git-cicd v$VERSION from mangimangi/git-cicd"* ]]
}

@test "an upgrade replaces the code, keeps the config and regenerates" {
    mkdir -p "$INSTALL_DIR/templates" .github/workflows .vendored/configs
    echo "old tool" > "$INSTALL_DIR/git-cicd"
    echo "old template" > "$INSTALL_DIR/templates/workflow.yml"
    echo "old workflow" > .github/workflows/git-cicd.yml
    # the single Manual workflow of 0.4.2, and a manual workflow of a job
    # that is gone
    echo "old manual workflow" > .github/workflows/git-cicd-manual.yml
    echo "gone" > .github/workflows/git-cicd-manual-gone.yml
    echo "not git-cicd's" > .github/workflows/ci.yml
    mkdir -p ci
    printf '#!/bin/sh\nexit 0\n' > ci/nightly.sh
    chmod +x ci/nightly.sh
    cat > .vendored/configs/git-cicd.json <<'JSON'
{"jobs": {"nightly": {"on": ["cron", "open"], "cron": "0 3 * * *",
                      "branches": ["main"], "steps": ["ci/nightly.sh"]}}}
JSON
    cp .vendored/configs/git-cicd.json "$BATS_TEST_TMPDIR/config.before"
    # the manifest of a version that listed the generated workflows
    printf '%s\n' "$INSTALL_DIR/git-cicd" .github/workflows/git-cicd-open.yml \
        .github/workflows/git-cicd-merge.yml \
        .github/workflows/git-cicd-manual.yml > "$MANIFEST"
    install v1.3.0
    [ "$status" -eq 0 ]
    [[ "$output" != *"Created .vendored/configs/git-cicd.json"* ]]
    cmp "$ROOT/git-cicd" "$INSTALL_DIR/git-cicd"
    # the repository's keys are kept; the registry block this version ships
    # (_vendor) is set, so git-vendored takes it (and strips it again)
    python3 - "$BATS_TEST_TMPDIR/config.before" .vendored/configs/git-cicd.json \
        "$ROOT/templates/config.json" <<'PY'
import json, sys
before, after, template = (json.load(open(p)) for p in sys.argv[1:])
assert after.pop("_vendor") == template["_vendor"]
assert after == before, after
PY
    [ ! -e "$INSTALL_DIR/templates/workflow.yml" ]
    [ ! -e .github/workflows/git-cicd.yml ]
    grep -q "0 3 \* \* \*" .github/workflows/git-cicd-cron.yml
    # exactly the expected files: one per trigger the config uses and one
    # per manual job; the single Manual workflow and the gone job's are
    # removed, a workflow that is not git-cicd's is left alone
    [ "$(ls .github/workflows)" = "$(printf '%s\n' ci.yml git-cicd-cron.yml \
        git-cicd-manual-nightly.yml git-cicd-open.yml)" ]
    [[ "$output" == *"removed .github/workflows/git-cicd-manual.yml"* ]]
    [[ "$output" == *"removed .github/workflows/git-cicd-manual-gone.yml"* ]]
    python3 "$INSTALL_DIR/git-cicd" verify
    grep -qx "$INSTALL_DIR/git-cicd" "$MANIFEST"
    ! grep -q '^\.github/workflows/' "$MANIFEST"
}

@test "without VENDOR_INSTALL_DIR the install refuses" {
    unset VENDOR_INSTALL_DIR
    install v1.2.3
    [ "$status" -ne 0 ]
    [[ "$output" == *"VENDOR_INSTALL_DIR is required"* ]]
    [ ! -e .vendored ]
}
