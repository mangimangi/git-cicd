"""The host adapter for github.com: where a repository lives.

All that a tool knows of the host, once: the API, the form a token takes in git
over https and the names of the host's own, who its CI commits as, a
repository's address and path, change requests, releases, the commit status,
starting a run, a person's role. How the host's settings are read is git-cicd's
alone, and in its facts file for this host.

A tool loads this file with `Adapters` of common.py by its name, the host in a
repository's address, and says there which of the functions of ADAPTER, at the
end, it calls. A function's docstring starts with its name there and says what
it is given and returns. The file uses the standard library and what the loader
gives it:

  host          the host's name in the addresses it is asked about: github.com,
                or an instance of the same platform that a config names (its API
                is then its own, and no token goes to github.com)
  hide(text)    a text without any token, for one that is cut

There is one client of the API: every request goes through http_send (the one
boundary tests replace), and every failed one is a PlatformError with the HTTP
status (None: the host could not be reached) and the host's message. A
function uses the token and the repository's address it is given, and looks
for neither: only `tokens` reads a token, for a tool to choose from. Pull
requests and release pages are made with GitHub's command line, gh: only here.
Its tokens are

  GITHUB_TOKEN   the workflow's own token. GitHub starts no workflow for a pull
                 request opened, or a branch pushed, with it, and it may not
                 push files under .github/workflows/
  GH_TOKEN       the token gh uses

actions/checkout leaves the workflow's token in the checkout's git config, as
the header http.https://<host>/.extraheader.
"""

import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request

GITHUB_HOST = host
GITHUB_PUBLIC = GITHUB_HOST == "github.com"
GITHUB_API = "https://api.github.com" if GITHUB_PUBLIC else \
    f"https://{GITHUB_HOST}/api/v3"
GITHUB_GRAPHQL = "https://api.github.com/graphql" if GITHUB_PUBLIC else \
    f"https://{GITHUB_HOST}/api/graphql"
GITHUB_TIMEOUT = 30


# ── The API: one client ─────────────────────────────────────────────────────

class PlatformError(Exception):
    """A request to the platform failed: `status` is the HTTP status it
    answered (None when the host could not be reached) and `message` the
    host's message (or why it could not be reached). It does not leave the
    adapter. `reason` is the message too, as for a network error."""

    def __init__(self, host, status, message):
        self.host = host
        self.status = status
        self.message = message
        self.reason = message
        if status is None:
            text = f"could not reach {host}: {message}"
        else:
            text = f"{host} answered HTTP {status}" + (
                f" ({host} said: {message})" if message else "")
        super().__init__(text)


def http_send(method, url, headers, body, timeout=60):
    """The one boundary through which a tool makes a request to the platform's
    API (standard library only): (status, response text); an error answer is
    returned like any other. Raises PlatformError (status None) when the host
    cannot be reached. Tests replace it."""
    req = urllib.request.Request(url, data=body, headers=headers,
                                 method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError, ValueError) as e:
        # ValueError: a token that is no header, which the message quotes
        reason = hide(str(getattr(e, "reason", e)))
        host = urllib.parse.urlsplit(url).hostname
        raise PlatformError(host, None, reason) from None


def _github_message(text):
    """The "message" of the host's answer: its JSON's "message", or the
    start of a text that is not JSON (without a token before the cut, which
    could leave a part)."""
    if isinstance(text, bytes):
        text = text.decode("utf-8", "replace")
    try:
        data = json.loads(text)
    except ValueError:
        return hide(text).strip()[:200]
    return str(data.get("message", "")) if isinstance(data, dict) else ""


def github_failure(status, text):
    """The answer `status`, `text` (not a success) as a PlatformError."""
    return PlatformError(GITHUB_HOST, status, _github_message(text))


def _github_headers(token):
    """A request's headers, with the token's value when it has one."""
    headers = {"Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "git-cicd"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _ask(method, path, token, body=None):
    """One request to the API: (HTTP status, text). PlatformError when the host
    could not be reached. `path` is from the API's root; /graphql is the other
    API."""
    headers = _github_headers(token)
    if body is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(body).encode()
    url = GITHUB_GRAPHQL if path == "/graphql" else GITHUB_API + path
    return http_send(method, url, headers, body, timeout=GITHUB_TIMEOUT)


def github_request(method, path, token, body=None):
    """request: given a method, an API path (from its root; /graphql is the
    other API), a token's value or "" and what to send as JSON or None,
    returns the answer, (HTTP status, text), or (None, why the host could not
    be reached)."""
    try:
        return _ask(method, path, token, body)
    except PlatformError as e:
        return None, e.message


def github_refusal(status, text):
    """refusal: given an answer that is no success, returns (the host's own
    message, the whole in words)."""
    failure = github_failure(status, text)
    return failure.message, str(failure)


# ── Addresses, tokens and names ─────────────────────────────────────────────

def github_repository_url(name):
    """repository_url: given owner/repo, returns the address git fetches it
    from."""
    return f"https://{GITHUB_HOST}/{name}.git"


def github_repository_path(address):
    """repository_path: given a repository's address, returns its owner/name,
    or None when it names none."""
    if "://" in address:
        path = urllib.parse.urlsplit(address).path
    else:
        path = address.partition(":")[2]
    path = path.strip("/").removesuffix(".git")
    parts = path.split("/")
    return path if len(parts) == 2 and all(parts) else None


def github_credentials(token):
    """credentials: given a token's value, returns the user:password git sends:
    any token is the password of the user x-access-token."""
    return f"x-access-token:{token}"


def github_tokens():
    """tokens: given nothing, returns (the token of the run itself, the token a
    shell holds for the host's command line), "" for one not set."""
    return os.environ.get("GITHUB_TOKEN", ""), os.environ.get("GH_TOKEN", "")


def github_header_key(address):
    """header_key: given an address, returns the git config key of the http
    header that carries a token to its server: the key the host's CI leaves its
    own token under. An address that is not https sends no header; it gets the
    host's."""
    match = re.match(r"https://(?:[^/@]*@)?([^/]+)", address, re.I)
    server = match.group(1).lower() if match else GITHUB_HOST
    return f"http.https://{server}/.extraheader"


def github_identity():
    """identity: given nothing, returns the (name, email) the host's CI commits
    and tags with."""
    return ("github-actions[bot]",
            "github-actions[bot]@users.noreply.github.com")


def github_branch_files():
    """branch_files: given nothing, returns the names of the empty files a
    branch that is served as pages holds beside the site, for the host to serve
    it as it is. Pages runs a branch through Jekyll, which drops some files,
    unless this one is there."""
    return [".nojekyll"]


# ── GitHub's command line: pull requests and release pages ──────────────────

# Where gh looks for a token, for a repository and for a host: none of what
# the environment holds there reaches it.
GH_READS = ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN",
            "GITHUB_ENTERPRISE_TOKEN", "GH_REPO", "GH_HOST")


def github_own_names():
    """own_names: given nothing, returns the names of the variables the host's
    command line reads for itself."""
    return GH_READS


def _gh(token, *args):
    """Run gh with `token`: (exit code, stdout, stderr), the code None when it
    could not be run. With an empty one gh has only the login it keeps itself
    (`gh auth login`, on a person's machine). For another instance gh has to
    be told its name, and reads the token under another."""
    env = {k: v for k, v in os.environ.items() if k not in GH_READS}
    if not GITHUB_PUBLIC:
        env["GH_HOST"] = GITHUB_HOST
    if token:
        env["GH_TOKEN" if GITHUB_PUBLIC else "GH_ENTERPRISE_TOKEN"] = token
    try:
        result = subprocess.run(["gh", *args], capture_output=True, text=True,
                                env=env)
    except OSError as e:
        return None, "", f"gh could not be run: {e}"
    return result.returncode, result.stdout or "", result.stderr or ""


GITHUB_NO_REPOSITORY = \
    "the address of the repository names no owner and repository"


def _gh_repository(address):
    """The repository of an address as gh's --repo takes it, or None."""
    path = github_repository_path(address)
    return path if path is None or GITHUB_PUBLIC else f"{GITHUB_HOST}/{path}"


def _gh_pr(token, *args):
    """`gh pr <args>`: (its stdout, None), or (None, all it printed)."""
    code, out, err = _gh(token, "pr", *args)
    return (out.strip(), None) if code == 0 else (None, out + err)


def github_open_request(address, title, text, branch, into, token):
    """open_request: given a repository's address, a title, a text, a branch,
    the branch it goes into and a token, opens a pull request there; returns
    (its address, None), (None, None) when the branch has one already, or
    (None, why)."""
    repository = _gh_repository(address)
    if repository is None:
        return None, GITHUB_NO_REPOSITORY
    opened, why = _gh_pr(token, "create", "--repo", repository, "--title",
                         title, "--body", text, "--head", branch, "--base",
                         into)
    if why is not None and "already exists" in why:
        return None, None
    return opened, why


def github_update_request(address, branch, title, text, token):
    """update_request: given a repository's address, a branch, a title, a text
    and a token, gives the branch's open pull request there that title and
    text; returns None, or why not."""
    repository = _gh_repository(address)
    if repository is None:
        return GITHUB_NO_REPOSITORY
    return _gh_pr(token, "edit", branch, "--repo", repository, "--title",
                  title, "--body", text)[1]


def github_merge_request(address, token):
    """merge_request: given a pull request's address and a token, asks the host
    to merge it, squashed, once its checks pass; returns None, or why not."""
    return _gh_pr(token, "merge", address, "--auto", "--squash")[1]


def github_request_words():
    """request_words: given nothing, returns what messages about a change
    request name: the word in the host's refusal of a push for the workflow
    files in it (workflows_refused), and the commands that open and update one
    by hand (open_by_hand, update_by_hand)."""
    return {
        "workflows_refused": "workflow",
        "open_by_hand": "gh pr create --head {branch} --base {into} --fill",
        "update_by_hand": "gh pr edit {branch} --title {title}",
    }


# gh's message when a release does not exist; it exits 1 for that as for any
# other failure, so the message tells them apart.
GITHUB_NO_RELEASE = "release not found"


def _gh_release(action, address, tag, token, *options):
    """Run `gh release <action> <tag>`: None, or why it failed."""
    repository = _gh_repository(address)
    if repository is None:
        return GITHUB_NO_REPOSITORY
    command = ["release", action, tag, "--repo", repository]
    code, _, err = _gh(token, *command, *options)
    if code == 0:
        return None
    return err if code is None else (
        f"`gh {' '.join(command)}` failed (exit {code}): {err.strip()}")


def github_has_page(address, tag, token):
    """has_page: given a repository's address, a tag and a token, returns
    (whether the tag has a release page, None), or (None, why it cannot
    tell)."""
    why = _gh_release("view", address, tag, token)
    if why is None:
        return True, None
    if GITHUB_NO_RELEASE in why.lower():
        return False, None
    return None, why


def github_make_page(address, tag, token):
    """make_page: given a repository's address, a tag and a token, makes the
    tag's release page, with the notes GitHub generates; returns None, or why
    not."""
    return _gh_release("create", address, tag, token, "--title", tag,
                       "--generate-notes")


# ── Starting a manual run ───────────────────────────────────────────────────

# POST, with the job's manual workflow file by name: the workflow_dispatch
# event. `return_run_details` asks for the run's id and link in the answer
# (200); without them GitHub answers 204.
GITHUB_DISPATCH_PATH = "/repos/{path}/actions/workflows/{workflow}/dispatches"
# The token's permission, in GitHub's words.
GITHUB_PERMISSION = ('the repository permission "Actions: Read and write" '
                     "(a fine-grained token) or the repo scope (a classic "
                     "token)")


def github_start_run(path, job, file, branch, inputs, token):
    """start: given the repository's path on the host, a job, the file its
    manual run starts from, a branch, the inputs and a token (its variable's
    name, its value), starts a manual run: dispatches the workflow `file` on
    `branch` with `inputs` as its form. Returns (the address to watch or None,
    None), or (None, why it did not start)."""
    if path.count("/") != 1:
        return None, (f"{GITHUB_HOST}/{path} is not a repository URL "
                      f"(expected {GITHUB_HOST}/<owner>/<repo>)")
    token_name, value = token
    body = {"ref": branch, "inputs": inputs, "return_run_details": True}
    try:
        status, text = _ask("POST", GITHUB_DISPATCH_PATH.format(
            path=path, workflow=os.path.basename(file)), value, body)
    except PlatformError as e:
        return None, str(e)
    where = f"{GITHUB_HOST}/{path}"
    if status in (200, 201, 204):
        try:
            data = json.loads(text) if text.strip() else {}
        except ValueError:
            data = {}
        watch = data.get("html_url") if isinstance(data, dict) else None
        return (watch if isinstance(watch, str) and watch else None), None
    message = github_failure(status, text).message
    said = f" ({GITHUB_HOST} said: {message})" if message else ""
    if status == 401:
        return None, (f"{GITHUB_HOST} did not accept the token in "
                      f"{token_name} (wrong or expired){said}")
    if status == 403:
        return None, (f"the token may not start runs in {where}: it needs "
                      f"{GITHUB_PERMISSION} on {where}{said}")
    if status == 404:
        return None, (
            f"{where} has no manual workflow for the job {job} "
            f"({file}): the job may not allow manual "
            "runs (it says \"manual\": false, or there is no such job); a "
            "token that cannot see a private repository gets the same "
            f"answer{said}")
    if status == 422:
        return None, (f"{GITHUB_HOST} refused to start {job} in {where} "
                      f"on {branch}: {message or 'no reason given'} (an "
                      "input the workflow does not take, a value it "
                      "refuses, or a branch it does not have)")
    return None, (f"{GITHUB_HOST} answered HTTP {status} when asked to "
                  f"start {job} in {where}{said}")


# ── What a run asks: the status, open pull requests, a role ─────────────────

def github_read(path, what, token):
    """read: given the repository's path on the host, what to read of it (a
    path below /repos/<path>/) and a token (name, value), returns (the answer,
    None), or (None, why there is none)."""
    try:
        status, text = _ask("GET", f"/repos/{path}/{what}", token[1])
    except PlatformError as e:
        return None, str(e)
    if status != 200:
        return None, str(github_failure(status, text))
    try:
        return json.loads(text), None
    except ValueError:
        return None, f"{GITHUB_HOST}'s answer is not JSON"


def github_set_status(path, commit, name, state, description, link, token):
    """set_status: given the repository's path, a commit, the status's name,
    state, description and link, and a token, sets it (a commit status, `name`
    its context); returns None, or why it was not set."""
    try:
        status, text = _ask(
            "POST", f"/repos/{path}/statuses/{commit}", token[1],
            {"state": state, "context": name, "description": description,
             "target_url": link})
    except PlatformError as e:
        return str(e)
    return None if status == 201 else str(github_failure(status, text))


def github_has_request(path, commit, token):
    """has_request: given the repository's path, a commit and a token, returns
    (whether an open pull request has the commit as its head, None), or (None,
    why that is unknown). The listing also names closed pull requests, and
    open ones that only contain the commit."""
    pulls, reason = github_read(path, f"commits/{commit}/pulls", token)
    if reason:
        return None, reason
    if not isinstance(pulls, list):
        return None, f"{GITHUB_HOST}'s answer is not a list"
    return any(p["state"] == "open" and p["head"]["sha"] == commit
               for p in pulls), None


def github_role(path, person, token):
    """role: given the repository's path, a person and a token, returns (their
    role there, None), or (None, why it is unknown). GitHub's `permission` is
    in git-cicd's words: read, write, admin, or none, which is no role."""
    who = urllib.parse.quote(person, safe="")
    answer, reason = github_read(path, f"collaborators/{who}/permission",
                                 token)
    if reason:
        return None, reason
    role = answer.get("permission") if isinstance(answer, dict) else None
    return (role, None) if isinstance(role, str) else (
        None, f"{GITHUB_HOST}'s answer names no permission")


STATUS_DESCRIPTION_MAX = 140  # GitHub's limit on a commit status description


def status_description(verdict, failed=()):
    """The verdict line as a commit status description: one line, at most
    STATUS_DESCRIPTION_MAX characters. When jobs failed, their names come
    first (`FAILED - failed: test, lint; <the rest of the verdict>`), as
    many as fit and `+N more` for the rest, so a reader of the status finds
    each failed job's row by `<repo>:<job>`; the rest of the verdict is
    shortened first."""
    text = " ".join(str(verdict).split())
    if failed:
        word, _, rest = text.partition(" - ")
        shown = list(failed)
        while True:
            more = len(failed) - len(shown)
            names = ", ".join(shown) + (f" +{more} more" if more else "")
            head = f"{word} - failed: {names}"
            if len(head) <= STATUS_DESCRIPTION_MAX or len(shown) <= 1:
                break
            shown.pop()
        text = head + (f"; {rest}" if rest else "")
    if len(text) > STATUS_DESCRIPTION_MAX:
        text = text[:STATUS_DESCRIPTION_MAX - 3].rstrip() + "..."
    return text


def github_status(passed, verdict, failed):
    """status: given whether the verdict passed (None: it is still to come),
    its line and the failed jobs, returns a commit status's (state,
    description)."""
    state = {None: "pending", True: "success"}.get(passed, "failure")
    return state, status_description(verdict, failed)


ADAPTER = {
    "request": github_request,
    "refusal": github_refusal,
    "repository_url": github_repository_url,
    "repository_path": github_repository_path,
    "credentials": github_credentials,
    "tokens": github_tokens,
    "header_key": github_header_key,
    "identity": github_identity,
    "branch_files": github_branch_files,
    "open_request": github_open_request,
    "update_request": github_update_request,
    "merge_request": github_merge_request,
    "request_words": github_request_words,
    "has_page": github_has_page,
    "make_page": github_make_page,
    "start": github_start_run,
    "read": github_read,
    "has_request": github_has_request,
    "role": github_role,
    "own_names": github_own_names,
    "set_status": github_set_status,
    "status": github_status,
}
