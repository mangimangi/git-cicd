"""The host adapter for github.com: where the repository lives.

The API (starting a run, reading settings), the commit status, and the form a
token takes in git over https. git-cicd loads this file by its name, the host
in a repository's address, and calls it through ADAPTER, at the end; what each
function is given and returns is written in git-cicd (INTERFACE). It uses the
standard library, and of git-cicd one function, which the loader gives it:
hide(text, *tokens) returns a text without any token, for one that is cut.

There is one client: every request goes through http_send (the one boundary
tests replace; the suite refuses every connection), and every failed
request is reported as one PlatformError carrying the HTTP status (None:
the host could not be reached) and the host's message, from which
github_start_run makes its reason and the reader its own. It reads no token
itself: each comes as (the variable's name, its value), the name for
messages.
"""

import inspect
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

GITHUB_HOST = "github.com"
GITHUB_API = "https://api.github.com"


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
    """The one boundary through which git-cicd makes a request to the
    platform (standard library only): (status, response text); an error
    answer is returned like any other. Raises PlatformError (status None)
    when the host cannot be reached. Tests replace it (start's) or
    github_transport and github_query (the reader's), and the suite refuses
    every connection."""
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
    """The interface's start: dispatch the job's manual workflow `file` on
    `branch` with `inputs` as its form."""
    if path.count("/") != 1:
        return None, (f"{GITHUB_HOST}/{path} is not a repository URL "
                      f"(expected {GITHUB_HOST}/<owner>/<repo>)")
    token_name, value = token
    url = GITHUB_API + GITHUB_DISPATCH_PATH.format(
        path=path, workflow=os.path.basename(file))
    body = json.dumps({"ref": branch, "inputs": inputs,
                       "return_run_details": True}).encode()
    headers = {"Accept": "application/vnd.github+json",
               "Authorization": f"Bearer {value}",
               "Content-Type": "application/json",
               "User-Agent": "git-cicd",
               "X-GitHub-Api-Version": "2022-11-28"}
    try:
        status, text = http_send("POST", url, headers, body)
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
    """The interface's read: GET /repos/<path>/<what>."""
    try:
        status, text = http_send(
            "GET", f"{GITHUB_API}/repos/{path}/{what}",
            _github_headers(token[1]), None, timeout=GITHUB_TIMEOUT)
    except PlatformError as e:
        return None, str(e)
    if status != 200:
        return None, str(github_failure(status, text))
    try:
        return json.loads(text), None
    except ValueError:
        return None, f"{GITHUB_HOST}'s answer is not JSON"


def github_set_status(path, commit, name, state, description, link, token):
    """The interface's set_status: a commit status, `name` its context."""
    body = json.dumps({"state": state, "context": name,
                       "description": description,
                       "target_url": link}).encode()
    try:
        status, text = http_send(
            "POST", f"{GITHUB_API}/repos/{path}/statuses/{commit}",
            dict(_github_headers(token[1]),
                 **{"Content-Type": "application/json"}), body,
            timeout=GITHUB_TIMEOUT)
    except PlatformError as e:
        return str(e)
    return None if status == 201 else str(github_failure(status, text))


def github_open_request(path, commit, token):
    """The interface's open_request. The listing also names closed pull
    requests, and open ones that only contain the commit."""
    pulls, reason = github_read(path, f"commits/{commit}/pulls", token)
    if reason:
        return None, reason
    if not isinstance(pulls, list):
        return None, f"{GITHUB_HOST}'s answer is not a list"
    return any(p["state"] == "open" and p["head"]["sha"] == commit
               for p in pulls), None


def github_role(path, person, token):
    """The interface's role: the person's repository permission."""
    who = urllib.parse.quote(person, safe="")
    answer, reason = github_read(path, f"collaborators/{who}/permission",
                                 token)
    if reason:
        return None, reason
    role = answer.get("permission") if isinstance(answer, dict) else None
    return (role, None) if isinstance(role, str) else (
        None, f"{GITHUB_HOST}'s answer names no permission")


# ── Reading host facts (workspace check) ───────────────────────────────────
#
# Each function reads one fact for a repository on github.com through the
# REST API (GET requests, through http_send), authenticated with the token
# github_read_fact is given when it has a value, and returns the fact in the
# vocabulary's neutral form or raises _GitHubUnknown(reason). It decides nothing: the comparison is the
# check's. The merge settings, which the REST answer leaves out for a token
# that may only read, are then asked of the GraphQL API: one fixed query, a
# POST that changes nothing.

GITHUB_PAGE = 100           # items per page
GITHUB_MAX_PAGES = 20       # a listing longer than this is cut short
GITHUB_TIMEOUT = 30

# What a token needs to read each fact. The reader's docstring says what is
# read; `git-cicd docs` prints both (github_facts).
GITHUB_NEEDS = {
    "repository.visibility": "Metadata: read",
    "repository.license": "Metadata: read",
    "site.served": "Pages: read",
    "site.source_branch": "Pages: read",
    "merge.methods": "Metadata: read",
    "merge.delete_source_branch": "Metadata: read",
    "merge.auto_merge_allowed": "Metadata: read",
    "branch.change_request_required": "Administration: read",
    "branch.required_statuses": "Administration: read",
    "branch.up_to_date_before_merge": "Administration: read",
    "branch.required_approvals": "Administration: read",
    "branch.force_push": "Administration: read",
    "branch.deletion": "Administration: read",
    "branch.bypass": "Administration: read",
    "tag.protected": "Metadata: read",
    "secret.present": "Secrets: read",
    "ci.may_open_change_requests": "Administration: read",
    "ci.schedules_enabled": "Administration: read and Actions: read",
}

# The merge settings: the REST answer's name -> GraphQL's.
GITHUB_MERGE_SETTINGS = {
    "allow_merge_commit": "mergeCommitAllowed",
    "allow_squash_merge": "squashMergeAllowed",
    "allow_rebase_merge": "rebaseMergeAllowed",
    "delete_branch_on_merge": "deleteBranchOnMerge",
    "allow_auto_merge": "autoMergeAllowed",
}
GITHUB_MERGE_QUERY = (
    "query($owner: String!, $name: String!) { "
    "repository(owner: $owner, name: $name) { "
    + " ".join(GITHUB_MERGE_SETTINGS.values()) + " } }")

# Repository roles a ruleset's bypass actor may name, by the platform's ids.
GITHUB_ROLES = {2: "maintain", 4: "write", 5: "admin"}


def github_transport(url, headers):
    """GET `url`; return (status, body). The reader's requests, all but the
    merge settings' query, go through here to http_send (tests replace
    this)."""
    return http_send("GET", url, headers, None, timeout=GITHUB_TIMEOUT)


def github_query(headers, variables):
    """Ask GraphQL for the merge settings (GITHUB_MERGE_QUERY, a read);
    return (status, body). Tests replace this."""
    body = json.dumps({"query": GITHUB_MERGE_QUERY,
                       "variables": variables}).encode()
    return http_send("POST", f"{GITHUB_API}/graphql", headers, body,
                     timeout=GITHUB_TIMEOUT)


def _github_headers(token):
    """The reader's headers, with the token's value when it has one."""
    headers = {"Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "git-cicd"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


class _GitHubUnknown(Exception):
    """A fact could not be read, and why; github_read_fact returns it."""


class GitHub:
    """Reads for one repository on github.com, each URL fetched once.
    `matches` says whether a glob (first) takes in a name (second)."""

    def __init__(self, url, token, matches):
        self.token_name, self.token = token
        self.matches = matches
        self.cache = {}
        path = github_repository_path(url)
        if path is None:
            raise _GitHubUnknown(
                f"{url} does not name an owner and a repository")
        self.path = path
        self.base = f"{GITHUB_API}/repos/{path}"
        self.asked = None       # what GraphQL answered, once asked

    def said(self, text):
        """The host's own words for a reason: one line, cut short, without
        the token (hidden before the cut, which could leave a part)."""
        return " ".join(hide(str(text), self.token).split())[:200]

    def get(self, path, what, fact, ok_404=False):
        """GET one API path (relative to the repository); the parsed JSON.

        A 401, 403 or 404 means the token may not read it (unless `ok_404`:
        a 404 is then a GitHubNotFound carrying the answer's message); any
        other failure is unknown too, with a reason. `fact` None: the reason
        is what the host answered, naming no permission.
        """
        url = path if path.startswith("https://") else self.base + path
        if url not in self.cache:
            try:
                status, body = github_transport(
                    url, _github_headers(self.token))
            except (PlatformError, OSError, ValueError) as exc:
                reason = getattr(exc, "reason", exc)
                raise _GitHubUnknown(
                    f"the host could not be reached reading {what}: "
                    f"{reason}") from None
            self.cache[url] = (status, body)
        status, body = self.cache[url]
        failure = None if status == 200 else github_failure(status, body)
        if status == 404 and ok_404:
            return GitHubNotFound(failure.message)
        if failure and fact is None:
            raise _GitHubUnknown(self.said(failure))
        if status in (401, 403, 404):
            raise _GitHubUnknown(
                f"the token may not read {what} (HTTP {status}): it needs "
                f"{GITHUB_NEEDS[fact]}")
        if status != 200:
            raise _GitHubUnknown(f"the host answered HTTP {status} reading "
                                 f"{what}")
        try:
            return json.loads(body)
        except ValueError:
            raise _GitHubUnknown(f"the host's answer reading {what} is not "
                                 "JSON") from None

    def pages(self, path, what, fact, key=None):
        """Every item of a paginated listing (`key`: the list's key in an
        object answer)."""
        items = []
        sep = "&" if "?" in path else "?"
        for page in range(1, GITHUB_MAX_PAGES + 1):
            data = self.get(f"{path}{sep}per_page={GITHUB_PAGE}&page={page}",
                            what, fact)
            batch = data.get(key) if key else data
            if not isinstance(batch, list):
                raise _GitHubUnknown(f"the host's answer reading {what} has "
                                     "no list")
            items.extend(batch)
            if len(batch) < GITHUB_PAGE:
                break
        return items

    def repo(self, fact):
        data = self.get("", "the repository", fact)
        if not isinstance(data, dict):
            raise _GitHubUnknown("the host's answer reading the repository "
                                 "is not an object")
        return data

    def merge_settings(self):
        """The merge settings by GraphQL, asked once: ({GraphQL name:
        value}, what the host answered in words when it is not all)."""
        if self.asked is None:
            self.asked = self._ask_merge_settings()
        return self.asked

    def _ask_merge_settings(self):
        if not self.token:
            return {}, (f"was not asked (it takes a token, and "
                        f"{self.token_name} is not set)")
        owner, name = map(urllib.parse.unquote, self.path.split("/"))
        try:
            status, body = github_query(_github_headers(self.token),
                                        {"owner": owner, "name": name})
        except (PlatformError, OSError, ValueError) as exc:
            return {}, ("could not be reached: "
                        + self.said(getattr(exc, "reason", exc)))
        if status != 200:
            return {}, f"failed: {self.said(github_failure(status, body))}"
        try:
            answer = json.loads(body)
        except ValueError:
            return {}, "answered something that is not JSON"
        if not isinstance(answer, dict):
            return {}, "answered something that is not an object"
        data = answer.get("data")
        found = data.get("repository") if isinstance(data, dict) else None
        errors = answer.get("errors")
        if errors:
            said = "; ".join(
                str(e.get("message", e)) if isinstance(e, dict) else str(e)
                for e in (errors if isinstance(errors, list) else [errors]))
            words = f"answered an error: {self.said(said)}"
        else:
            words = "answered without it"
        return found if isinstance(found, dict) else {}, words


@dataclass(frozen=True)
class GitHubNotFound:
    message: str


def github_repository_path(url):
    """owner/name from a github.com URL, or None."""
    if "://" in url:
        path = urllib.parse.urlsplit(url).path
    else:
        path = url.split(":", 1)[1] if ":" in url else ""
    path = path.strip("/")
    if path.endswith(".git"):
        path = path[:-4]
    parts = path.split("/")
    if len(parts) != 2 or not all(parts):
        return None
    return "/".join(urllib.parse.quote(p, safe="") for p in parts)


_GITHUB_CLIENTS = {}


GITHUB_FACTS = {}


def _github_fact(fact):
    """Register the decorated function as the reader of `fact`."""
    def register(fn):
        GITHUB_FACTS[fact] = fn
        return fn
    return register


def github_read_fact(url, fact, scope, token, matches):
    """The interface's read_fact: ask the fact's reader, with one client per
    repository, and return the _GitHubUnknown it raises as the reason."""
    if fact not in GITHUB_FACTS:
        return None, f"the host adapter cannot read {fact}"
    try:
        if url not in _GITHUB_CLIENTS:
            _GITHUB_CLIENTS[url] = GitHub(url, token, matches)
        return GITHUB_FACTS[fact](_GITHUB_CLIENTS[url], scope, fact), None
    except _GitHubUnknown as exc:
        return None, str(exc)


def _settings(client, *keys):
    """The merge settings `keys` (the REST answer's names), in order. The
    REST answer of the repository carries them only for a token that may
    push to the repository or administer it; GraphQL shows them to any token
    that can read it, and is asked only for what the REST answer lacks.
    What neither carries is unknown, and the reason says what was tried and
    what the host answered."""
    try:
        rest, words = client.repo(None), "does not carry it"
    except _GitHubUnknown as exc:
        rest, words = {}, f"was not read: {exc}"
    values = {k: rest.get(k) for k in keys}
    missing = [k for k in keys if not isinstance(values[k], bool)]
    if missing:
        found, answered = client.merge_settings()
        for key in missing:
            values[key] = found.get(GITHUB_MERGE_SETTINGS[key])
        missing = [k for k in missing if not isinstance(values[k], bool)]
    if missing:
        names = ", ".join(GITHUB_MERGE_SETTINGS[k] for k in missing)
        raise _GitHubUnknown(
            f"the host did not show {', '.join(missing)}: the REST answer "
            f"for the repository {words}; GraphQL (repository: {names}) "
            f"{answered}")
    return [values[k] for k in keys]


@_github_fact("repository.visibility")
def github_visibility(client, scope, fact):
    """The repository. GitHub's `internal` is reported as `private`."""
    data = client.repo(fact)
    visibility = data.get("visibility")
    if visibility is None and isinstance(data.get("private"), bool):
        visibility = "private" if data["private"] else "public"
    if visibility not in ("public", "private", "internal"):
        raise _GitHubUnknown("the repository's visibility is not in the "
                             "host's answer")
    # internal: visible inside an enterprise only, which is not public.
    return "public" if visibility == "public" else "private"


@_github_fact("repository.license")
def github_license(client, scope, fact):
    """The repository: the license GitHub detected in its default branch.
    None is `none`; one GitHub cannot name (`NOASSERTION`) is `other`."""
    data = client.repo(fact)
    if "license" in data and data["license"] is None:
        return "none"
    found = data.get("license")
    if not isinstance(found, dict) or "spdx_id" not in found:
        raise _GitHubUnknown("the repository's license is not in the "
                             "host's answer")
    identifier = found["spdx_id"]
    # null: a license GitHub knows by a name of its own, without an identifier.
    if identifier is None or identifier == "NOASSERTION":
        return "other"
    if not isinstance(identifier, str) or not identifier:
        raise _GitHubUnknown("the license's SPDX identifier in the host's "
                             "answer is not a name")
    return identifier


def _site(client, fact):
    """The repository's Pages site as GitHub describes it, or None when it
    has none. GitHub answers 404 for both "no site" and "this token may not
    read it", so a 404 is "no site" only when the repository's own answer
    (`has_pages`, which takes no more than Metadata: read) says so too."""
    what = "the site served from the repository"
    site = client.get("/pages", what, fact, ok_404=True)
    if not isinstance(site, GitHubNotFound):
        if not isinstance(site, dict):
            raise _GitHubUnknown(f"the host's answer reading {what} is not "
                                 "an object")
        return site
    try:
        has_pages = client.repo(None).get("has_pages")
    except _GitHubUnknown as exc:
        said = f"was not read: {exc}"
    else:
        if has_pages is False:
            return None
        said = ("says there is a site" if has_pages is True
                else "does not say whether there is a site")
    raise _GitHubUnknown(
        f"the token may not read {what} (HTTP 404): it needs "
        f"{GITHUB_NEEDS[fact]}; the repository's own answer {said}")


@_github_fact("site.served")
def github_site_served(client, scope, fact):
    """The repository's GitHub Pages site: true when there is one, built or
    not, whoever may see it. False only when GitHub answers 404 for the site
    and the repository's `has_pages` is false; a 404 alone may be a token
    without the permission, and is unknown."""
    return _site(client, fact) is not None


@_github_fact("site.source_branch")
def github_site_source_branch(client, scope, fact):
    """The repository's GitHub Pages site: the branch of its source. No site,
    told as for `site.served`, is `none`; one a workflow builds
    (`build_type`) is `other`, whatever its source says. A branch that is
    itself named `none` or `other` is unknown."""
    site = _site(client, fact)
    if site is None:
        return "none"
    build = site.get("build_type")
    if build == "workflow":
        return "other"
    source = site.get("source")
    branch = source.get("branch") if isinstance(source, dict) else None
    # null or absent: GitHub's documented example has no build_type.
    if build not in (None, "legacy") or not isinstance(branch, str) \
            or not branch:
        raise _GitHubUnknown("what the site is served from is not in the "
                             "host's answer")
    if branch in ("none", "other"):
        raise _GitHubUnknown(f"the site is served from a branch named "
                             f"{branch}, which this fact uses for a site "
                             "without one")
    return branch


@_github_fact("merge.methods")
def github_merge_methods(client, scope, fact):
    """The merge settings: which of the three buttons are allowed."""
    allowed = _settings(client, "allow_merge_commit", "allow_squash_merge",
                        "allow_rebase_merge")
    return sorted(m for m, on in zip(("merge", "squash", "rebase"), allowed) if on)


@_github_fact("merge.delete_source_branch")
def github_delete_source_branch(client, scope, fact):
    """The merge settings: "Automatically delete head branches"."""
    return _settings(client, "delete_branch_on_merge")[0]


@_github_fact("merge.auto_merge_allowed")
def github_auto_merge(client, scope, fact):
    """The merge settings: "Allow auto-merge"."""
    return _settings(client, "allow_auto_merge")[0]


# Branch and tag facts: classic branch protection and rulesets ──────────────

GITHUB_GLOB_CHARS = re.compile(r"[*?\[]")


def _ref_hit(client, entries, pattern, prefix, default):
    """Whether a ruleset's ref condition entries name `pattern`: an entry
    identical to it, ~ALL, the default branch, or (for a pattern with no
    wildcard, a plain name) an entry whose glob matches it."""
    for entry in entries or ():
        if entry == "~ALL":
            return True
        if entry == "~DEFAULT_BRANCH":
            entry = prefix + (default or "")
        if not isinstance(entry, str) or not entry.startswith(prefix):
            continue
        name = entry[len(prefix):]
        if name == pattern or (not GITHUB_GLOB_CHARS.search(pattern)
                               and client.matches(name, pattern)):
            return True
    return False


def _rulesets(client, target, pattern, fact):
    """The active rulesets of `target` (branch or tag) whose ref
    conditions take in `pattern`, in full (rules and bypass actors)."""
    prefix = "refs/heads/" if target == "branch" else "refs/tags/"
    default = client.repo(fact).get("default_branch") \
        if target == "branch" else None
    found = []
    listing = client.pages("/rulesets?includes_parents=true",
                           "the repository's rulesets", fact)
    for summary in listing:
        if summary.get("enforcement") != "active" or \
                summary.get("target", "branch") != target:
            continue
        ruleset = client.get(f"/rulesets/{summary['id']}?includes_parents=true",
                             f"ruleset {summary.get('name', summary['id'])}",
                             fact)
        if ruleset.get("enforcement") != "active":
            continue
        condition = (ruleset.get("conditions") or {}).get("ref_name")
        if condition is None:
            named = True
        else:
            named = _ref_hit(client, condition.get("include"), pattern,
                             prefix, default) and not _ref_hit(
                client, condition.get("exclude"), pattern, prefix, default)
        if named:
            found.append(ruleset)
    return found


def _bypass_actor(actor):
    kind = actor.get("actor_type")
    ident = actor.get("actor_id")
    if kind == "RepositoryRole":
        return f"role:{GITHUB_ROLES.get(ident, ident)}"
    if kind == "OrganizationAdmin":
        return "role:organization-admin"
    if kind == "Team":
        return f"team:{ident}"
    if kind == "Integration":
        return f"app:{ident}"
    if kind == "DeployKey":
        return "app:deploy-key"
    return f"role:{kind}"


def _branch_rules(client, pattern, fact):
    """What applies to `pattern`: one dict per rule (classic protection of a
    matching protected branch, or a ruleset), in neutral terms."""
    rules = []
    branches = client.pages("/branches?protected=true",
                            "the repository's protected branches", fact)
    for branch in branches:
        name = branch.get("name", "")
        if name != pattern and not client.matches(pattern, name):
            continue
        quoted = urllib.parse.quote(name, safe="")
        protection = client.get(f"/branches/{quoted}/protection",
                                f"the protection of branch {name}", fact,
                                ok_404=True)
        if isinstance(protection, GitHubNotFound):
            # Listed as protected by rulesets only: no classic protection,
            # unless the token may not read it.
            if protection.message != "Branch not protected":
                raise _GitHubUnknown(
                    f"the token may not read the protection of branch {name} "
                    f"(HTTP 404): it needs {GITHUB_NEEDS[fact]}")
            continue
        reviews = protection.get("required_pull_request_reviews")
        checks = protection.get("required_status_checks") or {}
        statuses = set(checks.get("contexts") or ())
        statuses |= {c.get("context") for c in checks.get("checks") or ()
                     if c.get("context")}
        bypass = set()
        if not (protection.get("enforce_admins") or {}).get("enabled"):
            bypass.add("role:admin")
        allowances = (reviews or {}).get("bypass_pull_request_allowances") \
            or {}
        bypass |= {f"user:{u.get('login')}" for u in allowances.get("users")
                   or ()}
        bypass |= {f"team:{t.get('slug')}" for t in allowances.get("teams")
                   or ()}
        bypass |= {f"app:{a.get('slug')}" for a in allowances.get("apps")
                   or ()}
        rules.append({
            "change_request": reviews is not None,
            "approvals": (reviews or {}).get("required_approving_review_count",
                                             0),
            "statuses": statuses,
            "strict": bool(checks.get("strict")),
            "force_push_forbidden": not (protection.get("allow_force_pushes")
                                         or {}).get("enabled"),
            "deletion_forbidden": not (protection.get("allow_deletions")
                                       or {}).get("enabled"),
            "bypass": bypass,
        })
    for ruleset in _rulesets(client, "branch", pattern, fact):
        rule = {"change_request": False, "approvals": 0, "statuses": set(),
                "strict": False, "force_push_forbidden": False,
                "deletion_forbidden": False, "bypass": None}
        if "bypass_actors" in ruleset:
            rule["bypass"] = {_bypass_actor(a)
                              for a in ruleset["bypass_actors"] or ()}
        for r in ruleset.get("rules") or ():
            params = r.get("parameters") or {}
            if r.get("type") == "pull_request":
                rule["change_request"] = True
                rule["approvals"] = params.get(
                    "required_approving_review_count", 0)
            elif r.get("type") == "required_status_checks":
                rule["statuses"] = {c.get("context") for c in
                                    params.get("required_status_checks")
                                    or () if c.get("context")}
                rule["strict"] = bool(params.get(
                    "strict_required_status_checks_policy"))
            elif r.get("type") == "non_fast_forward":
                rule["force_push_forbidden"] = True
            elif r.get("type") == "deletion":
                rule["deletion_forbidden"] = True
        rules.append(rule)
    return rules


@_github_fact("branch.change_request_required")
def github_change_request_required(client, pattern, fact):
    """Branch protection and rulesets: required if any rule requires a pull
    request, not required without one."""
    return any(r["change_request"] for r in _branch_rules(client, pattern,
                                                          fact))


@_github_fact("branch.required_statuses")
def github_required_statuses(client, pattern, fact):
    """Branch protection and rulesets: the required status checks of all rules
    together, none without a rule."""
    statuses = set()
    for r in _branch_rules(client, pattern, fact):
        statuses |= r["statuses"]
    return sorted(statuses)


@_github_fact("branch.up_to_date_before_merge")
def github_up_to_date(client, pattern, fact):
    """Branch protection and rulesets: required if any rule requires it, not
    required without one."""
    return any(r["strict"] for r in _branch_rules(client, pattern, fact))


@_github_fact("branch.required_approvals")
def github_required_approvals(client, pattern, fact):
    """Branch protection and rulesets: the highest number of any rule, 0 without
    one."""
    return max([r["approvals"] for r in _branch_rules(client, pattern, fact)],
               default=0)


@_github_fact("branch.force_push")
def github_force_push(client, pattern, fact):
    """Branch protection and rulesets: allowed only if no rule forbids it."""
    return not any(r["force_push_forbidden"]
                   for r in _branch_rules(client, pattern, fact))


@_github_fact("branch.deletion")
def github_deletion(client, pattern, fact):
    """Branch protection and rulesets: allowed only if no rule forbids it."""
    return not any(r["deletion_forbidden"]
                   for r in _branch_rules(client, pattern, fact))


@_github_fact("branch.bypass")
def github_bypass(client, pattern, fact):
    """Branch protection and the bypass actors of rulesets: everyone any rule
    lets bypass, nobody without one. From classic protection: `role:admin`
    unless administrators are included, and `user:<login>`, `team:<slug>` and
    `app:<slug>` for its allowances. From a ruleset: `role:admin`,
    `role:maintain`, `role:write`, `role:organization-admin`, `team:<id>`,
    `app:<id>` and `app:deploy-key`."""
    who = set()
    for r in _branch_rules(client, pattern, fact):
        if r["bypass"] is None:
            raise _GitHubUnknown(
                "the token may not read who may bypass a ruleset (it is not "
                f"in the answer): it needs {GITHUB_NEEDS[fact]}")
        who |= r["bypass"]
    return sorted(who)


@_github_fact("tag.protected")
def github_tag_protected(client, pattern, fact):
    """Tag rulesets: the rule `creation` forbids create, `update` or
    `non_fast_forward` forbids move, `deletion` forbids delete. All are
    allowed without a rule."""
    allowed = {"create": True, "move": True, "delete": True}
    forbids = {"creation": "create", "update": "move",
               "non_fast_forward": "move", "deletion": "delete"}
    for ruleset in _rulesets(client, "tag", pattern, fact):
        for r in ruleset.get("rules") or ():
            if r.get("type") in forbids:
                allowed[forbids[r["type"]]] = False
    return allowed


# CI and secrets ─────────────────────────────────────────────────────────────

@_github_fact("secret.present")
def github_secret_present(client, name, fact):
    """The names of the repository's secrets and of those its organization
    shares with it. No value is ever read."""
    names = {s.get("name") for s in client.pages(
        "/actions/secrets", "the repository's secret names", fact,
        key="secrets")}
    if name in names:
        return True
    names = {s.get("name") for s in client.pages(
        "/actions/organization-secrets",
        "the organization secret names shared with the repository", fact,
        key="secrets")}
    return name in names


@_github_fact("ci.may_open_change_requests")
def github_ci_change_requests(client, scope, fact):
    """The workflow permissions: "Allow GitHub Actions to create and approve
    pull requests"."""
    data = client.get("/actions/permissions/workflow",
                      "the repository's workflow permissions", fact)
    value = data.get("can_approve_pull_request_reviews")
    if not isinstance(value, bool):
        raise _GitHubUnknown("can_approve_pull_request_reviews is not in the "
                             "host's answer")
    return value


@_github_fact("ci.schedules_enabled")
def github_schedules_enabled(client, scope, fact):
    """The Actions settings and the workflows' states: Actions is enabled, and
    no workflow is disabled for inactivity, as GitHub does to a scheduled one
    after a long time without activity."""
    data = client.get("/actions/permissions",
                      "the repository's workflow settings", fact)
    if not isinstance(data.get("enabled"), bool):
        raise _GitHubUnknown("enabled is not in the host's answer")
    if not data["enabled"]:
        return False
    workflows = client.pages("/actions/workflows",
                             "the repository's workflows", fact,
                             key="workflows")
    return not any(w.get("state") == "disabled_inactivity"
                   for w in workflows)


GITHUB_FACTS_ABOUT = """\
Each fact is read with requests to the REST API, and one fixed GraphQL query for
the merge settings, which REST leaves out for a read-only token. Nothing is
changed. The merge settings need a token even for a public repository.

The permissions are a fine-grained token's repository permissions. A classic
token needs `repo`, and an administrator's for the facts marked Administration.
A fact the token may not read, or that GitHub does not answer, is *unknown*, with
the reason and the permission needed.

Every active rule GitHub has for a branch or tag pattern counts: classic branch
protection and rulesets, the organization's too. A ruleset applies when its
conditions name the pattern itself, all branches or the default branch, or match
a plain name, and do not exclude it. The strictest rule is reported."""


def github_facts():
    """The interface's facts: each reader's docstring and GITHUB_NEEDS."""
    return GITHUB_FACTS_ABOUT, {
        fact: (" ".join(inspect.getdoc(reader).split()), GITHUB_NEEDS[fact])
        for fact, reader in GITHUB_FACTS.items()}


# ── The commit status and git over https ────────────────────────────────────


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
    """The interface's status: a commit status's state and description."""
    state = {None: "pending", True: "success"}.get(passed, "failure")
    return state, status_description(verdict, failed)


def github_credentials(token):
    """The interface's credentials: any token is the password of the user
    x-access-token."""
    return f"x-access-token:{token}"


ADAPTER = {
    "start": github_start_run,
    "read_fact": github_read_fact,
    "facts": github_facts,
    "status": github_status,
    "credentials": github_credentials,
    "read": github_read,
    "set_status": github_set_status,
    "open_request": github_open_request,
    "role": github_role,
}
