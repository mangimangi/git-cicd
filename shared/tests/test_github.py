"""The shipped adapters: the host github.com and the runner GitHub Actions. No
test reaches the network: the one request function is replaced. Every token is
made up."""

import ast
import io
import json
import re
import urllib.error

import pytest

from tests.conftest import REPO_ROOT, common

TOKEN = "made-up-token"
ADDRESS = "https://github.com/o/r.git"
HOST_FILE = REPO_ROOT / "shared/hosts/github.com.py"
RUNNER_FILE = REPO_ROOT / "shared/runners/github-actions.py"


def host_file(host="github.com"):
    adapters = common.Adapters(
        "host", (), lambda text: text.replace(TOKEN, "***"))
    adapters.load("github.com", host)
    return adapters.modules["github.com", host]


github = host_file()
call = github.ADAPTER
runner = common.Adapters("runner", (), str).load("github-actions")


@pytest.mark.parametrize("path", [HOST_FILE, RUNNER_FILE],
                         ids=["host", "runner"])
def test_each_functions_docstring_is_its_contract(path):
    """What a function is given and returns is written there and nowhere else:
    each starts with the name it has in ADAPTER."""
    tree = ast.parse(path.read_text())
    adapter = next(node.value for node in tree.body
                   if isinstance(node, ast.Assign)
                   and node.targets[0].id == "ADAPTER")
    names = {value.id: key.value
             for key, value in zip(adapter.keys, adapter.values)}
    docs = {node.name: ast.get_docstring(node) for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name in names}
    assert len(docs) == len(names)
    for function, text in docs.items():
        assert re.match(rf"{names[function]}: given ", text), function
        assert re.search("[Rr]eturn|hands them", text), function


# ── The API ────────────────────────────────────────────────────────────────

@pytest.fixture
def api(monkeypatch):
    """The answers to give, in order; what was asked is in `asked`."""
    class Answers(list):
        asked = []
    answers = Answers()
    answers.asked = []

    def send(method, url, headers, body, timeout):
        answers.asked.append((method, url, headers, body))
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        status, value = answer
        return status, value if isinstance(value, str) else json.dumps(value)
    monkeypatch.setattr(github, "http_send", send)
    return answers


NOWHERE = "the address of the repository names no owner and repository"


def unreachable():
    return github.PlatformError("api.github.com", None, "refused")


def test_a_request(api):
    api += [(200, "{}"), (201, "x"), unreachable()]
    assert call["request"]("GET", "/a", "") == (200, "{}")
    method, url, headers, body = api.asked[0]
    assert (method, url, body) == ("GET", "https://api.github.com/a", None)
    assert "Authorization" not in headers and "Content-Type" not in headers
    assert call["request"]("POST", "/graphql", "t", {"a": 1}) == (201, "x")
    method, url, headers, body = api.asked[1]
    assert (url, body) == ("https://api.github.com/graphql", b'{"a": 1}')
    assert headers["Authorization"] == "Bearer t"
    assert headers["Content-Type"] == "application/json"
    assert call["request"]("GET", "/a", "") == (None, "refused")


def test_http_send(monkeypatch):
    class Response(io.BytesIO):
        status = 200
    asked = []

    def urlopen(request, timeout):
        asked.append((request.full_url, timeout))
        return Response(b"yes")
    monkeypatch.setattr(github.urllib.request, "urlopen", urlopen)
    send = github.http_send
    assert send("GET", "https://h.example/p", {}, None) == (200, "yes")
    assert asked == [("https://h.example/p", 60)]

    def refused(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 404, "x", {},
                                     io.BytesIO(b"no"))
    monkeypatch.setattr(github.urllib.request, "urlopen", refused)
    assert send("GET", "https://h.example/p", {}, None) == (404, "no")

    def gone(request, timeout):
        raise ValueError(f"bad header {TOKEN}")
    monkeypatch.setattr(github.urllib.request, "urlopen", gone)
    with pytest.raises(github.PlatformError) as e:
        send("GET", "https://h.example/p", {}, None)
    assert str(e.value) == "could not reach h.example: bad header ***"


@pytest.mark.parametrize("text, said", [
    ('{"message": "No"}', "No"),
    ('{"message": "No", "errors": [{"message": "a"}, {"field": "b", "code": '
     '"c"}, "d"]}', "No; a; b c; d"),
    ('{"errors": "e"}', "e"), (b'{"message": "No"}', "No"), ("[1]", ""),
    ("x" * 195 + TOKEN, "x" * 195 + "***")])
def test_a_refusal(text, said):
    assert call["refusal"](403, text) == (
        said, "github.com answered HTTP 403"
        + (f" (github.com said: {said})" if said else ""))


def start(api, *answer, address=ADDRESS):
    api += [answer] if len(answer) > 1 else answer
    return call["start"](address, "test", ".github/workflows/m-test.yml", "main",
                         {"a": "b"}, TOKEN)


def test_starting_a_run(api):
    assert start(api, 200, {"html_url": "https://w"}) == ("https://w", None)
    method, url, headers, body = api.asked[0]
    assert (method, url) == ("POST", "https://api.github.com/repos/o/r/actions"
                             "/workflows/m-test.yml/dispatches")
    assert headers["Authorization"] == f"Bearer {TOKEN}"
    assert json.loads(body) == {"ref": "main", "inputs": {"a": "b"},
                                "return_run_details": True}
    for answer in ((204, ""), (200, "not json"), (200, [1]),
                   (200, {"html_url": 5})):
        assert start(api, *answer) == (None, None)
    assert start(api, unreachable()) == (
        None, "could not reach api.github.com: refused")
    assert start(api, address="https://github.com/o") == (None, NOWHERE)


@pytest.mark.parametrize("status, words", [
    (401, "did not accept the token (wrong or expired)"), (403, "may not start runs in"),
    (404, "has no manual workflow for the job test"),
    (422, "refused to start test in github.com/o/r on main: No (an input"),
    (500, "answered HTTP 500 when asked to start test")])
def test_a_run_that_is_not_started(api, status, words):
    watch, why = start(api, status, {"message": "No"})
    assert watch is None and words in why and "No" in why


def test_reading_and_the_status(api):
    api += [(200, {"a": 1}), (404, {"message": "No"}), (200, "{"),
            unreachable(), (201, {}), (422, {"message": "No"}), unreachable()]
    read = [call["read"](ADDRESS, "x", TOKEN) for _ in range(4)]
    assert read == [
        ({"a": 1}, None),
        (None, "github.com answered HTTP 404 (github.com said: No)"),
        (None, "github.com's answer is not JSON"),
        (None, "could not reach api.github.com: refused")]
    assert api.asked[0][1] == "https://api.github.com/repos/o/r/x"
    given = (ADDRESS, "abc", "name", "success", "text", "https://l", TOKEN)
    assert [call["set_status"](*given) for _ in range(3)] == [
        None, "github.com answered HTTP 422 (github.com said: No)",
        "could not reach api.github.com: refused"]
    assert api.asked[4][1].endswith("/repos/o/r/statuses/abc")
    assert json.loads(api.asked[4][3]) == {
        "state": "success", "context": "name", "description": "text",
        "target_url": "https://l"}


def test_whether_a_commit_has_a_request_is_not_opening_one(api):
    """git-cicd asks the first (has_request), an install does the second
    (open_request): two questions that had one name."""
    def pull(state, sha):
        return {"state": state, "head": {"sha": sha}}
    api += [(200, [pull("closed", "abc"), pull("open", "def")]),
            (200, [pull("open", "abc")]), (200, {}), (403, "")]
    assert [call["has_request"](ADDRESS, "abc", TOKEN) for _ in range(4)] == [
        (False, None), (True, None),
        (None, "github.com's answer is not a list"),
        (None, "github.com answered HTTP 403")]
    assert {method for method, *_ in api.asked} == {"GET"}


def test_a_role(api):
    api += [(200, {"permission": "write"}), (200, {}), (404, "")]
    assert [call["role"](ADDRESS, "a b", TOKEN) for _ in range(3)] == [
        ("write", None), (None, "github.com's answer names no permission"),
        (None, "github.com answered HTTP 404")]
    assert api.asked[0][1].endswith("/collaborators/a%20b/permission")


def test_a_verdicts_status():
    assert call["status"](None, "wait", ()) == ("pending", "wait")
    assert call["status"](True, "PASSED - a", ()) == ("success", "PASSED - a")
    state, text = call["status"](False, "FAILED - " + "x" * 200, ["a", "b"])
    assert state == "failure" and len(text) == 140
    assert text.startswith("FAILED - failed: a, b; x") and text[-3:] == "..."
    _, text = call["status"](False, "FAILED", [f"job-{i}" for i in range(50)])
    assert len(text) <= 140 and text.endswith(" more")


# ── Addresses, tokens and names ────────────────────────────────────────────

@pytest.mark.parametrize("address, path", [
    ("https://github.com/o/r", "o/r"), ("https://github.com/o/r.git/", "o/r"),
    ("https://u:p@github.com/o/r.git", "o/r"), ("git@github.com:o/r", "o/r"),
    ("ssh://git@github.com:22/o/r.git", "o/r"), ("github.com:o/r", "o/r"),
    ("https://github.com/o", None), ("https://github.com/a/b/c", None),
    ("github.com", None), ("", None)])
def test_a_repositorys_path(address, path):
    assert call["repository_path"](address) == path


def test_names_and_tokens(monkeypatch):
    assert call["repository_url"]("o/r") == "https://github.com/o/r.git"
    assert call["credentials"]("t") == "x-access-token:t"
    assert call["branch_files"]() == [".nojekyll"]
    assert call["identity"]()[0] == "github-actions[bot]"
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setenv("GH_TOKEN", "shell")
    assert call["tokens"]() == ("", "shell")


@pytest.mark.parametrize("address, server", [
    ("https://github.com/o/r", "github.com"),
    ("https://u:p@GitHub.com/o/r.git", "github.com"),
    ("https://forge.example:8443/o/r", "forge.example:8443"),
    ("git@forge.example:o/r.git", "github.com"), ("", "github.com")])
def test_the_header_key_follows_the_address(address, server):
    assert call["header_key"](address) == f"http.https://{server}/.extraheader"


# ── Pull requests and release pages ────────────────────────────────────────

def asked(api):
    """[(method, what is asked below the API, the JSON sent)], and that each
    had the token."""
    assert all(headers["Authorization"] == f"Bearer {TOKEN}"
               for _, _, headers, _ in api.asked)
    return [(method, url.removeprefix("https://api.github.com/"),
             body and json.loads(body)) for method, url, _, body in api.asked]


THERE = {"message": "Validation Failed", "errors": [
    {"message": "A pull request already exists for o:b/c."}]}
OPENING = ("git@github.com:o/r.git", "title", "text", "b/c", "main", TOKEN)
UPDATING = (ADDRESS, "b/c", "title", "text", TOKEN)
LOOKING = ("GET", "repos/o/r/pulls?state=open&head=o%3Ab%2Fc", None)


def into(branch, number=7):
    return {"number": number, "base": {"ref": branch}}


def test_opening_a_pull_request(api):
    api += [(201, {"html_url": "https://p/1"})]
    assert call["open_request"](*OPENING) == ("https://p/1", None)
    assert asked(api) == [("POST", "repos/o/r/pulls", {
        "title": "title", "body": "text", "head": "b/c", "base": "main"})]


@pytest.mark.parametrize("found, result", [
    ((200, [into("x"), into("main")]), (None, None)),
    ((200, [into("x")]), "HTTP 422"), ((200, []), "HTTP 422"),
    ((500, ""), "HTTP 422")])
def test_a_pull_request_that_is_there(api, found, result):
    """GitHub answers 422 for it and for others: the open ones are looked at,
    not the words."""
    api += [(422, THERE), found]
    opened, why = call["open_request"](*OPENING)
    assert asked(api)[1] == LOOKING
    assert (opened, why) == result if isinstance(result, tuple) else (
        opened is None and result in why and "already exists for" in why)


def test_a_pull_request_that_is_not_opened(api):
    api += [(403, {"message": "No"}), unreachable()]
    assert [call["open_request"](*OPENING) for _ in range(2)] == [
        (None, "github.com answered HTTP 403 (github.com said: No)"),
        (None, "could not reach api.github.com: refused")]


def test_updating_a_pull_request(api):
    api += [(200, [into("main")]), (200, {}), (200, []), (403, ""),
            (200, [into("main")]), (422, {"message": "No"})]
    assert [call["update_request"](*UPDATING) for _ in range(4)] == [
        None, "b/c has no open pull request", "github.com answered HTTP 403",
        "github.com answered HTTP 422 (github.com said: No)"]
    assert asked(api)[:2] == [LOOKING, (
        "PATCH", "repos/o/r/pulls/7", {"title": "title", "body": "text"})]


def test_merging_once_the_checks_pass(api):
    refusal = {"data": None, "errors": [{"message": "not allowed"}]}
    api += [(200, {"node_id": "PR_x"}), (200, {"data": {}}),
            (200, {"node_id": "PR_x"}), (200, refusal), (404, "")]
    pull = "https://github.com/o/r/pull/7"
    assert [call["merge_request"](pull, TOKEN) for _ in range(3)] == [
        None, "github.com answered HTTP 200 (github.com said: not allowed)",
        "github.com answered HTTP 404"]
    look, (method, path, body) = asked(api)[:2]
    assert look == ("GET", "repos/o/r/pulls/7", None)
    assert (method, path) == ("POST", "graphql")
    assert body["variables"] == {"id": "PR_x"}
    assert "enablePullRequestAutoMerge" in body["query"]
    assert "mergeMethod: SQUASH" in body["query"]


def test_the_words_of_a_change_request():
    assert call["request_words"]() == {"workflows_refused": "workflow"}


def test_a_release_page(api):
    def pages(*tags):
        return 200, [{"tag_name": tag} for tag in tags]
    api += [pages("v3", "v1"), pages("v3"), pages("v1"), pages("v11"),
            pages(), (404, {"message": "Not Found"}), (201, {}), (422, "")]
    assert [call["has_page"](ADDRESS, "v1", TOKEN) for _ in range(4)] == [
        (True, None), (True, None), (False, None),
        (None, "github.com answered HTTP 404 (github.com said: Not Found)")]
    look = "repos/o/r/releases?per_page=100&page="
    assert [path for _, path, _ in asked(api)] == [
        look + page for page in "112121"]
    assert [call["make_page"](ADDRESS, "a/v1", TOKEN) for _ in range(2)] == [
        None, "github.com answered HTTP 422"]
    assert asked(api)[-1] == ("POST", "repos/o/r/releases", {
        "tag_name": "a/v1", "name": "a/v1", "generate_release_notes": True})


CHANGES = {"open_request": OPENING, "update_request": UPDATING,
           "merge_request": ("https://github.com/o/r/pull/7", TOKEN),
           "has_page": (ADDRESS, "v1", TOKEN),
           "make_page": (ADDRESS, "v1", TOKEN)}


@pytest.mark.parametrize("name", CHANGES)
def test_without_a_token_or_a_repository_nothing_is_asked(
        api, name, monkeypatch):
    """The reason says what to set; what the environment holds is not looked
    at."""
    monkeypatch.setenv("CICD_WRITE_TOKEN", "the-environments")
    monkeypatch.setenv("GH_TOKEN", "the-environments")
    _, *given, token = CHANGES[name]
    for address, held, why in (
            (CHANGES[name][0], "",
             "it takes a token, and none was given: set CICD_WRITE_TOKEN"),
            ("/srv/r", token, NOWHERE)):
        answer = call[name](address, *given, held)
        assert (answer[1] if isinstance(answer, tuple) else answer) == why
    assert api.asked == []


def test_another_instance_is_asked_itself(monkeypatch):
    """With its own API, names and form; no token goes to github.com."""
    corp = host_file("git.corp.example")
    ask = corp.ADAPTER
    sent = []
    monkeypatch.setattr(corp, "http_send", lambda method, url, *rest, **_: (
        sent.append(url), (200, '{"node_id": "x"}'))[1])
    ask["request"]("GET", "/repos/o/r", "t")
    ask["request"]("POST", "/graphql", "t", {})
    ask["merge_request"]("https://git.corp.example/o/r/pull/7", "t")
    assert sent == ["https://git.corp.example/api/v3/repos/o/r",
                    "https://git.corp.example/api/graphql",
                    "https://git.corp.example/api/v3/repos/o/r/pulls/7",
                    "https://git.corp.example/api/graphql"]
    assert ask["repository_url"]("o/r") == "https://git.corp.example/o/r.git"
    assert ask["header_key"]("git@x:o/r") == \
        "http.https://git.corp.example/.extraheader"


# ── The runner ─────────────────────────────────────────────────────────────

def test_the_run(monkeypatch, tmp_path):
    for name in ("GITHUB_ACTIONS", "GITHUB_HEAD_REF", "GITHUB_BASE_REF",
                 "GITHUB_OUTPUT"):
        monkeypatch.delenv(name, raising=False)
    assert runner["in_run"]() is False and runner["change"]() == ("", "")
    runner["output"]({"a": "1"})    # nowhere to write it
    out = tmp_path / "out"
    out.write_text("before\n")
    for name, value in (("GITHUB_ACTIONS", "true"), ("GITHUB_HEAD_REF", "x"),
                        ("GITHUB_BASE_REF", "main"),
                        ("GITHUB_OUTPUT", str(out))):
        monkeypatch.setenv(name, value)
    assert runner["in_run"]() is True and runner["change"]() == ("x", "main")
    runner["output"]({"a": "1", "b": "2"})
    assert out.read_text() == "before\na=1\nb=2\n"
    assert runner["annotation"]("error", "x: y") == "::error::x: y"
    assert runner["words"]() == {"runner": "GitHub Actions",
                                 "workflows": ".github/workflows/"}
