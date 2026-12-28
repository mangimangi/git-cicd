"""A host for the tests of the four tools, forge.example: all that a second
host takes for them is a file like this one. It proves that a tool finds a host
by its address, calls the functions by their names, and gives each the token and
the address that the real adapter's docstrings promise: a call without one is an
AssertionError, which ends the tool and fails the test. It does not prove the
other arguments, nor anything of a real host. What it is asked to do it writes
to the file $STAND_IN_LOG, one JSON line each. With $STAND_IN_OPEN set, a branch
has its change request already."""

import json
import os


def log(*entry):
    with open(os.environ["STAND_IN_LOG"], "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def at(address):
    """`address`, which has to be a repository's or a request's on the host."""
    assert isinstance(address, str) and \
        address.startswith(f"https://{host}/"), f"no address: {address!r}"
    return address


def held(token):
    """`token`, which has to be a value."""
    assert isinstance(token, str) and token, "no token was given"
    return token


def start(address, job, file, branch, inputs, token):
    held(token)
    log("start", at(address), job, file, branch, inputs)
    return f"https://{host}/runs/1", None


def status(passed, verdict, failed):
    state = {None: "grey", True: "green"}.get(passed, "red")
    return state, f"{verdict} {list(failed)}"


def open_request(address, title, text, branch, into, token):
    log("open", at(address), title, branch, into, held(token))
    if os.environ.get("STAND_IN_OPEN"):
        return None, None
    return f"https://{host}/team/r/7", None


def update_request(address, branch, title, text, token):
    log("update", at(address), branch, title, held(token))


def merge_request(address, token):
    log("merge", at(address))
    return f"not here, {held(token)}"


def has_page(address, tag, token):
    at(address), held(token)
    return False, None


def make_page(address, tag, token):
    log("page", at(address), tag, held(token))


def read(address, what, token):
    at(address), held(token)
    return [], None


def set_status(address, commit, name, state, description, link, token):
    held(token)
    log(at(address), commit, name, state, description, link, token)


def has_request(address, commit, token):
    at(address), held(token)
    return False, None


def role(address, person, token):
    at(address), held(token)
    return "admin", None


ADAPTER = {
    # an address, a token, a name
    "repository_url": lambda name: f"https://{host}/{name}",
    "repository_path": lambda address: address.partition(f"{host}/")[2],
    "credentials": lambda token: f"me:{held(token)}",
    "tokens": lambda: (os.environ.get("FORGE_TOKEN", ""), ""),
    "header_key": lambda address: f"http.{at(address)}.extraHeader",
    "identity": lambda: ("robot", "robot@forge.example"),
    "branch_files": lambda: [".serve-as-is"],
    # change requests and release pages
    "open_request": open_request,
    "update_request": update_request,
    "merge_request": merge_request,
    "request_words": lambda: {"workflows_refused": "pipeline"},
    "has_page": has_page,
    "make_page": make_page,
    # what git-cicd asks; `request` may be given an empty token
    "start": start,
    "status": status,
    "read": read,
    "set_status": set_status,
    "has_request": has_request,
    "role": role,
    "request": lambda method, path, token, body=None: (200, "{}"),
    "refusal": lambda status, text: (text, f"{host} answered {status}"),
}
