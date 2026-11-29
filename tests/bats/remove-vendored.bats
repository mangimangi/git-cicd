#!/usr/bin/env bats
# ci/remove-vendored.sh: .vendored/remove <vendor> --pr with the job's input.

load helper

setup() {
    common_setup
    # a stand-in for .vendored/remove that logs its argv, and whether it was
    # given the write token (never its value)
    mkdir -p .vendored
    cat > .vendored/remove <<'PY'
#!/usr/bin/env python3
import os, sys
with open(os.environ["LOG"], "a") as f:
    f.write("call %s\n" % sys.argv[0])
    for arg in sys.argv[1:]:
        f.write("arg %s\n" % arg)
    for key in ("CICD_WRITE_TOKEN", "GH_TOKEN"):
        if key in os.environ:
            f.write("env %s=%s\n" % (key, os.environ[key]))
PY
}

@test "the vendor reaches .vendored/remove as one argument with --pr" {
    export CICD_INPUT_VENDOR=git-deps
    run bash ci/remove-vendored.sh
    [ "$status" -eq 0 ]
    [ "$(logged | head -n1)" = "call .vendored/remove" ]
    [ "$(args)" = "$(printf '%s\n' git-deps --pr)" ]
}

@test "a value with spaces or shell characters arrives verbatim, nothing runs" {
    export CICD_INPUT_VENDOR='$(touch pwned); `touch pwned2` x && touch pwned3 | y'
    run bash ci/remove-vendored.sh
    [ "$status" -eq 0 ]
    [ "$(args | wc -l)" -eq 2 ]
    [ "$(args | sed -n 1p)" = '$(touch pwned); `touch pwned2` x && touch pwned3 | y' ]
    [ "$(args | sed -n 2p)" = "--pr" ]
    [ ! -e pwned ] && [ ! -e pwned2 ] && [ ! -e pwned3 ]
}

@test "an empty or missing vendor is refused and nothing runs" {
    run bash ci/remove-vendored.sh
    [ "$status" -ne 0 ]
    [[ "$output" == *"vendor input is required"* ]]
    CICD_INPUT_VENDOR="" run bash ci/remove-vendored.sh
    [ "$status" -ne 0 ]
    [[ "$output" == *"vendor input is required"* ]]
    [ -z "$(logged)" ]
}

@test "a vendor that reads as an option is refused and nothing runs" {
    CICD_INPUT_VENDOR=--force run bash ci/remove-vendored.sh
    [ "$status" -ne 0 ]
    [[ "$output" == *"cannot start with '-'"* ]]
    [ -z "$(logged)" ]
}

@test "the write token reaches .vendored/remove and is not printed" {
    export CICD_INPUT_VENDOR=git-deps CICD_WRITE_TOKEN=write_token_sentinel
    run bash ci/remove-vendored.sh
    [ "$status" -eq 0 ]
    [ "$(env_of CICD_WRITE_TOKEN)" = "write_token_sentinel" ]
    [ "$(env_of GH_TOKEN)" = "write_token_sentinel" ]
    [[ "$output" != *write_token_sentinel* ]]
    CICD_INPUT_VENDOR="" run bash ci/remove-vendored.sh
    [[ "$output" != *write_token_sentinel* ]]
}
