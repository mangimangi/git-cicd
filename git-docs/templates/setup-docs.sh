#!/bin/bash
# setup-docs.sh - the setup of the jobs publish-docs and publish-state: the
# Python package markdown, which git-docs renders with.
#
# Installed as .vendored/pkg/git-docs/setup-docs.sh, beside the tool. Does
# nothing when python3 already imports markdown. Otherwise it installs the
# version below with pip into the user site of the python3 on PATH, the one the
# tool runs with (`#!/usr/bin/env python3`): a virtualenv would not reach the
# job's step. PIP_BREAK_SYSTEM_PACKAGES=1 because a hosted runner's Python is
# externally managed (PEP 668); the user site leaves the system's packages
# alone. pip runs without the job's tokens in its environment.
set -euo pipefail

MARKDOWN=markdown==3.11.4

# Away from the checkout: `python3 -c` imports from the current directory
# first, where a directory markdown/ would pass for the package.
cd /

# What the tool imports (import_markdown in git-docs).
have_markdown() {
    python3 -c "import markdown.extensions, markdown.treeprocessors" 2>/dev/null
}

if have_markdown; then
    echo "setup-docs.sh: python3 already has markdown"
    exit 0
fi
echo "setup-docs.sh: installing $MARKDOWN into the user site"
env -u CICD_WRITE_TOKEN -u CICD_READ_TOKEN -u GITHUB_TOKEN -u GH_TOKEN \
    -u DOCS_BUCKET_KEY_ID -u DOCS_BUCKET_SECRET \
    PIP_BREAK_SYSTEM_PACKAGES=1 \
    python3 -m pip install --user --quiet --disable-pip-version-check "$MARKDOWN"
if ! have_markdown; then
    echo "setup-docs.sh: pip installed $MARKDOWN, but python3 still cannot import it" >&2
    exit 1
fi
