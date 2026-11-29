#!/usr/bin/env bats
# Tests of ci/remove-vendored.sh: the remove-vendored job's vendor input
# becomes a .vendored/remove argument, and the token it gets.

load helpers

setup() {
    sandbox
    # python3 (the stand-in for .vendored/remove) prints each argument on
    # its own line, then the tokens it sees.
    stub python3 '
printf "arg=%s\n" "$@"
printf "GH_TOKEN=%s\n" "$GH_TOKEN"
printf "CICD_WRITE_TOKEN=%s\n" "${CICD_WRITE_TOKEN:-}"'
}

@test "passes the vendor with --pr to .vendored/remove" {
    export CICD_INPUT_VENDOR=git-deps
    run bash "$ROOT/ci/remove-vendored.sh"
    [ "$status" -eq 0 ]
    logged "python3 .vendored/remove git-deps --pr"
    [[ "$output" == *"arg=.vendored/remove"$'\n'"arg=git-deps"$'\n'"arg=--pr"$'\n'* ]]
}

@test "the vendor is one argument and never run by a shell" {
    export CICD_INPUT_VENDOR='a b; touch pwned $(touch pwned2) `touch pwned3`'
    run bash "$ROOT/ci/remove-vendored.sh"
    [ "$status" -eq 0 ]
    [[ "$output" == *'arg=a b; touch pwned $(touch pwned2) `touch pwned3`'$'\n''arg=--pr'$'\n'* ]]
    [ ! -e pwned ] && [ ! -e pwned2 ] && [ ! -e pwned3 ]
}

@test "an empty vendor is refused" {
    export CICD_INPUT_VENDOR=
    run bash "$ROOT/ci/remove-vendored.sh"
    [ "$status" -ne 0 ]
    [[ "$output" == *"no vendor given"* ]]
    [ ! -s "$STUB_LOG" ]
}

@test "a missing vendor is refused" {
    run bash "$ROOT/ci/remove-vendored.sh"
    [ "$status" -ne 0 ]
    [[ "$output" == *"no vendor given"* ]]
    [ ! -s "$STUB_LOG" ]
}

@test "CICD_WRITE_TOKEN reaches .vendored/remove, and GH_TOKEN is it" {
    export CICD_INPUT_VENDOR=git-deps CICD_WRITE_TOKEN=cwt VENDOR_PAT=pat GITHUB_TOKEN=gt
    run bash "$ROOT/ci/remove-vendored.sh"
    [[ "$output" == *"GH_TOKEN=cwt"* ]]
    [[ "$output" == *"CICD_WRITE_TOKEN=cwt"* ]]
}

@test "GH_TOKEN is the deprecated VENDOR_PAT without CICD_WRITE_TOKEN" {
    export CICD_INPUT_VENDOR=git-deps VENDOR_PAT=pat GITHUB_TOKEN=gt
    run bash "$ROOT/ci/remove-vendored.sh"
    [[ "$output" == *"GH_TOKEN=pat"* ]]
}

@test "GH_TOKEN is GITHUB_TOKEN without CICD_WRITE_TOKEN or VENDOR_PAT" {
    export CICD_INPUT_VENDOR=git-deps GITHUB_TOKEN=gt
    run bash "$ROOT/ci/remove-vendored.sh"
    [[ "$output" == *"GH_TOKEN=gt"* ]]
}

@test "the script prints no token" {
    stub python3 'exit 0'
    export CICD_INPUT_VENDOR=git-deps CICD_WRITE_TOKEN=cwt-secret VENDOR_PAT=pat-secret GITHUB_TOKEN=gt-secret
    run bash "$ROOT/ci/remove-vendored.sh"
    [ "$status" -eq 0 ]
    [[ "$output" != *secret* ]]
    export CICD_INPUT_VENDOR=
    run bash "$ROOT/ci/remove-vendored.sh"
    [[ "$output" != *secret* ]]
}

@test "exits with .vendored/remove's status" {
    stub python3 'exit 3'
    export CICD_INPUT_VENDOR=git-deps
    run bash "$ROOT/ci/remove-vendored.sh"
    [ "$status" -eq 3 ]
}
