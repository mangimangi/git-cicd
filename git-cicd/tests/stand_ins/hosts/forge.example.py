"""A host for the tests, forge.example. What it is asked to do it writes to
the file $STAND_IN_LOG, one JSON line each."""

import json
import os


def log(*entry):
    with open(os.environ["STAND_IN_LOG"], "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def start(path, job, file, branch, inputs, token):
    log("start", path, job, file, branch, inputs)
    return "https://forge.example/runs/1", None


def status(passed, verdict, failed):
    state = {None: "grey", True: "green"}.get(passed, "red")
    return state, f"{verdict} {list(failed)}"


ADAPTER = {
    "start": start,
    "read_fact": lambda url, fact, scope, token, matches: (True, None),
    "facts": lambda: ("Everything holds here.", {}),
    "status": status,
    "credentials": lambda token: f"me:{token}",
    "read": lambda path, what, token: ([], None),
    "set_status": lambda *given: log(*given),
    "open_request": lambda path, commit, token: (False, None),
    "role": lambda path, person, token: ("admin", None),
}
