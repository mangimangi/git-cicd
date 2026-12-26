#!/bin/bash
# git-docs/install.sh - install or update git-docs in a project: the installer
# of the package git-docs of mangimangi/git-cicd.
#
# git-vendored runs it, from the root of the project, for
# `.vendored/install mangimangi/git-cicd:git-docs`, with the version's checkout
# and its helper library ($VENDOR_LIB: fetch_file and fetch_dir copy a file or
# a directory of the package and list it in the manifest). It needs nothing
# else: no network, no token.
#
# The config, .vendored/configs/git-docs.json, is the repository's: it is made
# from the template when there is none, and never touched again.
set -euo pipefail
source "$VENDOR_LIB"

CONFIG=.vendored/configs/git-docs.json

fetch_file git-docs                "$VENDOR_INSTALL_DIR/git-docs" +x
# The fonts of a site, which the tool reads beside itself
fetch_dir  templates/fonts         "$VENDOR_INSTALL_DIR/templates/fonts"
# The git-cicd job git-docs ships, and its setup
fetch_file templates/jobs.json     "$VENDOR_INSTALL_DIR/jobs.json"
fetch_file templates/setup-docs.sh "$VENDOR_INSTALL_DIR/setup-docs.sh" +x
# The config's schema, for .vendored/audit
fetch_file templates/config.schema .vendored/manifests/git-docs.schema

if [ ! -f "$CONFIG" ]; then
    mkdir -p .vendored/configs
    cat "$VENDOR_CHECKOUT/git-docs/templates/config.json" > "$CONFIG"
    echo "Created $CONFIG (say in it what to show of each package)"
fi
