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
#                      on an upgrade; set it by hand to bootstrap with git. A
#                      checkout laid out as git-vendored's own repository
#                      (mangimangi/git-vendored, its files at the root: no
#                      git-vendored/install.sh in it) is read from its root.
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
#     the repository's git-cicd config already runs; an upgrade never adds one
#   - Preserves .vendored/config.json (only creates if missing)
#   - Writes manifest to $VENDOR_MANIFEST and .vendored/manifests/ (v2 contract)
#   - Registers git-vendored when nothing does yet (no
#     .vendored/manifests/git-vendored.registry and no
#     .vendored/configs/git-vendored.json naming a repo): writes the registry
#     naming $VENDOR_REPO (mangimangi/git-cicd) and the package git-vendored,
#     and a `{}` .vendored/configs/git-vendored.json when that is missing, so
#     the next update hands over within the package's own tag series. An
#     existing registry is never overwritten, but a registry file naming the
#     old repository mangimangi/git-vendored and no package (an install of a
#     release of that repository) is moved to the package: its repo and
#     package rewritten, its other fields kept. Neither file is in the
#     manifest.
#   - Cleans up old .vendored/add and .vendored/update (merged into install)
#   - Cleans up deprecated .vendored/.version (replaced by manifests)
#
set -euo pipefail

PACKAGE=git-vendored
SEMVER='[0-9]+\.[0-9]+\.[0-9]+'
NAME='[a-uw-z0-9][a-z0-9._-]*'  # not v...: a v glued onto a tag (vgit-vendored/v0.5.0) is no tag
GIVEN="${VENDOR_REF:-${1:?Usage: install.sh <version> [<repo>]}}"
# git-vendored before 0.4.0 passes a package's tag <name>/vX.Y.Z as $1 and
# v<tag> as VENDOR_REF (vgit-vendored/v0.5.0, not a ref): the tag is $1
if [ "${VENDOR_REF:-}" = "v${1:-}" ] && [[ "${1:-}" =~ ^$NAME/v$SEMVER$ ]]; then
    GIVEN="$1"
fi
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

# Where the package's files are, relative to the repository: under
# git-vendored/, unless VENDOR_CHECKOUT is laid out as git-vendored's own
# repository (its files at the root, as mangimangi/git-vendored's releases).
SOURCE_DIR="$PACKAGE/"
if [ -z "${VENDOR_PACKAGE:-}" ] && [ -n "${VENDOR_CHECKOUT:-}" ] \
        && [ -d "$VENDOR_CHECKOUT" ] && [ ! -e "$VENDOR_CHECKOUT/$PACKAGE/install.sh" ] \
        && [ -f "$VENDOR_CHECKOUT/install.sh" ] && [ -f "$VENDOR_CHECKOUT/templates/install" ]; then
    SOURCE_DIR=""
fi

# Track installed files for manifest
INSTALLED_FILES=()

# File download helper - copies from $VENDOR_CHECKOUT when given (content
# only, so modes are what a download gives); otherwise gh api when
# GITHUB_TOKEN or GH_TOKEN is set (in that order, the installer's), curl
# otherwise
fetch_file() {
    local repo_path="$SOURCE_DIR$1"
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

echo "Installing git-vendored v$VERSION from $VENDORED_REPO"

# Bootstrap or upgrade? Decided before anything is written: any of these is
# left by an earlier git-vendored install.
EARLIER_INSTALL=""
for marker in .vendored/manifests/git-vendored.version \
        .vendored/manifests/git-vendored.files .vendored/.version .vendored/install; do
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

# Download vendor helper library
echo "Downloading .vendored/feedback..."
fetch_file "templates/feedback" ".vendored/feedback"
chmod +x .vendored/feedback
INSTALLED_FILES+=(".vendored/feedback")

echo "Downloading .vendored/audit..."
fetch_file "templates/audit" ".vendored/audit"
chmod +x .vendored/audit
INSTALLED_FILES+=(".vendored/audit")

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

# Clean up old add/update scripts (merged into install)
rm -f .vendored/add .vendored/update

# Clean up deprecated .vendored/.version (replaced by manifests/<vendor>.version)
rm -f .vendored/.version

# config.json - only create if missing (preserves user settings)
if [ ! -f .vendored/config.json ]; then
    fetch_file "templates/config.json" ".vendored/config.json"
    echo "Created .vendored/config.json"
fi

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

install_workflow() {
    local workflow="$1" command="$2" job
    if [ -f ".github/workflows/$workflow" ]; then
        echo "Workflow .github/workflows/$workflow already exists, skipping"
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

# v2 contract: install.sh does NOT self-register in config.json.
# The framework handles registration after reading the manifest.
#
# But the registry: with none installed (the bootstrap), write git-vendored's
# own, naming this repository and the package, so the next update's handover
# resolves git-vendored in the package's tag series ($PACKAGE/vX.Y.Z) of
# $VENDORED_REPO, not in mangimangi/git-vendored's (an older release). An
# existing registry, in either place the installer reads one, is never
# overwritten, but for one: a registry file naming git-vendored's old
# repository (mangimangi/git-vendored, as owner/repo or its github.com URL)
# and no package, left by a release of that repository, is moved to the
# package when installing from it: its repo becomes $VENDORED_REPO and its
# package git-vendored, its other fields kept. Without that, the next update
# would resolve git-vendored in the old repository's tags and hand over to
# an older release (gcd-478d.1: moving an install to the packages).
REGISTRY_FILE=".vendored/manifests/$PACKAGE.registry"
REGISTRY_CONFIG=".vendored/configs/$PACKAGE.json"
registry_installed() {
    [ -e "$REGISTRY_FILE" ] && return 0
    [ -f "$REGISTRY_CONFIG" ] || return 1
    # A config file: does it name a repo (in its _vendor block, else at its
    # top level)? Without python3 to read it, it is left as it is.
    command -v python3 &>/dev/null || return 0
    python3 - "$REGISTRY_CONFIG" <<'PY'
import json, sys
try:
    with open(sys.argv[1]) as f:
        data = json.load(f)
except (OSError, ValueError):
    sys.exit(0)  # unreadable: not this installer's to replace
if not isinstance(data, dict):
    sys.exit(0)
block = data.get("_vendor") if isinstance(data.get("_vendor"), dict) else data
sys.exit(0 if block.get("repo") else 1)
PY
}
json_string() {
    local s="$1"
    s="${s//\\/\\\\}"
    s="${s//\"/\\\"}"
    printf '"%s"' "$s"
}
# move_old_registry: the registry file, when it names the old repository
# and no package, rewritten to name $VENDORED_REPO and the package. Only
# when installing the package (not from a checkout laid out as the old
# repository) of another repository than the old one; without python3 it is
# left as it is.
OLD_REPO="mangimangi/git-vendored"
move_old_registry() {
    [ -f "$REGISTRY_FILE" ] && [ -n "$SOURCE_DIR" ] || return 0
    command -v python3 &>/dev/null || return 0
    python3 - "$REGISTRY_FILE" "$OLD_REPO" "$VENDORED_REPO" "$PACKAGE" <<'PY'
import json, sys
path, old, repo, package = sys.argv[1:]
def key(r):
    r = str(r or "").strip().rstrip("/")
    if r.endswith(".git"):
        r = r[:-4]
    for prefix in ("https://github.com/", "http://github.com/",
                   "git@github.com:", "ssh://git@github.com/"):
        if r.lower().startswith(prefix):
            r = r[len(prefix):]
    return r.lower()
try:
    with open(path) as f:
        registry = json.load(f)
except (OSError, ValueError):
    sys.exit(0)  # unreadable: not this installer's to replace
if (not isinstance(registry, dict) or registry.get("package")
        or key(registry.get("repo")) != key(old) or key(repo) == key(old)):
    sys.exit(0)
moved = {"repo": repo, "package": package}
moved.update((k, v) for k, v in registry.items() if k not in moved)
with open(path, "w") as f:
    json.dump(moved, f, indent=2)
    f.write("\n")
print(f"Moved git-vendored to the package: {path} names {repo}, "
      f"package {package} (was {registry.get('repo')})")
PY
}
move_old_registry
if ! registry_installed; then
    {
        echo "{"
        echo "  \"repo\": $(json_string "$VENDORED_REPO"),"
        echo "  \"package\": \"$PACKAGE\","
        echo "  \"install_branch\": \"chore/install-git-vendored\","
        echo "  \"protected\": ["
        echo "    \".vendored/**\","
        echo "    \".github/workflows/install-vendored.yml\","
        echo "    \".github/workflows/check-vendor.yml\""
        echo "  ],"
        echo "  \"allowed\": ["
        echo "    \".vendored/config.json\""
        echo "  ]"
        echo "}"
    } > "$REGISTRY_FILE"
    if [ ! -e "$REGISTRY_CONFIG" ]; then
        echo "{}" > "$REGISTRY_CONFIG"
    fi
    echo "Registered git-vendored: $REGISTRY_FILE names $VENDORED_REPO, package $PACKAGE"
fi

# Write manifest (v2 contract)
write_manifest() {
    # Write to $VENDOR_MANIFEST if set (framework reads this)
    if [ -n "${VENDOR_MANIFEST:-}" ]; then
        printf '%s\n' "${INSTALLED_FILES[@]}" > "$VENDOR_MANIFEST"
    fi

    # Also write to .vendored/manifests/ for direct storage
    printf '%s\n' "${INSTALLED_FILES[@]}" | sort > .vendored/manifests/git-vendored.files
    echo "$VERSION" > .vendored/manifests/git-vendored.version
}

write_manifest

echo ""
echo "Done! git-vendored v$VERSION installed."
