#!/bin/bash
# git-vendored/install.sh - Install or update git-vendored in a project
#
# git-vendored is the package git-vendored/ of mangimangi/git-cicd, released
# as tags git-vendored/vX.Y.Z of that repository. This is the package's
# installer under git-vendored's package contract, and the bootstrap a person
# runs from a checkout of the repository.
#
# Usage:
#   install.sh <version> [<repo>]
#
# Bootstrap with git (any host), from the target repo's root:
#   git clone --depth 1 --branch git-vendored/v<X.Y.Z> <repository URL> <tmpdir>
#   VENDOR_CHECKOUT=<tmpdir> bash <tmpdir>/git-vendored/install.sh <X.Y.Z>
#
# The version is given as git-vendored/vX.Y.Z (the package's tag), vX.Y.Z or
# X.Y.Z, or as a 40-character commit id (an override installs one); anything
# else, another package's tag among it, is refused naming what was given. It
# is checked, never glued onto: the tag a download reads is
# git-vendored/vX.Y.Z (or the commit), and the version recorded X.Y.Z (or
# the commit).
#
# Environment (v2 contract — preferred):
#   VENDOR_REF       - Git ref (version) to install at. Falls back to $1.
#   VENDOR_CHECKOUT  - The repository holding git-vendored, checked out at
#                      that version: files are copied from its git-vendored/
#                      (content only; no gh, no curl). Set by the framework
#                      on an upgrade; set it by hand to bootstrap with git.
#   VENDOR_PACKAGE   - Set by the framework for a package vendor: the
#                      package, which must be git-vendored.
#   VENDOR_REPO      - owner/repo to download from when no VENDOR_CHECKOUT
#                      is given. Falls back to $2 / mangimangi/git-cicd.
#   GITHUB_TOKEN, GH_TOKEN - Without VENDOR_CHECKOUT: the first set is the
#                      token for gh api downloads (the installer's order for
#                      a public vendor; handed to gh as GH_TOKEN). With
#                      neither, files come by curl (public repos only).
#   VENDOR_MANIFEST  - Path to write manifest of installed files (v2 contract).
#
# Behavior:
#   - Always updates: .vendored/install, .vendored/check, .vendored/remove,
#     .vendored/pkg/git-vendored/git-host.requires.json, and the git-cicd
#     jobs git-vendored ships: .vendored/pkg/git-vendored/jobs.json with its
#     step scripts update-vendored.sh, remove-vendored.sh and
#     update-vendored-workspace
#   - Installs workflow templates in .github/workflows/ on the bootstrap
#     install only (no earlier git-vendored install), and not one whose job
#     the repository's git-cicd config already runs; an upgrade never adds one,
#     and changes one only to drop the option --deps=install, which
#     .vendored/install no longer has
#   - Writes manifest to $VENDOR_MANIFEST and .vendored/manifests/ (v2 contract):
#     git-vendored.files, git-vendored.version, and git-vendored.commit, the
#     commit installed (VENDOR_CHECKOUT's HEAD when it is a git work tree of
#     its own, else a commit id given as the version, else the tag's commit
#     in $VENDOR_REPO by git ls-remote); when none can be read, an earlier
#     .commit is removed and one line says so
#   - Registers git-vendored when it is not (no
#     .vendored/manifests/git-vendored.registry): writes that file naming
#     $VENDOR_REPO (mangimangi/git-cicd) and the package git-vendored, and a
#     `{}` .vendored/configs/git-vendored.json when that is missing, so the
#     next update hands over within the package's own tag series. An existing
#     registry is never overwritten. Neither file is in the manifest.
#   - Refuses, before anything is written, an install from before the
#     packages: git-vendored registered to a retired repository or to the
#     root of mangimangi/git-cicd, a .vendored/config.json that lists
#     vendors (a registry no longer read; one that lists none is ignored),
#     and a retired repository given as $VENDOR_REPO. One line names the
#     state and the remedy.
#
set -euo pipefail

PACKAGE=git-vendored
SEMVER='[0-9]+\.[0-9]+\.[0-9]+'
NAME='[a-uw-z0-9][a-z0-9._-]*'  # not v...: a v glued onto a tag (vgit-vendored/v0.5.0) is no tag
GIVEN="${VENDOR_REF:-${1:?Usage: install.sh <version> [<repo>]}}"
# TAG: the tag (or commit) of the repository to install from; VERSION: what
# is recorded. Both checked, never glued onto the string given.
if [[ "$GIVEN" =~ ^v?($SEMVER)$ ]]; then
    VERSION="${BASH_REMATCH[1]}"
    TAG="$PACKAGE/v$VERSION"
elif [[ "$GIVEN" =~ ^[0-9a-f]{40}$ ]]; then
    VERSION="$GIVEN"
    TAG="$GIVEN"  # a commit (git-vendored's override installs one)
elif [[ "$GIVEN" =~ ^($NAME)/v($SEMVER)$ ]]; then
    if [ "${BASH_REMATCH[1]}" != "$PACKAGE" ]; then
        echo "Error: install.sh was given '$GIVEN', a tag of the package ${BASH_REMATCH[1]}, not of $PACKAGE" >&2
        exit 1
    fi
    VERSION="${BASH_REMATCH[2]}"
    TAG="$GIVEN"
else
    echo "Error: install.sh was given '$GIVEN', which is neither a version (X.Y.Z or vX.Y.Z) nor a tag of $PACKAGE ($PACKAGE/vX.Y.Z) nor a commit id" >&2
    exit 1
fi
if [ -n "${VENDOR_PACKAGE:-}" ] && [ "$VENDOR_PACKAGE" != "$PACKAGE" ]; then
    echo "Error: install.sh is $PACKAGE's installer, but VENDOR_PACKAGE is '$VENDOR_PACKAGE'" >&2
    exit 1
fi
VENDORED_REPO="${VENDOR_REPO:-${2:-mangimangi/git-cicd}}"

# refused_source <repo> [<package>]: print what <repo> is when nothing is
# installed from it, else nothing: a retired repository, or mangimangi/git-cicd
# without a package (it has no root vendor any more). The same rule, in the
# same words, as refused_source of templates/install.
refused_source() {
    local name why=""
    local github='((https?|ssh|git)://([^/@]*@)?github\.com(:[0-9]+)?/|([^/@:]*@)?github\.com:)?'
    shopt -s nocasematch
    for name in mangimangi/git-vendored mangimangi/git-semver mangimangi/git-host mangimangi/git-cicd; do
        [[ "$1" =~ ^$github$name(\.git)?/*$ ]] || continue
        if [ "$name" != mangimangi/git-cicd ]; then
            why="the retired repository $name"
        elif [ -z "${2:-}" ]; then
            why="the root of $name, which is installed only by package"
        fi
    done
    shopt -u nocasematch
    [ -z "$why" ] || echo "$why"
}
README_REFUSED="git-vendored's README, \"An install that is refused\""
WHY="$(refused_source "$VENDORED_REPO" "$PACKAGE")"
if [ -n "$WHY" ]; then
    echo "Error: install.sh was given $WHY to install from. Nothing was changed. Bootstrap from mangimangi/git-cicd ($README_REFUSED)" >&2
    exit 1
fi

# Track installed files for manifest
INSTALLED_FILES=()

# File download helper - copies from $VENDOR_CHECKOUT when given (content
# only, so modes are what a download gives); otherwise gh api when
# GITHUB_TOKEN or GH_TOKEN is set (in that order, the installer's), curl
# otherwise
fetch_file() {
    local repo_path="$PACKAGE/$1"
    local dest="$2"
    local ref="$TAG"

    if [ -n "${VENDOR_CHECKOUT:-}" ] && [ -d "$VENDOR_CHECKOUT" ]; then
        local src="$VENDOR_CHECKOUT/$repo_path"
        if [ -L "$src" ] || [ ! -f "$src" ]; then
            echo "Error: $repo_path not found in the git-vendored checkout" >&2
            return 1
        fi
        cat "$src" > "$dest"
    elif [ -n "${GITHUB_TOKEN:-${GH_TOKEN:-}}" ] && command -v gh &>/dev/null; then
        GH_TOKEN="${GITHUB_TOKEN:-${GH_TOKEN:-}}" gh api "repos/$VENDORED_REPO/contents/$repo_path?ref=$ref" --jq '.content' | base64 -d > "$dest"
    else
        local base="https://raw.githubusercontent.com/$VENDORED_REPO"
        if [[ "$ref" =~ ^[0-9a-f]{40}$ ]]; then
            curl -fsSL "$base/$ref/$repo_path" -o "$dest"
        else
            curl -fsSL "$base/refs/tags/$ref/$repo_path" -o "$dest"
        fi
    fi
}

REGISTRY_FILE=".vendored/manifests/$PACKAGE.registry"
REGISTRY_CONFIG=".vendored/configs/$PACKAGE.json"
# registry_field <key>: the registry's value of <key> (a string), or nothing.
registry_field() {
    local text
    text="$(cat "$REGISTRY_FILE")"
    if [[ "$text" =~ \"$1\"[[:space:]]*:[[:space:]]*\"([^\"]*)\" ]]; then
        echo "${BASH_REMATCH[1]}"
    fi
}

# An install from before the packages is refused before anything is written.
if [ -f .vendored/config.json ] \
        && [[ "$(cat .vendored/config.json)" =~ \"vendors\"[[:space:]]*:[[:space:]]*\{[[:space:]]*\" ]]; then
    echo "Error: .vendored/config.json lists vendors, a registry no longer read. Nothing was changed. Remove them from it and bootstrap from mangimangi/git-cicd ($README_REFUSED)" >&2
    exit 1
fi
REGISTERED=""
if [ -f "$REGISTRY_FILE" ]; then
    REGISTERED=yes
    WHY="$(refused_source "$(registry_field repo)" "$(registry_field package)")"
    if [ -n "$WHY" ]; then
        echo "Error: git-vendored is registered to $WHY. Nothing was changed. Remove the registration and bootstrap from mangimangi/git-cicd ($README_REFUSED)" >&2
        exit 1
    fi
fi

echo "Installing git-vendored v$VERSION from $VENDORED_REPO"

# Bootstrap or upgrade? Decided before anything is written: any of these is
# left by an earlier git-vendored install.
EARLIER_INSTALL=""
for marker in .vendored/manifests/git-vendored.version \
        .vendored/manifests/git-vendored.files .vendored/install; do
    if [ -e "$marker" ]; then
        EARLIER_INSTALL="$marker"
        break
    fi
done

# Create directories
mkdir -p .vendored .vendored/manifests .vendored/configs .vendored/pkg .vendored/lib .github/workflows

# Download vendored scripts
echo "Downloading .vendored/install..."
fetch_file "templates/install" ".vendored/install"
chmod +x .vendored/install
INSTALLED_FILES+=(".vendored/install")

echo "Downloading .vendored/check..."
fetch_file "templates/check" ".vendored/check"
chmod +x .vendored/check
INSTALLED_FILES+=(".vendored/check")

echo "Downloading .vendored/remove..."
fetch_file "templates/remove" ".vendored/remove"
chmod +x .vendored/remove
INSTALLED_FILES+=(".vendored/remove")

echo "Downloading .vendored/audit..."
fetch_file "templates/audit" ".vendored/audit"
chmod +x .vendored/audit
INSTALLED_FILES+=(".vendored/audit")

# Download vendor helper library
echo "Downloading .vendored/lib/vendor-helpers.sh..."
fetch_file "templates/lib/vendor-helpers.sh" ".vendored/lib/vendor-helpers.sh"
chmod +x .vendored/lib/vendor-helpers.sh
INSTALLED_FILES+=(".vendored/lib/vendor-helpers.sh")

# What git-vendored requires of its host (read by `git-host check`). Under
# .vendored/pkg/git-vendored/ so one pattern, .vendored/pkg/*/git-host.requires.json,
# finds every installed tool's file.
echo "Downloading .vendored/pkg/git-vendored/git-host.requires.json..."
mkdir -p .vendored/pkg/git-vendored
fetch_file "git-host.requires.json" ".vendored/pkg/git-vendored/git-host.requires.json"
INSTALLED_FILES+=(".vendored/pkg/git-vendored/git-host.requires.json")

# The git-cicd jobs git-vendored ships and their step scripts. A repository
# that uses git-cicd takes them with an include line in its own config; no
# git-vendored command reads them, and a repository without git-cicd ignores
# them.
for script in update-vendored.sh remove-vendored.sh update-vendored-workspace; do
    echo "Downloading .vendored/pkg/git-vendored/$script..."
    fetch_file "templates/$script" ".vendored/pkg/git-vendored/$script"
    chmod +x ".vendored/pkg/git-vendored/$script"
    INSTALLED_FILES+=(".vendored/pkg/git-vendored/$script")
done
echo "Downloading .vendored/pkg/git-vendored/jobs.json..."
fetch_file "templates/jobs.json" ".vendored/pkg/git-vendored/jobs.json"
INSTALLED_FILES+=(".vendored/pkg/git-vendored/jobs.json")

# Workflow templates. A workflow that is present stays (and is listed in the
# manifest). One that is absent is installed only on the bootstrap install:
# on an upgrade, absent means the repository removed it on purpose, and it
# is not installed either when a git-cicd job already runs the command it
# exists for (GITHUB_TOKEN cannot push workflow files anyway).
GIT_CICD_CONFIG=".vendored/configs/git-cicd.json"

# git_cicd_job_running <command>: print the name of a job in the git-cicd
# config with a step that names <command> or runs a script in the repository
# that does; print nothing (and succeed) when there is none.
git_cicd_job_running() {
    [ -f "$GIT_CICD_CONFIG" ] || return 0
    command -v python3 &>/dev/null || return 0
    python3 - "$GIT_CICD_CONFIG" "$1" <<'PY' 2>/dev/null || true
import json, os, re, shlex, sys
config_path, command = sys.argv[1], sys.argv[2]
pattern = re.compile(r"(?<![\w./-])(\./)?" + re.escape(command) + r"(?![\w./-])")
with open(config_path) as f:
    jobs = json.load(f).get("jobs", {})
for name, job in jobs.items():
    for step in job.get("steps", []):
        words = step if isinstance(step, list) else shlex.split(str(step))
        text = " ".join(str(w) for w in words)
        if pattern.search(text):
            print(name)
            sys.exit(0)
        script = str(words[0]) if words else ""
        if script and os.path.isfile(script):
            with open(script, errors="replace") as s:
                if pattern.search(s.read()):
                    print(name)
                    sys.exit(0)
PY
}

# drop_removed_option <workflow>: take `--deps=install` out of an installed
# install-vendored.yml. Versions before 0.10.0 shipped it there,
# .vendored/install no longer has it, and nothing else rewrites the workflow,
# so the update would leave one that fails.
drop_removed_option() {
    local text
    grep -q -- '\.vendored/install .* --deps=install' "$1" || return 0
    text="$(sed '/\.vendored\/install /s/ --deps=install//' "$1")"
    printf '%s\n' "$text" > "$1"
    echo "Removed --deps=install from $1: .vendored/install has no such option any more"
}

install_workflow() {
    local workflow="$1" command="$2" job
    if [ -f ".github/workflows/$workflow" ]; then
        echo "Workflow .github/workflows/$workflow already exists, skipping"
        drop_removed_option ".github/workflows/$workflow"
        INSTALLED_FILES+=(".github/workflows/$workflow")
        return
    fi
    if [ -n "$EARLIER_INSTALL" ]; then
        echo "Not installing .github/workflows/$workflow: this is an upgrade ($EARLIER_INSTALL exists) and the repository has no such workflow"
        return
    fi
    job="$(git_cicd_job_running "$command")"
    if [ -n "$job" ]; then
        echo "Not installing .github/workflows/$workflow: git-cicd job '$job' in $GIT_CICD_CONFIG already runs $command"
        return
    fi
    if fetch_file "templates/github/workflows/$workflow" ".github/workflows/$workflow" 2>/dev/null; then
        echo "Installed .github/workflows/$workflow"
        INSTALLED_FILES+=(".github/workflows/$workflow")
    else
        # gh path's redirect leaves an empty file behind on failure
        rm -f ".github/workflows/$workflow"
    fi
}

install_workflow "install-vendored.yml" ".vendored/install"
install_workflow "check-vendor.yml" ".vendored/check"

# With no registry installed (the bootstrap), write git-vendored's own,
# naming this repository and the package, so the next update's handover
# resolves git-vendored in the package's tag series ($PACKAGE/vX.Y.Z) of
# $VENDORED_REPO. An existing registry is never overwritten.
json_string() {
    local s="$1"
    s="${s//\\/\\\\}"
    s="${s//\"/\\\"}"
    printf '"%s"' "$s"
}
# PROTECTED: what git-vendored declares protected in this repository (its
# registry's `protected`, a vendor-owned field): .vendored/**, and each of
# its two workflows only when this install installed it or kept it (it is
# in INSTALLED_FILES), so a workflow the repository does not have is not
# named and a generated .github/workflows/git-cicd-*.yml is never git-vendored's.
PROTECTED=(".vendored/**")
for workflow in .github/workflows/install-vendored.yml .github/workflows/check-vendor.yml; do
    for file in "${INSTALLED_FILES[@]}"; do
        if [ "$file" = "$workflow" ]; then
            PROTECTED+=("$workflow")
            break
        fi
    done
done

if [ -z "$REGISTERED" ]; then
    {
        echo "{"
        echo "  \"repo\": $(json_string "$VENDORED_REPO"),"
        echo "  \"package\": \"$PACKAGE\","
        echo "  \"install_branch\": \"chore/install-git-vendored\","
        echo "  \"protected\": ["
        for i in "${!PROTECTED[@]}"; do
            if [ "$i" -lt $((${#PROTECTED[@]} - 1)) ]; then
                echo "    $(json_string "${PROTECTED[$i]}"),"
            else
                echo "    $(json_string "${PROTECTED[$i]}")"
            fi
        done
        echo "  ]"
        echo "}"
    } > "$REGISTRY_FILE"
    if [ ! -e "$REGISTRY_CONFIG" ]; then
        echo "{}" > "$REGISTRY_CONFIG"
    fi
    echo "Registered git-vendored: $REGISTRY_FILE names $VENDORED_REPO, package $PACKAGE"
fi

# declare_protected: the registry file's `protected` becomes $PROTECTED, on
# every install and update (gcd-2354.5). `protected` is vendor-owned, but
# this installer wrote it only on a first registration, and the installer's
# update keeps a registry the vendor does not ship as it is, so an old,
# wider value (medici's [".github/**", ".vendored/**"], carried from its
# registration before the packages) stayed in force and made every change
# to a generated workflow a violation of git-vendored's rule. A different
# value is replaced, its other fields kept, in one line saying what it was
# and what it is; an equal one is left byte for byte. Only a registry file
# of git-vendored's own package is touched; without python3 nothing is
# changed.
declare_protected() {
    [ -f "$REGISTRY_FILE" ] || return 0
    command -v python3 &>/dev/null || return 0
    python3 - "$REGISTRY_FILE" "$PACKAGE" "${PROTECTED[@]}" <<'PY'
import json, sys
path, package, *declared = sys.argv[1:]
try:
    with open(path) as f:
        registry = json.load(f)
except (OSError, ValueError):
    sys.exit(0)  # unreadable: not this installer's to replace
if not isinstance(registry, dict) or registry.get("package") not in (None, package):
    sys.exit(0)
was = registry.get("protected")
if was == declared:
    sys.exit(0)
registry["protected"] = declared
with open(path, "w") as f:
    json.dump(registry, f, indent=2)
    f.write("\n")
print(f"git-vendored's registry: protected was {json.dumps(was)}, "
      f"is {json.dumps(declared)} (what git-vendored declares for this "
      f"repository; {path})")
PY
}
declare_protected

# The commit installed, recorded as .vendored/manifests/git-vendored.commit
# beside .version (gcd-dd2d.3), so the next install of this version does not
# warn that its tag "now points at" another commit than one an earlier
# install recorded. It is the commit the files came from: with
# VENDOR_CHECKOUT a git work tree of its own (its top level), its HEAD;
# else a commit id given as the version; else what the tag points at in
# $VENDORED_REPO (git ls-remote, the peeled tag preferred). Prints nothing
# when none can be read.
installed_commit() {
    local top here url lines sha ref peeled="" plain=""
    if [ -n "${VENDOR_CHECKOUT:-}" ] && [ -d "$VENDOR_CHECKOUT" ] && command -v git &>/dev/null; then
        top="$(git -C "$VENDOR_CHECKOUT" rev-parse --show-toplevel 2>/dev/null)" || top=""
        here="$(cd "$VENDOR_CHECKOUT" && pwd -P)"
        if [ -n "$top" ] && [ "$(cd "$top" && pwd -P)" = "$here" ]; then
            if git -C "$VENDOR_CHECKOUT" rev-parse --verify -q 'HEAD^{commit}' 2>/dev/null; then
                return 0
            fi
        fi
    fi
    if [[ "$TAG" =~ ^[0-9a-f]{40}$ ]]; then
        echo "$TAG"
        return 0
    fi
    command -v git &>/dev/null || return 0
    url="$VENDORED_REPO"
    [[ "$url" == *://* || "$url" == *@*:* ]] || url="https://github.com/$url"
    lines="$(GIT_TERMINAL_PROMPT=0 git ls-remote "$url" "refs/tags/$TAG" "refs/tags/$TAG^{}" 2>/dev/null)" || return 0
    while IFS=$'\t' read -r sha ref; do
        [[ "$sha" =~ ^[0-9a-f]{40}$ ]] || continue
        if [ "$ref" = "refs/tags/$TAG^{}" ]; then
            peeled="$sha"
        elif [ "$ref" = "refs/tags/$TAG" ]; then
            plain="$sha"
        fi
    done <<<"$lines"
    if [ -n "${peeled:-$plain}" ]; then
        echo "${peeled:-$plain}"
    fi
}

# Write manifest (v2 contract)
write_manifest() {
    # Write to $VENDOR_MANIFEST if set (framework reads this)
    if [ -n "${VENDOR_MANIFEST:-}" ]; then
        printf '%s\n' "${INSTALLED_FILES[@]}" > "$VENDOR_MANIFEST"
    fi

    # Also write to .vendored/manifests/ for direct storage
    printf '%s\n' "${INSTALLED_FILES[@]}" | sort > .vendored/manifests/git-vendored.files
    echo "$VERSION" > .vendored/manifests/git-vendored.version

    # The commit installed (not listed in the manifest, as .version is not).
    # Run by the framework (VENDOR_MANIFEST set), the framework writes the
    # same commit after this.
    local commit
    commit="$(installed_commit)"
    if [ -n "$commit" ]; then
        echo "$commit" > .vendored/manifests/git-vendored.commit
    else
        rm -f .vendored/manifests/git-vendored.commit
        echo "Not recording the commit of $TAG: it could not be read (no git checkout, commit id or readable tag); the next install records it"
    fi
}

write_manifest

echo ""
echo "Done! git-vendored v$VERSION installed."
