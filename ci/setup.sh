#!/bin/bash
# ci/setup.sh [suite] - install what ci/test.sh needs, from the repository's
# root: for every suite without an argument, else for the one named (git-cicd,
# git-vendored, git-semver, git-docs or ci). An unknown name installs nothing
# and exits 2. A job's `setup` is one file without arguments, so each job
# names ci/setup-<suite>.sh, which calls this with its suite.
#
# It makes one virtualenv for each Python floor (requires-python in the
# packages' pyproject.toml; `ci` has git-cicd's), $CACHE/venv-<floor>, with all
# that any suite uses. That Python is the one present (python3.X, the runner's
# tool cache) or is installed with uv (itself installed when missing). No
# Python version is written in a workflow or the config.
#
# For a suite with bats tests it also puts bats-core in the cache when `bats`
# is not on PATH: the pinned release's npm tarball (bats-core publishes itself
# to npm as `bats`), checked against its sha256.
#
# Setup may download; the tests themselves use no network.
set -euo pipefail

SUITES=(git-cicd git-vendored git-semver git-docs ci)
case "$#:${1:-}" in
    0:) ;;
    1:git-cicd|1:git-vendored|1:git-semver|1:git-docs|1:ci) SUITES=("$1") ;;
    *)
        echo "ci/setup.sh: expected no argument or one suite (${SUITES[*]}), got: $*" >&2
        exit 2 ;;
esac

# coverage >= 7.10 measures subprocesses (`patch` in each pyproject.toml);
# pytest-xdist runs the tests in parallel; git-docs renders with markdown; the
# rest is what tests read schemas and generated workflows with.
TEST_PACKAGES=(pytest pytest-cov "coverage>=7.10" pytest-xdist jsonschema pyyaml markdown)
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/git-cicd"
TOOLS="$CACHE/tools"   # holds uv when it has to be installed
TOOL_CACHE="${RUNNER_TOOL_CACHE:-/opt/hostedtoolcache}"
BATS_VERSION=1.11.1
BATS_SHA256=1d8a88fc70bc5a518c7cf17e5201b80b24e9475be95abe6508b3197a64b73365
BATS_DIR="$CACHE/bats"  # ci/test.sh runs $BATS_DIR/bin/bats when bats is not on PATH

# floors: the Python floors of the suites, each once.
floors() {
    local suite floor
    for suite in "${SUITES[@]}"; do
        [ "$suite" != ci ] || suite=git-cicd
        floor="$(sed -n 's/^requires-python *= *">= *\([0-9][0-9.]*\)".*/\1/p' "$suite/pyproject.toml" | head -n1)"
        if [ -z "$floor" ]; then
            echo "ci/setup.sh: cannot read requires-python (\">=X.Y\") from $suite/pyproject.toml" >&2
            return 1
        fi
        echo "$floor"
    done | sort -u
}

find_floor() {
    local candidate
    for candidate in "python$FLOOR" "$TOOL_CACHE"/Python/"$FLOOR".*/x64/bin/python3; do
        if command -v "$candidate" >/dev/null 2>&1; then
            command -v "$candidate"
            return 0
        fi
    done
    local uv
    uv="$(command -v uv 2>/dev/null || true)"
    if [ -z "$uv" ] && python3 -m venv "$TOOLS" >&2 \
            && "$TOOLS/bin/python" -m pip install --quiet uv >&2; then
        uv="$TOOLS/bin/uv"
    fi
    if [ -n "$uv" ]; then
        "$uv" python install "$FLOOR" >&2 && "$uv" python find "$FLOOR" && return 0
    fi
    return 1
}

install_bats() {
    if command -v bats >/dev/null 2>&1; then
        echo "ci/setup.sh: using $(bats --version) at $(command -v bats)"
        return 0
    fi
    if [ "$(cat "$BATS_DIR/VERSION" 2>/dev/null)" = "$BATS_VERSION" ] \
            && [ -x "$BATS_DIR/bin/bats" ]; then
        echo "ci/setup.sh: using bats $BATS_VERSION at $BATS_DIR/bin/bats"
        return 0
    fi
    local tmp
    tmp="$(mktemp -d)"
    if ! curl -fsSL -o "$tmp/bats.tgz" \
            "https://registry.npmjs.org/bats/-/bats-$BATS_VERSION.tgz"; then
        echo "ci/setup.sh: cannot download bats $BATS_VERSION" >&2
        rm -rf "$tmp"
        return 1
    fi
    if ! echo "$BATS_SHA256  $tmp/bats.tgz" | sha256sum -c --quiet - >/dev/null 2>&1; then
        echo "ci/setup.sh: bats $BATS_VERSION does not match its pinned sha256" >&2
        rm -rf "$tmp"
        return 1
    fi
    tar -xzf "$tmp/bats.tgz" -C "$tmp"
    rm -rf "$BATS_DIR"
    mkdir -p "$(dirname "$BATS_DIR")"
    mv "$tmp/package" "$BATS_DIR"
    echo "$BATS_VERSION" > "$BATS_DIR/VERSION"
    rm -rf "$tmp"
    echo "ci/setup.sh: installed bats $BATS_VERSION at $BATS_DIR/bin/bats"
}

FLOORS="$(floors)"
for FLOOR in $FLOORS; do
    if PYTHON="$(find_floor)"; then
        echo "ci/setup.sh: using Python $FLOOR at $PYTHON"
    elif [ -z "${CI:-}" ] && python3 -c "import sys; sys.exit(sys.version_info < tuple(map(int, '$FLOOR'.split('.'))))"; then
        PYTHON="$(command -v python3)"
        echo "ci/setup.sh: Python $FLOOR not found; using $("$PYTHON" --version) locally (CI runs the floor)"
    else
        echo "ci/setup.sh: Python $FLOOR not found (looked for python$FLOOR and the runner tool cache; uv could not install it)" >&2
        exit 1
    fi
    VENV="$CACHE/venv-$FLOOR"
    "$PYTHON" -m venv --clear "$VENV"
    "$VENV/bin/python" -m pip install --quiet --upgrade pip
    "$VENV/bin/python" -m pip install --quiet "${TEST_PACKAGES[@]}"
    "$VENV/bin/python" --version
done
for SUITE in "${SUITES[@]}"; do
    if [ -d "$SUITE/tests/bats" ]; then
        install_bats
        break
    fi
done
