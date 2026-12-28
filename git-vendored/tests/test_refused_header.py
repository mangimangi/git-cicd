"""A refused Authorization header falls back to git's own credentials
(gcd-2354.1).

In a cloud session GH_TOKEN and GITHUB_TOKEN hold a placeholder and a git
proxy supplies the real credential through git's own credential handling.
The installer sent the variable as its own Authorization header, which the
proxy refused, so `.vendored/install` failed with "Cannot access repo" where
a plain `git ls-remote` worked.

The remote here is that proxy, built by the test (rule 13): a loopback HTTP
server (127.0.0.1 only) in front of `git http-backend`. A request carrying
the installer's header (Basic x-access-token:...) is refused (403); any
other is answered 401 until it carries the credential git's own credential
helper gives (a helper the test configures through GIT_CONFIG_*, as a
session inherits one), and then served. Every token is a fake value.
"""

import base64
import http.server
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from conftest import on_a_host, install_common, install_json

ROOT = Path(__file__).resolve().parent.parent

PLACEHOLDER = "placeholder-token-2354"
HELPER_USER = "proxy-user"
HELPER_PASSWORD = "proxy-secret-2354"


def _load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


inst = _load("vendored_install_refused", ROOT / "templates" / "install")


def _basic(user, password):
    return "Basic " + base64.b64encode(
        f"{user}:{password}".encode()).decode()


class _Proxy(http.server.BaseHTTPRequestHandler):
    """Refuses the installer's header; serves git's own credential."""

    root = None
    seen = None
    accept_helper = True
    refusal = 403

    def _handle(self):
        headers = self.headers.get_all("Authorization") or []
        self.seen.append(headers)
        if any(h.startswith("Basic ") and base64.b64decode(
                h[6:]).decode().startswith("x-access-token:")
               for h in headers):
            return self._reply(self.refusal, [
                ("WWW-Authenticate", 'Basic realm="proxy"')])
        if not (self.accept_helper
                and headers == [_basic(HELPER_USER, HELPER_PASSWORD)]):
            return self._reply(401, [("WWW-Authenticate",
                                      'Basic realm="proxy"')])
        path, _, query = self.path.partition("?")
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        env = dict(os.environ, GIT_PROJECT_ROOT=str(self.root),
                   GIT_HTTP_EXPORT_ALL="1", PATH_INFO=path,
                   QUERY_STRING=query, REQUEST_METHOD=self.command,
                   CONTENT_TYPE=self.headers.get("Content-Type", ""),
                   CONTENT_LENGTH=str(len(body)), REMOTE_ADDR="127.0.0.1")
        if self.headers.get("Git-Protocol"):
            env["GIT_PROTOCOL"] = self.headers["Git-Protocol"]
        out = subprocess.run(["git", "http-backend"], input=body, env=env,
                             capture_output=True).stdout
        head, _, payload = out.partition(b"\r\n\r\n")
        status, fields = 200, []
        for line in head.decode().split("\r\n"):
            name, _, value = line.partition(":")
            if name.lower() == "status":
                status = int(value.split()[0])
            elif name:
                fields.append((name, value.strip()))
        self._reply(status, fields, payload)

    def _reply(self, status, fields=(), payload=b""):
        self.send_response(status)
        for name, value in fields:
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = _handle

    def log_message(self, *args):
        pass


@pytest.fixture
def proxy(tmp_path_factory, monkeypatch):
    """(base URL, served root, seen headers, handler class)."""
    root = tmp_path_factory.mktemp("served")
    seen = []
    handler = type("Handler", (_Proxy,), {"root": root, "seen": seen})
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file:http")
    try:
        yield f"http://127.0.0.1:{httpd.server_port}", root, seen, handler
    finally:
        httpd.shutdown()
        httpd.server_close()


def _git_helper_env():
    """git's own credentials, as a session inherits them: a helper."""
    helper = (f"!f() {{ echo username={HELPER_USER}; "
              f"echo password={HELPER_PASSWORD}; }}; f")
    return {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "credential.helper",
            "GIT_CONFIG_VALUE_0": helper}


@pytest.fixture
def helper(monkeypatch):
    for key, value in _git_helper_env().items():
        monkeypatch.setenv(key, value)
    for key in ("GIT_CONFIG_GLOBAL",):
        monkeypatch.setenv(key, os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


@pytest.fixture(autouse=True)
def _fresh_state():
    """Each test starts as a new run: no URL read without the header yet."""
    refused = getattr(inst, "_HEADER_REFUSED", set())
    refused.clear()
    inst._LABELS_READ.clear()
    yield
    refused.clear()


def _served(vendor_repo, root, name="tool"):
    """A vendor with v1.0.0 and v1.1.0, served bare as <root>/<name>.git."""
    repo = vendor_repo(name)
    repo.write("install.json", install_json())
    repo.write("tool.sh", "echo 1.0.0\n")
    repo.commit("one")
    repo.tag("v1.0.0")
    repo.write("tool.sh", "echo 1.1.0\n")
    repo.commit("two")
    repo.tag("v1.1.0")
    subprocess.run(["git", "clone", "-q", "--bare", str(repo.path),
                    str(root / f"{name}.git")], check=True,
                   capture_output=True)
    return repo


def _notices(err):
    return [line for line in err.splitlines()
            if "Authorization header was refused" in line]


class TestReproduction:
    def test_header_refused_then_gits_own_credentials_read_it(
            self, vendor_repo, proxy, helper, capsys):
        base, root, seen, _ = proxy
        repo = _served(vendor_repo, root)
        url = f"{base}/tool.git"
        tags, _ = inst.ls_remote(url, PLACEHOLDER)
        assert tags == {"v1.0.0": repo.rev("v1.0.0"),
                        "v1.1.0": repo.rev("v1.1.0")}
        err = capsys.readouterr().err
        assert _notices(err) == [
            f"notice: {url}: the token's Authorization header was refused "
            "and git's own credentials worked; reading it without the header "
            "for the rest of this run"]
        assert PLACEHOLDER not in err
        # Later reads of that repository send no header of the installer's.
        seen.clear()
        with inst.fetch_vendor(url, "v1.1.0", PLACEHOLDER,
                               commit=repo.rev("v1.1.0")) as checkout:
            assert Path(checkout, "tool.sh").read_text() == "echo 1.1.0\n"
        labels, why = inst.read_labels(url, PLACEHOLDER)
        assert (labels, why) == ({}, None)
        assert seen
        assert all(h in ([], [_basic(HELPER_USER, HELPER_PASSWORD)])
                   for h in seen)
        assert _notices(capsys.readouterr().err) == []

    def test_a_token_that_is_not_known_falls_back_and_says_so(
            self, vendor_repo, proxy, helper, monkeypatch, capsys):
        """The host asks for another credential (401) where it could refuse
        (403). Until 0.21.0 git asked the helper in the same read, and nothing
        said that the token was not the one that worked."""
        base, root, seen, handler = proxy
        repo = _served(vendor_repo, root)
        monkeypatch.setattr(handler, "refusal", 401)
        tags, _ = inst.ls_remote(f"{base}/tool.git", PLACEHOLDER)
        assert tags["v1.0.0"] == repo.rev("v1.0.0")
        assert len(_notices(capsys.readouterr().err)) == 1
        # the first read asked the helper for nothing
        assert seen[0] == [_basic("x-access-token", PLACEHOLDER)]
        assert seen[1] == []

    def test_a_push_does_not_fall_back(self, vendor_repo, proxy, helper,
                                       monkeypatch):
        """It is made with the write token or not at all: one made as anyone
        else may start no checks."""
        base, root, seen, handler = proxy
        repo = _served(vendor_repo, root)
        monkeypatch.setattr(handler, "refusal", 401)
        monkeypatch.chdir(repo.path)
        repo.git("remote", "add", "origin", f"{base}/tool.git")
        assert inst.push_branch("main", PLACEHOLDER).returncode != 0
        assert seen and all(
            headers == [_basic("x-access-token", PLACEHOLDER)]
            for headers in seen)

    def test_a_fetch_of_a_commit_falls_back_too(self, vendor_repo, proxy,
                                                helper, tmp_path, capsys):
        base, root, _, _ = proxy
        repo = _served(vendor_repo, root)
        url = f"{base}/tool.git"
        result = inst._fetch_commit(url, repo.rev("v1.0.0"),
                                    str(tmp_path / "co"), PLACEHOLDER)
        assert result.returncode == 0
        assert (tmp_path / "co" / "tool.sh").read_text() == "echo 1.0.0\n"
        assert len(_notices(capsys.readouterr().err)) == 1

    def test_a_clone_falls_back_too(self, vendor_repo, proxy, helper, capsys):
        base, root, _, _ = proxy
        _served(vendor_repo, root)
        with inst.fetch_vendor(f"{base}/tool.git", "v1.0.0",
                               PLACEHOLDER) as checkout:
            assert Path(checkout, "tool.sh").read_text() == "echo 1.0.0\n"
        assert len(_notices(capsys.readouterr().err)) == 1

    def test_labels_and_an_override_ref_fall_back_too(self, vendor_repo,
                                                      proxy, helper, capsys):
        base, root, _, _ = proxy
        repo = _served(vendor_repo, root)
        url = f"{base}/tool.git"
        assert inst.read_labels(url, PLACEHOLDER) == ({}, None)
        assert len(_notices(capsys.readouterr().err)) == 1
        inst._HEADER_REFUSED.clear()
        assert inst.resolve_override_ref(url, "v1.0.0", PLACEHOLDER) == (
            repo.rev("v1.0.0"), None)
        inst._HEADER_REFUSED.clear()
        assert inst.resolve_override_ref(url, repo.rev("v1.1.0"),
                                         PLACEHOLDER) == (
            repo.rev("v1.1.0"), None)
        assert len(_notices(capsys.readouterr().err)) == 2

    def test_labels_of_a_repository_with_no_default_branch(self, proxy,
                                                           helper, capsys):
        base, root, _, _ = proxy
        subprocess.run(["git", "init", "-q", "--bare",
                        str(root / "empty.git")], check=True)
        url = f"{base}/empty.git"
        assert inst.read_labels(url, PLACEHOLDER) == ({}, None)
        assert len(_notices(capsys.readouterr().err)) == 1


class TestBothFail:
    def test_the_error_is_unchanged(self, vendor_repo, proxy, capsys,
                                    monkeypatch):
        base, root, _, handler = proxy
        handler.accept_helper = False
        _served(vendor_repo, root)
        url = f"{base}/tool.git"
        with pytest.raises(inst.VendorUnreadable):
            inst.resolve_version("tool", url, "latest", PLACEHOLDER)
        captured = capsys.readouterr()
        lines = captured.out.splitlines()
        assert captured.err == f"error: Cannot access repo: {url}\n"
        assert "403" in lines[0]  # git's message from the read with the header
        assert lines[-1] == ("Ensure the repo exists; a private vendor needs "
                             "CICD_READ_TOKEN (or CICD_WRITE_TOKEN).")
        assert _notices(captured.err) == []
        assert PLACEHOLDER not in captured.out + captured.err
        assert url not in inst._HEADER_REFUSED


class TestNoToken:
    def test_one_anonymous_read_and_no_retry(self, vendor_repo, proxy,
                                             monkeypatch, capsys):
        base, root, _, _ = proxy
        _served(vendor_repo, root)
        calls = []
        real = subprocess.run

        def spy(cmd, *args, **kwargs):
            calls.append(cmd)
            return real(cmd, *args, **kwargs)
        monkeypatch.setattr(inst.subprocess, "run", spy)
        tags, detail = inst.ls_remote(f"{base}/tool.git", "")
        assert tags is None and detail
        assert [c for c in calls if "ls-remote" in c] == [
            ["git", "ls-remote", "--tags", f"{base}/tool.git"]]
        assert _notices(capsys.readouterr().err) == []

    def test_a_working_read_with_the_header_is_not_retried(self, vendor_repo,
                                                           monkeypatch):
        repo = vendor_repo()
        repo.commit("one")
        commit = repo.tag("v1.0.0")
        calls = []
        real = subprocess.run

        def spy(cmd, *args, **kwargs):
            calls.append(cmd)
            return real(cmd, *args, **kwargs)
        monkeypatch.setattr(inst.subprocess, "run", spy)
        assert inst.ls_remote(repo.url, PLACEHOLDER) == (
            {"v1.0.0": commit}, None)
        assert len(calls) == 1
        assert repo.url not in inst._HEADER_REFUSED


class TestInstall:
    """The installer proper, run as a session runs it, falls back."""

    def test_install_with_a_placeholder_token(self, vendor_repo, proxy,
                                              tmp_path):
        base, root, _, _ = proxy
        _served(vendor_repo, root)
        url = f"{base}/tool.git"
        work = tmp_path / "work"
        work.mkdir()
        subprocess.run(["git", "init", "-q", str(work)], check=True)
        on_a_host(work, base)
        shutil.copy(ROOT / "templates" / "install",
                    work / ".vendored" / "install")
        install_common(work)
        shutil.copy(ROOT / "templates" / "install.schema",
                    work / ".vendored/pkg/git-vendored")
        env = dict(os.environ, GH_TOKEN=PLACEHOLDER, GITHUB_TOKEN=PLACEHOLDER,
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                   **_git_helper_env())
        result = subprocess.run(
            [sys.executable, ".vendored/install", url, "--name", "tool"],
            cwd=work, capture_output=True, text=True, env=env)
        out = result.stdout + result.stderr
        assert result.returncode == 0, out
        assert len(_notices(result.stderr)) == 1
        assert PLACEHOLDER not in out
        assert (work / ".vendored" / "manifests" / "tool.version"
                ).read_text().strip() == "1.1.0"


class TestUpdateVendoredWorkspace:
    def test_a_repository_is_read_through_the_fallback(self, vendor_repo,
                                                       proxy, tmp_path):
        base, root, _, _ = proxy
        source = vendor_repo("tool-a")
        source.commit("start")
        source.commit("0.2.0")
        source.tag("v0.2.0")
        one = vendor_repo("one")
        one.write(".vendored/manifests/tool-a.version", "0.1.0\n")
        one.write(".vendored/manifests/tool-a.registry",
                  json.dumps({"repo": source.url}))
        one.commit("install")
        subprocess.run(["git", "clone", "-q", "--bare", str(one.path),
                        str(root / "one.git")], check=True,
                       capture_output=True)
        ws = Path.cwd()
        subprocess.run(["git", "init", "-q"], check=True)
        on_a_host(ws, base)
        shutil.copy(ROOT / "templates" / "install",
                    ws / ".vendored" / "install")
        install_common(ws)
        listing = tmp_path / "list.json"
        listing.write_text(json.dumps({"one": {"url": f"{base}/one.git"}}))
        starts = tmp_path / "starts.log"
        stub = tmp_path / "git-cicd"
        stub.write_text(
            "#!/bin/bash\n"
            f'if [ "$1" = workspace ]; then cat "{listing}"; exit 0; fi\n'
            f'echo "$*" >> "{starts}"\n')
        stub.chmod(0o755)
        env = dict(os.environ, GIT_CICD=str(stub), CICD_READ_TOKEN=PLACEHOLDER,
                   CICD_WRITE_TOKEN="fake-write-2354",
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                   **_git_helper_env())
        result = subprocess.run(
            [sys.executable,
             str(ROOT / "templates" / "update-vendored-workspace")],
            capture_output=True, text=True, env=env)
        out = result.stdout + result.stderr
        assert result.returncode == 0, out
        assert _notices(result.stderr) == [
            f"notice: {base}/one.git: the token's Authorization header was "
            "refused and git's own credentials worked; reading it without "
            "the header for the rest of this run"]
        assert "one: behind: tool-a 0.1.0 < 0.2.0" in out
        assert "one: cannot be read" not in out
        assert PLACEHOLDER not in out
