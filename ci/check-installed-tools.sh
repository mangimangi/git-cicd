#!/bin/bash
# ci/check-installed-tools.sh - run this repository's tests that use the tools
# installed under .vendored/, with the commit under test installed there. The
# second step of the job `check-upgrade`, beside ci/check-upgrade.
#
# Those tests run, in the `test-` jobs, against the release installed here,
# which is the one before the change; a release that breaks them would show
# only after its tag, in this repository's own update. So this step installs
# the four packages from the commit under test ($CICD_HEAD, else HEAD) into a
# scratch copy of this repository at that commit, commits that, as the update
# does, and runs the tests there. They are the pytest tests marked
# `installed_tools`, of every suite (each <directory>/pyproject.toml with
# tests/); no list is kept: ci/pytest-plugins/installed_tools.py, which every
# suite loads, fails a test that reads the installed tools unmarked.
#
# The caller's checkout is only read, and nothing is fetched: git reaches the
# packages' source as a copy of the caller (url.<copy>.insteadOf), so an
# unpushed commit can be checked. No token reaches a command here. Uncommitted
# changes are not checked. Uses git-cicd's virtualenv
# (ci/setup-check-upgrade.sh), else a python3 that has pytest.
#
# Exit codes: 0 the marked tests pass; 1 the install or a test failed, or no
# test is marked.
set -euo pipefail

PACKAGES=(git-vendored git-semver git-cicd git-docs)
MARKER=installed_tools

say() { echo "ci/check-installed-tools.sh: $*"; }
die() { say "$*" >&2; exit 1; }

TOP="$(git rev-parse --show-toplevel)"
SHA="$(git -C "$TOP" rev-parse --verify --quiet "${CICD_HEAD:-HEAD}^{commit}")" \
    || die "the commit under test ${CICD_HEAD:-HEAD} is not in this checkout"

FLOOR="$(sed -n 's/^requires-python *= *">= *\([0-9][0-9.]*\)".*/\1/p' "$TOP/git-cicd/pyproject.toml" | head -n1)"
PYTHON="${XDG_CACHE_HOME:-$HOME/.cache}/git-cicd/venv-$FLOOR/bin/python"
if [ ! -x "$PYTHON" ]; then
    python3 -c "import pytest" 2>/dev/null \
        || die "pytest is not installed; run: ci/setup-check-upgrade.sh"
    PYTHON="$(command -v python3)"
fi

# Nothing of the caller's run reaches the install or the tests: no token, no
# fact of git-cicd or the platform, no override, no git variable.
for NAME in $(compgen -e); do
    case "$NAME" in
        CICD_*|GITHUB_*|GH_TOKEN|VENDORED_*|VENDOR_*|GIT_*|COVERAGE_*|PYTEST_*)
            unset "$NAME" ;;
    esac
done

SCRATCH="$(mktemp -d)"
trap 'rm -rf "$SCRATCH"' EXIT
case "$SCRATCH/" in "$TOP"/*)
    die "the temporary directory $SCRATCH is inside the checkout; set TMPDIR to one outside it" ;;
esac

# The packages' source, as the registries at the commit under test name it.
SOURCE="$(git -C "$TOP" show "$SHA:.vendored/manifests/git-vendored.registry" \
    | "$PYTHON" -c 'import json, sys; print(json.load(sys.stdin)["repo"])')"
# The address the commit under test says the packages have moved to, if any:
# its install looks for the commit there too.
MOVED_TO="$(git -C "$TOP" show "$SHA:git-vendored/install.json" \
    | "$PYTHON" -c 'import json, sys; print(json.load(sys.stdin).get("moved_to", sys.argv[1]))' "$SOURCE")"
# Git reaches it as this copy: every branch and tag of the caller, and the
# commit under test as the default branch.
git clone --quiet --bare --no-hardlinks "$TOP" "$SCRATCH/source"
git -C "$SCRATCH/source" update-ref refs/heads/check-installed-tools "$SHA"
git -C "$SCRATCH/source" symbolic-ref HEAD refs/heads/check-installed-tools
cat > "$SCRATCH/gitconfig" <<CONFIG
[user]
	name = check-installed-tools
	email = check-installed-tools@invalid
[url "file://$SCRATCH/source"]
	insteadOf = https://github.com/$SOURCE
	insteadOf = https://github.com/$SOURCE.git
	insteadOf = https://github.com/$MOVED_TO
	insteadOf = https://github.com/$MOVED_TO.git
CONFIG
export GIT_CONFIG_GLOBAL="$SCRATCH/gitconfig" GIT_CONFIG_NOSYSTEM=1
export GIT_TERMINAL_PROMPT=0 GIT_ALLOW_PROTOCOL=file PYTHONDONTWRITEBYTECODE=1
git clone --quiet "file://$SCRATCH/source" "$SCRATCH/repo"
cd "$SCRATCH/repo"

say "install ${PACKAGES[*]} from the commit under test $SHA into a scratch copy"
if ! VENDORED_OVERRIDES="$SOURCE=$SHA" "$PYTHON" .vendored/install all \
        > "$SCRATCH/install.log" 2>&1; then
    cat "$SCRATCH/install.log"
    die "the commit under test could not be installed"
fi
# A package this repository does not have yet is added, as `update-vendored`
# adds one.
for PACKAGE in "${PACKAGES[@]}"; do
    [ ! -f ".vendored/manifests/$PACKAGE.registry" ] || continue
    if ! VENDORED_OVERRIDES="$SOURCE=$SHA" "$PYTHON" .vendored/install \
            "$SOURCE:$PACKAGE" >> "$SCRATCH/install.log" 2>&1; then
        cat "$SCRATCH/install.log"
        die "$PACKAGE could not be added at the commit under test"
    fi
done
for PACKAGE in "${PACKAGES[@]}"; do
    HAVE="$(cat ".vendored/manifests/$PACKAGE.commit" 2>/dev/null || true)"
    if [ "$HAVE" != "$SHA" ]; then
        cat "$SCRATCH/install.log"
        die "$PACKAGE is installed at ${HAVE:-no commit}, not at the commit under test"
    fi
done
git add -A
git commit --quiet --allow-empty -m "install the commit under test"

XDIST=()
if "$PYTHON" -c "import xdist" 2>/dev/null; then
    XDIST=(-n auto)
fi
STATUS=0
RAN=0
for PROJECT in */pyproject.toml; do
    SUITE="${PROJECT%/*}"
    [ -d "$SUITE/tests" ] || continue
    say "$SUITE: the tests marked $MARKER"
    CODE=0
    (cd "$SUITE" && "$PYTHON" -m pytest tests/ -q -rf -p no:cacheprovider \
        -m "$MARKER" "${XDIST[@]}") || CODE=$?
    case "$CODE" in
        0) RAN=$((RAN + 1)) ;;
        5) say "$SUITE: no test is marked $MARKER" ;;   # pytest: none selected
        *) RAN=$((RAN + 1)); STATUS=1 ;;
    esac
done
[ "$RAN" -gt 0 ] || die "no suite has a test marked $MARKER"
[ "$STATUS" -eq 0 ] || die "tests that use the installed tools fail with the commit under test installed (named above)"
say "the tests that use the installed tools pass with the commit under test installed"
