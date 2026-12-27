"""The shipped adapters: the host github.com and the runner GitHub Actions. No
test reaches the network or runs gh: the one request function and
subprocess.run are replaced. Every token is made up."""

import ast
import io
import json
import re
import subprocess
import urllib.error

import pytest

from tests.conftest import REPO_ROOT, common

TOKEN = ("NAME", "made-up-token")
HOST_FILE = REPO_ROOT / "shared/hosts/github.com.py"
RUNNER_FILE = REPO_ROOT / "shared/runners/github-actions.py"


def host_file(host="github.com"):
    adapters = common.Adapters(
        "host", (), lambda text: text.replace(TOKEN[1], "***"))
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
        raise ValueError(f"bad header {TOKEN[1]}")
    monkeypatch.setattr(github.urllib.request, "urlopen", gone)
    with pytest.raises(github.PlatformError) as e:
        send("GET", "https://h.example/p", {}, None)
    assert str(e.value) == "could not reach h.example: bad header ***"


@pytest.mark.parametrize("text, said", [
    ('{"message": "No"}', "No"), (b'{"message": "No"}', "No"), ("[1]", ""),
    ("x" * 195 + TOKEN[1], "x" * 195 + "***")])
def test_a_refusal(text, said):
    assert call["refusal"](403, text) == (
        said, "github.com answered HTTP 403"
        + (f" (github.com said: {said})" if said else ""))


def start(api, *answer, path="o/r"):
    api += [answer] if len(answer) > 1 else answer
    return call["start"](path, "test", ".github/workflows/m-test.yml", "main",
                         {"a": "b"}, TOKEN)


def test_starting_a_run(api):
    assert start(api, 200, {"html_url": "https://w"}) == ("https://w", None)
    method, url, headers, body = api.asked[0]
    assert (method, url) == ("POST", "https://api.github.com/repos/o/r/actions"
                             "/workflows/m-test.yml/dispatches")
    assert headers["Authorization"] == f"Bearer {TOKEN[1]}"
    assert json.loads(body) == {"ref": "main", "inputs": {"a": "b"},
                                "return_run_details": True}
    for answer in ((204, ""), (200, "not json"), (200, [1]),
                   (200, {"html_url": 5})):
        assert start(api, *answer) == (None, None)
    assert start(api, unreachable()) == (
        None, "could not reach api.github.com: refused")
    assert start(api, path="o")[1].startswith("github.com/o is not a repo")


@pytest.mark.parametrize("status, words", [
    (401, "did not accept the token in NAME"), (403, "may not start runs in"),
    (404, "has no manual workflow for the job test"),
    (422, "refused to start test in github.com/o/r on main: No (an input"),
    (500, "answered HTTP 500 when asked to start test")])
def test_a_run_that_is_not_started(api, status, words):
    watch, why = start(api, status, {"message": "No"})
    assert watch is None and words in why and "No" in why


def test_reading_and_the_status(api):
    api += [(200, {"a": 1}), (404, {"message": "No"}), (200, "{"),
            unreachable(), (201, ""), (422, {"message": "No"}), unreachable()]
    read = [call["read"]("o/r", "x", TOKEN) for _ in range(4)]
    assert read == [
        ({"a": 1}, None),
        (None, "github.com answered HTTP 404 (github.com said: No)"),
        (None, "github.com's answer is not JSON"),
        (None, "could not reach api.github.com: refused")]
    assert api.asked[0][1] == "https://api.github.com/repos/o/r/x"
    given = ("o/r", "abc", "name", "success", "text", "https://l", TOKEN)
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
    assert [call["has_request"]("o/r", "abc", TOKEN) for _ in range(4)] == [
        (False, None), (True, None),
        (None, "github.com's answer is not a list"),
        (None, "github.com answered HTTP 403")]
    assert {method for method, *_ in api.asked} == {"GET"}


def test_a_role(api):
    api += [(200, {"permission": "write"}), (200, {}), (404, "")]
    assert [call["role"]("o/r", "a b", TOKEN) for _ in range(3)] == [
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


# ── gh ─────────────────────────────────────────────────────────────────────

@pytest.fixture
def gh(monkeypatch):
    """gh's answers (code, stdout, stderr), in order; `ran`: [(arguments,
    environment)]."""
    class Answers(list):
        ran = []
    answers = Answers()
    answers.ran = []

    def run(command, capture_output, text, env):
        assert command[0] == "gh"
        answers.ran.append((command[1:], env))
        answer = answers.pop(0)
        if isinstance(answer, OSError):
            raise answer
        return subprocess.CompletedProcess(command, *answer)
    monkeypatch.setattr(subprocess, "run", run)
    # what gh would find in the environment, were it left there
    for name in LOOKED_FOR:
        monkeypatch.setenv(name, "the-environments")
    return answers


LOOKED_FOR = ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN",
              "GITHUB_ENTERPRISE_TOKEN", "GH_REPO", "GH_HOST")


def given(env):
    """What gh is given of all it looks for."""
    return {name: env[name] for name in LOOKED_FOR if name in env}


def test_a_pull_request(gh):
    gh += [(0, "https://p/1\n", ""), (1, "", "a pull request already exists"),
           (1, "out ", "err"), (0, "", ""), (1, "", "no"), (0, "", ""),
           FileNotFoundError("gh")]
    address = "git@github.com:o/r.git"
    opening = (address, "title", "text", "b", "main", "tok")
    assert [call["open_request"](*opening) for _ in range(3)] == [
        ("https://p/1", None), (None, None), (None, "out err")]
    assert gh.ran[0][0] == ["pr", "create", "--repo", "o/r", "--title",
                            "title", "--body", "text", "--head", "b",
                            "--base", "main"]
    assert given(gh.ran[0][1]) == {"GH_TOKEN": "tok"}
    update = (address, "b", "title", "text", "")
    assert [call["update_request"](*update) for _ in range(2)] == [None, "no"]
    assert gh.ran[3][0] == ["pr", "edit", "b", "--repo", "o/r", "--title",
                            "title", "--body", "text"]
    assert given(gh.ran[3][1]) == {}    # gh has the login it keeps, if any
    assert call["merge_request"]("https://p/1", "tok") is None
    assert gh.ran[5][0] == ["pr", "merge", "https://p/1", "--auto", "--squash"]
    assert call["merge_request"]("https://p/1", "tok") == \
        "gh could not be run: gh"
    nowhere = "the address of the repository names no owner and repository"
    assert call["open_request"]("/srv/r", *opening[1:]) == (None, nowhere)
    assert call["update_request"]("/srv/r", *update[1:]) == nowhere


def test_the_words_of_a_change_request():
    words = call["request_words"]()
    assert words["open_by_hand"].format(branch="b", into="main") == \
        "gh pr create --head b --base main --fill"
    assert words["update_by_hand"].format(branch="b", title="t") == \
        "gh pr edit b --title t"
    assert words["workflows_refused"] == "workflow"


def test_a_release_page(gh):
    gh += [(0, "", ""), (1, "", "release not found\n"), (1, "", "no\n"),
           FileNotFoundError("gh"), (0, "", "")]
    address = "https://github.com/o/r.git"
    assert [call["has_page"](address, "v1", "tok") for _ in range(4)] == [
        (True, None), (False, None),
        (None, "`gh release view v1 --repo o/r` failed (exit 1): no"),
        (None, "gh could not be run: gh")]
    assert call["make_page"](address, "v1", "tok") is None
    assert all(given(env) == {"GH_TOKEN": "tok"} for _, env in gh.ran)
    assert gh.ran[-1][0] == ["release", "create", "v1", "--repo", "o/r",
                             "--title", "v1", "--generate-notes"]
    assert call["has_page"]("https://github.com/o", "v1", "tok") == (
        None, "the address of the repository names no owner and repository")


def test_another_instance_is_asked_itself(gh, monkeypatch):
    """With its own API, names and form; no token goes to github.com."""
    corp = host_file("git.corp.example")
    ask = corp.ADAPTER
    sent = []
    monkeypatch.setattr(corp, "http_send", lambda method, url, *rest, **_: (
        sent.append(url), (200, "{}"))[1])
    ask["request"]("GET", "/repos/o/r", "t")
    ask["request"]("POST", "/graphql", "t", {})
    assert sent == ["https://git.corp.example/api/v3/repos/o/r",
                    "https://git.corp.example/api/graphql"]
    assert ask["repository_url"]("o/r") == "https://git.corp.example/o/r.git"
    assert ask["header_key"]("git@x:o/r") == \
        "http.https://git.corp.example/.extraheader"
    gh += [(0, "", "")] * 2
    ask["has_page"]("https://git.corp.example/o/r", "v1", "")
    arguments, env = gh.ran[0]
    assert arguments[-1] == "git.corp.example/o/r"
    assert given(env) == {"GH_HOST": "git.corp.example"}
    ask["merge_request"]("p", "tok")
    assert given(gh.ran[1][1]) == {"GH_HOST": "git.corp.example",
                                   "GH_ENTERPRISE_TOKEN": "tok"}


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
