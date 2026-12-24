#!/bin/bash
# vendor-helpers.sh - Shell helper library for vendor install.sh scripts.
#
# fetch_file and fetch_dir copy files from the vendor's checkout and list
# them in the manifest. They need the checkout and nothing else: no network,
# no token. Without one they fail, in one line.
#
# Usage in a vendor's install.sh:
#   source "$VENDOR_LIB"
#   fetch_file src/tool.py "$VENDOR_INSTALL_DIR/tool.py" +x
#   fetch_dir  src/templates "$VENDOR_INSTALL_DIR/templates"
#
# What a vendor's script may rely on:
#   - the two functions, their arguments and what they write, as described at
#     each below; a name that starts with _vendor_ is internal;
#   - a file gets its content only: its mode is the umask default, and
#     executable only through `fetch_file ... +x`;
#   - a failure returns nonzero with one line on stderr, so it ends a script
#     that runs under `set -e` (sourcing this file sets `set -euo pipefail`).
#
# Environment (git-vendored sets it before it runs install.sh):
#   VENDOR_CHECKOUT  - The vendor's repository checked out at the version (its
#                      root, also for a package). Required
#   VENDOR_PACKAGE   - The package's name for a package vendor (unset for a
#                      repository's root vendor): fetch_file and fetch_dir
#                      then read a relative repo path under <name>/, so a
#                      package's install.sh is written as a root one is
#   VENDOR_MANIFEST  - Path of the file manifest to append to (optional)
set -euo pipefail

# ── Internal helpers ─────────────────────────────────────────────────────

_vendor_path() {
    # A repo path as the vendor's installer names it, resolved in the
    # checkout: under <name>/ for a package vendor (VENDOR_PACKAGE). Fails
    # without a checkout.
    if [ ! -d "${VENDOR_CHECKOUT:-}" ]; then
        echo "Error: VENDOR_CHECKOUT is '${VENDOR_CHECKOUT:-}', not a directory: a vendor's install.sh copies from a checkout of its repository. Run it with: .vendored/install <vendor>" >&2
        return 1
    fi
    printf '%s\n' "${VENDOR_PACKAGE:+$VENDOR_PACKAGE/}$1"
}

_vendor_list_dir() {
    # Print a directory's entries (dotfiles too), NUL-separated, with bash
    # globbing only (no find or ls needed).
    local restore entry
    restore="$(shopt -p nullglob dotglob || true)"
    shopt -s nullglob dotglob
    for entry in "$1"/*; do
        printf '%s\0' "$entry"
    done
    eval "$restore"
}

_vendor_is_empty_dir() {
    local restore
    restore="$(shopt -p nullglob dotglob || true)"
    shopt -s nullglob dotglob
    local entries=("$1"/*)
    eval "$restore"
    [ "${#entries[@]}" -eq 0 ]
}

_vendor_fetch_file() {
    # fetch_file for a resolved repo path. Failures return explicitly: set -e
    # does not apply when the caller tests the result.
    local src="$VENDOR_CHECKOUT/$1"
    local local_path="$2"
    if [ -L "$src" ] || [ ! -f "$src" ]; then
        echo "Error: $1 not found in the vendor checkout" >&2
        return 1
    fi
    mkdir -p "$(dirname "$local_path")" || return
    cat "$src" > "$local_path" || return
    if [ "${3:-}" = "+x" ]; then
        chmod +x "$local_path" || return
    fi
    if [ -n "${VENDOR_MANIFEST:-}" ]; then
        echo "$local_path" >> "$VENDOR_MANIFEST"
    fi
}

_vendor_fetch_dir() {
    # fetch_dir for a resolved repo path.
    local repo_path="${1%/}"
    local local_path="$2"
    local src="$VENDOR_CHECKOUT/$repo_path"
    local entry name
    if [ -L "$src" ] || [ ! -d "$src" ]; then
        echo "Error: directory $repo_path not found in the vendor checkout" >&2
        return 1
    fi
    mkdir -p "$local_path" || return
    while IFS= read -r -d '' entry; do
        name="${entry##*/}"
        [ "$name" = ".git" ] && continue
        [ -L "$entry" ] && continue
        if [ -d "$entry" ]; then
            # A submodule is a gitlink: initialized it holds .git,
            # uninitialized it is empty (git tracks no empty directory).
            [ -e "$entry/.git" ] && continue
            _vendor_is_empty_dir "$entry" && continue
            _vendor_fetch_dir "$repo_path/$name" "$local_path/$name" || return
        elif [ -f "$entry" ]; then
            _vendor_fetch_file "$repo_path/$name" "$local_path/$name" || return
        fi
    done < <(_vendor_list_dir "$src")
}

# ── Public API ───────────────────────────────────────────────────────────

fetch_file() {
    # Copy a single file from the vendor's checkout.
    #
    # Usage: fetch_file <repo_path> <local_path> [+x]
    #
    # Args:
    #   repo_path  - Path within the vendor repo (e.g., "prl.py")
    #   local_path - Destination path relative to repo root (e.g., "$VENDOR_INSTALL_DIR/prl.py")
    #   +x         - Optional: make the file executable
    #
    # Side effects:
    #   - Creates parent directories as needed
    #   - Appends local_path to $VENDOR_MANIFEST
    local repo_path
    repo_path="$(_vendor_path "$1")" || return
    _vendor_fetch_file "$repo_path" "$2" "${3:-}"
}

fetch_dir() {
    # Copy a directory tree from the vendor's checkout: regular files and
    # directories; .git, symlinks and submodules are skipped.
    #
    # Usage: fetch_dir <repo_path> <local_path>
    #
    # Args:
    #   repo_path  - Directory path within the vendor repo (e.g., "templates/hooks")
    #   local_path - Destination directory relative to repo root
    #
    # Side effects:
    #   - Creates the local directory tree
    #   - Appends each file's destination to $VENDOR_MANIFEST
    local repo_path
    repo_path="$(_vendor_path "$1")" || return
    _vendor_fetch_dir "$repo_path" "$2"
}
