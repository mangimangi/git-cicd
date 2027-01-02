# ci/clean-environment.sh - for the bats tests, what
# ci/pytest-plugins/clean_environment.py is for the pytest suites: sourced by
# each helper of tests/bats/, whose setup calls clean_environment first, so that
# no test reads the run it is part of, nor a token. A test that needs such a
# variable sets it itself. ci/tests/test_clean_environment.py compares the names
# with the plugin's.

clean_environment() {
    local name
    for name in $(compgen -e); do
        case "$name" in
            CI|GITHUB_*|GH_*|RUNNER_*|ACTIONS_*|INPUT_*) unset "$name" ;;
            CICD_*|VENDOR_*|VENDORED_*|CHECK_UPGRADE_*|DOCS_BUCKET_*) unset "$name" ;;
        esac
    done
}
