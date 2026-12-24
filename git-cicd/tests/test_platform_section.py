"""Every request to the platform's API is made in one delimited section of
git-cicd (rule 10): the platform adapter, which starts a manual run
(`start`) and reads host facts (`workspace check`). Its header lists where
else GitHub is assumed.

Inside the section there is one client: one function that sends a request
(http_send, the only urlopen), one that reads a token (platform_token) and
one failure type (PlatformError).
"""

import re

import pytest

import git_cicd
from tests.conftest import ROOT

BEGIN = "# ═══ BEGIN platform adapter: GitHub ═"
END = "# ═══ END platform adapter: GitHub ═"

# The platform's host, its API and its words: none of them outside.
PLATFORM = [r"(?<![\w.])github\.com", r"api\.github\.com", r"/repos/",
            r"/actions/(?:workflows|permissions|secrets|organization)",
            r"/rulesets", r"/branches", r"/protection",
            r"dispatches", r"/graphql", r"X-GitHub-Api-Version", r"return_run_details",
            r"application/vnd\.github", r"Actions: Read and write",
            r"Bearer ", r"urlopen", r"bypass_actors",
            r"can_approve_pull_request_reviews", r"disabled_inactivity"]

# Reading a token from the environment (not naming it: a token's name may
# appear outside as a declared secret, in help and in messages).
TOKEN_READ = re.compile(
    r"(?:environ|env)\s*(?:\.get\(|\[)\s*(?:\"CICD_(?:WRITE|READ)_TOKEN\"|"
    r"START_TOKEN_ENV|READ_TOKEN_ENV)")

# The section's own names: used outside only through the registries and
# the named functions below.
SECTION_NAMES = ("GITHUB_HOST", "GITHUB_API", "GITHUB_DISPATCH_PATH",
                 "GITHUB_PERMISSION", "GITHUB_NEEDS", "GITHUB_ADAPTER",
                 "_GITHUB_CLIENTS", "github_start_run", "github_transport",
                 "github_query", "GITHUB_MERGE_QUERY",
                 "GITHUB_MERGE_SETTINGS",
                 "github_failure", "_github_message", "http_send",
                 "GitHubNotFound", "_GitHubUnknown", "github_repository_path",
                 "github_visibility", "github_merge_methods",
                 "github_secret_present", "github_schedules_enabled")


def parts():
    text = (ROOT / "git-cicd").read_text()
    begin, end = text.index(BEGIN), text.index(END)
    assert begin < end
    return text, text[begin:end], text[:begin] + text[end:]


def test_one_section():
    text, _, _ = parts()
    assert text.count("# ═══ BEGIN ") == 1
    assert text.count("# ═══ END ") == 1
    assert "runner adapter: GitHub" not in text


@pytest.mark.parametrize("pattern", PLATFORM)
def test_the_platform_occurs_only_in_the_section(pattern):
    _, inside, outside = parts()
    assert re.search(pattern, inside), pattern
    assert not re.search(pattern, outside), pattern


def test_no_token_is_read_outside_the_section():
    _, inside, outside = parts()
    assert not TOKEN_READ.search(outside), TOKEN_READ.search(outside)
    # Inside, only platform_token reads one, from the name it is given.
    assert not TOKEN_READ.search(inside)
    reads = re.findall(r"(?:environ|env)\.get\(", inside)
    assert reads == ["environ.get("]
    body = inside[inside.index("def platform_token("):]
    body = body[:body.index("\ndef ", 1)]
    assert "os.environ.get(name" in body


def test_one_client_one_token_reader_one_failure_type():
    _, inside, outside = parts()
    for name in ("http_send", "platform_token"):
        assert len(re.findall(rf"^def {name}\(", inside, re.M)) == 1, name
    assert len(re.findall(r"urlopen\(", inside)) == 1
    assert len(re.findall(r"^def \w+\(method, url", inside, re.M)) == 1
    # One failure type: every failed request becomes a PlatformError, made
    # in http_send (unreachable) and github_failure (an error answer) only.
    assert "class PlatformError(StartError):" in inside
    made = [m.start() for m in re.finditer(r"PlatformError\(", inside)]
    places = [inside.index("def http_send("),
              inside.index("def github_failure(")]
    assert len(made) == 3   # the class line, and the two places
    for at in made[1:]:
        assert any(p < at < inside.index("\ndef ", p + 1) for p in places)
    # The reader's transports go through http_send, nothing else.
    transport = inside[inside.index("def github_transport("):]
    transport = transport[:transport.index("\n\n\n")]
    assert 'http_send("GET", ' in transport
    assert "urllib" not in transport
    query = inside[inside.index("def github_query("):]
    query = query[:query.index("\n\n\n")]
    assert 'http_send("POST", f"{GITHUB_API}/graphql"' in query
    assert "urllib" not in query


def test_the_reader_only_reads():
    """The host-fact reader's requests are GETs, and one POST: the fixed
    GraphQL query, which is no mutation (moved from git-host's test that its
    script issues no other method)."""
    _, inside, _ = parts()
    reader = inside[inside.index("# ── Reading host facts"):]
    assert re.findall(r'http_send\("(\w+)"', reader) == ["GET", "POST"]
    assert re.findall(r'http_send\("(\w+)"', inside) == \
        ["POST", "GET", "POST"]
    assert git_cicd.GITHUB_MERGE_QUERY.startswith("query(")
    assert "mutation" not in reader
    for verb in ("PUT", "PATCH", "DELETE"):
        assert f'"{verb}"' not in reader


def test_the_section_is_reached_only_through_named_functions():
    """Its names appear outside it only where the neutral side calls it:
    START_ADAPTERS in start_run, ADAPTERS in adapter_for, platform_token,
    PlatformError nowhere (it is a StartError)."""
    _, _, outside = parts()
    for name in SECTION_NAMES:
        assert not re.search(rf"\b{name}\b", outside), name

    def only_in(name, function):
        callers = [m.start() for m in re.finditer(rf"\b{name}\b", outside)]
        begin = outside.index(f"def {function}(")
        end = outside.index("\ndef ", begin + 1)
        assert callers and all(begin < c < end for c in callers), name

    only_in("START_ADAPTERS", "start_run")
    assert len(re.findall(r"\bADAPTERS\[", outside)) == 0
    only_in("ADAPTERS.get", "adapter_for")
    assert len(re.findall(r"platform_token\(", outside)) == 5


def test_the_failure_type():
    unreachable = git_cicd.PlatformError("h.example", None, "refused")
    assert str(unreachable) == "could not reach h.example: refused"
    assert unreachable.reason == "refused"
    assert isinstance(unreachable, git_cicd.StartError)
    answered = git_cicd.github_failure(403, '{"message": "Forbidden"}')
    assert (answered.status, answered.message) == (403, "Forbidden")
    assert str(answered) == "github.com answered HTTP 403 (github.com said: " \
        "Forbidden)"
    assert str(git_cicd.github_failure(500, b"")) == \
        "github.com answered HTTP 500"
    assert git_cicd.github_failure(502, b"<html>bad</html>").message == \
        "<html>bad</html>"
    assert git_cicd.github_failure(400, "[1]").message == ""


def test_platform_token_reads_the_name_given(monkeypatch):
    monkeypatch.setenv("CICD_READ_TOKEN", "r")
    assert git_cicd.platform_token("CICD_READ_TOKEN") == "r"
    monkeypatch.delenv("CICD_WRITE_TOKEN", raising=False)
    assert git_cicd.platform_token("CICD_WRITE_TOKEN") == ""


def test_the_header_names_what_exists():
    """Every name of the header's list of where else GitHub is assumed is a
    name of the tool, outside the section."""
    _, inside, outside = parts()
    listed = inside[inside.index("# GitHub is assumed outside"):
                    inside.index("# Inside it there is one client")]
    names = {n for n in re.findall(r"\b[A-Za-z]*_\w+\b", listed)
             if not n.startswith(("GITHUB_", "CICD_"))
             and n != "platform_token"}
    assert {"render_workflow", "status_description", "_basic"} <= names
    for name in names:
        assert re.search(rf"^(?:def )?{name}\b", outside, re.M), name
