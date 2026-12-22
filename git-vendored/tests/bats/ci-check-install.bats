#!/usr/bin/env bats
# ci/check-install.sh: a real install through git from inside the checkout,
# here with git, python3 and the candidate's install.sh stubbed (nothing
# reaches the network, nothing is installed). Checks the commands and pins,
# the anonymous and token runs, the copied extraheader, cleanup of the
# scratch, failures, that a sentinel token never reaches the output, and the
# eight cases (install, labelled, override, remove (with --pr), registry,
# upgrade, first, unreadable), the three regenerate cases (regenerate,
# regenerate-old-limit, regenerate-control), the four package cases (package,
# package-labelled, package-override, package-bare), refused-header
# (gcd-2354.1), manifest-drop (gcd-2354.2), registry-protected
# (gcd-2354.5), the move cases (move,
# move-config-registry) and the workspace case (update-vendored-workspace,
# gcd-f993.2) with their failures.

load ci-helpers

SENTINEL="sentinel-check-install-token-deff"
HEADER_VALUE="AUTHORIZATION: basic c2VjcmV0LWhlYWRlci12YWx1ZQ=="

setup() {
    ci_setup
    # The candidate: the package git-vendored/ of the checkout.
    PKG_DIR="$WORK/git-vendored"
    mkdir -p "$PKG_DIR"
    echo "7.8.9" > "$PKG_DIR/VERSION"
    export STUB_GIT_CONFIG="$BATS_TEST_TMPDIR/git-config.log"
    : > "$STUB_GIT_CONFIG"
    export STUB_HEADERS="http.https://github.com/.extraheader $HEADER_VALUE"
    # The candidate's install.sh: logs how it was run.
    cat > "$PKG_DIR/install.sh" <<'STUB'
echo "install.sh [$*] checkout=$VENDOR_CHECKOUT cwd=$PWD" >> "$STUB_LOG"
# The registry a bootstrap writes: the package of this repository.
mkdir -p .vendored/manifests
# STUB_BOOTSTRAP_KEEPS: a bootstrap that leaves an installed git-vendored
# at the version it was (the move cases start from a release).
if [ -n "${STUB_BOOTSTRAP_KEEPS:-}" ] && [ -f .vendored/manifests/git-vendored.version ]; then
    :
else
    echo "$1" > .vendored/manifests/git-vendored.version
fi
[ -n "${STUB_NO_PKG_REGISTRY:-}" ] || \
    echo "{\"repo\": \"${STUB_PKG_REGISTRY_REPO:-mangimangi/git-cicd}\", \"package\": \"${STUB_PKG_REGISTRY_PACKAGE-git-vendored}\"}" \
    > .vendored/manifests/git-vendored.registry
# The commit installed: the checkout's HEAD (gcd-dd2d.3).
echo "${STUB_BOOTSTRAP_COMMIT:-$CHECKOUT_SHA}" > .vendored/manifests/git-vendored.commit
# An old _vendor block naming the old repository is moved (gcd-dd2d.1).
if grep -qs mangimangi/git-vendored .vendored/configs/git-vendored.json; then
    [ -n "${STUB_NO_CONFIG_MOVE:-}" ] || echo "{}" > .vendored/configs/git-vendored.json
    [ -n "${STUB_MOVE_UNSAID:-}" ] || \
        echo "Moved git-vendored to the package: .vendored/manifests/git-vendored.registry names mangimangi/git-cicd, package git-vendored (was mangimangi/git-vendored)"
fi
# Its two workflows (manifest-drop deletes them), listed in its manifest.
if [ -z "${STUB_NO_WORKFLOWS:-}" ] && [ ! -f .vendored/manifests/git-vendored.files ]; then
    mkdir -p .github/workflows
    for wf in install-vendored.yml check-vendor.yml; do
        echo "# $wf" > ".github/workflows/$wf"
        echo ".github/workflows/$wf" >> .vendored/manifests/git-vendored.files
    done
fi
# The files it ships for git-cicd, unless a test leaves one out.
pkg=.vendored/pkg/git-vendored
mkdir -p "$pkg" .vendored/manifests
for f in update-vendored.sh remove-vendored.sh update-vendored-workspace jobs.json; do
    [ "$f" = "${STUB_NOT_SHIPPED:-}" ] && continue
    echo "# $f" > "$pkg/$f"
    # the workspace step is Python, run by its #! line (the python3 stub)
    [ "$f" = update-vendored-workspace ] && printf '#!/usr/bin/env python3\n' > "$pkg/$f"
    case "$f" in *.sh|update-vendored-workspace)
        case "${STUB_NOT_EXECUTABLE:-}" in 1|"$f") ;; *) chmod +x "$pkg/$f" ;; esac ;;
    esac
    [ "$f" = "${STUB_NOT_LISTED:-}" ] || echo "$pkg/$f" >> .vendored/manifests/git-vendored.files
done
exit "${STUB_BOOTSTRAP_STATUS:-0}"
STUB
    cat > "$BIN/git" <<'STUB'
#!/bin/bash
if [ "$1" = "-C" ] && [ "$3 $4 $5" = "config --local --get-regexp" ]; then
    echo "git -C $2 get-regexp" >> "$STUB_LOG"
    [ -n "${STUB_HEADERS:-}" ] && printf '%s\n' "$STUB_HEADERS"
    exit 0
fi
if [ "$1" = "-C" ] && [ "$3 $4 $5" = "config --local --add" ]; then
    printf '%s\t%s\t%s\n' "$2" "$6" "$7" >> "$STUB_GIT_CONFIG"
    echo "git -C $2 config-add $6" >> "$STUB_LOG"
    exit 0
fi
echo "git $*" >> "$STUB_LOG"
case "$*" in
    "-C .git/gv-labels fetch -q --depth 1 https://github.com/mangimangi/git-vendored.git HEAD")
        exit "${STUB_LABELS_FETCH_STATUS:-0}" ;;
    "-C .git/gv-labels show FETCH_HEAD:release-labels.json")
        [ -n "${STUB_NO_LABELS_FILE:-}" ] && exit 128
        printf '%s\n' "$STUB_LABELS"
        exit 0 ;;
    "-C .git/gv-labelled.git fetch -q https://github.com/mangimangi/git-vendored.git "*)
        # labelled: the copy of git-vendored's source it builds.
        exit "${STUB_GV_LABELLED_STATUS:-0}" ;;
    "init -q .") mkdir -p .git ;;
    "init -q -b main "*) mkdir -p "$5" ;;
    "-C "*"/vendor-suite "*" rev-parse "*) echo "suite-${!#}" ;;
    "rev-parse HEAD") echo "install-commit-sha" ;;
    "symbolic-ref --short HEAD") echo "${STUB_NOW_ON:-main}" ;;
    "--git-dir "*" rev-parse refs/heads/chore/remove-"*"~1")
        echo "${STUB_PUSHED_PARENT:-install-commit-sha}" ;;
    "status --porcelain") [ -e .changed ] && echo " M changed" ;;
    "show --name-only --format= HEAD")
        echo "${STUB_COMMITTED-.github/workflows/git-cicd-manual-update-vendored.yml}" ;;
    "ls-remote https://github.com/mangimangi/git-vendored.git refs/heads/main")
        [ -n "${STUB_NO_HEAD:-}" ] || printf '%s\trefs/heads/main\n' "$HEAD_SHA" ;;
    "ls-remote --tags --refs https://github.com/mangimangi/git-vendored.git")
        [ -n "${STUB_NO_TAGS:-}" ] && exit 0
        for v in 0.0.9 0.1.0 0.10.0-rc1 ${STUB_NEWEST:-0.2.0}; do
            printf 'sha-tag-%s\trefs/tags/v%s\n' "$v" "$v"
        done
        printf 'x\trefs/heads/v9.9.9\n' ;;
    "ls-remote --tags https://github.com/mangimangi/git-vendored.git refs/tags/v"*)
        v="${4#refs/tags/v}"; v="${v%^\{\}}"
        printf 'sha-tag-%s\trefs/tags/v%s\n' "$v" "$v"
        printf 'sha-commit-%s\trefs/tags/v%s^{}\n' "$v" "$v" ;;
    "ls-remote --tags https://github.com/mangimangi/git-cicd.git refs/tags/"*)
        # A package's tag of this repository (the move case).
        t="${4#refs/tags/}"; t="${t%^\{\}}"
        [ "$t" = "${STUB_NO_PACKAGE_TAG:-}" ] && exit 0
        printf 'sha-tag-%s\trefs/tags/%s\n' "$t" "$t"
        printf 'sha-commit-%s\trefs/tags/%s^{}\n' "$t" "$t" ;;
    "ls-remote --tags --refs https://github.com/mangimangi/git-cicd.git")
        # This repository's tags: the newest released git-vendored (the
        # move-config-registry case).
        for t in git-vendored/v0.6.0 "git-vendored/v${STUB_GV_NEWEST:-0.7.0}" git-semver/v0.7.1 v0.6.1; do
            printf 'sha-tag-%s\trefs/tags/%s\n' "$t" "$t"
        done ;;
    "-C .git/as-released.git fetch -q https://github.com/mangimangi/git-cicd.git "*)
        # The move case's stand-in for this repository as released.
        exit "${STUB_AS_RELEASED_STATUS:-0}" ;;
    "clone -q --depth 1 --branch v"*)
        [ -n "${STUB_CLONE_FAIL:-}" ] && exit 128
        dest="${!#}"; version="${6#v}"
        mkdir -p "$dest"
        # The release's install.sh: installs git-vendored <version>.
        cat > "$dest/install.sh" <<'REL'
echo "release install.sh [$*] checkout=$VENDOR_CHECKOUT" >> "$STUB_LOG"
mkdir -p .vendored/manifests
echo "$1" > .vendored/manifests/git-vendored.version
echo "# git-vendored $1" > .vendored/install
printf '%s\n' .vendored/install .vendored/pkg/git-vendored/jobs.json \
    > .vendored/manifests/git-vendored.files
mkdir -p .vendored/pkg/git-vendored
if [ -n "${STUB_SAME_JOBS:-}" ]; then
    echo '# jobs under test "CICD_READ_TOKEN"' > .vendored/pkg/git-vendored/jobs.json
else
    echo "# jobs $1" > .vendored/pkg/git-vendored/jobs.json
fi
REL
        ;;
esac
if [ "$1" = "-C" ] && [ "$3 $4" = "rev-parse HEAD" ]; then
    echo "$CHECKOUT_SHA"
fi
exit 0
STUB
    # python3: .vendored/install and the candidate's templates/install act
    # out each case (manifests, refusals, the lines the step looks for);
    # .vendored/check logs the branch and base; -c runs for real. GH_TOKEN
    # goes to the log (a file, never the output).
    cat > "$BIN/python3" <<'STUB'
#!/bin/bash
line="python3"
for a in "$@"; do line+=" [$a]"; done
printf '%s cwd=%s gh_token=%s others=%s\n' "$line" "$PWD" "${GH_TOKEN-<unset>}" \
    "${GITHUB_TOKEN-}${CICD_WRITE_TOKEN-}${CICD_READ_TOKEN-}${VENDOR_PAT-}" >> "$STUB_LOG"
# stub_package <url> <name> <version> <commit>: a package vendor's
# manifests and files, as the installer leaves them.
stub_package() {
    local d=".vendored/pkg/$2" m=".vendored/manifests/$2"
    mkdir -p "$d" .vendored/manifests
    echo "echo $2 ${STUB_PKG_TOOL:-$3}" > "$d/tool.sh"
    echo "$2/v$3|${STUB_PKG_ENV:-$2}" > "$d/env.txt"
    printf '%s\n' "$d/tool.sh" "$d/env.txt" ${STUB_PKG_EXTRA_FILE:-} > "$m.files"
    echo "$3" > "$m.version"
    echo "$4" > "$m.commit"
    printf '{"repo": "%s", "package": "%s"}\n' "$1" "${STUB_PKG_RECORDS:-$2}" > "$m.registry"
}
# The candidate's installer run from the checkout for `all` acts out `all`
# as the installed one does, but installs the override rather than handing
# over to it.
DIRECT=""
if [[ "$1" == */git-vendored/templates/install ]] && [ "${2:-}" = all ]; then
    DIRECT=1
    set -- .vendored/install all
fi
case "$1" in
    -c|-) exec "$REAL_PYTHON3" "$@" ;;
    .vendored/install)
        case "$2 ${3:-} ${4:-}" in
            http://127.0.0.1:*/vendor-suite.git:a*)
                # refused-header: the install through the stand-in git
                # proxy, with the placeholder tokens and git's helper.
                suite_url="${2%:a}"
                echo "refused-header tokens=${GH_TOKEN-}|${GITHUB_TOKEN-}|${CICD_READ_TOKEN-} helper=${GIT_CONFIG_KEY_0:-}" >> "$STUB_LOG"
                [ -n "${STUB_FALLBACK_PRINTS_TOKEN:-}" ] && echo "token: $GH_TOKEN"
                [ -n "${STUB_FALLBACK_UNSAID:-}" ] || \
                    echo "::notice::$suite_url: the token's Authorization header was refused and git's own credentials worked; reading it without the header for the rest of this run" >&2
                [ -n "${STUB_FALLBACK_FAIL:-}" ] && exit 1
                stub_package "$suite_url" a 1.1.0 "suite-a/v1.1.0^{commit}"
                exit 0 ;;
            file://*/.git/vendor-suite*)
                # The package cases' scratch vendor repository (built for
                # real with the stub git: files, no commits or tags).
                suite="${2#file://}"; suite="${suite%%:*}"
                suite_url="file://$suite"
                case "$2" in *:a|*:b) pkg="${2##*:}" ;; *) pkg="" ;; esac
                if [ -z "$pkg" ]; then
                    if [ ! -f "$suite/install.sh" ]; then
                        [ -n "${STUB_BARE_INSTALLS:-}" ] && exit 0
                        echo "::error::$suite_url has no installer at its root (install.sh); it releases packages: a, b"
                        echo "  .vendored/install $suite_url:a"
                        [ -n "${STUB_BARE_ONE:-}" ] || echo "  .vendored/install $suite_url:b"
                        exit 1
                    fi
                    mkdir -p .vendored/manifests
                    echo "${STUB_ROOT_VERSION:-1.1.0}" > .vendored/manifests/vendor-suite.version
                    exit 0
                fi
                version="${4:-latest}"
                labelled=""
                if [ -f "$suite/release-labels.json" ]; then
                    grep -q a/v1.1.0 "$suite/release-labels.json" && [ "$pkg" = a ] && labelled=1
                fi
                if [ "$version" = 1.1.0 ] && [ -n "$labelled" ] && [ -z "${STUB_LABEL_IGNORED:-}" ]; then
                    [ -n "${STUB_PKG_REFUSAL_CHANGES:-}" ] && touch .changed
                    echo "::error::a a/v1.1.0 is ruled out by a label (release-labels.json of $suite_url):"
                    exit 1
                fi
                if [ "$version" = latest ]; then
                    version=1.1.0
                    if [ -n "$labelled" ] && [ -z "${STUB_LABEL_IGNORED:-}" ]; then
                        echo "a: passed over a/v1.1.0 (newer than a/v1.0.0): defect: check-install label (fixed in 1.2.0)"
                        version=1.0.0
                    fi
                fi
                stub_package "$suite_url" "$pkg" "$version" "suite-$pkg/v$version^{commit}"
                exit 0 ;;
            "a --pr ")
                # --pr refused while an override variable is set.
                if [ -n "${VENDORED_OVERRIDES:-}" ]; then
                    echo "::error::--pr is refused while VENDORED_OVERRIDES is set: x"
                    exit 1
                fi
                exit 0 ;;
            "a  "|"b  ")
                # A package vendor by its name: update, or an override.
                pkg="$2"
                suite_url="$(sed -n 's/.*"repo": "\([^"]*\)".*/\1/p' ".vendored/manifests/$pkg.registry")"
                overrides="${VENDORED_OVERRIDES:-}"
                if [ -n "$overrides" ]; then
                    sha="${overrides##*=}"
                    [ "$pkg" = "${STUB_OVERRIDE_SKIPS:-}" ] && exit 0
                    echo "::warning::$pkg: installing override $sha ($sha), not a release; labels not consulted"
                    stub_package "$suite_url" "$pkg" "$sha" "$sha"
                    [ "$pkg" = a ] && echo "echo unreleased" > .vendored/pkg/a/tool.sh
                    exit 0
                fi
                stub_package "$suite_url" "$pkg" "${STUB_UPDATE_TO:-1.1.0}" "suite-$pkg/v${STUB_UPDATE_TO:-1.1.0}^{commit}"
                exit 0 ;;
            "git-vendored --version 0.0.33")
                # labelled: its reads of git-vendored's source go to the
                # copy it built.
                echo "labelled reads ${GIT_CONFIG_KEY_0:-}=${GIT_CONFIG_VALUE_0:-}" >> "$STUB_LOG"
                [ -n "${STUB_REFUSAL_CHANGES:-}" ] && touch .changed
                [ -n "${STUB_NOT_REFUSED:-}" ] && exit 0
                echo "  defect: no install works (fixed in 0.0.34)"
                exit 1 ;;
            "git-vendored  ")
                # Latest: from the candidate (above every release) nothing
                # is installed (gcd-dd2d.2); from below the labelled
                # history, the release tags and labels give. Listed files
                # that are gone are dropped from the manifest (gcd-2354.2).
                m=.vendored/manifests/git-vendored.files
                if [ -f "$m" ] && [ -z "${STUB_NO_DROP:-}" ]; then
                    gone=""
                    while IFS= read -r f; do
                        [ -e "$f" ] || gone+="${gone:+, }$f"
                    done < "$m"
                    if [ -n "$gone" ]; then
                        while IFS= read -r f; do
                            [ -e "$f" ] && echo "$f"
                        done < "$m" > "$m.new"
                        cat "$m.new" > "$m"
                        rm -f "$m.new"
                        [ -n "${STUB_DROP_UNSAID:-}" ] || \
                            echo "git-vendored: dropped from $m (not there): $gone"
                    fi
                fi
                [ -z "${STUB_REINSTALLS:-}" ] || echo again > .github/workflows/check-vendor.yml
                mkdir -p .vendored/manifests
                if [ "$(cat .vendored/manifests/git-vendored.version 2>/dev/null)" != 0.0.31 ]; then
                    [ -n "${STUB_LATEST_CHANGES:-}" ] && touch .changed
                    [ -n "${STUB_NO_DOWN_WARNING:-}" ] || \
                        echo "::warning::git-vendored: installed $(cat .vendored/manifests/git-vendored.version), latest of https://github.com/mangimangi/git-vendored.git is ${STUB_LATEST_RESOLVES:-${STUB_GV_INSTALLS:-0.1.0}}; not installed: an update to latest never goes down a version (name it with --version to install it)"
                    # An installer that says it keeps the version and goes
                    # down all the same.
                    [ -z "${STUB_LATEST_GOES_DOWN:-}" ] \
                        || echo "${STUB_GV_INSTALLS:-0.1.0}" > .vendored/manifests/git-vendored.version
                    exit "${STUB_LATEST_STATUS:-0}"
                fi
                echo "${STUB_GV_INSTALLS:-0.1.0}" > .vendored/manifests/git-vendored.version
                exit 0 ;;
            "git-vendored --force ")
                # registry-protected: the forced update runs install.sh,
                # which declares git-vendored's protected (gcd-2354.5).
                echo "forced update with ${GIT_CONFIG_KEY_0:-}=${GIT_CONFIG_VALUE_0:-}" >> "$STUB_LOG"
                [ -n "${STUB_FORCE_FAIL:-}" ] && exit 8
                [ -n "${STUB_PROTECTED_KEPT:-}" ] && exit 0
                "$REAL_PYTHON3" - "${STUB_PROTECTED_UNSAID:-}" "${STUB_PROTECTED_DROPS_FIELD:-}" <<'PY'
import json, sys
unsaid, drops = sys.argv[1:]
path = ".vendored/manifests/git-vendored.registry"
registry = json.load(open(path))
declared = [".vendored/**", ".github/workflows/install-vendored.yml",
            ".github/workflows/check-vendor.yml"]
was = registry.get("protected")
if was != declared:
    registry["protected"] = declared
    if drops:
        registry.pop("install_branch", None)
    json.dump(registry, open(path, "w"), indent=2)
    if not unsaid:
        print(f"git-vendored's registry: protected was {json.dumps(was)}, is "
              f"{json.dumps(declared)} (what git-vendored declares for this "
              f"repository; {path})")
PY
                exit 0 ;;
            "git-vendored --version "*)
                # A release registering itself (GIT_VENDORED_HANDOVER set).
                echo "register handover=${GIT_VENDORED_HANDOVER:-} version=$4" >> "$STUB_LOG"
                [ -n "${STUB_NO_REGISTER:-}" ] && exit 0
                echo '{"repo": "mangimangi/git-vendored"}' > .vendored/manifests/git-vendored.registry
                exit 0 ;;
            "mangimangi/git-cicd  ")
                # The released git-cicd: a program that generates the
                # workflow from git-vendored's jobs.json and verifies it.
                # git-vendored 0.3.3 installs it as the root vendor, its
                # registry naming no package.
                mkdir -p .vendored/pkg/git-cicd .vendored/configs .vendored/manifests
                echo '{"jobs": {}}' > .vendored/configs/git-cicd.json
                echo '{"repo": "mangimangi/git-cicd"}' > .vendored/manifests/git-cicd.registry
                cat > .vendored/pkg/git-cicd/git-cicd <<'CICD'
#!/bin/bash
echo "git-cicd $*" >> "$STUB_LOG"
wf=.github/workflows/git-cicd-manual-update-vendored.yml
case "$1" in
    generate)
        # git-cicd's refusal of a job asking for a secret its include
        # line's limit leaves out (the old limit of regenerate-old-limit).
        if grep -qF '"update-vendored": {"secrets": ["CICD_WRITE_TOKEN"]}' .vendored/configs/git-cicd.json \
                && grep -qF CICD_READ_TOKEN .vendored/pkg/git-vendored/jobs.json \
                && [ -z "${STUB_OLD_LIMIT_PASSES:-}" ]; then
            echo ".vendored/configs/git-cicd.json: include .vendored/pkg/git-vendored/jobs.json: job update-vendored: secret CICD_READ_TOKEN is not in the include line's limit (allowed: CICD_WRITE_TOKEN); widening it is an edit to the include line" >&2
            exit 1
        fi
        mkdir -p .github/workflows
        cat .vendored/pkg/git-vendored/jobs.json > "$wf" ;;
    verify)
        if [ -n "${STUB_VERIFY_PASSES:-}" ] || cmp -s .vendored/pkg/git-vendored/jobs.json "$wf"; then
            echo "workflows match config"
            exit 0
        fi
        echo "the workflows do not match the config"
        exit 1 ;;
esac
CICD
                chmod +x .vendored/pkg/git-cicd/git-cicd
                exit 0 ;;
            "mangimangi/git-cicd --version 0.6.1")
                # The move case: git-cicd 0.6.1 through the root installer,
                # which leaves it the package git-cicd.
                m=.vendored/manifests/git-cicd
                mkdir -p .vendored/pkg/git-cicd .vendored/manifests
                printf '#!/bin/bash\necho "git-cicd $*" >> "$STUB_LOG"\nexit "${STUB_MOVE_VERIFY_STATUS:-0}"\n' \
                    > .vendored/pkg/git-cicd/git-cicd
                chmod +x .vendored/pkg/git-cicd/git-cicd
                echo .vendored/pkg/git-cicd/git-cicd > "$m.files"
                echo 0.6.1 > "$m.version"
                echo "sha-commit-git-cicd/v0.6.1" > "$m.commit"
                echo '{"repo": "mangimangi/git-cicd", "package": "git-cicd"}' > "$m.registry"
                exit 0 ;;
            "mangimangi/git-cicd:git-semver  ")
                # The move of git-semver to the package.
                [ -n "${STUB_MOVE_FAIL:-}" ] && exit 6
                m=.vendored/manifests/git-semver
                echo "${STUB_MOVED_SEMVER:-0.6.0}" > "$m.version"
                echo "sha-commit-git-semver/v0.6.0" > "$m.commit"
                echo .vendored/pkg/git-semver/git-semver > "$m.files"
                [ -n "${STUB_MOVE_KEEPS_OLD:-}" ] || rm -f .github/workflows/version-bump.yml
                [ -n "${STUB_MOVE_UNLISTS:-}" ] && : > "$m.files"
                [ -n "${STUB_MOVE_NO_REGISTRY:-}" ] || \
                    echo '{"repo": "https://github.com/mangimangi/git-cicd.git", "package": "git-semver"}' > "$m.registry"
                exit 0 ;;
            "mangimangi/git-cicd:git-cicd  ")
                exit 0 ;;
            "all  ")
                if [ -z "${VENDORED_OVERRIDES:-}" ] \
                        && grep -qs '"package": "git-cicd"' .vendored/manifests/git-cicd.registry; then
                    # After the move: nothing to change.
                    echo "all after the move with ${GIT_CONFIG_KEY_0:-}=${GIT_CONFIG_VALUE_0:-}" >> "$STUB_LOG"
                    [ -n "${STUB_MOVE_ALL_CHANGES:-}" ] && touch .changed
                    # The newest release is below the candidate: not
                    # installed (gcd-dd2d.2).
                    [ -n "${STUB_NO_DOWN_LINE:-}" ] || \
                        echo "::warning::git-vendored: installed 7.8.9, latest of https://github.com/mangimangi/git-cicd.git is git-vendored/v0.7.0 (0.7.0); not installed: an update to latest never goes down a version (name it with --version to install it)"
                    [ -z "${STUB_POINTS_AT:-}" ] || \
                        echo "::warning::git-vendored: tag git-vendored/v7.8.9 now points at x, recorded y"
                    echo "results=[]"
                    echo "changed_count=${STUB_MOVE_ALL_COUNT:-0}"
                    exit 0
                fi
                echo "all overrides=${VENDORED_OVERRIDES:-} direct=$DIRECT no_regenerate=${GIT_VENDORED_NO_REGENERATE:-}" >> "$STUB_LOG"
                [ -n "${STUB_ALL_FAIL:-}" ] && exit 4
                m=.vendored/manifests/git-vendored
                overrides="${VENDORED_OVERRIDES:-}"
                if [ -n "$overrides" ]; then
                    # The installed installer hands over to the commit
                    # under test (the candidate run from the checkout
                    # installs it), which installs itself.
                    sha="${overrides##*=}"
                    if [ -n "$DIRECT" ]; then
                        echo "::warning::git-vendored: installing override $sha ($sha), not a release; labels not consulted"
                    else
                        echo "::warning::git-vendored: handing over to override $sha ($sha), not a release; labels not consulted"
                    fi
                    if [ -f .vendored/manifests/no-such-vendor.registry ]; then
                        # The unreadable case: the others update, the run
                        # fails naming the vendor it could not read.
                        echo "$sha" > "$m.version"
                        echo "$sha" > "$m.commit"
                        [ -n "${STUB_SEMVER_STAYS:-}" ] || echo 0.5.0 > .vendored/manifests/git-semver.version
                        echo "results=[{\"vendor\": \"git-semver\", \"new_version\": \"0.5.0\"}, {\"vendor\": \"git-vendored\", \"new_version\": \"$sha\", \"changed\": true}]"
                        [ -n "${STUB_UNNAMED:-}" ] || {
                            echo '::error::no-such-vendor: a "not found" answer usually means a private repository; mark it private ...'
                            echo "::error::no-such-vendor could not be read (could not read x); it was not installed"
                        }
                        exit "${STUB_UNREADABLE_EXIT:-1}"
                    fi
                    regen_failed=""
                    if [ -x .vendored/pkg/git-cicd/git-cicd ]; then
                        # The regenerate cases: the commit under test ships
                        # its jobs.json and regenerates git-cicd's workflows.
                        cp "$CHECKOUT_DIR/templates/jobs.json" .vendored/pkg/git-vendored/jobs.json
                        # git-cicd's package overridden too (gcd-d356):
                        # installed at the commit under test.
                        if [[ ",$overrides" == *",https://github.com/mangimangi/git-cicd.git:git-cicd="* ]] \
                                && grep -qs '"package": "git-cicd"' .vendored/manifests/git-cicd.registry \
                                && [ -z "${STUB_CICD_NOT_OVERRIDDEN:-}" ]; then
                            echo "::warning::git-cicd: installing override $sha ($sha), not a release; labels not consulted"
                            [ -n "${STUB_CICD_NOT_RECORDED:-}" ] || {
                                echo "$sha" > .vendored/manifests/git-cicd.version
                                echo "$sha" > .vendored/manifests/git-cicd.commit
                            }
                        fi
                        if [ -n "${GIT_VENDORED_NO_REGENERATE:-}" ]; then
                            echo "git-cicd generate: not run (GIT_VENDORED_NO_REGENERATE is set, for a test)"
                        elif [ -z "${STUB_NO_REGEN:-}" ]; then
                            if .vendored/pkg/git-cicd/git-cicd generate; then
                                echo "git-cicd generate: workflows changed: .github/workflows/git-cicd-manual-update-vendored.yml"
                            else
                                regen_failed=1
                                [ -n "${STUB_REGEN_UNSAID:-}" ] || \
                                    echo "::error::The workflows could not be regenerated: .vendored/pkg/git-cicd/git-cicd generate failed: x" >&2
                            fi
                        fi
                    fi
                    echo "${STUB_UPGRADE_RECORDS:-$sha}" > "$m.version"
                    echo "$sha" > "$m.commit"
                    [ -n "${STUB_OLD_INSTALLER:-}" ] || cp "$CHECKOUT_DIR/templates/install" .vendored/install
                    echo "results=[{\"vendor\": \"git-vendored\", \"new_version\": \"${STUB_REPORTED:-$sha}\", \"changed\": true}]"
                    echo "changed_count=1"
                    [ -n "$regen_failed" ] && exit 1
                    exit 0
                fi
                newest="${STUB_NEWEST:-0.2.0}"
                if [ "$newest" = 0.2.0 ] && [ -z "${STUB_FIXED:-}" ]; then
                    # 0.2.0's defect: the old installer re-executed.
                    echo "Coordinator updated on disk, re-executing with new version..."
                    printf 'vendor=git-semver\nnew_version=0.5.0\nvendor=git-vendored\nold_version=unknown\nnew_version=%s\nchanged=true\n' \
                        "$(cat "$m.version")"
                    exit 0
                fi
                echo "$newest" > "$m.version"
                echo "sha-commit-$newest" > "$m.commit"
                echo "results=[{\"vendor\": \"git-semver\", \"new_version\": \"0.5.0\"}, {\"vendor\": \"git-vendored\", \"new_version\": \"${STUB_FIRST_REPORTED:-$newest}\", \"changed\": true}]"
                exit 0 ;;
        esac
        [ -n "${STUB_NOTE:-}" ] && echo "::warning::x: labels were not consulted; resolving versions from tags alone"
        version="$4"
        [ "$version" = "${STUB_FAIL_VERSION:-}" ] && exit 5
        mkdir -p .vendored/manifests .vendored/pkg/git-semver
        echo x > .vendored/pkg/git-semver/git-semver
        echo "${STUB_WRITE_VERSION:-$version}" > .vendored/manifests/git-semver.version
        echo "sha-$version" > .vendored/manifests/git-semver.commit
        [ -n "${STUB_NO_REGISTRY:-}" ] || \
            echo '{"repo": "mangimangi/git-semver", "allowed": ["a"]}' \
            > .vendored/manifests/git-semver.registry
        printf '%s\n' .vendored/pkg/git-semver/git-semver ${STUB_EXTRA_FILE:-} \
            > .vendored/manifests/git-semver.files
        if [ "$version" = 0.5.1 ] && [ -z "${STUB_NO_BUMP_WORKFLOW:-}" ]; then
            # The move case's git-semver 0.5.1 ships the bump workflow.
            mkdir -p .github/workflows
            echo bump > .github/workflows/version-bump.yml
            echo .github/workflows/version-bump.yml >> .vendored/manifests/git-semver.files
        fi
        ;;
    */templates/install)
        echo "overrides=$VENDORED_OVERRIDES" >> "$STUB_LOG"
        sha="${VENDORED_OVERRIDES##*=}"
        if [ "${3:-}" = "--pr" ]; then
            [ -n "${STUB_PR_ALLOWED:-}" ] && exit 0
            echo "::error::--pr is refused while VENDORED_OVERRIDES is set: x"
            exit 1
        fi
        mkdir -p .vendored/manifests
        echo "${STUB_OVERRIDE_RECORDS:-$sha}" > .vendored/manifests/git-vendored.version
        echo "$sha" > .vendored/manifests/git-vendored.commit
        echo "::warning::git-vendored: installing override $sha ($sha), not a release; labels not consulted"
        ;;
    .git/proxy.py)
        # refused-header: the stand-in git proxy, started; its port.
        [ -n "${STUB_PROXY_NO_START:-}" ] || echo 4242 > "$3"
        exit 0 ;;
    */update-vendored-workspace)
        # The shipped workspace step, acted out: it reads the list through
        # GIT_CICD (whose workspace list runs this checkout's git-cicd, so
        # python3 again) and starts what the STUB_WS_ variables say.
        echo "workspace step mode=${CICD_INPUT_MODE:-} git_cicd=$GIT_CICD" >> "$STUB_LOG"
        cat git-cicd.workspace.json >> "$STUB_LOG"
        "$GIT_CICD" workspace list --json
        ws="$PWD/.git/workspace"
        if [ "${CICD_INPUT_MODE:-outdated}" = everywhere ]; then
            for r in repo-behind repo-current; do
                "$GIT_CICD" start update-vendored --repo "file://$ws/$r" --input vendor=all
            done
            [ -n "${STUB_WS_EVERYWHERE_ONE:-}" ] || "$GIT_CICD" start update-vendored --input vendor=all
        else
            echo "repo-behind: behind: tool 1.0.0 < ${STUB_WS_TARGET:-1.1.0}; starting the update"
            echo "repo-current: up to date"
            "$GIT_CICD" start update-vendored --repo "file://$ws/repo-behind" --input "vendor=${STUB_WS_VENDOR:-all}"
            [ -z "${STUB_WS_STARTS_CURRENT:-}" ] || \
                "$GIT_CICD" start update-vendored --repo "file://$ws/repo-current" --input vendor=all
        fi
        exit "${STUB_WS_STATUS:-0}" ;;
    .vendored/check)
        echo "check branch=$CICD_SOURCE_BRANCH head=$GITHUB_HEAD_REF" >> "$STUB_LOG"
        if [ "$CICD_SOURCE_BRANCH" = chore/not-a-removal ]; then
            exit "${STUB_OTHER_BRANCH_STATUS:-1}"
        fi
        if [ "$CICD_SOURCE_BRANCH" = owner/set-automerge ]; then
            grep -q '"automerge": true' .vendored/manifests/git-semver.registry || exit 9
            exit "${STUB_AUTOMERGE_STATUS:-0}"
        fi
        if [ "$CICD_SOURCE_BRANCH" = owner/widen-allowed ]; then
            grep -q 'widened/\*\*' .vendored/manifests/git-semver.registry || exit 9
            [ -n "${STUB_WIDEN_UNNAMED:-}" ] || \
                echo ".vendored/manifests/git-semver.registry changes vendor-owned field: allowed"
            exit "${STUB_WIDEN_STATUS:-1}"
        fi
        if [ "$CICD_SOURCE_BRANCH" = owner/regenerate ]; then
            exit "${STUB_REGEN_BRANCH_STATUS:-0}"
        fi
        if [ "$CICD_SOURCE_BRANCH" = chore/install-vendors ] \
                && [ -f .github/workflows/git-cicd-manual-update-vendored.yml ]; then
            # The regenerate cases' update (git-vendored and git-cicd).
            exit "${STUB_REGEN_CHECK_STATUS:-0}"
        fi
        if [ "$CICD_SOURCE_BRANCH" = chore/install-vendors ]; then
            exit "${STUB_MOVE_CHECK_STATUS:-0}"
        fi
        exit "${STUB_CHECK_STATUS:-0}"
        ;;
    .vendored/remove)
        echo "remove $2 $3" >> "$STUB_LOG"
        [ -n "${STUB_REMOVE_FAIL:-}" ] && exit 3
        [ -n "${STUB_REMOVE_KEEPS:-}" ] || rm -f ".vendored/manifests/$2."*
        [ "$2" = a ] && [ -n "${STUB_PKG_REMOVE_KEEPS:-}" ] && echo x > .vendored/manifests/a.registry
        if [ "${3:-}" = "--pr" ]; then
            # The pull request call, made through the gh first on PATH (the
            # step's stub) with the write token, as templates/remove makes it.
            [ -n "${STUB_PR_FAIL:-}" ] && exit 7
            [ -n "${STUB_PR_PRINTS_TOKEN:-}" ] && echo "token: $CICD_WRITE_TOKEN"
            [ -n "${STUB_PR_NO_CALL:-}" ] && { echo "Created PR: https://check-install.invalid/o/r/pull/1"; exit 0; }
            url="$(GH_TOKEN="${STUB_PR_TOKEN:-$CICD_WRITE_TOKEN}" gh pr create --title "chore: remove $2" \
                --body "b" --head "chore/remove-$2" --base "${STUB_PR_BASE:-main}")"
            echo "Created PR: $url"
            exit 0
        fi
        [ -n "${STUB_REMOVE_SILENT:-}" ] || \
            echo "Commit this on a branch named chore/remove-$2: the vendor check accepts the removal there."
        ;;
esac
exit 0
STUB
    chmod +x "$BIN/git" "$BIN/python3"
    # git-vendored's labels as the stub's default branch has them: the
    # newest release labelled, so latest is the one before it.
    export STUB_LABELS='{"format": 1, "versions": {"v0.2.0": [{"name": "defect"}], "v0.1.0": [{"name": "slow"}]}}'
    export HEAD_SHA="0123456789abcdef0123456789abcdef01234567"
    export CHECKOUT_SHA="fedcba9876543210fedcba9876543210fedcba98"
    export CHECKOUT_DIR="$PKG_DIR"
    mkdir -p "$PKG_DIR/templates"
    echo "# the installer under test" > "$PKG_DIR/templates/install"
    echo '# jobs under test "CICD_READ_TOKEN"' > "$PKG_DIR/templates/jobs.json"
}

run_step() { run env PATH="$BIN" "$@" bash "$ROOT/ci/check-install.sh"; }

count() { grep -cF -- "$1" "$STUB_LOG" || true; }

no_scratch_left() { ! ls -d "$WORK"/.check-install.* >/dev/null 2>&1; }

@test "without a token: one anonymous run, with the pins, and the note" {
    run_step
    [ "$status" -eq 0 ]
    [[ "$output" == *"no CICD_WRITE_TOKEN (a pull request from a fork has none): anonymous run only"* ]]
    [[ "$output" == *"check-install: passed"* ]]
    logged "install.sh [7.8.9] checkout=$WORK cwd=$WORK/.check-install."
    logged "python3 [.vendored/install] [mangimangi/git-semver] [--version] [0.1.2] cwd=$WORK/.check-install."
    logged "python3 [.vendored/install] [git-semver] [--version] [0.2.0]"
    logged "python3 [.vendored/check] [--base] [install-commit-sha]"
    logged "check branch=chore/install-git-semver head=chore/install-git-semver"
    logged "git init -q ."
    [ "$(count 'python3 [.vendored/install]')" -eq 47 ]
    ! logged "gh_token=$SENTINEL"
    [ "$(count 'gh_token=<unset> others=')" -eq 124 ]
    [ "$(count 'commit -q -m')" -eq 78 ]
    # the candidate is bootstrapped in seventeen cases (upgrade and
    # unreadable start from it), from the package directory
    [ "$(count 'install.sh [7.8.9]')" -eq 17 ]
    no_scratch_left
}

@test "with a token: anonymous run, then a token run with GH_TOKEN; the token is never printed" {
    run_step CICD_WRITE_TOKEN="$SENTINEL" GH_TOKEN=outer GITHUB_TOKEN=outer \
        VENDOR_PAT=outer CICD_READ_TOKEN=outer
    [ "$status" -eq 0 ]
    [[ "$output" == *"check-install: anonymous run passed"* ]]
    [[ "$output" == *"check-install: token (CICD_WRITE_TOKEN) run passed"* ]]
    [[ "$output" != *"anonymous run only"* ]]
    [[ "$output" != *"$SENTINEL"* ]]
    [[ "$output" != *outer* ]]
    [ "$(count 'gh_token=<unset> others=')" -eq 124 ]
    # the token run leaves out the six cases that read nothing the token
    # changes (ANONYMOUS_ONLY): their 30 calls and 6 bootstraps
    [ "$(count "gh_token=$SENTINEL others=")" -eq 94 ]
    ! logged "others=outer"
    [ "$(count 'install.sh [7.8.9]')" -eq 28 ]
    no_scratch_left
}

@test "every case prints its seconds in each run, and each run its total" {
    run_step CICD_WRITE_TOKEN="$SENTINEL"
    [ "$status" -eq 0 ]
    local name label
    for name in install labelled override remove registry upgrade first unreadable \
            regenerate regenerate-old-limit regenerate-control \
            package package-labelled package-override package-bare \
            refused-header manifest-drop registry-protected workspace move \
            move-config-registry; do
        [ "$(grep -cE "^check-install: time: anonymous run, case $name: [0-9]+s$" <<< "$output")" -eq 1 ]
        case " package package-labelled package-override package-bare refused-header workspace " in
            *" $name "*)
                ! grep -qE "^check-install: time: token \(CICD_WRITE_TOKEN\) run, case $name: " <<< "$output" ;;
            *)
                [ "$(grep -cE "^check-install: time: token \(CICD_WRITE_TOKEN\) run, case $name: [0-9]+s$" <<< "$output")" -eq 1 ] ;;
        esac
    done
    for label in "anonymous" "token \(CICD_WRITE_TOKEN\)"; do
        [ "$(grep -cE "^check-install: time: $label run: [0-9]+s$" <<< "$output")" -eq 1 ]
    done
    # exactly the six cases are left out of the token run, each said once
    [ "$(grep -c ", not run: it reads nothing the token changes" <<< "$output")" -eq 6 ]
}

@test "without a token, no case is left out and no token run is timed" {
    run_step
    [ "$status" -eq 0 ]
    [[ "$output" != *"not run: it reads nothing the token changes"* ]]
    [[ "$output" != *"time: token"* ]]
    grep -qE "^check-install: time: anonymous run, case workspace: [0-9]+s$" <<< "$output"
}

@test "an empty CICD_WRITE_TOKEN: anonymous run only" {
    run_step CICD_WRITE_TOKEN=
    [ "$status" -eq 0 ]
    [[ "$output" == *"anonymous run only"* ]]
    [ "$(count 'install.sh [7.8.9]')" -eq 17 ]
}

@test "the checkout's extraheader is copied into the scratch, its value never printed" {
    run_step CICD_WRITE_TOKEN="$SENTINEL"
    [ "$status" -eq 0 ]
    logged "git -C $WORK get-regexp"
    # every case of the anonymous run (21) and of the token run (15: the
    # six of ANONYMOUS_ONLY left out)
    [ "$(wc -l < "$STUB_GIT_CONFIG")" -eq 36 ]
    while IFS=$'\t' read -r dir key value; do
        [[ "$dir" == "$WORK/.check-install."* ]]
        [ "$key" = "http.https://github.com/.extraheader" ]
        [ "$value" = "$HEADER_VALUE" ]
    done < "$STUB_GIT_CONFIG"
    [[ "$output" == *"copied 1 http extraheader entry from the checkout"* ]]
    [[ "$output" != *"c2VjcmV0LWhlYWRlci12YWx1ZQ"* ]]
}

@test "no extraheader in the checkout: none copied" {
    run_step STUB_HEADERS=
    [ "$status" -eq 0 ]
    [[ "$output" == *"copied 0 http extraheader entries"* ]]
    [ ! -s "$STUB_GIT_CONFIG" ]
}

@test "a failing install fails the step and removes the scratch" {
    run_step STUB_FAIL_VERSION=0.1.2 CICD_WRITE_TOKEN="$SENTINEL"
    [ "$status" -eq 1 ]
    [[ "$output" == *"::error::check-install: install of mangimangi/git-semver 0.1.2 failed"* ]]
    [[ "$output" == *"::error::check-install: anonymous run, case install, failed (exit 1)"* ]]
    ! logged "[git-semver] [--version] [0.2.0]"
    [ "$(count 'install.sh [7.8.9]')" -eq 1 ]
    [[ "$output" != *"$SENTINEL"* ]]
    no_scratch_left
}

@test "a failing update fails the step" {
    run_step STUB_FAIL_VERSION=0.2.0
    [ "$status" -eq 1 ]
    [[ "$output" == *"anonymous run, case install, failed"* ]]
    ! logged "[.vendored/check]"
    no_scratch_left
}

@test "a failing bootstrap fails the step" {
    run_step STUB_BOOTSTRAP_STATUS=2
    [ "$status" -eq 1 ]
    ! logged "python3 [.vendored/install]"
    no_scratch_left
}

@test "the bootstrap's shipped jobs file and step scripts are checked" {
    local f
    for f in update-vendored.sh remove-vendored.sh update-vendored-workspace jobs.json; do
        : > "$STUB_LOG"
        run_step STUB_NOT_SHIPPED="$f"
        [ "$status" -eq 1 ]
        [[ "$output" == *"the bootstrap did not install .vendored/pkg/git-vendored/$f"* ]]
        ! logged "python3 [.vendored/install]"
        no_scratch_left
    done
}

@test "a shipped file missing from the manifest fails the step" {
    run_step STUB_NOT_LISTED=jobs.json
    [ "$status" -eq 1 ]
    [[ "$output" == *".vendored/pkg/git-vendored/jobs.json is not listed in .vendored/manifests/git-vendored.files"* ]]
    no_scratch_left
}

@test "a shipped step script that is not executable fails the step" {
    run_step STUB_NOT_EXECUTABLE=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"installed .vendored/pkg/git-vendored/update-vendored.sh not executable"* ]]
    no_scratch_left
}

@test "a wrong installed version fails the step" {
    run_step STUB_WRITE_VERSION=0.0.1
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-semver is at 0.0.1, expected 0.1.2"* ]]
    no_scratch_left
}

@test "a file listed in the manifest but missing fails the step" {
    run_step STUB_EXTRA_FILE=.vendored/pkg/git-semver/missing
    [ "$status" -eq 1 ]
    [[ "$output" == *".vendored/pkg/git-semver/missing (in .vendored/manifests/git-semver.files) is missing"* ]]
}

@test "a failing .vendored/check fails the step" {
    run_step STUB_CHECK_STATUS=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"anonymous run, case install, failed (exit 1)"* ]]
    no_scratch_left
}

# ── labels and overrides ──────────────────────────────────────────────────

@test "install: nothing says labels were not consulted, else the step fails" {
    run_step
    [ "$status" -eq 0 ]
    [[ "$output" != *"labels were not consulted"* ]]
    [[ "$output" == *"anonymous run, case install, passed"* ]]
    run_step STUB_NOTE=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"not expected in the output: labels were not consulted"* ]]
    no_scratch_left
}

@test "labelled: 0.0.33 refused; latest is what tags and labels give" {
    run_step
    [ "$status" -eq 0 ]
    logged "python3 [.vendored/install] [git-vendored] [--version] [0.0.33]"
    logged "python3 [.vendored/install] [git-vendored] cwd="
    # the labelled copy of git-vendored's source it builds, and reads
    logged "git init -q --bare .git/gv-labelled.git"
    logged "git -C .git/gv-labelled.git fetch -q https://github.com/mangimangi/git-vendored.git +refs/tags/*:refs/tags/* +HEAD:refs/heads/main"
    logged "git -C .git/gv-labelled.git hash-object -w --stdin"
    logged " commit-tree  -p main -m release-labels.json"
    logged "git -C .git/gv-labelled.git mktree"
    logged "git -C .git/gv-labelled.git update-ref refs/heads/main"
    logged "labelled reads url.file://$WORK/.check-install."
    logged "/.git/gv-labelled.git.insteadOf=https://github.com/mangimangi/git-vendored.git"
    logged "git init -q .git/gv-labels"
    logged "git -C .git/gv-labels fetch -q --depth 1 https://github.com/mangimangi/git-vendored.git HEAD"
    logged "git -C .git/gv-labels show FETCH_HEAD:release-labels.json"
    [[ "$output" == *"git-vendored 0.0.33 refused, nothing changed"* ]]
    [[ "$output" == *"latest git-vendored is 0.1.0, past the labelled history"* ]]
    [[ "$output" == *"anonymous run, case labelled, passed"* ]]
}

@test "labelled: latest from the candidate installs nothing and says so" {
    run_step
    [ "$status" -eq 0 ]
    [[ "$output" == *"::warning::git-vendored: installed 7.8.9, latest of https://github.com/mangimangi/git-vendored.git is 0.1.0"* ]]
    [[ "$output" == *"latest (0.1.0) below the candidate 7.8.9 installed nothing"* ]]
    [[ "$output" == *"latest git-vendored is 0.1.0, past the labelled history"* ]]
    [[ "$output" != *"case labelled, failed"* ]]
}

@test "labelled: latest that goes down from the candidate fails the step" {
    run_step STUB_LATEST_GOES_DOWN=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"latest took git-vendored from 7.8.9 down to 0.1.0"* ]]
}

@test "labelled: latest from the candidate without the never-goes-down line fails the step" {
    run_step STUB_NO_DOWN_WARNING=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"expected in the output: ::warning::git-vendored: installed 7.8.9"* ]]
}

@test "labelled: latest from the candidate that fails fails the step" {
    run_step STUB_LATEST_STATUS=3
    [ "$status" -eq 1 ]
    [[ "$output" == *"latest from the candidate 7.8.9 failed"* ]]
}

@test "labelled: latest from the candidate that changes the tree fails the step" {
    run_step STUB_LATEST_CHANGES=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"latest below the candidate changed the working tree"* ]]
}

@test "labelled: 0.0.33 not refused fails the step" {
    run_step STUB_NOT_REFUSED=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-vendored 0.0.33 (labelled) was not refused"* ]]
}

@test "labelled: a refusal that changes the tree fails the step" {
    run_step STUB_REFUSAL_CHANGES=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"the refused install changed the working tree"* ]]
}

@test "labelled: latest installing a labelled version fails the step" {
    run_step STUB_GV_INSTALLS=0.0.32 STUB_LATEST_RESOLVES=0.1.0
    [ "$status" -eq 1 ]
    [[ "$output" == *"latest installed the labelled git-vendored 0.0.32"* ]]
}

@test "labelled: latest other than the tags and labels give fails the step" {
    run_step STUB_GV_INSTALLS=0.2.0 STUB_LATEST_RESOLVES=0.1.0
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-vendored is at 0.2.0, its tags and labels give 0.1.0"* ]]
}

@test "labelled: with no labels file, latest is the newest release" {
    run_step STUB_NO_LABELS_FILE=1 STUB_GV_INSTALLS=0.2.0
    [[ "$output" == *"latest git-vendored is 0.2.0, past the labelled history"* ]]
}

@test "labelled: the labelled copy that cannot be built fails the step" {
    run_step STUB_GV_LABELLED_STATUS=128
    [ "$status" -eq 1 ]
    [[ "$output" == *"cannot fetch https://github.com/mangimangi/git-vendored.git"* ]]
    [[ "$output" == *"anonymous run, case labelled, failed"* ]]
    no_scratch_left
}

@test "labelled: every release labelled fails the step" {
    run_step STUB_LABELS='{"format": 1, "versions": {"v0.2.0": [{"name": "eol"}], "v0.1.0": [{"name": "defect"}], "v0.0.9": [{"name": "defect"}]}}'
    [ "$status" -eq 1 ]
    [[ "$output" == *"no release of https://github.com/mangimangi/git-vendored.git is free of labels"* ]]
}

@test "labelled: the labels cannot be fetched fails the step" {
    run_step STUB_LABELS_FETCH_STATUS=128
    [ "$status" -eq 1 ]
    [[ "$output" == *"cannot fetch the default branch of https://github.com/mangimangi/git-vendored.git"* ]]
    no_scratch_left
}

@test "override: --pr refused, then installed at the head of main's sha" {
    run_step
    [ "$status" -eq 0 ]
    logged "git ls-remote https://github.com/mangimangi/git-vendored.git refs/heads/main"
    logged "python3 [$WORK/git-vendored/templates/install] [git-vendored] [--pr]"
    logged "python3 [$WORK/git-vendored/templates/install] [git-vendored] cwd="
    # The new name: this commit's installer reads it; the old is not set.
    logged "overrides=https://github.com/mangimangi/git-vendored.git=$HEAD_SHA"
    [[ "$output" == *"git-vendored installed at override $HEAD_SHA"* ]]
    [[ "$output" == *"anonymous run, case override, passed"* ]]
    # The override is never set for the other cases' single installs.
    ! grep -F "[.vendored/install]" "$STUB_LOG" | grep -qF "overrides=" || false
}

@test "override: --pr allowed fails the step" {
    run_step STUB_PR_ALLOWED=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"--pr under an override was not refused"* ]]
}

@test "override: a version other than the sha fails the step" {
    run_step STUB_OVERRIDE_RECORDS=main
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-vendored's version is main, expected the override $HEAD_SHA"* ]]
}

@test "override: no head of main fails the step" {
    run_step STUB_NO_HEAD=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"cannot read the head of"* ]]
    no_scratch_left
}

# ── a removal through the vendor check ────────────────────────────────────

@test "remove: removed on chore/remove-git-semver, the check passes there and fails elsewhere" {
    run_step
    [ "$status" -eq 0 ]
    logged "git checkout -q -b chore/remove-git-semver"
    logged "python3 [.vendored/remove] [git-semver] [--force]"
    logged "check branch=chore/remove-git-semver head=chore/remove-git-semver"
    logged "check branch=chore/not-a-removal head=chore/not-a-removal"
    [[ "$output" == *"git-semver removed on chore/remove-git-semver, the vendor check passed there and only there"* ]]
    [[ "$output" == *"anonymous run, case remove, passed"* ]]
}

@test "remove: --pr against a scratch origin, the call into the starting branch, the pushed branch checked" {
    run_step
    [ "$status" -eq 0 ]
    logged "git checkout -q -f main"
    logged "git branch -q -D chore/remove-git-semver"
    logged "git init -q --bare $WORK/.check-install."
    logged "git remote add origin $WORK/.check-install."
    logged "python3 [.vendored/remove] [git-semver] [--pr]"
    logged "rev-parse refs/heads/chore/remove-git-semver~1"
    logged "git fetch -q origin chore/remove-git-semver"
    logged "git checkout -q --detach FETCH_HEAD"
    [ "$(count 'check branch=chore/remove-git-semver head=chore/remove-git-semver')" -eq 2 ]
    [[ "$output" == *"--pr pushed chore/remove-git-semver to a scratch origin (one commit, the vendor check passes), proposed it into main, back on main"* ]]
    [[ "$output" != *"check-install-fake-write-token"* ]]
}

@test "remove: a failing --pr fails the step" {
    run_step STUB_PR_FAIL=1
    [ "$status" -eq 1 ]
    [[ "$output" == *".vendored/remove git-semver --pr failed"* ]]
}

@test "remove: --pr printing the token fails the step" {
    run_step STUB_PR_PRINTS_TOKEN=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"not expected in the output: check-install-fake-write-token"* ]]
}

@test "remove: --pr making no pull request call fails the step" {
    run_step STUB_PR_NO_CALL=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"made no pull request call"* ]]
}

@test "remove: a pull request into another branch fails the step" {
    run_step STUB_PR_BASE=elsewhere
    [ "$status" -eq 1 ]
    [[ "$output" == *"the pull request is not into main"* ]]
}

@test "remove: a pull request call without the write token fails the step" {
    run_step STUB_PR_TOKEN=other
    [ "$status" -eq 1 ]
    [[ "$output" == *"not made with the write token"* ]]
}

@test "remove: --pr leaving the checkout elsewhere fails the step" {
    run_step STUB_NOW_ON=chore/remove-git-semver
    [ "$status" -eq 1 ]
}

@test "remove: a pushed branch that is not one commit on the start fails the step" {
    run_step STUB_PUSHED_PARENT=other-sha
    [ "$status" -eq 1 ]
    [[ "$output" == *"the pushed chore/remove-git-semver is not one commit on main"* ]]
}

@test "remove: a failing remove fails the step" {
    run_step STUB_REMOVE_FAIL=1
    [ "$status" -eq 1 ]
    [[ "$output" == *".vendored/remove git-semver failed"* ]]
}

@test "remove: no branch named by remove fails the step" {
    run_step STUB_REMOVE_SILENT=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"expected in the output: chore/remove-git-semver"* ]]
}

@test "remove: a manifest left behind fails the step" {
    run_step STUB_REMOVE_KEEPS=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-semver's manifest is still there after its removal"* ]]
}

@test "remove: the check failing on the removal branch fails the step" {
    run_step STUB_CHECK_STATUS=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"failed (exit 1)"* ]]
}

@test "remove: the check passing on another branch fails the step" {
    run_step STUB_OTHER_BRANCH_STATUS=0
    [ "$status" -eq 1 ]
    [[ "$output" == *"the removal of git-semver passed the vendor check on another branch"* ]]
}

# ── a repository-owned registry field (gv-8c5a) ───────────────────────────

@test "registry: automerge set passes the check on its branch, allowed widened fails it" {
    run_step
    [ "$status" -eq 0 ]
    logged "git checkout -q -b owner/set-automerge"
    logged "check branch=owner/set-automerge head=owner/set-automerge"
    logged "git checkout -q -b owner/widen-allowed"
    logged "check branch=owner/widen-allowed head=owner/widen-allowed"
    [[ "$output" == *"git-semver's registry: automerge may change on an ordinary branch, allowed may not"* ]]
    [[ "$output" == *"anonymous run, case registry, passed"* ]]
}

@test "registry: no .registry after the install fails the step" {
    run_step STUB_NO_REGISTRY=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-semver has no .registry after its install"* ]]
}

@test "registry: the check failing on automerge fails the step" {
    run_step STUB_AUTOMERGE_STATUS=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"setting automerge in git-semver's registry failed the vendor check"* ]]
}

@test "registry: the check passing on a widened allowed fails the step" {
    run_step STUB_WIDEN_STATUS=0
    [ "$status" -eq 1 ]
    [[ "$output" == *"widening allowed in git-semver's registry passed the vendor check"* ]]
}

@test "registry: a violation that does not name allowed fails the step" {
    run_step STUB_WIDEN_UNNAMED=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"expected in the output: .vendored/manifests/git-semver.registry changes vendor-owned field: allowed"* ]]
}

# ── from an installed release (gv-27ec) ───────────────────────────────────

@test "upgrade: the bootstrapped package hands over within this repository to the commit under test" {
    run_step
    [ "$status" -eq 0 ]
    logged "git -C $WORK rev-parse HEAD"
    logged "all overrides=https://github.com/mangimangi/git-cicd.git:git-vendored=$CHECKOUT_SHA direct= "
    [[ "$output" == *"all from the bootstrapped package git-vendored 7.8.9 handed over within https://github.com/mangimangi/git-cicd.git and ended at $CHECKOUT_SHA"* ]]
    [[ "$output" == *"anonymous run, case upgrade, passed"* ]]
    # No release of mangimangi/git-vendored is cloned for it: only first
    # and the regenerate cases start from one.
    [ "$(grep -c "^release install.sh \[0.2.0\]" "$STUB_LOG")" -eq 0 ]
    # The override is set for that run, the unreadable case's and the three
    # regenerate cases'.
    [ "$(grep -c "^all overrides=https" "$STUB_LOG")" -eq 5 ]
    # Between the bootstrap and the first overridden all (the upgrade
    # case's), git-semver 0.1.2 is installed: a vendor that sorts before
    # git-vendored, as the update job meets one.
    run awk '/^install.sh \[7.8.9\]/ { sem = "missing" }
             /python3 \[.vendored\/install\] \[mangimangi\/git-semver\] \[--version\] \[0.1.2\]/ && sem { sem = "ordered" }
             /^all overrides=https/ { print sem; exit }' "$STUB_LOG"
    [ "$output" = ordered ]
    [ "$(grep -cx "all overrides= direct= no_regenerate=" "$STUB_LOG")" -eq 1 ]
}

@test "upgrade: a registry that does not name the package fails the step" {
    run_step STUB_PKG_REGISTRY_PACKAGE=
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-vendored.registry does not name https://github.com/mangimangi/git-cicd.git and the package git-vendored"* ]]
}

@test "first: the newest release is the highest v<X.Y.Z> tag" {
    run_step STUB_NEWEST=0.12.3 STUB_FIXED=1 STUB_GV_INSTALLS=0.12.3
    [ "$status" -eq 0 ]
    [[ "$output" == *"all from registered git-vendored 0.1.0 ended at 0.12.3"* ]]
}

@test "no release tags fails the step (labelled, the first case to read them)" {
    run_step STUB_NO_TAGS=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"no release of https://github.com/mangimangi/git-vendored.git is free of labels"* ]]
    no_scratch_left
}

@test "a failing clone of a release fails the step (first, the first case to clone)" {
    run_step STUB_CLONE_FAIL=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"cannot clone git-vendored v0.1.0"* ]]
    [[ "$output" == *"case first, failed"* ]]
}

@test "a release that does not register itself fails the step" {
    run_step STUB_NO_REGISTER=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-vendored 0.1.0 did not register itself"* ]]
}

@test "a failing all fails the step (upgrade, the first case to run all)" {
    run_step STUB_ALL_FAIL=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"all from git-vendored 7.8.9 to $CHECKOUT_SHA failed"* ]]
}

@test "upgrade: git-vendored left at another version fails the step" {
    run_step STUB_UPGRADE_RECORDS=0.2.0
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-vendored is at '0.2.0', expected $CHECKOUT_SHA"* ]]
}

@test "upgrade: a reported version other than the manifest's fails the step" {
    run_step STUB_REPORTED=0.1.0
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-vendored was reported at '0.1.0', its manifest says $CHECKOUT_SHA"* ]]
}

@test "upgrade: an installer other than the one under test fails the step" {
    run_step STUB_OLD_INSTALLER=1
    [ "$status" -eq 1 ]
    [[ "$output" == *".vendored/install is not the installer under test"* ]]
}

@test "first: while 0.2.0 is the newest, the known result is asserted and said" {
    run_step
    [ "$status" -eq 0 ]
    logged "release install.sh [0.1.0]"
    logged "register handover=0.1.0 version=0.1.0"
    [[ "$output" == *"known result: the newest release, 0.2.0, leaves a registered 0.1.0 at 0.1.0 (gv-27ec"* ]]
    [[ "$output" == *"anonymous run, case first, passed"* ]]
}

@test "first: 0.2.0 newest but git-vendored updated is not the known result" {
    run_step STUB_FIXED=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"expected in the output: Coordinator updated on disk, re-executing"* ]]
}

@test "first: a fixed newest release must be reached" {
    run_step STUB_NEWEST=0.2.1 STUB_GV_INSTALLS=0.2.1
    [ "$status" -eq 0 ]
    logged "ls-remote --tags https://github.com/mangimangi/git-vendored.git refs/tags/v0.2.1^{} refs/tags/v0.2.1"
    [[ "$output" == *"all from registered git-vendored 0.1.0 ended at 0.2.1"* ]]
    [[ "$output" != *"known result"* ]]
}

@test "first: a fixed newest release reported at another version fails the step" {
    run_step STUB_NEWEST=0.2.1 STUB_GV_INSTALLS=0.2.1 STUB_FIRST_REPORTED=0.1.0
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-vendored was reported at '0.1.0', its manifest says 0.2.1"* ]]
}

@test "unreadable: all goes past the unreadable vendor, updates the others, fails naming it" {
    run_step
    [ "$status" -eq 0 ]
    logged "python3 [.vendored/install] [mangimangi/git-semver] [--version] [0.1.2]"
    [[ "$output" == *"all went past the unreadable no-such-vendor: git-semver 0.5.0 and git-vendored $CHECKOUT_SHA installed"* ]]
    [[ "$output" == *"anonymous run, case unreadable, passed"* ]]
    [ "$(grep -c "^all overrides=https" "$STUB_LOG")" -eq 5 ]
}

@test "unreadable: all exiting 0 fails the step" {
    run_step STUB_UNREADABLE_EXIT=0
    [ "$status" -eq 1 ]
    [[ "$output" == *"all with the unreadable no-such-vendor exited 0"* ]]
    no_scratch_left
}

@test "unreadable: the vendor not named fails the step" {
    run_step STUB_UNNAMED=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"expected in the output: ::error::no-such-vendor could not be read"* ]]
}

@test "unreadable: the real vendor not updated fails the step" {
    run_step STUB_SEMVER_STAYS=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-semver was not updated past 0.1.2 (it is at '0.1.2')"* ]]
}

# ── a refused header (gcd-2354.1) ───────────────────────────────────────

@test "refused-header: placeholder tokens, git's helper, the line said, a installed, in the anonymous run only" {
    run_step CICD_WRITE_TOKEN="$SENTINEL"
    [ "$status" -eq 0 ]
    [[ "$output" == *"check-install: anonymous run, case refused-header, passed"* ]]
    [[ "$output" != *"check-install: token (CICD_WRITE_TOKEN) run, case refused-header, passed"* ]]
    [[ "$output" == *"check-install: token (CICD_WRITE_TOKEN) run, case refused-header, not run: it reads nothing the token changes (the anonymous run proved it)"* ]]
    [[ "$output" == *"::notice::http://127.0.0.1:4242/vendor-suite.git: the token's Authorization header was refused"* ]]
    [[ "$output" == *"check-install: a placeholder token's header refused, a installed with git's own credentials"* ]]
    logged "git clone -q --bare $WORK/.check-install."
    logged "python3 [.git/proxy.py] [$WORK/.check-install."
    p=check-install-placeholder-token
    [ "$(count "refused-header tokens=$p|$p|$p helper=credential.helper")" -eq 1 ]
    [[ "$output" != *"$SENTINEL"* ]]
    no_scratch_left
}

@test "refused-header: the install failing fails the step" {
    run_step STUB_FALLBACK_FAIL=1
    [ "$status" -ne 0 ]
    [[ "$output" == *"the install with a placeholder token through the proxy failed (exit 1)"* ]]
    [[ "$output" == *"anonymous run, case refused-header, failed"* ]]
    no_scratch_left
}

@test "refused-header: the fallback not said fails the step" {
    run_step STUB_FALLBACK_UNSAID=1
    [ "$status" -ne 0 ]
    [[ "$output" == *"expected in the output: ::notice::http://127.0.0.1:4242/vendor-suite.git: the token's Authorization header was refused"* ]]
}

@test "refused-header: the placeholder printed fails the step" {
    run_step STUB_FALLBACK_PRINTS_TOKEN=1
    [ "$status" -ne 0 ]
    [[ "$output" == *"not expected in the output: check-install-placeholder-token"* ]]
}

@test "refused-header: a proxy that does not start fails the step" {
    run_step STUB_PROXY_NO_START=1
    [ "$status" -ne 0 ]
    [[ "$output" == *"the stand-in git proxy did not start"* ]]
}

# ── the manifest lists what is there (gcd-2354.2) ───────────────────────

@test "manifest-drop: the deleted workflows dropped, not installed again, the check on the install branch" {
    run_step CICD_WRITE_TOKEN="$SENTINEL"
    [ "$status" -eq 0 ]
    [[ "$output" == *"check-install: anonymous run, case manifest-drop, passed"* ]]
    [[ "$output" == *"check-install: token (CICD_WRITE_TOKEN) run, case manifest-drop, passed"* ]]
    [[ "$output" == *"git-vendored: dropped from .vendored/manifests/git-vendored.files (not there): .github/workflows/install-vendored.yml, .github/workflows/check-vendor.yml"* ]]
    [[ "$output" == *"check-install: deleted workflows dropped from git-vendored's manifest, not installed again"* ]]
    logged "check branch=chore/install-git-vendored head=chore/install-git-vendored"
    no_scratch_left
}

@test "manifest-drop: no workflows from the bootstrap fails the step" {
    run_step STUB_NO_WORKFLOWS=1
    [ "$status" -ne 0 ]
    [[ "$output" == *"the bootstrap installed no .github/workflows/install-vendored.yml"* ]]
}

@test "manifest-drop: a manifest still listing them fails the step" {
    run_step STUB_NO_DROP=1
    [ "$status" -ne 0 ]
    [[ "$output" == *".github/workflows/install-vendored.yml is still listed in .vendored/manifests/git-vendored.files"* ]]
}

@test "manifest-drop: a workflow installed again fails the step" {
    run_step STUB_REINSTALLS=1
    [ "$status" -ne 0 ]
    [[ "$output" == *".github/workflows/check-vendor.yml was installed again"* ]]
}

@test "manifest-drop: the drop not said fails the step" {
    run_step STUB_DROP_UNSAID=1
    [ "$status" -ne 0 ]
    [[ "$output" == *"expected in the output: git-vendored: dropped from .vendored/manifests/git-vendored.files (not there): "* ]]
}

# ── git-vendored's declared protected (gcd-2354.5) ──────────────────────

@test "registry-protected: medici's protected replaced, said once, the generated workflow passes the check" {
    run_step CICD_WRITE_TOKEN="$SENTINEL"
    [ "$status" -eq 0 ]
    [[ "$output" == *"check-install: anonymous run, case registry-protected, passed"* ]]
    [[ "$output" == *"check-install: token (CICD_WRITE_TOKEN) run, case registry-protected, passed"* ]]
    [[ "$output" == *"git-vendored's registry: protected was [\".github/**\", \".vendored/**\"], is [\".vendored/**\", \".github/workflows/install-vendored.yml\", \".github/workflows/check-vendor.yml\"]"* ]]
    [[ "$output" == *"check-install: medici's protected replaced by git-vendored's declared one, said once"* ]]
    logged "check branch=owner/regenerate head=owner/regenerate"
    [ "$(count "forced update with url.file://$WORK/.check-install.")" -eq 4 ]
    no_scratch_left
}

@test "registry-protected: a failing update fails the step" {
    run_step STUB_FORCE_FAIL=1
    [ "$status" -ne 0 ]
    [[ "$output" == *".vendored/install git-vendored --force failed"* ]]
}

@test "registry-protected: protected kept as medici's fails the step" {
    run_step STUB_PROTECTED_KEPT=1
    [ "$status" -ne 0 ]
    [[ "$output" == *"expected in the output: git-vendored's registry: protected was"* ]]
}

@test "registry-protected: the replacement not said fails the step" {
    run_step STUB_PROTECTED_UNSAID=1
    [ "$status" -ne 0 ]
    [[ "$output" == *"expected in the output: git-vendored's registry: protected was"* ]]
}

@test "registry-protected: another field lost fails the step" {
    run_step STUB_PROTECTED_DROPS_FIELD=1
    [ "$status" -ne 0 ]
    [[ "$output" == *"is not medici's with git-vendored's declared protected"* ]]
}

@test "registry-protected: the check reporting the generated workflow fails the step" {
    run_step STUB_REGEN_BRANCH_STATUS=1
    [ "$status" -ne 0 ]
    [[ "$output" == *".vendored/check reports a change to .github/workflows/git-cicd-pull-request.yml"* ]]
}

# ── package vendors (gv-38d8.5) ─────────────────────────────────────────

@test "package cases run by name in the anonymous run only, each named as not run in the token run" {
    run_step CICD_WRITE_TOKEN="$SENTINEL"
    [ "$status" -eq 0 ]
    for name in package package-labelled package-override package-bare; do
        [[ "$output" == *"check-install: anonymous run, case $name, passed"* ]]
        [[ "$output" != *"check-install: token (CICD_WRITE_TOKEN) run, case $name, passed"* ]]
        [[ "$output" == *"check-install: token (CICD_WRITE_TOKEN) run, case $name, not run: it reads nothing the token changes (the anonymous run proved it)"* ]]
    done
    [[ "$output" != *"$SENTINEL"* ]]
    no_scratch_left
}

@test "package: added at 1.0.0, updated, removed; the check on each branch" {
    run_step
    [ "$status" -eq 0 ]
    logged "git init -q -b main $WORK/.check-install."
    logged "python3 [.vendored/install] [file://$WORK/.check-install."
    logged "/.git/vendor-suite:a] [--version] [1.0.0]"
    logged "python3 [.vendored/install] [a] cwd="
    logged "check branch=chore/install-a head=chore/install-a"
    logged "remove a --force"
    logged "check branch=chore/remove-a head=chore/remove-a"
    [[ "$output" == *"check-install: package a 1.0.0 installed, manifests complete"* ]]
    [[ "$output" == *"check-install: package a 1.1.0 installed, manifests complete"* ]]
    [[ "$output" == *"check-install: package a added, updated and removed through git"* ]]
}

@test "package: an update to another version fails the step" {
    run_step STUB_UPDATE_TO=1.0.1
    [ "$status" -ne 0 ]
    [[ "$output" == *"a is at '1.0.1', expected 1.1.0"* ]]
    [[ "$output" == *"case package, failed"* ]]
}

@test "package: an installer not given VENDOR_PACKAGE fails the step" {
    run_step STUB_PKG_ENV=unset
    [ "$status" -ne 0 ]
    [[ "$output" == *"a's installer was not given VENDOR_REF=a/v1.0.0, VENDOR_PACKAGE=a"* ]]
}

@test "package: the root's tool.sh installed for a package fails the step" {
    run_step STUB_PKG_TOOL=root
    [ "$status" -ne 0 ]
    [[ "$output" == *"a's tool.sh is not a/tool.sh at 1.0.0"* ]]
}

@test "package: a registry without the package fails the step" {
    run_step STUB_PKG_RECORDS=other
    [ "$status" -ne 0 ]
    [[ "$output" == *".vendored/manifests/a.registry does not record repo and package"* ]]
}

@test "package: a file listed but missing fails the step" {
    run_step STUB_PKG_EXTRA_FILE=.vendored/pkg/a/missing
    [ "$status" -ne 0 ]
    [[ "$output" == *".vendored/pkg/a/missing (in .vendored/manifests/a.files) is missing"* ]]
}

@test "package: a manifest left by the removal fails the step" {
    run_step STUB_PKG_REMOVE_KEEPS=1
    [ "$status" -ne 0 ]
    [[ "$output" == *"a.registry was not removed"* ]]
}

@test "package-labelled: refused for a, a passed over, b and the root at 1.1.0" {
    run_step
    [ "$status" -eq 0 ]
    logged "/.git/vendor-suite:a] [--version] [1.1.0]"
    logged "/.git/vendor-suite:b] cwd="
    logged "/.git/vendor-suite] cwd="
    [[ "$output" == *"::error::a a/v1.1.0 is ruled out by a label"* ]]
    [[ "$output" == *"a: passed over a/v1.1.0 (newer than a/v1.0.0)"* ]]
    [[ "$output" == *"check-install: a/v1.1.0 refused for a only; b and the root at 1.1.0"* ]]
}

@test "package-labelled: the labelled version installed fails the step" {
    run_step STUB_LABEL_IGNORED=1
    [ "$status" -ne 0 ]
    [[ "$output" == *"a 1.1.0 (labelled) was not refused"* ]]
}

@test "package-labelled: a refusal that changes the tree fails the step" {
    run_step STUB_PKG_REFUSAL_CHANGES=1
    [ "$status" -ne 0 ]
    [[ "$output" == *"case package-labelled, failed"* ]]
    [[ "$output" == *"the refused install changed the working tree"* ]]
}

@test "package-labelled: the root at another version fails the step" {
    run_step STUB_ROOT_VERSION=1.0.0
    [ "$status" -ne 0 ]
    [[ "$output" == *"the root vendor is not at 1.1.0"* ]]
}

@test "package-override: one repository-URL override installs a and b at one commit" {
    run_step
    [ "$status" -eq 0 ]
    [[ "$output" == *"a: installing override suite-HEAD (suite-HEAD)"* ]]
    [[ "$output" == *"b: installing override suite-HEAD (suite-HEAD)"* ]]
    [[ "$output" == *"one repository-URL override installed a and b at suite-HEAD"* ]]
}

@test "package-override: a package the override does not reach fails the step" {
    run_step STUB_OVERRIDE_SKIPS=b
    [ "$status" -ne 0 ]
    [[ "$output" == *"expected in the output: b: installing override"* ]]
}

@test "package-bare: the bare address lists both packages and installs nothing" {
    run_step
    [ "$status" -eq 0 ]
    [[ "$output" == *"it releases packages: a, b"* ]]
    [[ "$output" == *"the bare address listed packages a and b, nothing installed"* ]]
}

@test "package-bare: a bare address that installs fails the step" {
    run_step STUB_BARE_INSTALLS=1
    [ "$status" -ne 0 ]
    [[ "$output" == *"the bare address of a packages-only repository installed"* ]]
}

@test "package-bare: a list without b fails the step" {
    run_step STUB_BARE_ONE=1
    [ "$status" -ne 0 ]
    [[ "$output" == *"expected in the output: .vendored/install file://"* ]]
}

# ── regenerate (gv-5bd7) ──────────────────────────────────────────────────

@test "regenerate cases run by name in both runs" {
    run_step CICD_WRITE_TOKEN="$SENTINEL"
    [ "$status" -eq 0 ]
    for name in regenerate regenerate-old-limit regenerate-control; do
        [[ "$output" == *"check-install: anonymous run, case $name, passed"* ]]
        [[ "$output" == *"check-install: token (CICD_WRITE_TOKEN) run, case $name, passed"* ]]
    done
}

@test "regenerate: from 0.3.3 with git-cicd including the shipped jobs, the update regenerates the workflow" {
    run_step
    [ "$status" -eq 0 ]
    logged "release install.sh [0.3.3]"
    logged "register handover=0.3.3 version=0.3.3"
    logged "python3 [.vendored/install] [mangimangi/git-cicd]"
    # its registry pointed at the package, the candidate run from the
    # checkout installs this repository's commit under test
    logged "python3 [$WORK/git-vendored/templates/install] [all]"
    logged "all overrides=https://github.com/mangimangi/git-cicd.git:git-vendored=$CHECKOUT_SHA,https://github.com/mangimangi/git-cicd.git:git-cicd=$CHECKOUT_SHA direct=1 no_regenerate="
    logged "all overrides=https://github.com/mangimangi/git-cicd.git:git-vendored=$CHECKOUT_SHA,https://github.com/mangimangi/git-cicd.git:git-cicd=$CHECKOUT_SHA direct=1 no_regenerate=1"
    logged "commit -q -m git-vendored's registry names https://github.com/mangimangi/git-cicd.git:git-vendored"
    # git-cicd's registry pointed at its package too, and the update takes
    # it from the commit under test with git-vendored (gcd-d356)
    logged "commit -q -m git-cicd's registry names https://github.com/mangimangi/git-cicd.git:git-cicd"
    [[ "$output" == *"git-cicd: installing override $CHECKOUT_SHA ($CHECKOUT_SHA)"* ]]
    logged "check branch=chore/install-vendors head=chore/install-vendors"
    [[ "$output" == *"all from git-vendored 0.3.3 to $CHECKOUT_SHA regenerated .github/workflows/git-cicd-manual-update-vendored.yml in the update's commit; git-cicd verify and the vendor check pass"* ]]
    [[ "$output" == *"without the regeneration, git-cicd verify fails after the same update (control)"* ]]
}

@test "regenerate: git-cicd left at its release by the update fails the step" {
    run_step STUB_CICD_NOT_OVERRIDDEN=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"expected in the output: git-cicd: installing override $CHECKOUT_SHA ($CHECKOUT_SHA)"* ]]
    [[ "$output" == *"case regenerate, failed"* ]]
    # said, but its manifest not at the commit under test
    run_step STUB_CICD_NOT_RECORDED=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-cicd is at '', expected the commit under test $CHECKOUT_SHA"* ]]
    [[ "$output" == *"case regenerate, failed"* ]]
}

@test "regenerate: the vendor check failing on chore/install-vendors fails the step" {
    run_step STUB_REGEN_CHECK_STATUS=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"the vendor check fails on the update's commit"* ]]
    [[ "$output" == *"case regenerate, failed"* ]]
}

@test "regenerate: a release shipping this commit's jobs.json fails the step" {
    run_step STUB_SAME_JOBS=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-vendored 0.3.3 ships the jobs.json of the commit under test: nothing to regenerate"* ]]
}

@test "regenerate: an update that does not regenerate fails the step" {
    run_step STUB_NO_REGEN=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"the update did not say that git-cicd generate changed .github/workflows/git-cicd-manual-update-vendored.yml"* ]]
    [[ "$output" == *"case regenerate, failed"* ]]
}

@test "regenerate: the workflow missing from the update's commit fails the step" {
    run_step STUB_COMMITTED=
    [ "$status" -eq 1 ]
    [[ "$output" == *".github/workflows/git-cicd-manual-update-vendored.yml is not in the update's commit"* ]]
}

@test "regenerate-old-limit: under the old limit the update installs, fails naming the secret; widened, it passes" {
    run_step
    [ "$status" -eq 0 ]
    logged "commit -q -m update git-vendored to $CHECKOUT_SHA, widen update-vendored's limit"
    [[ "$output" == *"secret CICD_READ_TOKEN is not in the include line's limit (allowed: CICD_WRITE_TOKEN)"* ]]
    [[ "$output" == *"under the old limit, all from git-vendored 0.3.3 to $CHECKOUT_SHA installs it and fails naming CICD_READ_TOKEN; widening the include line, generate, git-cicd verify and the vendor check pass"* ]]
}

@test "regenerate-old-limit: an update passing under the old limit fails the step" {
    run_step STUB_OLD_LIMIT_PASSES=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"passed under the old limit: git-cicd generate should refuse CICD_READ_TOKEN"* ]]
    [[ "$output" == *"case regenerate-old-limit, failed"* ]]
}

@test "regenerate-old-limit: an update not saying the workflows were not regenerated fails the step" {
    run_step STUB_REGEN_UNSAID=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"expected in the output: ::error::The workflows could not be regenerated"* ]]
}

@test "regenerate-old-limit: a jobs.json under test without CICD_READ_TOKEN fails the case" {
    echo "# jobs under test" > "$PKG_DIR/templates/jobs.json"
    run_step
    [ "$status" -eq 1 ]
    [[ "$output" == *"case regenerate, passed"* ]]
    [[ "$output" == *"declares no CICD_READ_TOKEN: the old limit shows nothing"* ]]
}

@test "regenerate-control: verify passing without the regeneration fails the step" {
    run_step STUB_VERIFY_PASSES=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"git-cicd verify passes without the regeneration: the regenerate case proves nothing"* ]]
    [[ "$output" == *"case regenerate-control, failed"* ]]
}

@test "labelled and override: the registry is pointed back at the released source first" {
    run_step
    [ "$status" -eq 0 ]
    # in labelled, override and nowhere else in the run
    [ "$(count "commit -q -m git-vendored's registry names https://github.com/mangimangi/git-vendored.git")" -eq 2 ]
    [ "$(count "commit -q -m git-vendored's registry names https://github.com/mangimangi/git-cicd.git:git-vendored")" -eq 3 ]
}

@test "a bootstrap that registers no package fails the step" {
    run_step STUB_NO_PKG_REGISTRY=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"does not name https://github.com/mangimangi/git-cicd.git and the package git-vendored"* ]]
    [[ "$output" == *"case install, failed"* ]]
    no_scratch_left
}

# ── move ────────────────────────────────────────────────────────────────

@test "move: the old releases installed, then the README's three commands; the result checked" {
    run_step
    [ "$status" -eq 0 ]
    [[ "$output" == *"check-install: anonymous run, case move, passed"* ]]
    logged "release install.sh [0.4.1]"
    logged "register handover=0.4.1 version=0.4.1"
    logged "python3 [.vendored/install] [mangimangi/git-semver] [--version] [0.5.1]"
    logged "python3 [.vendored/install] [mangimangi/git-cicd] [--version] [0.6.1]"
    logged "python3 [.vendored/install] [mangimangi/git-cicd:git-semver] cwd="
    logged "python3 [.vendored/install] [mangimangi/git-cicd:git-cicd] cwd="
    logged "check branch=chore/install-vendors head=chore/install-vendors"
    logged "git-cicd verify"
    logged "git init -q --bare .git/as-released.git"
    logged "git -C .git/as-released.git fetch -q https://github.com/mangimangi/git-cicd.git +refs/tags/*:refs/tags/*"
    logged "git -C .git/as-released.git fetch -q $WORK HEAD"
    logged "git -C .git/as-released.git update-ref refs/heads/main FETCH_HEAD"
    logged "all after the move with url.file://$WORK/.check-install."
    logged "/.git/as-released.git.insteadOf=https://github.com/mangimangi/git-cicd.git"
    # The bootstrap, then the two installs, in the README's order.
    run grep -n "install.sh \[7.8.9\]\|git-cicd:git-semver\]\|git-cicd:git-cicd\]\|all after the move" "$STUB_LOG"
    [[ "$(tail -n 4 <<< "$output" | cut -d: -f2-)" == "install.sh [7.8.9]"*"git-cicd:git-semver]"*"git-cicd:git-cicd]"*"all after the move with "* ]]
}

@test "move: the doc's commands and the case's are the same" {
    readme="$ROOT/README.md"
    grep -qF 'VENDOR_CHECKOUT=<tmpdir> bash <tmpdir>/git-vendored/install.sh <X.Y.Z>' "$readme"
    grep -qF '.vendored/install mangimangi/git-cicd:git-semver' "$readme"
    grep -qF '.vendored/install mangimangi/git-cicd:git-cicd' "$readme"
}

move_fails() {
    run_step "$@"
    [ "$status" -eq 1 ]
    [[ "$output" == *"::error::check-install: anonymous run, case move, failed (exit 1)"* ]]
    no_scratch_left
}

@test "move: a registry left on the old repository fails the case" {
    move_fails STUB_MOVE_NO_REGISTRY=1
    [[ "$output" == *"::error::check-install: .vendored/manifests/git-semver.registry does not name https://github.com/mangimangi/git-cicd.git and the package git-semver"* ]]
}

@test "move: git-vendored not at the candidate fails the case" {
    move_fails STUB_BOOTSTRAP_KEEPS=1
    [[ "$output" == *"::error::check-install: git-vendored is at 0.4.1, expected 7.8.9"* ]]
}

@test "move: a version with no tag in the package's series fails the case" {
    move_fails STUB_NO_PACKAGE_TAG=git-semver/v0.6.0
    [[ "$output" == *"::error::check-install: git-semver is at 0.6.0: no tag git-semver/v0.6.0 in https://github.com/mangimangi/git-cicd.git"* ]]
}

@test "move: a commit not the tag's fails the case" {
    move_fails STUB_MOVED_SEMVER=0.6.1
    [[ "$output" == *"::error::check-install: git-semver's commit is sha-commit-git-semver/v0.6.0, its tag git-semver/v0.6.1 names sha-commit-git-semver/v0.6.1"* ]]
}

@test "move: an old file left that the new install does not list fails the case" {
    move_fails STUB_MOVE_KEEPS_OLD=1
    [[ "$output" == *"::error::check-install: .github/workflows/version-bump.yml of the old git-semver install is left, not listed by the new one"* ]]
}

@test "move: an old release without the bump workflow fails the case" {
    move_fails STUB_NO_BUMP_WORKFLOW=1
    [[ "$output" == *"::error::check-install: git-semver 0.5.1 installed no .github/workflows/version-bump.yml"* ]]
}

@test "move: a failing move fails the case" {
    move_fails STUB_MOVE_FAIL=1
    [[ "$output" == *"::error::check-install: .vendored/install mangimangi/git-cicd:git-semver failed"* ]]
}

@test "move: a failing vendor check or git-cicd verify fails the case" {
    move_fails STUB_MOVE_CHECK_STATUS=1
    [[ "$output" == *"::error::check-install: .vendored/check fails on the move"* ]]
    move_fails STUB_MOVE_VERIFY_STATUS=1
    [[ "$output" == *"::error::check-install: git-cicd verify fails after the move"* ]]
}

@test "move: an all that changes something after the move fails the case" {
    move_fails STUB_MOVE_ALL_CHANGES=1
    [[ "$output" == *"::error::check-install: all after the move changed:  M changed"* ]]
    move_fails STUB_MOVE_ALL_COUNT=1
    [[ "$output" == *"::error::check-install: expected in the output: changed_count=0"* ]]
}

@test "a stand-in release that cannot be built fails the first case that builds one" {
    # registry-protected (gcd-2354.5) builds one before move does.
    run_step STUB_AS_RELEASED_STATUS=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"::error::check-install: anonymous run, case registry-protected, failed (exit 1)"* ]]
    [[ "$output" == *"::error::check-install: cannot fetch the tags of https://github.com/mangimangi/git-cicd.git"* ]]
    no_scratch_left
}

# ── move-config-registry (gcd-dd2d) ─────────────────────────────────────

@test "move-config-registry: madreperla's _vendor block, the three commands, then all against the real source" {
    run_step
    [ "$status" -eq 0 ]
    [[ "$output" == *"check-install: anonymous run, case move-config-registry, passed"* ]]
    [[ "$output" == *"Moved git-vendored to the package: .vendored/manifests/git-vendored.registry names mangimangi/git-cicd, package git-vendored (was mangimangi/git-vendored)"* ]]
    [[ "$output" == *"git-vendored registered by a _vendor block (madreperla's layout) moved to the package git-vendored of https://github.com/mangimangi/git-cicd.git; all kept it at 7.8.9 (newest released: 0.7.0)"* ]]
    logged "commit -q -m git-vendored 0.4.1 registered by a _vendor block, git-semver 0.5.1, git-cicd 0.6.1"
    logged "git ls-remote --tags --refs https://github.com/mangimangi/git-cicd.git"
    # the all of this case runs with no stand-in for the source
    [[ "$(grep "all after the move" "$STUB_LOG" | tail -n 1)" != *insteadOf* ]]
    # The bootstrap, then the two installs, in the README's order, then all
    run grep -n "install.sh \[7.8.9\]\|git-cicd:git-semver\]\|git-cicd:git-cicd\]\|all after the move" "$STUB_LOG"
    [[ "$(tail -n 4 <<< "$output" | cut -d: -f2-)" == "install.sh [7.8.9]"*"git-cicd:git-semver]"*"git-cicd:git-cicd]"*"all after the move with "* ]]
}

@test "move-config-registry: the README names the case" {
    grep -qF "move-config-registry" "$ROOT/README.md"
}

move_config_fails() {
    run_step "$@"
    [ "$status" -eq 1 ]
    [[ "$output" == *"::error::check-install: anonymous run, case move-config-registry, failed (exit 1)"* ]]
    [[ "$output" == *"check-install: anonymous run, case move, passed"* ]]
    no_scratch_left
}

@test "move-config-registry: a _vendor block left naming the old repository fails the case" {
    move_config_fails STUB_NO_CONFIG_MOVE=1
    [[ "$output" == *"::error::check-install: .vendored/configs/git-vendored.json still holds a _vendor block or names mangimangi/git-vendored"* ]]
}

@test "move-config-registry: a bootstrap that does not say it moved fails the case" {
    move_config_fails STUB_MOVE_UNSAID=1
    [[ "$output" == *"::error::check-install: expected in the output: Moved git-vendored to the package"* ]]
}

@test "move-config-registry: all without the never-goes-down line while the newest release is older fails the case" {
    move_config_fails STUB_NO_DOWN_LINE=1
    [[ "$output" == *"::error::check-install: expected in the output: git-vendored: installed 7.8.9, latest of"* ]]
}

@test "move-config-registry: the line is not asked for once the candidate is released" {
    run_step STUB_NO_DOWN_LINE=1 STUB_GV_NEWEST=7.8.9 STUB_POINTS_AT=1
    [ "$status" -eq 0 ]
    [[ "$output" == *"case move-config-registry, passed"* ]]
}

@test "move-config-registry: a now-points-at warning before the release fails the case" {
    move_config_fails STUB_POINTS_AT=1
    [[ "$output" == *"::error::check-install: not expected in the output: ::warning::git-vendored: tag "* ]]
}

@test "move: a bootstrap that records another commit than the checkout's HEAD fails the case" {
    move_fails STUB_BOOTSTRAP_COMMIT=0000000000000000000000000000000000000000
    [[ "$output" == *"::error::check-install: git-vendored's commit is '0000000000000000000000000000000000000000', expected the checkout's HEAD $CHECKOUT_SHA"* ]]
}


# ── update-vendored-workspace (gcd-f993.2) ──────────────────────────────

@test "workspace: runs by name in the anonymous run only, named as not run in the token run" {
    run_step CICD_WRITE_TOKEN="$SENTINEL"
    [ "$status" -eq 0 ]
    [[ "$output" == *"check-install: anonymous run, case workspace, passed"* ]]
    [[ "$output" != *"check-install: token (CICD_WRITE_TOKEN) run, case workspace, passed"* ]]
    [[ "$output" == *"check-install: token (CICD_WRITE_TOKEN) run, case workspace, not run: it reads nothing the token changes (the anonymous run proved it)"* ]]
    [[ "$output" != *"$SENTINEL"* ]]
    no_scratch_left
}

@test "workspace: the installed step run with the stand-in git-cicd; only the behind repository started, then both" {
    run_step
    [ "$status" -eq 0 ]
    # the source and the three repositories are made with git
    logged "git init -q -b main $WORK/.check-install."
    logged "/.git/workspace/tool"
    logged "tag v1.2.0"
    logged "/.git/workspace/repo-behind"
    logged "/.git/workspace/repo-current"
    logged "git remote add origin file://$WORK/.check-install."
    # the workspace file names both by file:// URL
    logged '"repo-behind": {"url": "file://'"$WORK"'/.check-install.'
    logged '"repo-current": {"url": "file://'"$WORK"'/.check-install.'
    # run twice from the root by its #! line, GIT_CICD the stand-in
    [ "$(count 'python3 [./.vendored/pkg/git-vendored/update-vendored-workspace]')" -eq 2 ]
    logged "workspace step mode= git_cicd=$WORK/.check-install."
    logged "workspace step mode=everywhere git_cicd=$WORK/.check-install."
    # workspace list is this checkout's git-cicd
    logged "python3 [$WORK/git-cicd/git-cicd] [workspace] [list] [--json]"
    [[ "$output" == *"git-cicd start update-vendored --repo file://$WORK/.check-install."*"/.git/workspace/repo-behind --input vendor=all recorded, not started"* ]]
    [[ "$output" == *"check-install: update-vendored-workspace started repo-behind alone"* ]]
}

@test "workspace: the up-to-date repository started fails the step" {
    run_step STUB_WS_STARTS_CURRENT=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"mode outdated started '"*"expected repo-behind alone with vendor=all"* ]]
    [[ "$output" == *"case workspace, failed"* ]]
    no_scratch_left
}

@test "workspace: a start without vendor=all fails the step" {
    run_step STUB_WS_VENDOR=tool
    [ "$status" -eq 1 ]
    [[ "$output" == *"expected repo-behind alone with vendor=all"* ]]
}

@test "workspace: the labelled release as the target fails the step" {
    run_step STUB_WS_TARGET=1.2.0
    [ "$status" -eq 1 ]
    [[ "$output" == *"expected in the output: repo-behind: behind: tool 1.0.0 < 1.1.0"* ]]
}

@test "workspace: a step exiting non-zero fails the step" {
    run_step STUB_WS_STATUS=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"update-vendored-workspace (mode outdated) failed"* ]]
}

@test "workspace: mode everywhere not starting every repository fails the step" {
    run_step STUB_WS_EVERYWHERE_ONE=1
    [ "$status" -eq 1 ]
    [[ "$output" == *"mode everywhere did not start the workspace itself"* ]]
}

@test "workspace: the step installed but not executable fails the step" {
    run_step STUB_NOT_EXECUTABLE=update-vendored-workspace
    [ "$status" -eq 1 ]
    [[ "$output" == *"installed .vendored/pkg/git-vendored/update-vendored-workspace not executable"* ]]
    no_scratch_left
}

@test "workspace: the step missing from the manifest fails the step" {
    run_step STUB_NOT_LISTED=update-vendored-workspace
    [ "$status" -eq 1 ]
    [[ "$output" == *".vendored/pkg/git-vendored/update-vendored-workspace is not listed in .vendored/manifests/git-vendored.files"* ]]
}
