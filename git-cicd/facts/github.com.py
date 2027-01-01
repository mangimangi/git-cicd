"""The host facts of github.com: how each setting that `git-cicd workspace
check` compares is read there.

git-cicd alone has this file. It is beside its host adapter, hosts/github.com.py,
and not in it: the other tools take that file and read no setting. It has no
client of its own: every request goes through the host adapter's `request`,
which the loader gives it with the rest of what it uses:

  access             the functions of the host adapter for the same host
  hide(text, *tokens) a text without any token, for one that is cut

Each reader reads one fact for a repository through the REST API (GET
requests), authenticated with the token github_read_fact is given when it has a
value, and returns the fact in the vocabulary's neutral form or raises
_GitHubUnknown(reason). It decides nothing: the comparison is the check's. The
merge settings, which the REST answer leaves out for a token that may only
read, are then asked of the GraphQL API: one fixed query, a POST that changes
nothing.
"""

import inspect
import json
import re
import urllib.parse
from dataclasses import dataclass

GITHUB_PAGE = 100           # items per page
GITHUB_MAX_PAGES = 20       # a listing longer than this is cut short

# What a token needs to read each fact. The reader's docstring says what is
# read; `git-cicd docs` prints both (github_facts).
GITHUB_NEEDS = {
    "repository.visibility": "Metadata: read",
    "repository.license": "Metadata: read",
    "access.write": "Metadata: read and Administration: read, and for an "
                    "organization's repository the organization permission "
                    "Administration: read",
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
    "ci.contributors_requiring_run_approval": "Administration: read",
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

# Whose workflow runs wait for approval in a public repository, as GitHub names
# its settings -> the fact's value. The first asks only for accounts that are
# new to GitHub too: less than `new`, so it has a word of its own.
GITHUB_RUN_APPROVAL = {
    "first_time_contributors_new_to_github": "new-to-host",
    "first_time_contributors": "new",
    "all_external_contributors": "external",
}

# Repository roles a ruleset's bypass actor may name, by the platform's ids.
GITHUB_ROLES = {2: "maintain", 4: "write", 5: "admin"}


def github_transport(path, token):
    """GET an API path; return (status, body), or (None, why the host could not
    be reached). The reader's requests, all but the merge settings' query, go
    through here (tests replace this)."""
    return access["request"]("GET", path, token)


def github_query(token, variables):
    """Ask GraphQL for the merge settings (GITHUB_MERGE_QUERY, a read);
    return as github_transport does. Tests replace this."""
    return access["request"]("POST", "/graphql", token, {
        "query": GITHUB_MERGE_QUERY, "variables": variables})


class _GitHubUnknown(Exception):
    """A fact could not be read, and why; github_read_fact returns it."""


class GitHub:
    """Reads for one repository on github.com, each URL fetched once.
    `matches` says whether a glob (first) takes in a name (second)."""

    def __init__(self, url, token, matches):
        self.token_name, self.token = token
        self.matches = matches
        self.cache = {}
        path = access["repository_path"](url)
        if path is None:
            raise _GitHubUnknown(
                f"{url} does not name an owner and a repository")
        self.owner, self.name = path.split("/")
        self.base = f"/repos/{urllib.parse.quote(path)}"
        self.asked = None       # what GraphQL answered, once asked

    def said(self, text):
        """The host's own words for a reason: one line, cut short, without
        the token (hidden before the cut, which could leave a part)."""
        return " ".join(hide(str(text), self.token).split())[:200]

    def get(self, path, what, fact, ok_404=False):
        """GET one API path (relative to the repository, but for one below
        /orgs/); the parsed JSON.

        A 401, 403 or 404 means the token may not read it (unless `ok_404`:
        a 404 is then a GitHubNotFound carrying the answer's message); any
        other failure is unknown too, with a reason. `fact` None: the reason
        is what the host answered, naming no permission.
        """
        if path not in self.cache:
            base = "" if path.startswith("/orgs/") else self.base
            self.cache[path] = github_transport(base + path, self.token)
        status, body = self.cache[path]
        if status is None:
            raise _GitHubUnknown(f"the host could not be reached reading "
                                 f"{what}: {body}")
        if status != 200:
            message, whole = access["refusal"](status, body)
            if status == 404 and ok_404:
                return GitHubNotFound(message)
            if fact is None:
                raise _GitHubUnknown(self.said(whole))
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
        status, body = github_query(self.token, {"owner": self.owner,
                                                 "name": self.name})
        if status is None:
            return {}, f"could not be reached: {self.said(body)}"
        if status != 200:
            _, whole = access["refusal"](status, body)
            return {}, f"failed: {self.said(whole)}"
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


_GITHUB_CLIENTS = {}
GITHUB_FACTS = {}


def _github_fact(fact):
    """Register the decorated function as the reader of `fact`."""
    def register(fn):
        GITHUB_FACTS[fact] = fn
        return fn
    return register


def github_read_fact(url, fact, scope, token, matches):
    """read_fact: given a repository's address, a fact of the workspace
    vocabulary, its scope, a token (name, value) and a function (pattern,
    name) -> bool, asks the fact's reader, with one client per repository;
    returns (the fact's value, None), or (None, why it is unknown). The token
    has its variable's name with it, which a reason names when it is not
    set."""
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


def _can_push(entry, what):
    """Whether an entry of the collaborators or the teams has write access or
    more: `push` is true for maintain and admin too."""
    push = (entry.get("permissions") or {}).get("push")
    if not isinstance(push, bool):
        raise _GitHubUnknown(f"the host's answer reading {what} does not say "
                             "who can write")
    return push


@_github_fact("access.write")
def github_access_write(client, scope, fact):
    """The owner when it is a user, and the collaborators and teams with write,
    maintain or admin access: `user:<login>`, `team:<slug>`. GitHub lists the
    collaborators only to a token whose owner can write. A deploy key that can
    write is `app:deploy-key`. The GitHub Apps installed in the organization
    with Contents: write are `app:<slug>`. Unknown, with the others named in
    the reason, when GitHub does not show the apps: for a repository of a
    personal account always, and for an organization's when such an app is
    installed on selected repositories only."""
    owner = client.repo(fact).get("owner") or {}
    who = set()
    if owner.get("type") == "User":
        who.add(f"user:{owner.get('login')}")
    for path, what, kind, name in (
            ("/collaborators", "the repository's collaborators", "user",
             "login"),
            ("/teams", "the repository's teams", "team", "slug")):
        who |= {f"{kind}:{entry.get(name)}"
                for entry in client.pages(path, what, fact)
                if _can_push(entry, what)}
    if any(not key.get("read_only") for key in client.pages(
            "/keys", "the repository's deploy keys", fact)):
        who.add("app:deploy-key")
    unread = None
    if owner.get("type") != "Organization":
        unread = ("the host shows no token which apps are installed on a "
                  "personal account's repository")
    else:
        apps = [app for app in client.pages(
                    f"/orgs/{urllib.parse.quote(client.owner)}/installations",
                    "the organization's installed apps", fact,
                    key="installations")
                if (app.get("permissions") or {}).get("contents") == "write"
                and not app.get("suspended_at")]
        who |= {f"app:{app.get('app_slug')}" for app in apps
                if app.get("repository_selection") == "all"}
        some = sorted(f"app:{app.get('app_slug')}" for app in apps
                      if app.get("repository_selection") != "all")
        if some:
            unread = ("the host shows no token which repositories these apps "
                      f"were given: {', '.join(some)}")
    if unread:
        raise _GitHubUnknown(f"not every app that can write is known: {unread}"
                             f"; known to write: {', '.join(sorted(who))}")
    return sorted(who)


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
    wildcard, a plain name) an entry whose glob matches it. GitHub's globs have
    sets, [ab], which `matches` does not: where one could decide, the answer is
    unknown unless another entry gives it."""
    plain, unread = not GITHUB_GLOB_CHARS.search(pattern), None
    for entry in entries or ():
        if entry == "~ALL":
            return True
        if entry == "~DEFAULT_BRANCH":
            entry = prefix + (default or "")
        if not isinstance(entry, str) or not entry.startswith(prefix):
            continue
        name = entry[len(prefix):]
        if name == pattern or (plain and client.matches(name, pattern)):
            return True
        # A set stands for one character: what ? does not match, it neither.
        if plain and "[" in name and client.matches(
                re.sub(r"\[[^]]*\]", "?", name), pattern):
            unread = entry
    if unread:
        raise _GitHubUnknown(f"a ruleset applies to {unread}, and a set in "
                             "brackets is not read")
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


@_github_fact("ci.contributors_requiring_run_approval")
def github_run_approval(client, scope, fact):
    """The Actions settings for pull requests from forks. Public repository,
    "Approval for running fork pull request workflows from contributors": all
    external contributors is `external`, first-time contributors is `new`, and
    first-time contributors who are new to GitHub, which is less than `new`, is
    reported as `new-to-host`. GitHub has no `none` there. Private repository:
    `external` when approval is required or no workflow runs for a fork's pull
    request, else `none`. Workflows on `pull_request_target` run the base
    branch's own files and never wait."""
    what = "whose workflow runs need approval"
    path = "/actions/permissions/fork-pr-"
    if github_visibility(client, scope, fact) == "public":
        policy = client.get(path + "contributor-approval", what,
                            fact).get("approval_policy")
        if policy not in GITHUB_RUN_APPROVAL:
            raise _GitHubUnknown("approval_policy in the host's answer is no "
                                 "setting that is known")
        return GITHUB_RUN_APPROVAL[policy]
    data = client.get(path + "workflows-private-repos", what, fact)
    runs, asks = (data.get("run_workflows_from_fork_pull_requests"),
                  data.get("require_approval_for_fork_pr_workflows"))
    if not isinstance(runs, bool) or not isinstance(asks, bool):
        raise _GitHubUnknown("the settings for pull requests from forks are "
                             "not in the host's answer")
    return "external" if asks or not runs else "none"


GITHUB_FACTS_ABOUT = """\
Each fact is read with requests to the REST API, and one fixed GraphQL query for
the merge settings, which REST leaves out for a read-only token. Nothing is
changed. The merge settings need a token even for a public repository.

The permissions are a fine-grained token's repository permissions, but for one
that is called an organization permission. A classic token needs `repo`, for
`access.write` `read:org` too, and an administrator's for the facts marked
Administration.
A fact the token may not read, or that GitHub does not answer, is *unknown*, with
the reason and the permission needed.

Every active rule GitHub has for a branch or tag pattern counts: classic branch
protection and rulesets, the organization's too. A ruleset applies when its
conditions name the pattern itself, all branches or the default branch, or match
a plain name, and do not exclude it. The strictest rule is reported."""


def github_facts():
    """facts: given nothing, returns how read_fact reads the host: (what holds
    for every fact, {fact: (what is read, the permission it needs)}), from
    each reader's docstring and GITHUB_NEEDS."""
    return GITHUB_FACTS_ABOUT, {
        fact: (" ".join(inspect.getdoc(reader).split()), GITHUB_NEEDS[fact])
        for fact, reader in GITHUB_FACTS.items()}


ADAPTER = {
    "read_fact": github_read_fact,
    "facts": github_facts,
}
