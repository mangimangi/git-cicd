#!/bin/bash
# ci/state.sh <directory> - write this repository's state for the site of
# `git-docs build-state`: its issues and its sessions, as the files they are in,
# each with the schema and the view in ci/state/.
#
# A stand-in: the formats are those of pearls and madreperla, whose own state
# commands take the place of this one.
set -euo pipefail
mkdir "$1/issues.records" "$1/sessions.records"
cp .pearls/issues.jsonl .pearls/archive/*.jsonl "$1/issues.records/"
cp .madreperla/sessions.jsonl "$1/sessions.records/"
cp ci/state/* "$1/"
