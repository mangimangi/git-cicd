"""A host for the tests of the four tools, forge.example: all that a second
host takes for them is a file like this one. What it is asked to do it writes to
the file $STAND_IN_LOG, one JSON line each."""

import json
import os


def log(*entry):
    with open(os.environ["STAND_IN_LOG"], "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def start(path, job, file, branch, inputs, token):
    log("start", path, job, file, branch, inputs)
    return f"https://{host}/runs/1", None


def status(passed, verdict, failed):
    state = {None: "grey", True: "green"}.get(passed, "red")
    return state, f"{verdict} {list(failed)}"


def open_request(title, text, branch, into, token):
    log("open", title, branch, into, token)
    return f"https://{host}/team/r/7", None


def merge_request(address, token):
    log("merge", address)
    return f"not here, {token}"


ADAPTER = {
    # an address, a token, a name
    "repository_url": lambda name: f"https://{host}/{name}",
    "repository_path": lambda address: address.partition(f"{host}/")[2],
    "credentials": lambda token: f"me:{token}",
    "tokens": lambda: (os.environ.get("FORGE_TOKEN", ""), ""),
    "header_key": lambda address: f"http.{address}.extraHeader",
    "identity": lambda: ("robot", "robot@forge.example"),
    "branch_files": lambda: [".serve-as-is"],
    # change requests and release pages
    "open_request": open_request,
    "update_request": lambda *given: log("update", *given),
    "merge_request": merge_request,
    "request_words": lambda: {"workflows_refused": "pipeline",
                              "open_by_hand": "forge open",
                              "update_by_hand": "forge update"},
    "has_page": lambda address, tag: (False, None),
    "make_page": lambda address, tag: log("page", address, tag),
    # what git-cicd asks
    "start": start,
    "status": status,
    "read": lambda path, what, token: ([], None),
    "set_status": lambda *given: log(*given),
    "has_request": lambda path, commit, token: (False, None),
    "role": lambda path, person, token: ("admin", None),
    "request": lambda method, path, token, body=None: (200, "{}"),
    "refusal": lambda status, text: (text, f"{host} answered {status}"),
}
