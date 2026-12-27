# git-cicd/tests/bats/helper.bash - shared setup for the bats tests of
# the ci/ scripts.
#
# Each test gets a temporary git repository ($REPO, the working directory)
# laid out as this one: copies of the repository's ci/ scripts, a directory
# for each suite with a pyproject.toml (the packages' floor is 3.11) and, for
# git-cicd and git-vendored, an empty tests/bats/; an empty cache
# (XDG_CACHE_HOME), an empty runner's tool cache (RUNNER_TOOL_CACHE) and a
# stub directory ($STUBS) first on PATH.
# Fake tools log their argv (one `arg` line per element) and the environment
# they were given (`env` lines) to $LOG. Nothing touches the network.

# ROOT: the git-cicd package (its script, install.sh, templates);
# REPO_ROOT: the repository holding it (ci/ is there).
ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
REPO_ROOT="$(cd "$ROOT/.." && pwd)"
source "$REPO_ROOT/ci/clean-environment.sh"

common_setup() {
    # Nothing from the caller's environment decides a test.
    clean_environment

    REPO="$BATS_TEST_TMPDIR/repo"
    STUBS="$BATS_TEST_TMPDIR/stubs"
    LOG="$BATS_TEST_TMPDIR/calls.log"
    export LOG
    export XDG_CACHE_HOME="$BATS_TEST_TMPDIR/cache"
    export RUNNER_TOOL_CACHE="$BATS_TEST_TMPDIR/toolcache"
    mkdir -p "$REPO" "$STUBS" "$XDG_CACHE_HOME" "$RUNNER_TOOL_CACHE"
    PATH="$STUBS:$PATH"

    git init -q -b main "$REPO"
    git -C "$REPO" config user.email test@example.com
    git -C "$REPO" config user.name Test
    git -C "$REPO" config commit.gpgsign false
    mkdir -p "$REPO/ci"
    cp "$REPO_ROOT"/ci/*.sh "$REPO/ci/"
    local directory
    for directory in git-cicd git-vendored git-semver git-docs ci shared; do
        mkdir -p "$REPO/$directory"
        touch "$REPO/$directory/pyproject.toml"
    done
    floor_of 3.11 git-cicd git-vendored git-semver git-docs
    mkdir -p "$REPO/git-cicd/tests/bats" "$REPO/git-vendored/tests/bats"
    cd "$REPO"
}

# floor_of <version> <package>...: the packages' pyproject.toml ask for it.
floor_of() {
    local version="$1" package
    shift
    for package in "$@"; do
        printf '[project]\nrequires-python = ">=%s"\n' "$version" > "$REPO/$package/pyproject.toml"
    done
}

# commit <subject>: an empty commit; prints its sha.
commit() {
    git commit -q --allow-empty -m "$1"
    git rev-parse HEAD
}

# fake_python_tool <path>: a Python script under the repository that logs its
# argv and the GITHUB_/INPUT_/GH_ environment to $LOG (run as python3 <path>).
fake_python_tool() {
    mkdir -p "$(dirname "$1")"
    cat > "$1" <<'PY'
#!/usr/bin/env python3
import os, sys
with open(os.environ["LOG"], "a") as f:
    f.write("call %s\n" % sys.argv[0])
    for arg in sys.argv[1:]:
        f.write("arg %s\n" % arg)
    for key in sorted(os.environ):
        if key.startswith(("GITHUB_", "INPUT_", "GH_")):
            f.write("env %s=%s\n" % (key, os.environ[key]))
PY
    chmod +x "$1"
}

# stub <name> [exit code]: a command on PATH that logs its argv to $LOG.
stub() {
    cat > "$STUBS/$1" <<SH
#!/bin/bash
echo "call $1" >> "\$LOG"
for arg in "\$@"; do echo "arg \$arg" >> "\$LOG"; done
exit ${2:-0}
SH
    chmod +x "$STUBS/$1"
}

# logged: the log (empty when nothing ran).
logged() {
    cat "$LOG" 2>/dev/null || true
}

# args: the argv lines of the log, without the prefix.
args() {
    sed -n 's/^arg //p' "$LOG" 2>/dev/null || true
}

# env_of <NAME>: the value a fake tool was given (empty line when unset).
env_of() {
    sed -n "s/^env $1=//p" "$LOG"
}

# has_env <NAME>: the fake tool was given NAME.
has_env() {
    grep -q "^env $1=" "$LOG"
}

# only_tools <name>...: sets ONLY_PATH to $STUBS plus a directory holding just
# the named system tools, so a command the host happens to have (bats, uv,
# python3.X) is not found. Use it for the script only:
# PATH="$ONLY_PATH" run bash ci/<script>.
only_tools() {
    local bin="$BATS_TEST_TMPDIR/bin" tool
    mkdir -p "$bin"
    for tool in "$@"; do
        # the system binary, not a wrapper an environment puts on PATH
        if [ -x "/usr/bin/$tool" ]; then
            ln -sf "/usr/bin/$tool" "$bin/$tool"
        elif [ -x "/bin/$tool" ]; then
            ln -sf "/bin/$tool" "$bin/$tool"
        else
            ln -sf "$(command -v "$tool")" "$bin/$tool"
        fi
    done
    ONLY_PATH="$STUBS:$bin"
}

# fake_python <path>: a python3 stand-in that logs `call python <args>` and
# acts out what the ci/ scripts ask of it: `-m venv DIR` creates DIR/bin/python
# (a copy of itself), `-m pip install` succeeds, but installing uv takes
# $FAKE_UV and fails without it, `--version` prints Python 3.99.9, the check
# of the floor fails with $FAKE_TOO_OLD, `-m pytest` exits $FAKE_PYTEST_EXIT
# (0), `-m coverage json` writes $FAKE_COVERAGE_JSON, a script on stdin runs
# with the real python3, and `-c "import M"` fails for each module in
# $FAKE_MISSING.
fake_python() {
    mkdir -p "$(dirname "$1")"
    export REAL_PYTHON3="${REAL_PYTHON3:-$(command -v python3)}"
    cat > "$1" <<'SH'
#!/bin/bash
echo "call python $*" >> "$LOG"
case "$1" in
    -) exec "$REAL_PYTHON3" "$@" ;;
    --version) echo "Python 3.99.9"; exit 0 ;;
    -c)
        for module in ${FAKE_MISSING:-}; do
            [ "$2" = "import $module" ] && exit 1
        done
        [[ "$2" == *sys.version_info* ]] && exit "${FAKE_TOO_OLD:-0}"
        exit 0 ;;
    -m)
        case "$2" in
            venv)
                dir="${!#}"; mkdir -p "$dir/bin"; cp "$0" "$dir/bin/python"
                exit 0 ;;
            pip)
                if [ "${!#}" = uv ]; then
                    cp "${FAKE_UV:-/none}" "$(dirname "$0")/uv" 2>/dev/null
                    exit
                fi
                exit "${FAKE_PIP_EXIT:-0}" ;;
            coverage) echo "$FAKE_COVERAGE_JSON" > "${!#}"; exit 0 ;;
            pytest)
                echo "pytest-in $(basename "$PWD")" >> "$LOG"
                [ -n "${COVERAGE_FILE:-}" ] && echo "coverage-file $COVERAGE_FILE" >> "$LOG"
                exit "${FAKE_PYTEST_EXIT:-0}" ;;
        esac ;;
esac
exit 0
SH
    chmod +x "$1"
}
