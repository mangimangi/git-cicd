"""Tests for `git-cicd start`: starting one manual run of a job, in this
repository or another, through the runner adapter.

No test reaches the network: the request is replaced at its one boundary
(git_cicd.http_send) and tests/conftest.py refuses every IP connection.
Default branches are read with `git ls-remote` from local bare repositories
that the hosted URLs are rewritten to (`url.<path>.insteadOf`)."""

import io
import json
import re
import socket
import urllib.error
import urllib.request

import pytest

from tests.conftest import ROOT, ConnectionRefusedByTests, git, git_cicd

TOKEN = "ghp_secret-token-value"
THIS = "https://github.com/acme/this.git"
OTHER = "https://github.com/acme/other"
API = "https://api.github.com/repos/{}/actions/workflows/{}/dispatches"


def bare(tmp_path, name, branch):
    """A bare repository whose HEAD is `branch`, with one commit on it."""
    path = tmp_path / f"{name}.git"
    git(tmp_path, "init", "-q", "--bare", "-b", branch, str(path))
    work = tmp_path / f"{name}-work"
    git(tmp_path, "init", "-q", "-b", branch, str(work))
    git(work, "-c", "user.email=t@example.com", "-c", "user.name=T",
        "commit", "-q", "--allow-empty", "-m", "init")
    git(work, "push", "-q", str(path), branch)
    return path


@pytest.fixture
def this(repo, tmp_path):
    """This repository, whose origin is a github.com URL served from a
    local bare repository with default branch `trunk`; and `other`, a
    github.com URL served from one with default branch `develop`."""
    repo.commit("init")
    repo.git("remote", "add", "origin", THIS)
    repo.git("config", f"url.{bare(tmp_path, 'this', 'trunk')}.insteadOf",
             THIS)
    repo.git("config", f"url.{bare(tmp_path, 'other', 'develop')}.insteadOf",
             OTHER)
    return repo


class Calls(list):
    """The requests made; `answers` the (status, text) queued for them."""


@pytest.fixture
def sent(monkeypatch):
    """Replace the request boundary; record every request and answer with
    the queued (status, text), by default 200 with a run link."""
    calls = Calls()
    answers = []

    def fake(method, url, headers, body):
        calls.append({"method": method, "url": url, "headers": headers,
                      "body": json.loads(body)})
        if answers:
            return answers.pop(0)
        return 200, json.dumps({
            "workflow_run_id": 7, "html_url":
            "https://github.com/acme/x/actions/runs/7"})

    monkeypatch.setattr(git_cicd, "http_send", fake)
    calls.answers = answers
    return calls


@pytest.fixture
def token(monkeypatch):
    monkeypatch.setenv("CICD_WRITE_TOKEN", TOKEN)


def start(capsys, *args):
    code = git_cicd.main(["start", *args])
    out, err = capsys.readouterr()
    assert TOKEN not in out + err
    return code, out, err


# ── The request ────────────────────────────────────────────────────────────

def test_this_repository_on_its_default_branch(this, sent, token, capsys):
    code, out, err = start(capsys, "release")
    assert (code, err) == (0, "")
    assert out == ("started release in github.com/acme/this on trunk: "
                   "https://github.com/acme/x/actions/runs/7\n")
    assert len(sent) == 1
    call = sent[0]
    assert call["method"] == "POST"
    assert call["url"] == API.format("acme/this", "git-cicd-manual-release.yml")
    assert call["body"] == {"ref": "trunk", "inputs": {},
                            "return_run_details": True}
    assert call["headers"]["Authorization"] == f"Bearer {TOKEN}"
    assert call["headers"]["Accept"] == "application/vnd.github+json"


def test_this_repository_uses_origin_head_when_known(this, sent, token,
                                                    capsys):
    this.git("fetch", "-q", "origin")
    this.git("remote", "set-head", "origin", "trunk")
    # A rewrite that no longer resolves proves ls-remote is not asked.
    this.git("config", "--unset-all", f"url.{this.path.parent}/this.git"
             ".insteadOf")
    code, out, _ = start(capsys, "release")
    assert code == 0 and " on trunk:" in out
    assert sent[0]["body"]["ref"] == "trunk"


def test_this_repository_with_branch_and_inputs(this, sent, token, capsys):
    code, out, _ = start(capsys, "update-vendored", "--branch", "feature/x",
                         "--input", "vendor=mangimangi/git-semver",
                         "--input", "private=true", "--input", "note=a=b",
                         "--input", "empty=")
    assert code == 0
    assert out.startswith("started update-vendored in github.com/acme/this "
                          "on feature/x: ")
    assert sent[0]["url"] == API.format(
        "acme/this", "git-cicd-manual-update-vendored.yml")
    assert sent[0]["body"] == {
        "ref": "feature/x", "return_run_details": True,
        "inputs": {"vendor": "mangimangi/git-semver", "private": "true",
                   "note": "a=b", "empty": ""}}


def test_another_repository_on_its_default_branch(this, sent, token, capsys):
    code, out, _ = start(capsys, "update-vendored", "--repo", OTHER,
                         "--input", "vendor=all")
    assert code == 0
    assert out.startswith("started update-vendored in github.com/acme/other "
                          "on develop: ")
    assert len(sent) == 1
    assert sent[0]["url"] == API.format(
        "acme/other", "git-cicd-manual-update-vendored.yml")
    assert sent[0]["body"] == {"ref": "develop", "inputs": {"vendor": "all"},
                               "return_run_details": True}


@pytest.mark.parametrize("url", [
    "git@github.com:acme/other.git",
    "ssh://git@github.com/acme/other.git",
    "https://x-access-token:abc@GitHub.com/acme/other/",
    "https://github.com:443/acme/other.git",
])
def test_another_repository_by_any_url_form(tmp_path, monkeypatch, sent,
                                            token, capsys, url):
    monkeypatch.chdir(tmp_path)  # outside any git repository
    code, out, _ = start(capsys, "deploy", "--repo", url, "--branch", "main")
    assert code == 0
    assert out.startswith("started deploy in github.com/acme/other on main: ")
    assert sent[0]["url"] == API.format("acme/other",
                                        "git-cicd-manual-deploy.yml")
    assert "abc" not in out


def test_no_run_link_when_the_runner_gives_none(this, sent, token, capsys):
    sent.answers.append((204, ""))
    code, out, _ = start(capsys, "release", "--branch", "main")
    assert code == 0
    assert out == ("started release in github.com/acme/this on main "
                   "(the runner gave no link to the run)\n")


def test_an_answer_that_is_no_json_still_started(this, sent, token, capsys):
    sent.answers.append((200, "<html>"))
    code, out, _ = start(capsys, "release", "--branch", "main")
    assert code == 0 and "no link" in out


# ── Failures ───────────────────────────────────────────────────────────────

def test_no_token(this, sent, capsys):
    code, out, err = start(capsys, "release")
    assert (code, out) == (1, "")
    assert err == ("git-cicd start: no token: CICD_WRITE_TOKEN is not set (a "
                   "git-cicd job holds it only when it declares the "
                   "secret)\n")
    assert sent == []


def test_other_tokens_are_not_read(this, sent, monkeypatch, capsys):
    for name in ("GH_TOKEN", "GITHUB_TOKEN", "VENDOR_PAT", "CICD_READ_TOKEN"):
        monkeypatch.setenv(name, TOKEN)
    code, _, err = start(capsys, "release")
    assert code == 1 and "no token" in err
    assert sent == []


@pytest.mark.parametrize("status,text,words", [
    (401, '{"message": "Bad credentials"}',
     ["github.com did not accept the token in CICD_WRITE_TOKEN (wrong or "
      "expired) (github.com said: Bad credentials)"]),
    (403, '{"message": "Resource not accessible by personal access token"}',
     ["the token may not start runs in github.com/acme/other: it needs the "
      'repository permission "Actions: Read and write" (a fine-grained '
      "token) or the repo scope (a classic token) on github.com/acme/other",
      "Resource not accessible"]),
    (404, '{"message": "Not Found"}',
     ["github.com/acme/other has no manual workflow for the job "
      "update-vendored (.github/workflows/git-cicd-manual-update-vendored"
      ".yml): the job may not allow manual runs",
      "older than per-job manual workflows (0.4.2 or earlier)"]),
    (422, '{"message": "Unexpected inputs provided: [\\"colour\\"]"}',
     ["github.com refused to start update-vendored in github.com/acme/other "
      'on develop: Unexpected inputs provided: ["colour"]']),
    (422, "", ["on develop: no reason given"]),
    (500, "Internal error", ["github.com answered HTTP 500 when asked to start"
                             " update-vendored in github.com/acme/other "
                             "(github.com said: Internal error)"]),
    (502, "[]", ["answered HTTP 502"]),
])
def test_a_refused_request(this, sent, token, capsys, status, text, words):
    sent.answers.append((status, text))
    code, out, err = start(capsys, "update-vendored", "--repo", OTHER,
                           "--input", "colour=red")
    assert (code, out) == (1, "")
    assert err.startswith("git-cicd start: ")
    for w in words:
        assert w in err
    assert len(sent) == 1


def test_the_token_is_never_printed(this, sent, token, capsys):
    sent.answers.append((403, json.dumps({"message": f"bad {TOKEN}"})))
    code, out, err = start(capsys, "release", "--branch", "main")
    assert code == 1
    assert "bad ***" in err


def test_unknown_host(this, sent, token, capsys):
    code, out, err = start(capsys, "release", "--repo",
                           "https://user:pw@gitlab.example.org/a/b.git")
    assert (code, out) == (1, "")
    assert err == ("git-cicd start: git-cicd has no runner adapter for "
                   "gitlab.example.org, so it cannot start a run in "
                   "https://gitlab.example.org/a/b.git (it can for: "
                   "github.com)\n")
    assert sent == []


@pytest.mark.parametrize("url", ["/srv/git/a.git", "file:///srv/a.git",
                                 "relative/path", "C:/x"])
def test_a_url_without_host(this, sent, token, capsys, url):
    code, _, err = start(capsys, "release", "--repo", url)
    assert code == 1
    assert "names no host" in err
    assert sent == []


def test_not_a_repository_path_on_the_host(this, sent, token, capsys):
    code, _, err = start(capsys, "release", "--repo",
                         "https://github.com/acme", "--branch", "main")
    assert code == 1
    assert ("github.com/acme is not a repository URL (expected "
            "github.com/<owner>/<repo>)") in err
    assert sent == []


def test_default_branch_unreadable(this, sent, token, capsys):
    url = "https://github.com/acme/missing"
    this.git("config", f"url.{this.path.parent}/nowhere.git.insteadOf", url)
    code, _, err = start(capsys, "release", "--repo", url)
    assert code == 1
    assert err.startswith("git-cicd start: could not read the default branch "
                          "of https://github.com/acme/missing (")
    assert err.rstrip().endswith("; pass --branch")
    assert sent == []


def test_no_origin(repo, sent, token, capsys):
    repo.commit("init")
    code, _, err = start(capsys, "release")
    assert code == 1
    assert "this repository has no origin remote: pass --repo <url>" in err


def test_this_repository_outside_a_repository(tmp_path, monkeypatch, sent,
                                              token, capsys):
    monkeypatch.chdir(tmp_path)
    code, _, err = start(capsys, "release")
    assert code == 2
    assert err == ("git-cicd: not inside a git repository: pass --repo "
                   "<url>\n")


def test_other_commands_still_need_a_repository(tmp_path, monkeypatch,
                                                capsys):
    monkeypatch.chdir(tmp_path)
    assert git_cicd.main(["validate"]) == 2
    assert "not inside a git repository" in capsys.readouterr().err


@pytest.mark.parametrize("args,message", [
    (["release", "--input", "novalue"], "--input 'novalue': expected "
     "NAME=VALUE"),
    (["release", "--input", "=x"], "--input '=x': expected NAME=VALUE"),
    (["release", "--input", "a=1", "--input", "a=2"],
     "--input a is given twice"),
    (["bad/job"], "job 'bad/job': a job is its config key"),
])
def test_usage_errors(this, sent, token, capsys, args, message):
    code, _, err = start(capsys, *args)
    assert code == 2
    assert message in err
    assert sent == []


# ── As a subprocess (the command line, no network) ─────────────────────────

def test_subprocess_no_token_and_unknown_host(this):
    result = this.run("start", "release")
    assert result.returncode == 1
    assert "no token: CICD_WRITE_TOKEN is not set" in result.stderr
    result = this.run("start", "release", "--repo", "git@example.org:a/b",
                      env={"CICD_WRITE_TOKEN": TOKEN})
    assert result.returncode == 1
    assert "no runner adapter for example.org" in result.stderr
    assert TOKEN not in result.stdout + result.stderr


# ── The boundary ───────────────────────────────────────────────────────────

class FakeResponse(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_http_send_makes_one_request(monkeypatch):
    seen = []

    def urlopen(req, timeout):
        seen.append((req.get_method(), req.full_url, req.data,
                     req.get_header("Authorization"), timeout))
        return FakeResponse(b'{"ok": 1}')

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    assert git_cicd.http_send("POST", "https://h.example/p",
                              {"Authorization": "Bearer t"}, b"{}") == (
        200, '{"ok": 1}')
    assert seen == [("POST", "https://h.example/p", b"{}", "Bearer t", 60)]


def test_http_send_returns_an_error_answer(monkeypatch):
    def urlopen(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {},
                                     io.BytesIO(b'{"message": "Not Found"}'))

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    assert git_cicd.http_send("POST", "https://h.example/p", {}, b"") == (
        404, '{"message": "Not Found"}')


def test_http_send_unreachable(monkeypatch):
    def urlopen(req, timeout):
        raise urllib.error.URLError("Name or service not known")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(git_cicd.StartError,
                       match=r"could not reach h\.example: Name or service"):
        git_cicd.http_send("POST", "https://h.example/p", {}, b"")


def test_the_suite_refuses_network_connections():
    """tests/conftest.py's guard: a test that tries to connect fails, so
    start's real request can never be made by the suite."""
    with pytest.raises(ConnectionRefusedByTests):
        socket.create_connection(("192.0.2.1", 443), timeout=1)
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        with pytest.raises(ConnectionRefusedByTests):
            s.connect_ex(("192.0.2.1", 443))
    finally:
        s.close()


def test_the_guard_lets_local_sockets_through(tmp_path):
    path = str(tmp_path / "s")
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(path)
    server.listen(2)
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    other = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        client.connect(path)
        assert other.connect_ex(path) == 0
    finally:
        client.close()
        other.close()
        server.close()


# ── The adapter is in one place ────────────────────────────────────────────

PLATFORM = [r"(?<![\w.])github\.com", r"api\.github\.com", r"/repos/",
            r"/actions/workflows/", r"dispatches", r"X-GitHub-Api-Version",
            r"return_run_details", r"application/vnd\.github",
            r"Actions: Read and write"]


def test_the_platform_occurs_only_in_the_adapter_section():
    text = (ROOT / "git-cicd").read_text()
    begin = text.index("# ═══ BEGIN runner adapter: GitHub Actions")
    end = text.index("# ═══ END runner adapter: GitHub Actions")
    assert begin < end
    # Two sections: start's, and workspace check's reader of host facts
    # (moved from git-host); code outside both names no platform.
    read_begin = text.index("# ═══ BEGIN runner adapter: GitHub, reading")
    read_end = text.index("# ═══ END runner adapter: GitHub, reading")
    assert end < read_begin < read_end
    assert text.count("# ═══ BEGIN runner adapter") == 2
    inside = text[begin:end]
    outside = text[:begin] + text[end:read_begin] + text[read_end:]
    for pattern in PLATFORM:
        assert re.search(pattern, inside), pattern
        assert not re.search(pattern, outside), pattern
    # The section is used by start alone: its names appear outside it only
    # in start_run, through START_ADAPTERS.
    for name in ("github_start_run", "GITHUB_HOST", "GITHUB_API",
                 "GITHUB_DISPATCH_PATH", "GITHUB_PERMISSION"):
        assert name not in outside, name
    callers = [m.start() for m in re.finditer(r"START_ADAPTERS", outside)]
    start_run = outside.index("def start_run(")
    after = outside.index("\ndef ", start_run + 1)
    assert callers and all(start_run < c < after for c in callers)
