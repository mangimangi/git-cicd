#!/bin/bash
# ci/check-install.sh - the step of git-vendored's own `check-install` job: a
# real install through git from inside the CI checkout, on every pull
# request, before anything is released. It is the only check that reaches
# the network; the unit tests read local repositories only.
#
# git-vendored is the package git-vendored/ of mangimangi/git-cicd
# (gcd-ab12): the candidate is that package of this checkout
# (git-vendored/install.sh, git-vendored/templates/install, the version in
# git-vendored/VERSION). git-cicd runs the step from the checkout's root
# (git-vendored/ci/check-install.sh). Every release it installs, of
# git-vendored and of the real vendor git-semver, is a tag of this repository
# ($SOURCE_URL), the only repository it reads through the network; what has no
# release here (a root vendor, a labelled release) a case builds locally.
#
# Each case runs in its own scratch repository made with mktemp under the
# checkout (removed on exit). Every case first:
#   1. `git init`s it and copies the checkout's local http.*.extraheader
#      entries (actions/checkout leaves one with the workflow's token) into
#      its local config, so the scratch carries the checkout's authorization
#      header as a consumer's checkout does (v0.0.32 failed exactly there:
#      `Cannot access repo`). The values are never printed.
#   2. bootstraps the candidate, this commit's code:
#      VENDOR_CHECKOUT=<checkout> bash <checkout>/git-vendored/install.sh \
#          $(cat git-vendored/VERSION)
#      and checks the files it ships for git-cicd to include are installed
#      and listed in its manifest: .vendored/pkg/git-vendored/jobs.json and
#      the step scripts update-vendored.sh, remove-vendored.sh and
#      update-vendored-workspace (executable), and that it registered
#      git-vendored as the package of $SOURCE_URL (no registry was
#      installed) and recorded the checkout's HEAD as its .commit
#      (gcd-dd2d.3).
#
# Labels and overrides are the candidate's own: no case installs another
# tool to read them. The cases:
#   install  - installs $VENDOR_SPEC (a package of this repository, as a
#              consumer does) at $INSTALL_VERSION through git
#              (`.vendored/install <spec> --version ...`), then updates it to
#              $UPDATE_VERSION through the update path (`.vendored/install
#              <name> --version ...`). After each: the manifest's version is
#              the pinned one, every file in its .files exists and its
#              .commit is set; each step is committed, and `.vendored/check
#              --base <install commit>` passes on the update commit, run as
#              on the vendor's install branch (CICD_SOURCE_BRANCH and
#              GITHUB_HEAD_REF = chore/install-<name>). Nothing printed
#              says labels were not consulted.
#   labelled - every read of $SOURCE_URL goes to gv_labelled's copy of it:
#              this repository's releases of git-vendored below the
#              candidate, two of them ($LABELLED_VERSIONS) labelled `defect`
#              in its release-labels.json ($GV_LABELS).
#              `.vendored/install git-vendored --version $LABELLED_VERSION`
#              is refused through the handover: it exits non-zero, prints the
#              label and `fixed in $FIXED_IN`, and leaves `git status
#              --porcelain` unchanged. Then `.vendored/install git-vendored`
#              (latest) from the candidate, whose version is above every
#              release of the copy, installs nothing: it exits 0, prints the
#              never-goes-down warning naming $CANDIDATE, the resolved
#              version and $SOURCE_URL, and leaves git-vendored at $CANDIDATE
#              and `git status --porcelain` unchanged. Then, with its
#              manifest recording $BELOW_LABELLED (a release below the
#              labelled ones; the candidate's installer kept, so its own
#              resolution of latest is what runs), latest hands over to and
#              installs the version this script computes from the tags and
#              labels read through git (release-labels.json, as the installer
#              reads them; the newest git-vendored/vX.Y.Z no `defect` or
#              `eol` label rules out), never a labelled one: its version, its
#              .commit (the tag's) and the version reported.
#   override - VENDORED_OVERRIDES set to override git-vendored
#              ($SOURCE_URL:git-vendored) to the commit at the head of this
#              repository's main branch (read with `git ls-remote`). The
#              candidate's installer (git-vendored/templates/install), run
#              from the checkout (so no handover to an older installer),
#              refuses `git-vendored --pr` before changing anything, then
#              installs git-vendored at that commit: the manifest's version
#              and .commit are the sha, and the override line is printed.
#              Where that install writes another .vendored/install, the
#              candidate re-execs it (--post-install-only): the line,
#              printed before, must be flushed first or it is lost when
#              stdout is a file, as here (gv-de3f).
#   remove   - the candidate bootstrapped, $VENDOR_SPEC installed and
#              committed, then on branch chore/remove-$VENDOR_NAME
#              `.vendored/remove $VENDOR_NAME --force` (which names that
#              branch) and a commit: `.vendored/check --base <install
#              commit>` passes as on chore/remove-$VENDOR_NAME and fails as
#              on any other branch. Then, back on the starting branch with
#              $VENDOR_NAME installed, `.vendored/remove $VENDOR_NAME --pr`
#              against a scratch bare origin, gh (the pull request call,
#              the only part replaced) a stub: the pushed branch is one
#              commit on the install commit and passes `.vendored/check`
#              there, the call is gh pr create from the branch into the
#              starting branch with the write token, the checkout is back
#              on the starting branch and clean, and the (fake) token is
#              never printed.
#   registry - a repository-owned registry field may change in an ordinary
#              pull request (gv-8c5a): the candidate bootstrapped,
#              $VENDOR_SPEC installed at $INSTALL_VERSION and committed; on
#              branch owner/set-automerge a commit setting `"automerge":
#              true` in its .registry passes `.vendored/check --base <install
#              commit>` (run as on that branch); on owner/widen-allowed one
#              adding a pattern to its `allowed` fails it, naming the
#              registry and the field.
#   upgrade  - the update job's path through the package's own handover
#              (gv-27ec, gcd-ab12.3). The candidate is bootstrapped (its
#              registry names $SOURCE_URL and the package git-vendored),
#              $VENDOR_SPEC is installed at $INSTALL_VERSION (it sorts
#              before git-vendored and has an update), and
#              `.vendored/install all` runs with VENDORED_OVERRIDES setting
#              the package git-vendored of this repository
#              ($SOURCE_URL:git-vendored, so no other vendor of the
#              repository is overridden) to the commit under test (the
#              checkout's HEAD): the installed installer hands
#              over to git-vendored/templates/install at that commit of
#              this repository, which installs the package there.
#              git-vendored must end at that commit (version and .commit
#              the sha, .vendored/install this checkout's
#              git-vendored/templates/install), and the version reported
#              for it must be the manifest's.
#   unreadable - one unreadable vendor does not stop `all` (gv-b54a). The
#              candidate, bootstrapped as in `upgrade`, with
#              $VENDOR_SPEC at $INSTALL_VERSION (a real vendor with an
#              update) and $UNREADABLE_NAME, registered with a URL that
#              cannot be read ($UNREADABLE_URL). `.vendored/install all`
#              with the package overridden to the commit under test (as in
#              `upgrade`) must
#              exit non-zero, update git-vendored to that commit and
#              $VENDOR_NAME past $INSTALL_VERSION, and name
#              $UNREADABLE_NAME with the hint on marking a private vendor.
#   regenerate - an update regenerates git-cicd's workflows (gv-5bd7).
#              git-vendored $REGEN_FROM (the newest release whose jobs.json
#              differs from this commit's; the case asserts they differ) is
#              bootstrapped with its own install.sh from its tag, git-cicd
#              $REGEN_CICD, the release beside it, installed by it
#              (`.vendored/install $CICD_SPEC:git-cicd --version ...`) with a
#              config that includes git-vendored's shipped jobs, and the
#              workflows generated (by that release) and committed. The
#              update takes git-cicd from the candidate together with
#              git-vendored, as a repository updates the packages (gcd-d356:
#              a new git-vendored beside an older git-cicd is not supported;
#              from git-cicd 0.9.0 the shipped jobs.json names its `source`,
#              which an older git-cicd refuses): the candidate's installer,
#              run from the checkout (git-vendored/templates/install all),
#              with VENDORED_OVERRIDES ($REGEN_OVERRIDES) setting both
#              packages installed, git-vendored and git-cicd of
#              $SOURCE_URL, to the commit under test: it installs each at
#              that commit over its release, and runs the candidate's
#              `git-cicd generate` after the installs, saying that
#              $REGEN_WORKFLOW changed. The update is committed: that
#              workflow is in the commit, `git-cicd verify` (the
#              candidate's) passes and `.vendored/check` is clean on it as
#              on chore/install-vendors (the branch of an update of more
#              than one vendor).
#              The scratch's include line limits update-vendored to
#              $REGEN_LIMIT, the line git-vendored's README gives.
#   regenerate-old-limit - the same update (both packages to the commit
#              under test) from git-vendored $REGEN_OLD_FROM and git-cicd
#              $REGEN_OLD_CICD (the last whose update-vendored declares no
#              CICD_READ_TOKEN), for an adopter whose include
#              line limits update-vendored to $REGEN_OLD_LIMIT, the line
#              before 0.6.0 (README "Upgrading to 0.6.0"): the update
#              installs the commit under test and exits non-zero, with
#              git-cicd's refusal naming CICD_READ_TOKEN and the limit and
#              the installer's "could not be regenerated"; widening the
#              line to $REGEN_LIMIT and `git-cicd generate` then leave
#              `git-cicd verify` and `.vendored/check` passing.
#   regenerate-control - the same update (both packages to the commit under
#              test) with the regeneration switched off
#              (GIT_VENDORED_NO_REGENERATE=1, a test-only switch the
#              installer honours): the installer says it did not run, and
#              the candidate's `git-cicd verify` fails ("do not match"): what the
#              regenerate case passes is the regeneration's doing.
#   package, root, package-labelled, package-override, package-bare - the
#              vendors of a repository with packages (gv-38d8.5), each from a scratch vendor repository
#              the case builds with `git init` inside its scratch and reads
#              by its file:// URL (no network): packages a and b, each with
#              <p>/install.sh (installing with the helpers' fetch_file) and
#              tags <p>/v1.0.0, <p>/v1.1.0, and a root vendor beside them.
#              package: add of a (`<url>:a`), update, remove, manifests and
#              `.vendored/check` after each; root: the same for the root
#              vendor (`<url>`); package-labelled: a/v1.1.0
#              labelled `defect` in release-labels.json is refused for a
#              only (b and the root install 1.1.0); package-override:
#              VENDORED_OVERRIDES keyed by the repository's URL installs a
#              and b at one commit; package-bare: `<url>` of a repository
#              with packages only fails listing `<url>:a` and `<url>:b`.
#              Each is described at its function below.
#   refused-header - a placeholder token's Authorization header refused by
#              a stand-in for a session's git proxy, and git's own
#              credentials used instead (gcd-2354.1); described at its
#              function below.
#   manifest-drop - workflows the repository deleted are dropped from
#              git-vendored's manifest by a plain install, not installed
#              again (gcd-2354.2); described at its function below.
#   registry-protected - medici's registry for git-vendored (.github/**)
#              gets git-vendored's declared `protected` from an update
#              (gcd-2354.5); described at its function below.
#   current  - `.vendored/install all` in a repository with the three
#              packages up to date changes nothing; described at its
#              function below.
#   workspace - the shipped job update-vendored-workspace (gcd-f993.2) run
#              against scratch repositories through git (file:// URLs, no
#              network). The candidate bootstrapped, its installed
#              .vendored/pkg/git-vendored/update-vendored-workspace is
#              checked (installed, executable, in the manifest). Under the
#              scratch's .git/: a source `tool` tagged v1.0.0, v1.1.0 and
#              v1.2.0, v1.2.0 labelled `defect` in its release-labels.json;
#              repo-behind with tool 1.0.0 installed (its .version and a
#              .registry naming the source), repo-current with tool 1.1.0
#              (the newest unlabelled release); and the workspace's own
#              origin, with no vendor. The scratch is the workspace: its
#              git-cicd.workspace.json names repo-behind and repo-current.
#              GIT_CICD is a stand-in that hands `workspace list` to this
#              checkout's real git-cicd/git-cicd and records `start`
#              (nothing is started). In mode outdated (the default) it exits
#              0 and starts only repo-behind, with --input vendor=all, said
#              behind 1.1.0, and v1.2.0 is never the target; in mode
#              everywhere it starts both (and the workspace itself, without
#              --repo).
#
# Names, each proved on the real path by the cases above:
#   VENDORED_OVERRIDES honoured         - override, package-override (and
#                                         upgrade, unreadable, regenerate)
#   release-labels.json read            - package-labelled, labelled
#
# The cases run once with no token (GH_TOKEN, GITHUB_TOKEN, CICD_READ_TOKEN,
# CICD_WRITE_TOKEN and VENDOR_PAT unset), then, when the job's declared
# CICD_WRITE_TOKEN is non-empty, once more, each in a fresh scratch, with
# GH_TOKEN set from it (the token update-vendored hands .vendored/install):
# every case but those that read nothing the token changes (package, root,
# package-labelled, package-override, package-bare, refused-header and
# workspace: ANONYMOUS_ONLY, below, says why), which the token run names
# and leaves out. A pull request from a fork has no secret: then only the
# anonymous run happens, and the step says so. Each case prints its seconds
# in each run (`check-install: time: <run> run, case <case>: <N>s`), and
# each run its total. No token is printed (no set -x; it is only
# ever in the environment). No pull request is opened, nothing is pushed
# (but to the remove case's scratch origin), no real gh (the remove case's
# is a stub), no platform API call.
set -euo pipefail

# The real vendor: the package git-semver of this repository, at two of its
# releases (the tags git-semver/v0.7.3 and git-semver/v0.7.4).
VENDOR_SPEC="mangimangi/git-cicd:git-semver"
VENDOR_NAME="git-semver"
INSTALL_VERSION="0.7.3"
UPDATE_VERSION="0.7.4"
# This repository: the candidate is its package git-vendored, and its
# releases (the tags git-vendored/vX.Y.Z) are the released git-vendored.
SOURCE_URL="https://github.com/mangimangi/git-cicd.git"
PACKAGE="git-vendored"
# labelled: the releases $GV_LABELS labels `defect`, the one asked for by
# version, and the release below them, the installed version latest is
# resolved from (an update to latest never goes down a version, so it cannot
# start from the candidate).
LABELLED_VERSIONS="0.7.2 0.7.3"
LABELLED_VERSION="0.7.3"
FIXED_IN="0.7.6"
BELOW_LABELLED="0.7.1"
# Never printed by the candidate: it reads labels itself.
NOT_CONSULTED="labels were not consulted"
GV_MANIFEST=".vendored/manifests/git-vendored"
# The workflows the bootstrap installs into a repository without git-cicd
# jobs for them (manifest-drop deletes them).
GV_WORKFLOWS=(.github/workflows/install-vendored.yml
              .github/workflows/check-vendor.yml)
# What the bootstrap installs for git-cicd to include (gv-2792): the three
# step scripts, then the jobs file.
WORKSPACE_STEP=".vendored/pkg/git-vendored/update-vendored-workspace"
SHIPPED=(.vendored/pkg/git-vendored/update-vendored.sh
         .vendored/pkg/git-vendored/remove-vendored.sh
         "$WORKSPACE_STEP"
         .vendored/pkg/git-vendored/jobs.json)
# A vendor whose repository does not exist: reading it fails as reading a
# private one without its token does ("not found").
UNREADABLE_NAME="no-such-vendor"
UNREADABLE_URL="https://github.com/mangimangi/git-cicd-check-install-no-such-repo.git"
# remove --pr: the write token it is given (fake: the push goes to a scratch
# bare origin, the pull request call to a stub) and the URL the stub answers.
FAKE_WRITE_TOKEN="check-install-fake-write-token"
FAKE_PR_URL="https://check-install.invalid/o/r/pull/1"
# regenerate: the newest git-vendored release whose shipped jobs.json differs
# from this commit's (0.7.2 names no `source`), and the git-cicd released
# beside it; regenerate-old-limit: the newest whose update-vendored declares
# no CICD_READ_TOKEN, and its git-cicd. All are tags of $SOURCE_URL. The
# workflow is generated from that jobs file. The update overrides both
# packages to the commit under test (REGEN_OVERRIDES, below).
REGEN_FROM="0.7.2"
REGEN_CICD="0.8.2"
REGEN_OLD_FROM="0.5.2"
REGEN_OLD_CICD="0.7.0"
CICD_SPEC="mangimangi/git-cicd"
CICD_PACKAGE="git-cicd"
CICD=".vendored/pkg/git-cicd/git-cicd"
REGEN_WORKFLOW=".github/workflows/git-cicd-manual-update-vendored.yml"
# update-vendored's include-line limit: the line the README gives, and the
# one before 0.6.0 (regenerate-old-limit).
REGEN_LIMIT='["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]'
REGEN_OLD_LIMIT='["CICD_WRITE_TOKEN"]'
# refused-header: the placeholder a session's token variables hold, and the
# credential its git proxy takes (git's credential helper gives it).
PLACEHOLDER="check-install-placeholder-token"
PROXY_USER="check-install-proxy"
PROXY_PASSWORD="check-install-proxy-credential"

CHECKOUT="$(pwd)"
PACKAGE_DIR="$CHECKOUT/$PACKAGE"
CANDIDATE="$(cat "$PACKAGE_DIR/VERSION")"
TOKEN="${CICD_WRITE_TOKEN:-}"
CHECKOUT_HEAD="$(git -C "$CHECKOUT" rev-parse HEAD)"
# The regenerate cases' update: git-vendored and git-cicd of this repository
# to the commit under test, together (gcd-d356).
REGEN_OVERRIDES="$SOURCE_URL:$PACKAGE=$CHECKOUT_HEAD,$SOURCE_URL:$CICD_PACKAGE=$CHECKOUT_HEAD"
unset GH_TOKEN GITHUB_TOKEN CICD_READ_TOKEN CICD_WRITE_TOKEN VENDOR_PAT

SCRATCHES=()
cleanup() {
    local dir
    for dir in "${SCRATCHES[@]+"${SCRATCHES[@]}"}"; do
        rm -rf "$dir"
    done
}
trap cleanup EXIT

fail() {
    echo "::error::check-install: $*" >&2
    exit 1
}

commit() {
    git add -A
    git -c user.name=check-install -c user.email=check-install@invalid \
        -c commit.gpgsign=false commit -q -m "$1"
}

# copy_extraheaders <scratch>: the checkout's local http.*.extraheader
# entries, added to the scratch's local config. Values are not printed.
copy_extraheaders() {
    local scratch="$1" entries key value count=0
    entries="$(git -C "$CHECKOUT" config --local --get-regexp \
        '^http\..*extraheader$' 2>/dev/null || true)"
    while read -r key value; do
        [ -n "$key" ] || continue
        git -C "$scratch" config --local --add "$key" "$value"
        count=$((count + 1))
    done <<< "$entries"
    echo "check-install: copied $count http extraheader entr$([ "$count" = 1 ] && echo y || echo ies) from the checkout"
}

# check_installed <version>: the vendor's manifests after an install.
check_installed() {
    local want="$1" manifest=".vendored/manifests/$VENDOR_NAME" have file
    [ -f "$manifest.version" ] || fail "$manifest.version is missing"
    have="$(cat "$manifest.version")"
    [ "$have" = "$want" ] || fail "$VENDOR_NAME is at $have, expected $want"
    [ -s "$manifest.commit" ] || fail "$manifest.commit is not set"
    [ -f "$manifest.files" ] || fail "$manifest.files is missing"
    while IFS= read -r file; do
        [ -z "$file" ] || [ -e "$file" ] || fail "$file (in $manifest.files) is missing"
    done < "$manifest.files"
    echo "check-install: $VENDOR_NAME $want installed, manifests complete"
}

# run_logged <log> <cmd...>: run a command, its output shown and kept in
# <log>; its exit status is returned.
run_logged() {
    local log="$1" status
    shift
    set +e
    "$@" > "$log" 2>&1
    status=$?
    set -e
    cat "$log"
    return "$status"
}

# expect_in <log> <text>: <text> was printed.
expect_in() {
    grep -qF -- "$2" "$1" || fail "expected in the output: $2"
}

# expect_not_in <log> <text>: <text> was not printed.
expect_not_in() {
    ! grep -qF -- "$2" "$1" || fail "not expected in the output: $2"
}

bootstrap() {
    git init -q .
    copy_extraheaders "$PWD"
    VENDOR_CHECKOUT="$CHECKOUT" bash "$PACKAGE_DIR/install.sh" "$CANDIDATE"
    check_shipped
    check_registry "$SOURCE_URL" "$PACKAGE"
    [ "$(cat "$GV_MANIFEST.commit" 2>/dev/null || true)" = "$CHECKOUT_HEAD" ] \
        || fail "git-vendored's commit is '$(cat "$GV_MANIFEST.commit" 2>/dev/null || true)', expected the checkout's HEAD $CHECKOUT_HEAD"
    commit "bootstrap git-vendored $CANDIDATE"
}

# check_registry <repo> [package]: git-vendored's registry names <repo>
# (as git-vendored compares them: owner/repo is its github.com URL) and
# <package> (none when not given).
check_registry() {
    python3 - "$GV_MANIFEST.registry" "$1" "${2:-}" <<'PY' \
        || fail "$GV_MANIFEST.registry does not name $1${2:+ and the package $2}"
import json, sys
try:
    registry = json.load(open(sys.argv[1]))
except (OSError, ValueError):
    sys.exit(1)
def url(repo):
    repo = str(repo or "")
    if "://" not in repo and ":" not in repo and repo.count("/") == 1:
        return f"https://github.com/{repo}.git"
    return repo
sys.exit(0 if (url(registry.get("repo")), registry.get("package") or "")
         == (url(sys.argv[2]), sys.argv[3]) else 1)
PY
}

# check_shipped: the git-cicd jobs git-vendored ships and their step scripts
# are installed (the scripts executable) and listed in its manifest.
check_shipped() {
    local f
    for f in "${SHIPPED[@]}"; do
        [ -f "$f" ] || fail "the bootstrap did not install $f"
        grep -qxF -- "$f" "$GV_MANIFEST.files" 2>/dev/null \
            || fail "$f is not listed in $GV_MANIFEST.files"
    done
    for f in "${SHIPPED[@]:0:3}"; do
        [ -x "$f" ] || fail "the bootstrap installed $f not executable"
    done
}

# package_tag_commit <tag>: the commit tag <tag> of this repository names.
package_tag_commit() {
    local line
    line="$(git ls-remote --tags "$SOURCE_URL" "refs/tags/$1^{}" "refs/tags/$1" | tail -n 1)"
    echo "${line%%[[:space:]]*}"
}

# version_below <a> <b>: X.Y.Z <a> is lower than <b>.
version_below() {
    python3 -c 'import sys; v = [tuple(map(int, a.split("."))) for a in sys.argv[1:]]; sys.exit(0 if v[0] < v[1] else 1)' "$1" "$2"
}

# released_gv [labels.json]: the newest git-vendored/vX.Y.Z tag of
# $SOURCE_URL (X.Y.Z) that no `defect` or `eol` label of the file rules out,
# or nothing.
released_gv() {
    git ls-remote --tags --refs "$SOURCE_URL" | python3 -c '
import json, re, sys
labels = json.load(open(sys.argv[1])).get("versions", {}) if sys.argv[1:] else {}
found = []
for line in sys.stdin:
    m = re.fullmatch(r"\S+\s+refs/tags/(git-vendored/v(\d+)\.(\d+)\.(\d+))", line.strip())
    if m and not any(isinstance(l, dict) and l.get("name") in ("defect", "eol")
                     for l in labels.get(m.group(1), [])):
        found.append(tuple(map(int, m.groups()[1:])))
print(".".join(map(str, max(found))) if found else "")
' "$@"
}

# gv_labelled: $GV_LABELLED, a bare copy of $SOURCE_URL (its tags, its
# default branch as main) as it is before the candidate's release and with
# releases labelled: the git-vendored/vX.Y.Z tags not below the candidate are
# left out (so the candidate is above every release also where its version is
# released already), and main has one commit more, release-labels.json with
# $GV_LABELS. This repository labels no release, so the case builds the
# labelled source itself (rule 13). The commit is made with git's plumbing
# (no work tree). gv_reads is the environment that sends every read of
# $SOURCE_URL there.
GV_LABELLED=".git/gv-labelled.git"
GV_LABELS='{"format": 1, "versions": {"git-vendored/v0.7.2": [{"name": "defect", "reason": "check-install label", "date": "2026-12-23", "commit": "0000000000000000000000000000000000000000", "fixed_in": "0.7.6"}], "git-vendored/v0.7.3": [{"name": "defect", "reason": "check-install label", "date": "2026-12-23", "commit": "0000000000000000000000000000000000000000", "fixed_in": "0.7.6"}]}}'
gv_labelled() {
    local blob tree head tag
    git init -q --bare "$GV_LABELLED"
    git -C "$GV_LABELLED" fetch -q "$SOURCE_URL" '+refs/tags/*:refs/tags/*' \
        '+HEAD:refs/heads/main' || fail "cannot fetch $SOURCE_URL"
    git -C "$GV_LABELLED" symbolic-ref HEAD refs/heads/main
    for tag in $(git -C "$GV_LABELLED" tag -l "$PACKAGE/v*"); do
        version_below "${tag#"$PACKAGE/v"}" "$CANDIDATE" \
            || git -C "$GV_LABELLED" update-ref -d "refs/tags/$tag"
    done
    printf '%s\n' "$GV_LABELS" > "$GV_LABELLED.labels"
    blob="$(git -C "$GV_LABELLED" hash-object -w --stdin < "$GV_LABELLED.labels")"
    git -C "$GV_LABELLED" ls-tree main > "$GV_LABELLED.tree"
    sed -i '/\trelease-labels\.json$/d' "$GV_LABELLED.tree"
    printf '100644 blob %s\trelease-labels.json\n' "$blob" >> "$GV_LABELLED.tree"
    tree="$(git -C "$GV_LABELLED" mktree < "$GV_LABELLED.tree")"
    head="$(git -C "$GV_LABELLED" -c user.name=check-install \
        -c user.email=check-install@invalid commit-tree "$tree" -p main \
        -m "release-labels.json")"
    git -C "$GV_LABELLED" update-ref refs/heads/main "$head"
}
gv_reads() {
    export GIT_CONFIG_COUNT=1
    export GIT_CONFIG_KEY_0="url.file://$PWD/$GV_LABELLED.insteadOf"
    export GIT_CONFIG_VALUE_0="$SOURCE_URL"
}

# expected_latest: the newest git-vendored/vX.Y.Z of $SOURCE_URL no `defect`
# or `eol` label in its release-labels.json (read from its default branch
# through git, as the installer reads it) rules out (X.Y.Z).
expected_latest() {
    local dir=".git/gv-labels"
    rm -rf "$dir"
    git init -q "$dir"
    git -C "$dir" fetch -q --depth 1 "$SOURCE_URL" HEAD \
        || fail "cannot fetch the default branch of $SOURCE_URL"
    git -C "$dir" show FETCH_HEAD:release-labels.json > "$dir.json" \
        || fail "no release-labels.json on the default branch of $SOURCE_URL"
    released_gv "$dir.json"
}

# bootstrap_release <version>: git-vendored <version> as released from this
# repository (its tag git-vendored/v<version>), installed with its own
# install.sh, which registers it as the package.
bootstrap_release() {
    local version="$1" release=".git/gv-release"
    git init -q .
    copy_extraheaders "$PWD"
    git clone -q --depth 1 --branch "$PACKAGE/v$version" -c advice.detachedHead=false \
        "$SOURCE_URL" "$release" || fail "cannot clone $PACKAGE/v$version"
    VENDOR_CHECKOUT="$PWD/$release" bash "$release/$PACKAGE/install.sh" "$version"
    rm -rf "$release"
    check_registry "$SOURCE_URL" "$PACKAGE"
    [ "$(cat "$GV_MANIFEST.version")" = "$version" ] \
        || fail "git-vendored is not at $version after its bootstrap"
    commit "bootstrap git-vendored $version"
}

# reported_version <log>: the new_version the installer printed for
# git-vendored (results=<json> for several vendors, else key=value lines).
reported_version() {
    python3 -c '
import json, sys
lines = open(sys.argv[1]).read().splitlines()
found, vendor = "", None
for line in lines:
    key, _, value = line.partition("=")
    if key == "results":
        for r in json.loads(value):
            if r.get("vendor") == "git-vendored":
                found = str(r.get("new_version"))
    elif key == "vendor":
        vendor = value
    elif key == "new_version" and vendor == "git-vendored":
        found = value
print(found)
' "$1"
}

# expect_gv <version> <commit> <log>: git-vendored's manifests, and the
# version reported for it, after an update that changed it (results= lists
# only changed vendors, and in each case that asks git-vendored changes).
expect_gv() {
    local have
    have="$(cat "$GV_MANIFEST.version" 2>/dev/null || true)"
    [ "$have" = "$1" ] || fail "git-vendored is at '$have', expected $1"
    have="$(cat "$GV_MANIFEST.commit" 2>/dev/null || true)"
    [ "$have" = "$2" ] || fail "git-vendored's commit is '$have', expected $2"
    have="$(reported_version "$3")"
    [ "$have" = "$1" ] || fail "git-vendored was reported at '$have', its manifest says $1"
}

case_install() {
    local base log="$SCRATCH_LOG"
    bootstrap
    run_logged "$log" python3 .vendored/install "$VENDOR_SPEC" --version "$INSTALL_VERSION" \
        || fail "install of $VENDOR_SPEC $INSTALL_VERSION failed"
    expect_not_in "$log" "$NOT_CONSULTED"
    check_installed "$INSTALL_VERSION"
    commit "install $VENDOR_NAME $INSTALL_VERSION"
    base="$(git rev-parse HEAD)"
    python3 .vendored/install "$VENDOR_NAME" --version "$UPDATE_VERSION"
    check_installed "$UPDATE_VERSION"
    commit "update $VENDOR_NAME $UPDATE_VERSION"
    CICD_SOURCE_BRANCH="chore/install-$VENDOR_NAME" \
        GITHUB_HEAD_REF="chore/install-$VENDOR_NAME" \
        python3 .vendored/check --base "$base"
}

case_labelled() {
    local before have want log="$SCRATCH_LOG"
    bootstrap
    gv_labelled
    gv_reads
    before="$(git status --porcelain)"
    if run_logged "$log" python3 .vendored/install git-vendored --version "$LABELLED_VERSION"; then
        fail "git-vendored $LABELLED_VERSION (labelled) was not refused"
    fi
    expect_in "$log" "defect: "
    expect_in "$log" "fixed in $FIXED_IN"
    [ "$(git status --porcelain)" = "$before" ] \
        || fail "the refused install changed the working tree"
    echo "check-install: git-vendored $LABELLED_VERSION refused, nothing changed"
    want="$(expected_latest)"
    [ -n "$want" ] || fail "no release of $SOURCE_URL below $CANDIDATE is free of labels"
    run_logged "$log" python3 .vendored/install git-vendored \
        || fail "latest from the candidate $CANDIDATE failed"
    expect_in "$log" "::warning::git-vendored: installed $CANDIDATE, latest of $SOURCE_URL is $PACKAGE/v$want ($want)"
    expect_in "$log" "an update to latest never goes down a version"
    have="$(cat .vendored/manifests/git-vendored.version)"
    [ "$have" = "$CANDIDATE" ] \
        || fail "latest took git-vendored from $CANDIDATE down to $have"
    [ "$(git status --porcelain)" = "$before" ] \
        || fail "latest below the candidate changed the working tree"
    echo "check-install: latest ($want) below the candidate $CANDIDATE installed nothing"
    echo "$BELOW_LABELLED" > .vendored/manifests/git-vendored.version
    commit "git-vendored's manifest records $BELOW_LABELLED"
    run_logged "$log" python3 .vendored/install git-vendored \
        || fail "latest from $BELOW_LABELLED failed"
    expect_not_in "$log" "never goes down a version"
    have="$(cat .vendored/manifests/git-vendored.version)"
    [[ " $LABELLED_VERSIONS " != *" $have "* ]] \
        || fail "latest installed the labelled git-vendored $have"
    [ "$have" = "$want" ] || fail "git-vendored is at $have, its tags and labels give $want"
    expect_gv "$want" "$(package_tag_commit "$PACKAGE/v$want")" "$log"
    echo "check-install: latest git-vendored is $have, past the labelled releases"
}

case_override() {
    local sha before have log="$SCRATCH_LOG"
    bootstrap
    sha="$(git ls-remote "$SOURCE_URL" refs/heads/main)"
    sha="${sha%%[[:space:]]*}"
    [ -n "$sha" ] || fail "cannot read the head of $SOURCE_URL main"
    export VENDORED_OVERRIDES="$SOURCE_URL:$PACKAGE=$sha"
    before="$(git status --porcelain)"
    if run_logged "$log" python3 "$PACKAGE_DIR/templates/install" git-vendored --pr; then
        fail "--pr under an override was not refused"
    fi
    expect_in "$log" "--pr is refused while VENDORED_OVERRIDES is set"
    [ "$(git status --porcelain)" = "$before" ] \
        || fail "the refused --pr changed the working tree"
    run_logged "$log" python3 "$PACKAGE_DIR/templates/install" git-vendored \
        || fail "install of git-vendored at the override failed"
    unset VENDORED_OVERRIDES
    expect_in "$log" "installing override $sha ($sha)"
    have="$(cat .vendored/manifests/git-vendored.version)"
    [ "$have" = "$sha" ] || fail "git-vendored's version is $have, expected the override $sha"
    have="$(cat .vendored/manifests/git-vendored.commit)"
    [ "$have" = "$sha" ] || fail "git-vendored's commit is $have, expected $sha"
    echo "check-install: git-vendored installed at override $sha"
}

case_remove() {
    local base start log="$SCRATCH_LOG" branch="chore/remove-$VENDOR_NAME"
    bootstrap
    start="$(git symbolic-ref --short HEAD)"
    python3 .vendored/install "$VENDOR_SPEC" --version "$INSTALL_VERSION"
    check_installed "$INSTALL_VERSION"
    commit "install $VENDOR_NAME $INSTALL_VERSION"
    base="$(git rev-parse HEAD)"
    git checkout -q -b "$branch"
    run_logged "$log" python3 .vendored/remove "$VENDOR_NAME" --force \
        || fail ".vendored/remove $VENDOR_NAME failed"
    expect_in "$log" "$branch"
    [ ! -e ".vendored/manifests/$VENDOR_NAME.files" ] \
        || fail "$VENDOR_NAME's manifest is still there after its removal"
    commit "remove $VENDOR_NAME"
    CICD_SOURCE_BRANCH="$branch" GITHUB_HEAD_REF="$branch" \
        run_logged "$log" python3 .vendored/check --base "$base" \
        || fail "the removal of $VENDOR_NAME on $branch failed the vendor check"
    if CICD_SOURCE_BRANCH="chore/not-a-removal" GITHUB_HEAD_REF="chore/not-a-removal" \
        run_logged "$log" python3 .vendored/check --base "$base"; then
        fail "the removal of $VENDOR_NAME passed the vendor check on another branch"
    fi
    echo "check-install: $VENDOR_NAME removed on $branch, the vendor check passed there and only there"
    remove_with_pr "$start" "$base" "$branch"
}

# remove_with_pr <start> <base> <branch>: back on <start> with the vendor
# installed, `.vendored/remove $VENDOR_NAME --pr` against a scratch bare
# origin, with gh (the pull request call) replaced by a stub that records
# its arguments: nothing else is replaced. The pushed branch holds one
# commit on <base>, the call is into <start>, the checkout is back on <start>
# and clean, the fake write token is never printed, and the pushed branch
# passes .vendored/check.
remove_with_pr() {
    local start="$1" base="$2" branch="$3" log="$SCRATCH_LOG"
    local origin="$PWD/.git/check-install-origin.git" bin="$PWD/.git/check-install-bin"
    local gh_log="$PWD/.git/check-install-gh.log" now
    git checkout -q -f "$start"
    git branch -q -D "$branch"
    git init -q --bare "$origin"
    git remote add origin "$origin"
    git push -q origin "$start"
    mkdir -p "$bin"
    cat > "$bin/gh" <<GH
#!/bin/bash
printf '%s\n' "\$@" > "$gh_log"
[ "\${GH_TOKEN:-}" = "$FAKE_WRITE_TOKEN" ] && echo "GH_TOKEN=the write token" >> "$gh_log"
echo "$FAKE_PR_URL"
GH
    chmod +x "$bin/gh"
    PATH="$bin:$PATH" CICD_WRITE_TOKEN="$FAKE_WRITE_TOKEN" \
        run_logged "$log" python3 .vendored/remove "$VENDOR_NAME" --pr \
        || fail ".vendored/remove $VENDOR_NAME --pr failed"
    expect_in "$log" "Created PR: $FAKE_PR_URL"
    expect_not_in "$log" "$FAKE_WRITE_TOKEN"
    [ -f "$gh_log" ] || fail ".vendored/remove --pr made no pull request call"
    grep -qx -- "pr" "$gh_log" && grep -qx -- "create" "$gh_log" \
        || fail "the pull request call was not gh pr create"
    grep -A1 -x -- "--base" "$gh_log" | tail -n1 | grep -qx -- "$start" \
        || fail "the pull request is not into $start"
    grep -A1 -x -- "--head" "$gh_log" | tail -n1 | grep -qx -- "$branch" \
        || fail "the pull request is not from $branch"
    grep -qx "GH_TOKEN=the write token" "$gh_log" \
        || fail "the pull request call was not made with the write token"
    now="$(git symbolic-ref --short HEAD)"
    [ "$now" = "$start" ] || fail ".vendored/remove --pr left the checkout on '$now', not $start"
    [ -z "$(git status --porcelain)" ] || fail ".vendored/remove --pr left the working tree changed"
    [ "$(git --git-dir "$origin" rev-parse "refs/heads/$branch~1")" = "$base" ] \
        || fail "the pushed $branch is not one commit on $start"
    git fetch -q origin "$branch"
    git checkout -q --detach FETCH_HEAD
    [ ! -e ".vendored/manifests/$VENDOR_NAME.files" ] \
        || fail "$VENDOR_NAME's manifest is still on the pushed $branch"
    CICD_SOURCE_BRANCH="$branch" GITHUB_HEAD_REF="$branch" \
        run_logged "$log" python3 .vendored/check --base "$base" \
        || fail "the pushed $branch failed the vendor check"
    echo "check-install: .vendored/remove $VENDOR_NAME --pr pushed $branch to a scratch origin (one commit, the vendor check passes), proposed it into $start, back on $start"
}

# set_registry_field <vendor> <field> <python expression of the value, with
# the field's current value as `old`>: rewrites the vendor's .registry.
set_registry_field() {
    python3 -c '
import json, sys
path = ".vendored/manifests/%s.registry" % sys.argv[1]
registry = json.load(open(path))
old = registry.get(sys.argv[2])
registry[sys.argv[2]] = eval(sys.argv[3])
open(path, "w").write(json.dumps(registry, indent=2) + "\n")
' "$@"
}

case_registry() {
    local base start log="$SCRATCH_LOG"
    bootstrap
    start="$(git symbolic-ref --short HEAD)"
    python3 .vendored/install "$VENDOR_SPEC" --version "$INSTALL_VERSION" \
        || fail "install of $VENDOR_SPEC $INSTALL_VERSION failed"
    [ -f ".vendored/manifests/$VENDOR_NAME.registry" ] \
        || fail "$VENDOR_NAME has no .registry after its install"
    commit "install $VENDOR_NAME $INSTALL_VERSION"
    base="$(git rev-parse HEAD)"
    git checkout -q -b owner/set-automerge
    set_registry_field "$VENDOR_NAME" automerge True
    commit "set automerge"
    CICD_SOURCE_BRANCH=owner/set-automerge GITHUB_HEAD_REF=owner/set-automerge \
        run_logged "$log" python3 .vendored/check --base "$base" \
        || fail "setting automerge in $VENDOR_NAME's registry failed the vendor check"
    git checkout -q "$start"
    git checkout -q -b owner/widen-allowed
    set_registry_field "$VENDOR_NAME" allowed '(old or []) + ["widened/**"]'
    commit "widen allowed"
    if CICD_SOURCE_BRANCH=owner/widen-allowed GITHUB_HEAD_REF=owner/widen-allowed \
        run_logged "$log" python3 .vendored/check --base "$base"; then
        fail "widening allowed in $VENDOR_NAME's registry passed the vendor check"
    fi
    expect_in "$log" ".vendored/manifests/$VENDOR_NAME.registry changes vendor-owned field: allowed"
    echo "check-install: $VENDOR_NAME's registry: automerge may change on an ordinary branch, allowed may not"
}

case_upgrade() {
    local sha log="$SCRATCH_LOG"
    bootstrap
    python3 .vendored/install "$VENDOR_SPEC" --version "$INSTALL_VERSION"
    check_installed "$INSTALL_VERSION"
    commit "install $VENDOR_NAME $INSTALL_VERSION"
    sha="$CHECKOUT_HEAD"
    VENDORED_OVERRIDES="$SOURCE_URL:$PACKAGE=$sha" run_logged "$log" python3 .vendored/install all \
        || fail "all from git-vendored $CANDIDATE to $sha failed"
    expect_in "$log" "handing over to override $sha ($sha)"
    expect_gv "$sha" "$sha" "$log"
    cmp -s .vendored/install "$PACKAGE_DIR/templates/install" \
        || fail ".vendored/install is not the installer under test"
    check_registry "$SOURCE_URL" "$PACKAGE"
    echo "check-install: all from the bootstrapped package git-vendored $CANDIDATE handed over within $SOURCE_URL and ended at $sha"
}

case_unreadable() {
    local sha have log="$SCRATCH_LOG"
    bootstrap
    python3 .vendored/install "$VENDOR_SPEC" --version "$INSTALL_VERSION"
    check_installed "$INSTALL_VERSION"
    mkdir -p .vendored/configs .vendored/manifests
    echo '{}' > ".vendored/configs/$UNREADABLE_NAME.json"
    printf '{"repo": "%s", "install_branch": "chore/install-%s", "protected": [".vendored/pkg/%s/**"]}\n' \
        "$UNREADABLE_URL" "$UNREADABLE_NAME" "$UNREADABLE_NAME" \
        > ".vendored/manifests/$UNREADABLE_NAME.registry"
    commit "install $VENDOR_NAME $INSTALL_VERSION, register $UNREADABLE_NAME"
    sha="$CHECKOUT_HEAD"
    if VENDORED_OVERRIDES="$SOURCE_URL:$PACKAGE=$sha" run_logged "$log" python3 .vendored/install all; then
        fail "all with the unreadable $UNREADABLE_NAME exited 0"
    fi
    expect_in "$log" "::error::$UNREADABLE_NAME could not be read"
    expect_in "$log" "$UNREADABLE_NAME: a \"not found\" answer usually means a private repository"
    expect_gv "$sha" "$sha" "$log"
    have="$(cat ".vendored/manifests/$VENDOR_NAME.version" 2>/dev/null || true)"
    [ -n "$have" ] && [ "$have" != "$INSTALL_VERSION" ] \
        || fail "$VENDOR_NAME was not updated past $INSTALL_VERSION (it is at '$have')"
    check_installed "$have"
    echo "check-install: all went past the unreadable $UNREADABLE_NAME: $VENDOR_NAME $have and git-vendored $sha installed, the run failed naming it"
}

# regen_config <update-vendored's secrets>: the scratch's git-cicd config,
# including git-vendored's shipped jobs with that limit on update-vendored.
regen_config() {
    cat > .vendored/configs/git-cicd.json <<JSON
{
  "jobs": {},
  "needs_nothing": [],
  "include": [{
    "path": ".vendored/pkg/git-vendored/jobs.json",
    "jobs": {
      "update-vendored": {"secrets": $1},
      "remove-vendored": {"secrets": ["CICD_WRITE_TOKEN"]}
    }
  }]
}
JSON
}

# expect_cicd <sha>: git-cicd, updated with git-vendored, is the package at
# the commit under test (its manifest's version and .commit), so the
# generate and verify that follow are the candidate's.
expect_cicd() {
    local have
    have="$(cat .vendored/manifests/git-cicd.version 2>/dev/null || true)"
    [ "$have" = "$1" ] || fail "git-cicd is at '$have', expected the commit under test $1"
    have="$(cat .vendored/manifests/git-cicd.commit 2>/dev/null || true)"
    [ "$have" = "$1" ] || fail "git-cicd's .commit is '$have', expected $1"
}

# regen_setup <git-vendored version> <git-cicd version> <update-vendored's
# secrets>: that release of git-vendored bootstrapped, git-cicd installed by
# it at the release beside it, with a config including git-vendored's shipped
# jobs (as this repository's own includes them; update-vendored limited to
# the secrets given), its workflows generated, all committed.
regen_setup() {
    bootstrap_release "$1"
    ! cmp -s .vendored/pkg/git-vendored/jobs.json "$PACKAGE_DIR/templates/jobs.json" \
        || fail "git-vendored $1 ships the jobs.json of the commit under test: nothing to regenerate"
    python3 .vendored/install "$CICD_SPEC:$CICD_PACKAGE" --version "$2" \
        || fail "install of the released git-cicd $2 failed"
    [ -x "$CICD" ] || fail "the git-cicd install left no $CICD"
    regen_config "$3"
    "$CICD" generate || fail "git-cicd generate failed on the scratch's config"
    [ -f "$REGEN_WORKFLOW" ] || fail "git-cicd generate wrote no $REGEN_WORKFLOW"
    "$CICD" verify || fail "git-cicd verify failed right after generate"
    commit "install git-cicd $2, include git-vendored's jobs"
}

case_regenerate() {
    local base sha log="$SCRATCH_LOG"
    regen_setup "$REGEN_FROM" "$REGEN_CICD" "$REGEN_LIMIT"
    base="$(git rev-parse HEAD)"
    sha="$CHECKOUT_HEAD"
    VENDORED_OVERRIDES="$REGEN_OVERRIDES" run_logged "$log" \
        python3 "$PACKAGE_DIR/templates/install" all \
        || fail "all from git-vendored $REGEN_FROM to $sha failed"
    expect_in "$log" "git-vendored: installing override $sha ($sha)"
    expect_in "$log" "git-cicd: installing override $sha ($sha)"
    expect_gv "$sha" "$sha" "$log"
    expect_cicd "$sha"
    grep -F "git-cicd generate: workflows changed:" "$log" | grep -qF -- "$REGEN_WORKFLOW" \
        || fail "the update did not say that git-cicd generate changed $REGEN_WORKFLOW"
    commit "update git-vendored to $sha"
    git show --name-only --format= HEAD | grep -qxF -- "$REGEN_WORKFLOW" \
        || fail "$REGEN_WORKFLOW is not in the update's commit"
    run_logged "$log" "$CICD" verify \
        || fail "git-cicd verify fails after the update"
    CICD_SOURCE_BRANCH="chore/install-vendors" \
        GITHUB_HEAD_REF="chore/install-vendors" \
        run_logged "$log" python3 .vendored/check --base "$base" \
        || fail "the vendor check fails on the update's commit"
    echo "check-install: all from git-vendored $REGEN_FROM to $sha regenerated $REGEN_WORKFLOW in the update's commit; git-cicd verify and the vendor check pass"
}

# regenerate-old-limit: what an adopter whose include line limits
# update-vendored to CICD_WRITE_TOKEN alone (the line before 0.6.0) sees
# when it updates to the commit under test (README "Upgrading to 0.6.0").
case_regenerate_old_limit() {
    local base sha log="$SCRATCH_LOG"
    grep -qF '"CICD_READ_TOKEN"' "$PACKAGE_DIR/templates/jobs.json" \
        || fail "the commit under test's jobs.json declares no CICD_READ_TOKEN: the old limit shows nothing"
    regen_setup "$REGEN_OLD_FROM" "$REGEN_OLD_CICD" "$REGEN_OLD_LIMIT"
    base="$(git rev-parse HEAD)"
    sha="$CHECKOUT_HEAD"
    if VENDORED_OVERRIDES="$REGEN_OVERRIDES" run_logged "$log" \
            python3 "$PACKAGE_DIR/templates/install" all; then
        fail "all from git-vendored $REGEN_OLD_FROM to $sha passed under the old limit: git-cicd generate should refuse CICD_READ_TOKEN"
    fi
    # Installed all the same, and the refusal names the secret and the limit.
    expect_gv "$sha" "$sha" "$log"
    expect_cicd "$sha"
    expect_in "$log" "secret CICD_READ_TOKEN is not in the include line's limit (allowed: CICD_WRITE_TOKEN)"
    expect_in "$log" "::error::The workflows could not be regenerated"
    # The upgrade step: widen the line, generate, commit.
    regen_config "$REGEN_LIMIT"
    run_logged "$log" "$CICD" generate \
        || fail "git-cicd generate fails after widening the include line"
    commit "update git-vendored to $sha, widen update-vendored's limit"
    run_logged "$log" "$CICD" verify \
        || fail "git-cicd verify fails after widening the include line"
    CICD_SOURCE_BRANCH="chore/install-vendors" \
        GITHUB_HEAD_REF="chore/install-vendors" \
        run_logged "$log" python3 .vendored/check --base "$base" \
        || fail "the vendor check fails on the update with the widened line"
    echo "check-install: under the old limit, all from git-vendored $REGEN_OLD_FROM to $sha installs it and fails naming CICD_READ_TOKEN; widening the include line, generate, git-cicd verify and the vendor check pass"
}

case_regenerate_control() {
    local sha log="$SCRATCH_LOG"
    regen_setup "$REGEN_FROM" "$REGEN_CICD" "$REGEN_LIMIT"
    sha="$CHECKOUT_HEAD"
    GIT_VENDORED_NO_REGENERATE=1 VENDORED_OVERRIDES="$REGEN_OVERRIDES" \
        run_logged "$log" python3 "$PACKAGE_DIR/templates/install" all \
        || fail "all from git-vendored $REGEN_FROM to $sha failed"
    expect_in "$log" "git-cicd generate: not run (GIT_VENDORED_NO_REGENERATE is set, for a test)"
    expect_cicd "$sha"
    commit "update git-vendored to $sha, not regenerated"
    if run_logged "$log" "$CICD" verify; then
        fail "git-cicd verify passes without the regeneration: the regenerate case proves nothing"
    fi
    expect_in "$log" "do not match"
    echo "check-install: without the regeneration, git-cicd verify fails after the same update (control)"
}

# ── Package vendors (gv-38d8.5) ───────────────────────────────────────────
#
# The scratch vendor repository the package cases install from: built with
# `git init` inside the scratch (under .git/, so out of `git status`) and
# reached by its file:// URL. Packages a and b each have <p>/install.sh,
# which installs <p>/tool.sh with the helper library's fetch_file (so a
# relative path resolving under <p>/ is proved on the real path), and the
# tag series <p>/vX.Y.Z; with "root", a root vendor (install.sh, tool.sh,
# tags vX.Y.Z) too. Two commits: 1.0.0 and 1.1.0 of every series.

# suite_installer: an install.sh as a vendor writes it, for the root or a
# package alike (the helpers resolve tool.sh under <p>/ for a package).
suite_installer() {
    cat <<'SH'
#!/bin/bash
set -euo pipefail
source "$VENDOR_LIB"
fetch_file tool.sh "$VENDOR_INSTALL_DIR/tool.sh"
printf '%s|%s\n' "$VENDOR_REF" "${VENDOR_PACKAGE-unset}" > "$VENDOR_INSTALL_DIR/env.txt"
echo "$VENDOR_INSTALL_DIR/env.txt" >> "$VENDOR_MANIFEST"
SH
}

# suite_git <args...>: git in the scratch vendor repository.
suite_git() {
    git -C "$SUITE" -c user.name=check-install \
        -c user.email=check-install@invalid -c commit.gpgsign=false \
        -c tag.gpgsign=false "$@"
}

# make_suite <root|noroot>: the scratch vendor repository at $SUITE, its
# URL in $SUITE_URL.
make_suite() {
    local with_root="$1" version series where
    SUITE="$PWD/.git/vendor-suite"
    SUITE_URL="file://$SUITE"
    git init -q -b main "$SUITE"
    for version in 1.0.0 1.1.0; do
        for series in a b root; do
            if [ "$series" = root ]; then
                [ "$with_root" = root ] || continue
                where=""
            else
                where="$series/"
            fi
            mkdir -p "$SUITE/${where:-.}"
            suite_installer > "$SUITE/${where}install.sh"
            echo "echo $series $version" > "$SUITE/${where}tool.sh"
        done
        suite_git add -A
        suite_git commit -q -m "$version"
        suite_git tag "a/v$version"
        suite_git tag "b/v$version"
        if [ "$with_root" = root ]; then
            suite_git tag "v$version"
        fi
    done
}

# check_package <vendor> <version> [root]: the package vendor's manifests
# after an install: its version, commit, files (each present), registry (repo
# and package) and what its installer was given (VENDOR_REF, VENDOR_PACKAGE).
# With root, the root vendor's: no package anywhere, tags v<version>.
check_package() {
    local name="$1" want="$2" manifest=".vendored/manifests/$1" have file
    local package="$1" tag="$1/v$2" tool="$1" given="$1"
    if [ "${3:-}" = root ]; then
        package="" tag="v$want" tool=root given=unset
    fi
    have="$(cat "$manifest.version" 2>/dev/null || true)"
    [ "$have" = "$want" ] || fail "$name is at '$have', expected $want"
    have="$(cat "$manifest.commit" 2>/dev/null || true)"
    [ "$have" = "$(suite_git rev-parse "$tag^{commit}")" ] \
        || fail "$name's commit is '$have', not that of $tag"
    [ -f "$manifest.files" ] || fail "$manifest.files is missing"
    while IFS= read -r file; do
        [ -z "$file" ] || [ -e "$file" ] || fail "$file (in $manifest.files) is missing"
    done < "$manifest.files"
    python3 - "$manifest.registry" "$SUITE_URL" "$package" <<'PY' || fail "$manifest.registry does not record repo and package"
import json, sys
reg = json.load(open(sys.argv[1]))
sys.exit(0 if (reg.get("repo"), reg.get("package") or "") == (sys.argv[2], sys.argv[3]) else 1)
PY
    [ "$(cat ".vendored/pkg/$name/tool.sh")" = "echo $tool $want" ] \
        || fail "$name's tool.sh is not that of $tag"
    [ "$(cat ".vendored/pkg/$name/env.txt")" = "$tag|$given" ] \
        || fail "$name's installer was not given VENDOR_REF=$tag, VENDOR_PACKAGE $given"
    echo "check-install: ${package:+package }$name $want installed, manifests complete"
}

#   package  - add of package a at 1.0.0 (`<url>:a --version 1.0.0`),
#              update to 1.1.0 by its vendor name, each committed with its
#              manifests checked, `.vendored/check` clean on the update
#              commit as on chore/install-a; then `.vendored/remove a` on
#              chore/remove-a: every manifest of a gone, `.vendored/check`
#              clean on that commit as on chore/remove-a.
case_package() {
    bootstrap
    make_suite root
    add_update_remove a "$SUITE_URL:a"
    echo "check-install: package a added, updated and removed through git"
}

#   root     - the same for a root vendor, a repository whose files are at
#              its root, without a package (`<url>`, the vendor
#              $ROOT_VENDOR, tags vX.Y.Z): its registry names no package.
ROOT_VENDOR="vendor-suite"
case_root() {
    bootstrap
    make_suite root
    add_update_remove "$ROOT_VENDOR" "$SUITE_URL" root
    echo "check-install: root vendor $ROOT_VENDOR added, updated and removed through git"
}

# add_update_remove <vendor> <address> [root]: what cases package and root
# do with their vendor.
add_update_remove() {
    local name="$1" address="$2" kind base
    python3 .vendored/install "$address" --version 1.0.0
    check_package "$name" 1.0.0 "${3:-}"
    commit "install $name 1.0.0"
    base="$(git rev-parse HEAD)"
    python3 .vendored/install "$name"
    check_package "$name" 1.1.0 "${3:-}"
    commit "update $name 1.1.0"
    CICD_SOURCE_BRANCH="chore/install-$name" GITHUB_HEAD_REF="chore/install-$name" \
        python3 .vendored/check --base "$base"
    base="$(git rev-parse HEAD)"
    git checkout -q -b "chore/remove-$name"
    python3 .vendored/remove "$name" --force
    for kind in files version commit registry; do
        [ ! -e ".vendored/manifests/$name.$kind" ] || fail "$name.$kind was not removed"
    done
    commit "remove $name"
    CICD_SOURCE_BRANCH="chore/remove-$name" GITHUB_HEAD_REF="chore/remove-$name" \
        python3 .vendored/check --base "$base"
}

#   package-labelled - release-labels.json labels a/v1.1.0 `defect`:
#              `<url>:a --version 1.1.0` is refused with nothing changed;
#              latest of a is 1.0.0 (a/v1.1.0 passed over, named by its
#              full tag), while b and the root vendor, at the same 1.1.0,
#              install 1.1.0.
case_package_labelled() {
    local before log="$SCRATCH_LOG"
    bootstrap
    make_suite root
    cat > "$SUITE/release-labels.json" <<'JSON'
{"format": 1, "versions": {"a/v1.1.0": [{"name": "defect", "reason": "check-install label", "date": "2026-12-01", "commit": "0000000000000000000000000000000000000000", "fixed_in": "1.2.0"}]}}
JSON
    suite_git add -A
    suite_git commit -q -m labels
    before="$(git status --porcelain)"
    if run_logged "$log" python3 .vendored/install "$SUITE_URL:a" --version 1.1.0; then
        fail "a 1.1.0 (labelled) was not refused"
    fi
    expect_in "$log" "a a/v1.1.0 is ruled out by a label"
    [ "$(git status --porcelain)" = "$before" ] \
        || fail "the refused install changed the working tree"
    run_logged "$log" python3 .vendored/install "$SUITE_URL:a" \
        || fail "latest of a failed"
    expect_in "$log" "a: passed over a/v1.1.0 (newer than a/v1.0.0)"
    check_package a 1.0.0
    python3 .vendored/install "$SUITE_URL:b"
    check_package b 1.1.0
    python3 .vendored/install "$SUITE_URL"
    [ "$(cat .vendored/manifests/vendor-suite.version)" = 1.1.0 ] \
        || fail "the root vendor is not at 1.1.0"
    echo "check-install: a/v1.1.0 refused for a only; b and the root at 1.1.0"
}

#   package-override - a and b installed and committed, then an unreleased
#              commit in the vendor repository: VENDORED_OVERRIDES keyed by
#              the repository's file:// URL installs a and b (each by its
#              vendor name) at that one commit, each printing its
#              `installing override` line.
case_package_override() {
    local sha name log="$SCRATCH_LOG"
    bootstrap
    make_suite root
    python3 .vendored/install "$SUITE_URL:a"
    python3 .vendored/install "$SUITE_URL:b"
    commit "install a and b"
    echo "echo unreleased" > "$SUITE/a/tool.sh"
    suite_git add -A
    suite_git commit -q -m unreleased
    sha="$(suite_git rev-parse HEAD)"
    for name in a b; do
        VENDORED_OVERRIDES="$SUITE_URL=$sha" run_logged "$log" \
            python3 .vendored/install "$name" \
            || fail "$name under the override failed"
        expect_in "$log" "$name: installing override $sha ($sha)"
        [ "$(cat ".vendored/manifests/$name.commit")" = "$sha" ] \
            || fail "$name is not at the override's commit"
    done
    [ "$(cat .vendored/pkg/a/tool.sh)" = "echo unreleased" ] \
        || fail "a was not installed from the override's commit"
    echo "check-install: one repository-URL override installed a and b at $sha"
}

#   package-bare - a vendor repository with packages only (no root
#              install.sh, no root tags): `.vendored/install <url>` fails,
#              lists `<url>:a` and `<url>:b`, and changes nothing.
case_package_bare() {
    local before log="$SCRATCH_LOG"
    bootstrap
    make_suite noroot
    before="$(git status --porcelain)"
    if run_logged "$log" python3 .vendored/install "$SUITE_URL"; then
        fail "the bare address of a packages-only repository installed"
    fi
    expect_in "$log" "it releases packages: a, b"
    expect_in "$log" ".vendored/install $SUITE_URL:a"
    expect_in "$log" ".vendored/install $SUITE_URL:b"
    [ "$(git status --porcelain)" = "$before" ] \
        || fail "the refused bare address changed the working tree"
    echo "check-install: the bare address listed packages a and b, nothing installed"
}

# proxy_server: a stand-in for a cloud session's git proxy (gcd-2354.1), a
# Python script run as `python3 <it> <served root> <port file>`: a loopback
# HTTP server (127.0.0.1 only) in front of `git http-backend` serving the
# bare repositories under <served root>. A request carrying the installer's
# own header (Authorization: Basic x-access-token:...) is refused (403);
# any other is answered 401 until it carries the credential git's own
# credential helper gives ($PROXY_USER, $PROXY_PASSWORD), then served. It
# writes its port to <port file> and stops by itself after five minutes.
proxy_server() {
    cat <<'PY'
import base64, http.server, os, subprocess, sys, threading
root, port_file = sys.argv[1:3]
GOOD = "Basic " + base64.b64encode(
    f"{os.environ['PROXY_USER']}:{os.environ['PROXY_PASSWORD']}".encode()).decode()

class Proxy(http.server.BaseHTTPRequestHandler):
    def handle_one(self):
        headers = self.headers.get_all("Authorization") or []
        for h in headers:
            if h.startswith("Basic ") and base64.b64decode(h[6:]).startswith(b"x-access-token:"):
                return self.reply(403)
        if headers != [GOOD]:
            return self.reply(401, [("WWW-Authenticate", 'Basic realm="proxy"')])
        path, _, query = self.path.partition("?")
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        env = dict(os.environ, GIT_PROJECT_ROOT=root, GIT_HTTP_EXPORT_ALL="1",
                   PATH_INFO=path, QUERY_STRING=query,
                   REQUEST_METHOD=self.command, REMOTE_ADDR="127.0.0.1",
                   CONTENT_TYPE=self.headers.get("Content-Type", ""),
                   CONTENT_LENGTH=str(len(body)),
                   GIT_PROTOCOL=self.headers.get("Git-Protocol", ""))
        out = subprocess.run(["git", "http-backend"], input=body, env=env,
                             capture_output=True).stdout
        head, _, payload = out.partition(b"\r\n\r\n")
        status, fields = 200, []
        for line in head.decode().split("\r\n"):
            name, _, value = line.partition(":")
            if name.lower() == "status":
                status = int(value.split()[0])
            elif name:
                fields.append((name, value.strip()))
        self.reply(status, fields, payload)

    def reply(self, status, fields=(), payload=b""):
        self.send_response(status)
        for name, value in fields:
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = handle_one

    def log_message(self, *args):
        pass

httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Proxy)
threading.Timer(300, httpd.shutdown).start()
with open(port_file + ".tmp", "w") as f:
    f.write(str(httpd.server_port))
os.replace(port_file + ".tmp", port_file)
httpd.serve_forever()
PY
}

#   refused-header - a session whose token variables hold a placeholder
#              and whose git proxy supplies the real credential through
#              git's own credential handling (gcd-2354.1). The scratch
#              vendor repository (make_suite) is served over loopback HTTP
#              by proxy_server, which refuses the installer's own
#              Authorization header. With GH_TOKEN, GITHUB_TOKEN and
#              CICD_READ_TOKEN set to $PLACEHOLDER and git's credential
#              helper (through GIT_CONFIG_*) giving the proxy's credential,
#              `.vendored/install <url>:a` exits 0, says in one line that
#              it reads <url> without the header, installs a 1.1.0 (its
#              registry naming <url>) and never prints the placeholder.
case_refused_header() {
    local log="$SCRATCH_LOG" status url helper i
    bootstrap
    make_suite root
    git clone -q --bare "$SUITE" .git/served/vendor-suite.git
    proxy_server > .git/proxy.py
    PROXY_USER="$PROXY_USER" PROXY_PASSWORD="$PROXY_PASSWORD" \
        python3 .git/proxy.py "$PWD/.git/served" .git/proxy.port &
    # The server stops when the case's subshell does, whatever its end.
    PROXY_PID=$!
    trap 'kill "${PROXY_PID:-}" 2>/dev/null || true' EXIT
    for ((i = 0; i < 100; i++)); do
        [ -s .git/proxy.port ] && break
        sleep 0.1
    done
    [ -s .git/proxy.port ] || fail "the stand-in git proxy did not start"
    url="http://127.0.0.1:$(cat .git/proxy.port)/vendor-suite.git"
    helper="!f() { echo username=$PROXY_USER; echo password=$PROXY_PASSWORD; }; f"
    status=0
    GH_TOKEN="$PLACEHOLDER" GITHUB_TOKEN="$PLACEHOLDER" \
        CICD_READ_TOKEN="$PLACEHOLDER" GIT_CONFIG_COUNT=1 \
        GIT_CONFIG_KEY_0=credential.helper GIT_CONFIG_VALUE_0="$helper" \
        run_logged "$log" python3 .vendored/install "$url:a" || status=$?
    [ "$status" -eq 0 ] \
        || fail "the install with a placeholder token through the proxy failed (exit $status)"
    expect_in "$log" "::notice::$url: the token's Authorization header was refused and git's own credentials worked"
    expect_not_in "$log" "$PLACEHOLDER"
    SUITE_URL="$url" check_package a 1.1.0
    echo "check-install: a placeholder token's header refused, a installed with git's own credentials"
}

#   manifest-drop - the manifest lists only files that are there after a
#              plain install (gcd-2354.2), from madreperla's state: the
#              candidate bootstrapped (it installs $GV_WORKFLOWS and lists
#              them), both workflows deleted and committed, the manifest
#              still listing them. `.vendored/install git-vendored` (no
#              --force, against the real $SOURCE_URL: git-vendored is
#              already at the newest release, or above it until the
#              candidate is released, and is not installed either way)
#              exits 0, installs neither workflow again, leaves
#              git-vendored at $CANDIDATE and its manifest without them,
#              says so in one line; committed, `.vendored/check --base
#              <deletion commit>` passes as on chore/install-git-vendored.
case_manifest_drop() {
    local base wf log="$SCRATCH_LOG"
    bootstrap
    for wf in "${GV_WORKFLOWS[@]}"; do
        [ -f "$wf" ] || fail "the bootstrap installed no $wf"
        grep -qxF -- "$wf" "$GV_MANIFEST.files" \
            || fail "$wf is not listed in $GV_MANIFEST.files after the bootstrap"
        rm -f "$wf"
    done
    commit "the repository no longer has git-vendored's two workflows"
    base="$(git rev-parse HEAD)"
    run_logged "$log" python3 .vendored/install git-vendored \
        || fail ".vendored/install git-vendored failed"
    for wf in "${GV_WORKFLOWS[@]}"; do
        [ ! -e "$wf" ] || fail "$wf was installed again"
        ! grep -qxF -- "$wf" "$GV_MANIFEST.files" \
            || fail "$wf is still listed in $GV_MANIFEST.files"
    done
    expect_in "$log" "git-vendored: dropped from $GV_MANIFEST.files (not there): "
    [ "$(cat "$GV_MANIFEST.version")" = "$CANDIDATE" ] \
        || fail "git-vendored is at $(cat "$GV_MANIFEST.version"), expected $CANDIDATE"
    commit "the manifest lists what is there"
    CICD_SOURCE_BRANCH=chore/install-git-vendored \
        GITHUB_HEAD_REF=chore/install-git-vendored \
        python3 .vendored/check --base "$base" \
        || fail ".vendored/check fails on the manifest the installer rewrote"
    echo "check-install: deleted workflows dropped from git-vendored's manifest, not installed again"
}

# as_released: $AS_RELEASED, a bare copy of this repository as the release
# of the commit under test will leave it: its tags (read from $SOURCE_URL),
# the checkout's HEAD as its main (its default branch, where labels are
# read), and that commit tagged $PACKAGE/v$CANDIDATE unless the tag exists.
# Nothing is pushed or tagged anywhere real.
AS_RELEASED=".git/as-released.git"
as_released() {
    git init -q --bare "$AS_RELEASED"
    git -C "$AS_RELEASED" fetch -q "$SOURCE_URL" '+refs/tags/*:refs/tags/*' \
        || fail "cannot fetch the tags of $SOURCE_URL"
    git -C "$AS_RELEASED" fetch -q "$CHECKOUT" HEAD \
        || fail "cannot fetch the commit under test from the checkout"
    git -C "$AS_RELEASED" update-ref refs/heads/main FETCH_HEAD
    git -C "$AS_RELEASED" symbolic-ref HEAD refs/heads/main
    git -C "$AS_RELEASED" rev-parse -q --verify "refs/tags/$PACKAGE/v$CANDIDATE" >/dev/null \
        || git -C "$AS_RELEASED" tag "$PACKAGE/v$CANDIDATE" FETCH_HEAD
}

#   registry-protected - git-vendored's registry `protected` becomes what
#              it declares (gcd-2354.5), from medici's registration
#              verbatim ($MEDICI_GV_REGISTRY: .github/** and .vendored/**,
#              no `allowed`). The candidate bootstrapped, its registry
#              rewritten to medici's, a generated workflow ($GENERATED_WF)
#              beside it, committed. Then `.vendored/install git-vendored
#              --force` with $SOURCE_URL read from as_released (so the
#              update runs the candidate's install.sh: against the real
#              repository, latest is below the candidate until it is
#              released and nothing would be installed): exits 0, prints
#              the one line saying what protected was and what it is,
#              leaves protected [".vendored/**", <the two workflows>] and
#              every other field as medici's; committed. A change to
#              $GENERATED_WF on an ordinary branch then passes
#              `.vendored/check`. A second run prints no such line.
MEDICI_GV_REGISTRY='{
  "repo": "mangimangi/git-cicd",
  "package": "git-vendored",
  "install_branch": "chore/install-git-vendored",
  "protected": [
    ".github/**",
    ".vendored/**"
  ]
}'
GENERATED_WF=".github/workflows/git-cicd-pull-request.yml"
case_registry_protected() {
    local base log="$SCRATCH_LOG"
    bootstrap
    printf '%s\n' "$MEDICI_GV_REGISTRY" > "$GV_MANIFEST.registry"
    echo "# generated by git-cicd" > "$GENERATED_WF"
    commit "git-vendored registered as medici is"
    as_released
    run_logged "$log" env GIT_CONFIG_COUNT=1 \
        GIT_CONFIG_KEY_0="url.file://$PWD/$AS_RELEASED.insteadOf" \
        GIT_CONFIG_VALUE_0="$SOURCE_URL" \
        python3 .vendored/install git-vendored --force \
        || fail ".vendored/install git-vendored --force failed"
    expect_in "$log" "git-vendored's registry: protected was [\".github/**\", \".vendored/**\"], is [\".vendored/**\", \"${GV_WORKFLOWS[0]}\", \"${GV_WORKFLOWS[1]}\"]"
    python3 - "$GV_MANIFEST.registry" "$MEDICI_GV_REGISTRY" "${GV_WORKFLOWS[@]}" <<'PY' \
        || fail "$GV_MANIFEST.registry is not medici's with git-vendored's declared protected"
import json, sys
path, medici, *workflows = sys.argv[1:]
want = dict(json.loads(medici), protected=[".vendored/**", *workflows])
sys.exit(0 if json.load(open(path)) == want else 1)
PY
    [ "$(cat "$GV_MANIFEST.version")" = "$CANDIDATE" ] \
        || fail "git-vendored is at $(cat "$GV_MANIFEST.version"), expected $CANDIDATE"
    commit "git-vendored's registry protects what it declares"
    base="$(git rev-parse HEAD)"
    git checkout -q -b owner/regenerate
    echo "# generated by git-cicd, changed" > "$GENERATED_WF"
    commit "a generated workflow changes"
    CICD_SOURCE_BRANCH=owner/regenerate GITHUB_HEAD_REF=owner/regenerate \
        python3 .vendored/check --base "$base" \
        || fail ".vendored/check reports a change to $GENERATED_WF"
    git checkout -q -
    run_logged "$log" env GIT_CONFIG_COUNT=1 \
        GIT_CONFIG_KEY_0="url.file://$PWD/$AS_RELEASED.insteadOf" \
        GIT_CONFIG_VALUE_0="$SOURCE_URL" \
        python3 .vendored/install git-vendored --force \
        || fail "the second .vendored/install git-vendored --force failed"
    expect_not_in "$log" "git-vendored's registry: protected was"
    echo "check-install: medici's protected replaced by git-vendored's declared one, said once"
}

#   current  - `all` in an up-to-date repository changes nothing: the
#              candidate bootstrapped, the packages git-semver and git-cicd
#              of $SOURCE_URL installed at latest, each at a version of its
#              tag series with that tag's commit, committed. Then
#              `.vendored/install all` against the real $SOURCE_URL (no
#              stand-in): exits 0, changed_count=0, `git status --porcelain`
#              unchanged, git-vendored still at $CANDIDATE; while the newest
#              released git-vendored/vX.Y.Z (git ls-remote) is below
#              $CANDIDATE, it says latest never goes down a version
#              (gcd-dd2d.2), and while the newest released is not
#              $CANDIDATE, no "tag ... now points at" warning for
#              git-vendored. `git-cicd verify` passes.
DOWN_LINE="an update to latest never goes down a version"
case_current() {
    local name version commit before newest log="$SCRATCH_LOG"
    bootstrap
    for name in git-semver git-cicd; do
        python3 .vendored/install "$CICD_SPEC:$name" \
            || fail ".vendored/install $CICD_SPEC:$name failed"
        version="$(cat ".vendored/manifests/$name.version")"
        commit="$(package_tag_commit "$name/v$version")"
        [ -n "$commit" ] || fail "$name is at $version: no tag $name/v$version in $SOURCE_URL"
        [ "$(cat ".vendored/manifests/$name.commit")" = "$commit" ] \
            || fail "$name's commit is $(cat ".vendored/manifests/$name.commit"), its tag $name/v$version names $commit"
    done
    commit "install git-semver and git-cicd"
    newest="$(released_gv)"
    before="$(git status --porcelain)"
    run_logged "$log" python3 .vendored/install all || fail "all in an up-to-date repository failed"
    expect_in "$log" "changed_count=0"
    [ "$(git status --porcelain)" = "$before" ] \
        || fail "all in an up-to-date repository changed: $(git status --porcelain)"
    version="$(cat "$GV_MANIFEST.version")"
    [ "$version" = "$CANDIDATE" ] || fail "git-vendored is at $version, expected $CANDIDATE"
    if [ -n "$newest" ] && version_below "$newest" "$CANDIDATE"; then
        expect_in "$log" "git-vendored: installed $CANDIDATE, latest of"
        expect_in "$log" "$DOWN_LINE"
    fi
    if [ "$newest" != "$CANDIDATE" ]; then
        expect_not_in "$log" "::warning::git-vendored: tag "
    fi
    "$CICD" verify || fail "git-cicd verify fails after all"
    echo "check-install: all in an up-to-date repository changed nothing; git-vendored stays at $CANDIDATE (newest released: ${newest:-none})"
}

# ws_git <dir> <args...>: git in a scratch repository of the workspace case.
ws_git() {
    local dir="$1"
    shift
    git -C "$dir" -c user.name=check-install \
        -c user.email=check-install@invalid -c commit.gpgsign=false \
        -c tag.gpgsign=false "$@"
}

# ws_repo <name> [tool-version]: the scratch repository $WS/<name>,
# committed on main; with a version, the vendor tool installed at it from
# the source (its .version, and a .registry naming the source's URL).
ws_repo() {
    local dir="$WS/$1" version="${2:-}"
    git init -q -b main "$dir"
    if [ -n "$version" ]; then
        mkdir -p "$dir/.vendored/manifests"
        echo "$version" > "$dir/.vendored/manifests/tool.version"
        printf '{"repo": "%s"}\n' "$WS_URL/tool" \
            > "$dir/.vendored/manifests/tool.registry"
    fi
    echo "$1" > "$dir/README"
    ws_git "$dir" add -A
    ws_git "$dir" commit -q -m "$1"
}

# ws_run <log> [VAR=value...]: the installed step run from the workspace's
# root, as the job runs it, with GIT_CICD the stand-in; the starts it made
# are in $WS/starts.
ws_run() {
    local log="$1"
    shift
    : > "$WS/starts"
    run_logged "$log" env GIT_CICD="$WS/git-cicd" "$@" "./$WORKSPACE_STEP"
}

case_workspace() {
    local log="$SCRATCH_LOG" version starts
    bootstrap
    [ -x "$WORKSPACE_STEP" ] || fail "$WORKSPACE_STEP is not installed executable"
    grep -qxF -- "$WORKSPACE_STEP" "$GV_MANIFEST.files" \
        || fail "$WORKSPACE_STEP is not listed in $GV_MANIFEST.files"
    WS="$PWD/.git/workspace"
    WS_URL="file://$WS"
    mkdir -p "$WS"
    # The source: three releases, the newest labelled defect.
    git init -q -b main "$WS/tool"
    for version in 1.0.0 1.1.0 1.2.0; do
        echo "$version" > "$WS/tool/VERSION"
        ws_git "$WS/tool" add -A
        ws_git "$WS/tool" commit -q -m "$version"
        ws_git "$WS/tool" tag "v$version"
    done
    cat > "$WS/tool/release-labels.json" <<'JSON'
{"format": 1, "versions": {"v1.2.0": [{"name": "defect", "reason": "check-install label", "date": "2026-12-11", "commit": "0000000000000000000000000000000000000000", "fixed_in": "1.2.1"}]}}
JSON
    ws_git "$WS/tool" add -A
    ws_git "$WS/tool" commit -q -m labels
    ws_repo repo-behind 1.0.0
    ws_repo repo-current 1.1.0
    ws_repo self
    git remote add origin "$WS_URL/self"
    cat > git-cicd.workspace.json <<JSON
{"format": 1, "repositories": {"repo-behind": {"url": "$WS_URL/repo-behind"}, "repo-current": {"url": "$WS_URL/repo-current"}}, "requirements": [], "policy": []}
JSON
    # git-cicd: workspace list is this checkout's; start is recorded.
    cat > "$WS/git-cicd" <<SH
#!/bin/bash
if [ "\$1" = workspace ]; then
    exec python3 "$CHECKOUT/git-cicd/git-cicd" "\$@"
fi
line=""
for a in "\$@"; do line+="[\$a]"; done
printf '%s\n' "\$line" >> "$WS/starts"
echo "check-install: git-cicd \$* recorded, not started"
SH
    chmod +x "$WS/git-cicd"

    ws_run "$log" || fail "update-vendored-workspace (mode outdated) failed"
    starts="$(cat "$WS/starts")"
    [ "$starts" = "[start][update-vendored][--repo][$WS_URL/repo-behind][--input][vendor=all]" ] \
        || fail "mode outdated started '$starts', expected repo-behind alone with vendor=all"
    expect_in "$log" "repo-behind: behind: tool 1.0.0 < 1.1.0; starting the update"
    expect_in "$log" "repo-current: up to date"
    expect_not_in "$log" "1.2.0"

    ws_run "$log" CICD_INPUT_MODE=everywhere \
        || fail "update-vendored-workspace (mode everywhere) failed"
    for starts in "[--repo][$WS_URL/repo-behind]" "[--repo][$WS_URL/repo-current]" ""; do
        grep -qxF -- "[start][update-vendored]$starts[--input][vendor=all]" "$WS/starts" \
            || fail "mode everywhere did not start ${starts:-the workspace itself}"
    done
    [ "$(grep -c '' "$WS/starts")" -eq 3 ] \
        || fail "mode everywhere started $(grep -c '' "$WS/starts") times, expected 3"
    echo "check-install: update-vendored-workspace started repo-behind alone (not to the labelled v1.2.0), and every repository in mode everywhere"
}

# run_case <case> <label> [token]: one case in a fresh scratch repository,
# then one line with its seconds (so every run shows what each case costs in
# each run).
run_case() {
    local name="$1" label="$2" token="${3:-}" scratch status start=$SECONDS
    scratch="$(mktemp -d "$CHECKOUT/.check-install.XXXXXX")"
    SCRATCHES+=("$scratch")
    echo "check-install: $label run, case $name"
    # The subshell is not in an `||` list, so `set -e` holds inside it.
    set +e
    (
        set -e
        cd "$scratch"
        # Inside .git: kept out of `git status`, removed with the scratch.
        SCRATCH_LOG=".git/check-install.log"
        if [ -n "$token" ]; then
            export GH_TOKEN="$token"
        fi
        "case_${name//-/_}"
    )
    status=$?
    set -e
    [ "$status" -eq 0 ] || fail "$label run, case $name, failed (exit $status)"
    rm -rf "$scratch"
    echo "check-install: $label run, case $name, passed"
    echo "check-install: time: $label run, case $name: $((SECONDS - start))s"
}

# ANONYMOUS_ONLY: the cases run in the anonymous run only. Each reads
# nothing the token run's GH_TOKEN changes, so the token run would repeat it
# exactly: its vendors are scratch repositories read by file:// URL (git
# sends no http header there) or, for refused-header, served over loopback
# HTTP with the case's own placeholder tokens set over GH_TOKEN; the
# candidate is bootstrapped from the checkout (no network); and it never
# runs `all` or `git-vendored` (the handover, which reads git-vendored's
# repository on GitHub with the token). workspace's step reads
# CICD_READ_TOKEN, never GH_TOKEN, and its repositories by file:// URL.
# Shown on 2026-12-22 (gcd-d294.2): run with a bogus GH_TOKEN, each printed
# the same as anonymously (scratch paths and ports aside), where any read of
# GitHub with it would have failed.
ANONYMOUS_ONLY=" package root package-labelled package-override package-bare refused-header workspace "

# run_once <label> [token]: every case, in the order of the header.
# In the token run the cases of ANONYMOUS_ONLY are left out, each said in one
# line. Each run ends with its total seconds.
run_once() {
    local name start=$SECONDS
    for name in install labelled override remove registry upgrade unreadable \
            regenerate regenerate-old-limit regenerate-control \
            package root package-labelled package-override package-bare \
            refused-header manifest-drop \
            registry-protected current workspace; do
        if [ -n "${2:-}" ] && [[ "$ANONYMOUS_ONLY" == *" $name "* ]]; then
            echo "check-install: $1 run, case $name, not run: it reads nothing the token changes (the anonymous run proved it)"
            continue
        fi
        run_case "$name" "$@"
    done
    echo "check-install: $1 run passed"
    echo "check-install: time: $1 run: $((SECONDS - start))s"
}

run_once anonymous
if [ -n "$TOKEN" ]; then
    run_once "token (CICD_WRITE_TOKEN)" "$TOKEN"
else
    echo "check-install: no CICD_WRITE_TOKEN (a pull request from a fork has none): anonymous run only"
fi
unset TOKEN
echo "check-install: passed"
