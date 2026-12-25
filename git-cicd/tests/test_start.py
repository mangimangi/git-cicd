"""Tests for `git-cicd start`: starting one manual run of a job, in this
repository or another, through the host adapter.

No test reaches the network: the request is replaced at its one boundary
(github_host.http_send) and tests/conftest.py refuses every IP connection.
Default branches are read with `git ls-remote` from local bare repositories
that the hosted URLs are rewritten to (`url.<path>.insteadOf`)."""

import base64
import http.server
import io
import json
import os
import shutil
import socket
import threading
import urllib.error
import urllib.request

import pytest

from tests.conftest import (ConnectionRefusedByTests, git, git_cicd,
                            github_host, register_host)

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

    monkeypatch.setattr(github_host, "http_send", fake)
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


def test_no_run_link_when_the_host_gives_none(this, sent, token, capsys):
    sent.answers.append((204, ""))
    code, out, _ = start(capsys, "release", "--branch", "main")
    assert code == 0
    assert out == ("started release in github.com/acme/this on main "
                   "(the host gave no link to the run)\n")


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
    for name in ("GH_TOKEN", "GITHUB_TOKEN", "CICD_READ_TOKEN"):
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
      ".yml): the job may not allow manual runs (it says "
      '"manual": false, or there is no such job); a token that cannot see a '
      "private repository gets the same answer (github.com said: Not Found)"
      ]),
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
    path = os.path.join(git_cicd.adapter_directory("host"),
                        "gitlab.example.org.py")
    assert err == ("git-cicd start: no host adapter for gitlab.example.org: "
                   f"{path} does not exist (installed: github.com), so "
                   "git-cicd cannot start a run in "
                   "https://gitlab.example.org/a/b.git\n")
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


# ── Another private repository's default branch ─────────────────────────────

BASIC = base64.b64encode(f"x-access-token:{TOKEN}".encode()).decode()
CHECKOUT = "Basic Y2hlY2tvdXQ6b3du"     # what actions/checkout left behind
HELPER = "Basic " + base64.b64encode(b"me:pw").decode()


def pkt(text):
    return f"{len(text) + 4:04x}{text}".encode()


class PrivateHost:
    """A git host on loopback with one private repository, acme/private,
    default branch `develop`: it answers only the Authorization header in
    `accepts`, and as GitHub does otherwise: 401 without a header, `refusal`
    to any other. `seen` is the headers of each request."""

    def __init__(self):
        self.accepts, self.refusal, self.seen = f"Basic {BASIC}", 404, []
        host = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                got = self.headers.get_all("Authorization") or []
                host.seen.append(got)
                body = b""
                if got == [host.accepts]:
                    self.send_response(200)
                    self.send_header(
                        "Content-Type",
                        "application/x-git-upload-pack-advertisement")
                    sha = "1" * 40
                    body = (pkt("# service=git-upload-pack\n") + b"0000"
                            + pkt(f"{sha} HEAD\0symref=HEAD:"
                                  "refs/heads/develop\n")
                            + pkt(f"{sha} refs/heads/develop\n") + b"0000")
                elif got:
                    self.send_response(host.refusal)
                else:
                    self.send_response(401)
                    self.send_header("WWW-Authenticate", 'Basic realm="x"')
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                                                      Handler)
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.url = f"{self.base}/acme/private"
        threading.Thread(target=self.server.serve_forever,
                         daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def private(this, sent, token, monkeypatch, tmp_path):
    """The private host, seen from a checkout holding a credential of its
    own for it. It speaks plain http, so the test lets the token go there,
    and stands in for a host start has an adapter for. git reads no config
    of the machine's and uses no proxy."""
    host = PrivateHost()
    monkeypatch.setattr(git_cicd, "TOKEN_SCHEMES", ("http://127.0.0.1:",))
    register_host(monkeypatch, "127.0.0.1", github_host.ADAPTER)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for name in ("GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS", "GIT_ASKPASS",
                 "SSH_ASKPASS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    this.git("config", f"http.{host.base}/.extraheader",
             f"AUTHORIZATION: {CHECKOUT}")
    yield host
    host.close()


@pytest.mark.parametrize("count", [None, "1", "junk"])
def test_a_private_repository_is_read_with_the_token(
        this, private, sent, monkeypatch, capsys, count):
    """Only the token's header is sent: not the checkout's, nor one the
    caller's environment carries."""
    if count:
        monkeypatch.setenv("GIT_CONFIG_COUNT", count)
        monkeypatch.setenv("GIT_CONFIG_KEY_0", "http.extraHeader")
        monkeypatch.setenv("GIT_CONFIG_VALUE_0", f"Authorization: {CHECKOUT}")
        monkeypatch.setenv("GIT_CONFIG_PARAMETERS", "'http.extraheader="
                           f"Authorization: {CHECKOUT}'")
    code, out, err = start(capsys, "update-vendored", "--repo", private.url)
    assert (code, err) == (0, "")
    assert out.startswith("started update-vendored in 127.0.0.1/acme/private "
                          "on develop: ")
    assert sent[0]["body"]["ref"] == "develop"
    assert private.seen == [[f"Basic {BASIC}"]]


def test_the_token_is_only_in_gits_environment(this, private, sent, tmp_path,
                                               monkeypatch, capsys):
    """Not in any git argv (so in no URL git is given), a config file or
    the output, in its plain or its header form."""
    log = tmp_path / "argv.log"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    wrapper = bin_dir / "git"
    wrapper.write_text(f"""#!/bin/sh
printf '%s\\n' "$*" >> '{log}'
exec '{shutil.which("git")}' "$@"
""")
    wrapper.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    config = this.path / ".git" / "config"
    before = config.read_text()
    code, out, err = start(capsys, "deploy", "--repo", private.url)
    assert code == 0
    private.accepts = "nobody"
    failed, out2, err2 = start(capsys, "deploy", "--repo", private.url)
    assert failed == 1
    argv = log.read_text()
    assert f"ls-remote --symref {private.url} HEAD" in argv
    for secret in (TOKEN, BASIC):
        assert secret not in argv + out + err + out2 + err2
        assert secret not in sent[0]["url"]
    assert config.read_text() == before
    assert "GIT_CONFIG_COUNT" not in os.environ


@pytest.mark.parametrize("refusal", [401, 403, 404])
@pytest.mark.parametrize("read_token", [False, True])
def test_a_repository_the_token_cannot_read(private, sent, monkeypatch,
                                            capsys, refusal, read_token):
    private.accepts, private.refusal = "nobody", refusal
    if read_token:
        monkeypatch.setenv("CICD_READ_TOKEN", "read-token-value")
    url = private.url.replace("http://", "http://user:pw@")
    monkeypatch.setattr(git_cicd, "TOKEN_SCHEMES", ("http://user:pw@",))
    code, out, err = start(capsys, "deploy", "--repo", url)
    assert (code, out) == (1, "")
    assert err == (
        f"git-cicd start: could not read the default branch of {private.url}:"
        " the token in CICD_WRITE_TOKEN cannot read this repository, or it "
        "does not exist"
        + (" (CICD_READ_TOKEN is set, but start uses only CICD_WRITE_TOKEN)"
           if read_token else "") + "; pass --branch\n")
    assert sent == []


def test_gits_own_credentials_when_the_token_is_refused(
        this, private, sent, tmp_path, capsys):
    """A credential helper still reads what it read before the token was
    offered, and is never told to forget its credential."""
    this.git("config", "--unset-all", f"http.{private.base}/.extraheader")
    log = tmp_path / "helper.log"
    this.git("config", "credential.helper",
             f"!f() {{ echo \"$1\" >> '{log}'; test \"$1\" != get || "
             "printf 'username=me\\npassword=pw\\n'; }; f")
    private.accepts, private.refusal = HELPER, 401
    code, out, _ = start(capsys, "deploy", "--repo", private.url)
    assert code == 0 and " on develop: " in out
    assert private.seen[0] == [f"Basic {BASIC}"]
    assert private.seen[-1] == [HELPER]
    assert "erase" not in log.read_text().split()


def test_an_unreachable_host_is_not_called_unreadable(private, sent, capsys):
    private.close()
    code, _, err = start(capsys, "deploy", "--repo", private.url)
    assert code == 1
    assert err.startswith("git-cicd start: could not read the default branch "
                          f"of {private.url} (fatal: unable to access ")
    assert "CICD_WRITE_TOKEN" not in err
    assert err.endswith("; pass --branch\n") and err.count("\n") == 1


@pytest.mark.parametrize("url", [None, "http://github.com/acme/other",
                                 "git@github.com:acme/other"])
def test_the_token_is_offered_to_no_other_read(this, sent, token, monkeypatch,
                                               capsys, url):
    """This repository is read as before, and a URL that is not https never
    gets the token."""
    if url:
        this.git("config", "--add",
                 f"url.{this.path.parent}/other.git.insteadOf", url)
    monkeypatch.setattr(git_cicd, "token_git_env", None)  # a call would fail
    code, out, _ = start(capsys, "deploy", *(["--repo", url] if url else []))
    assert code == 0
    assert (" on develop: " if url else " on trunk: ") in out


# ── As a subprocess (the command line, no network) ─────────────────────────

def test_subprocess_no_token_and_unknown_host(this):
    result = this.run("start", "release")
    assert result.returncode == 1
    assert "no token: CICD_WRITE_TOKEN is not set" in result.stderr
    result = this.run("start", "release", "--repo", "git@example.org:a/b",
                      env={"CICD_WRITE_TOKEN": TOKEN})
    assert result.returncode == 1
    assert "no host adapter for example.org: " in result.stderr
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
    assert github_host.http_send("POST", "https://h.example/p",
                                 {"Authorization": "Bearer t"}, b"{}") == (
        200, '{"ok": 1}')
    assert seen == [("POST", "https://h.example/p", b"{}", "Bearer t", 60)]


def test_http_send_returns_an_error_answer(monkeypatch):
    def urlopen(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {},
                                     io.BytesIO(b'{"message": "Not Found"}'))

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    assert github_host.http_send("POST", "https://h.example/p", {}, b"") == (
        404, '{"message": "Not Found"}')


def test_http_send_unreachable(monkeypatch):
    def urlopen(req, timeout):
        raise urllib.error.URLError("Name or service not known")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(github_host.PlatformError,
                       match=r"could not reach h\.example: Name or service"):
        github_host.http_send("POST", "https://h.example/p", {}, b"")


def test_an_unreachable_api_is_said_in_plain_words(this, token, capsys,
                                                   monkeypatch):
    def send(method, url, headers, body):
        raise github_host.PlatformError("api.github.com", None, "refused")

    monkeypatch.setattr(github_host, "http_send", send)
    code, out, err = start(capsys, "release")
    assert (code, out) == (1, "")
    assert err == ("git-cicd start: could not reach api.github.com: "
                   "refused\n")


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

