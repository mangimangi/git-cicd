#!/bin/bash
# ci/setup.sh [suite] - install what this repository's test suites need, from
# its root: everything without an argument, else what the one suite of
# ci/test.sh named (git-cicd, git-vendored, git-semver, git-docs or ci) uses. A job's
# `setup` is one file without arguments, so each job `test-<suite>` names
# ci/setup-<suite>.sh, which calls this script with its suite. An unknown name
# installs nothing and exits 2. The job `check-upgrade` names
# ci/setup-check-upgrade.sh, which calls it with git-cicd.
#
# git-cicd: a virtualenv ($CACHE/venv-<floor>) with pytest, pytest-cov,
# coverage, pytest-xdist (with which ci/test.sh runs pytest in parallel),
# jsonschema for the workspace formats' schemas and pyyaml to read generated
# workflows (the tool itself needs none of these), and markdown for the tests of
# ci/ that ci/check-installed-tools.sh runs with it; and
# bats-core (the shell tests under git-cicd/tests/bats/) in the cache when
# `bats` is not on PATH: the pinned release's npm tarball (bats-core publishes
# itself to npm as `bats`), checked against its sha256.
#
# git-docs: a virtualenv of its own ($CACHE/docs-venv-<floor>) with the same
# but pyyaml, and with markdown, which git-docs renders Markdown with; no bats.
#
# ci: a virtualenv of its own ($CACHE/ci-venv-<floor>, so two jobs' setups
# never replace each other's) with the same but jsonschema and pyyaml, markdown
# included (ci/tests/test_own_site.py builds the site), and no bats.
# Without an argument it is not made: ci/test.sh then runs that suite with
# git-cicd's virtualenv, which holds all of it.
#
# All three use the Python floor of requires-python in git-cicd/pyproject.toml:
# that Python if present (python3.X, the runner tool cache) or installed with
# uv (itself installed into a small venv when missing). No Python version is
# written in the workflow or the config: this script is the only place that
# decides it. Setup may download; the tests themselves use no network.
#
# A package that has its own <package>/ci/setup.sh (git-vendored: pyyaml, jsonschema,
# coverage with a subprocess hook, pytest-xdist, in its own virtualenv under
# $XDG_CACHE_HOME/git-vendored-ci; git-semver: pytest, coverage 7.10+, pyyaml,
# pytest-xdist and a bats, in its own virtualenv under
# $XDG_CACHE_HOME/git-semver-ci) is handed to it, run from the package's
# directory, as ci/test.sh runs the package's own <package>/ci/test.sh. A
# failing package setup fails this one.
set -euo pipefail

case "$#:${1:-}" in
    0:|1:git-cicd|1:git-vendored|1:git-semver|1:git-docs|1:ci) SUITE="${1:-}" ;;
    *)
        echo "ci/setup.sh: expected no argument or one suite (git-cicd, git-vendored, git-semver, git-docs, ci), got: $*" >&2
        exit 2 ;;
esac

# package_setup FILE: run a package's own ci/setup.sh from its directory.
package_setup() {
    local package="${1%%/*}"
    echo "ci/setup.sh: $package has its own ci/setup.sh; running $1"
    (cd "$package" && bash ci/setup.sh)
}

case "$SUITE" in
    git-vendored|git-semver)
        package_setup "$SUITE/ci/setup.sh"
        exit 0 ;;
esac

PYPROJECT=git-cicd/pyproject.toml
FLOOR="$(sed -n 's/^requires-python *= *">= *\([0-9][0-9.]*\)".*/\1/p' "$PYPROJECT" | head -n1)"
if [ -z "$FLOOR" ]; then
    echo "ci/setup.sh: cannot read requires-python (\">=X.Y\") from $PYPROJECT" >&2
    exit 1
fi
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/git-cicd"
TOOLS="$CACHE/tools"   # holds uv when it has to be installed
BATS_VERSION=1.11.1
BATS_SHA256=1d8a88fc70bc5a518c7cf17e5201b80b24e9475be95abe6508b3197a64b73365
BATS_DIR="$CACHE/bats"  # ci/test.sh runs $BATS_DIR/bin/bats when bats is not on PATH

find_floor() {
    local candidate
    for candidate in "python$FLOOR" /opt/hostedtoolcache/Python/"$FLOOR".*/x64/bin/python3; do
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

if PYTHON="$(find_floor)"; then
    echo "ci/setup.sh: using Python $FLOOR at $PYTHON"
elif [ -z "${CI:-}" ] && python3 -c "import sys; sys.exit(sys.version_info < tuple(map(int, '$FLOOR'.split('.'))))"; then
    PYTHON="$(command -v python3)"
    echo "ci/setup.sh: Python $FLOOR not found; using $("$PYTHON" --version) locally (CI runs the floor)"
else
    echo "ci/setup.sh: Python $FLOOR not found (looked for python$FLOOR and the runner tool cache; uv could not install it)" >&2
    exit 1
fi

# virtualenv DIR PACKAGE...: a fresh virtualenv with the packages.
virtualenv() {
    local venv="$1"
    shift
    "$PYTHON" -m venv --clear "$venv"
    "$venv/bin/python" -m pip install --quiet --upgrade pip
    "$venv/bin/python" -m pip install --quiet "$@"
    "$venv/bin/python" --version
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

# coverage >= 7.10 measures subprocesses (pyproject.toml patch = ["subprocess"]);
# pytest-xdist runs the suite in parallel (pytest-cov combines its workers' data).
TEST_PACKAGES=(pytest pytest-cov "coverage>=7.10" pytest-xdist)

case "$SUITE" in
    ""|git-cicd)
        virtualenv "$CACHE/venv-$FLOOR" "${TEST_PACKAGES[@]}" jsonschema pyyaml
        install_bats ;;
    ci) virtualenv "$CACHE/ci-venv-$FLOOR" "${TEST_PACKAGES[@]}" ;;
esac
# ci/tests/test_own_site.py builds the site with the source git-docs, in
# each virtualenv that runs the tests of ci/.
case "$SUITE" in
    ""|git-cicd) "$CACHE/venv-$FLOOR/bin/python" -m pip install --quiet markdown ;;
    ci) "$CACHE/ci-venv-$FLOOR/bin/python" -m pip install --quiet markdown ;;
esac
case "$SUITE" in
    ""|git-docs)
        virtualenv "$CACHE/docs-venv-$FLOOR" "${TEST_PACKAGES[@]}" jsonschema markdown ;;
esac
[ -z "$SUITE" ] || exit 0

for PACKAGE_SETUP in */ci/setup.sh; do
    [ -f "$PACKAGE_SETUP" ] || continue
    package_setup "$PACKAGE_SETUP"
done
