"""update-vendored reads a private vendor's dependencies with CICD_READ_TOKEN
(gcd-56ee.7).

The shipped update-vendored job declares CICD_READ_TOKEN beside
CICD_WRITE_TOKEN, so .vendored/install gets both. With the two set to
different values, a private vendor is read with the read token, and so is a
dependency the installer adds for it: one whose deps.json entry has no
`private` field under a private parent, and one marked `"private": true`
under a public parent. The dependency is read with real git against a
loopback HTTP server that records every Authorization header (127.0.0.1
only: nothing leaves the machine); the header must carry the read token.
Every token value is a fake one the test sets.
"""

import base64
import http.server
import importlib.machinery
import importlib.util
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

READ = "fake-read-token-56ee7"
WRITE = "fake-write-token-56ee7"
PUBLIC = "fake-github-token-56ee7"


def _load():
    path = str(ROOT / "templates" / "install")
    loader = importlib.machinery.SourceFileLoader("vendored_install_prt", path)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


inst = _load()


class _Recorder(http.server.BaseHTTPRequestHandler):
    seen = None

    def do_GET(self):
        self.seen.append(self.headers.get_all("Authorization") or [])
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_POST = do_GET

    def log_message(self, *args):
        pass


@pytest.fixture
def server(monkeypatch):
    seen = []
    handler = type("Handler", (_Recorder,), {"seen": seen})
    httpd = http.server.HTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    # conftest allows git only file://; this test reaches loopback only.
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file:http")
    try:
        yield f"http://127.0.0.1:{httpd.server_port}", seen
    finally:
        httpd.shutdown()
        httpd.server_close()


@pytest.fixture
def tokens(monkeypatch, tmp_path):
    monkeypatch.setenv("CICD_READ_TOKEN", READ)
    monkeypatch.setenv("CICD_WRITE_TOKEN", WRITE)
    monkeypatch.setenv("GITHUB_TOKEN", PUBLIC)
    (tmp_path / ".vendored").mkdir()
    monkeypatch.chdir(tmp_path)


def _basic(token):
    return "Basic " + base64.b64encode(
        f"x-access-token:{token}".encode()).decode()


def only_the_header(seen, header):
    """Every request carried `header`, the first among them, or none: a
    read refused with it is tried once without it (gcd-2354.1)."""
    return (bool(seen) and seen[0] == [header]
            and all(headers in ([header], []) for headers in seen))


def _read_dep(deps, parent_private):
    """resolve_deps as the installer calls it for a parent read with the
    token get_auth_token gives it; the dependency's read fails (404), after
    git has sent its header."""
    token = inst.get_auth_token(private=parent_private)
    with pytest.raises(SystemExit):
        inst.resolve_deps(deps, token, "install", private=parent_private)


def test_a_private_vendor_is_read_with_the_read_token(tokens):
    assert inst.get_auth_token({"repo": "o/r", "private": True}) == READ
    assert inst.get_auth_token(private=True) == READ


def test_a_dependency_of_a_private_vendor_is_read_with_the_read_token(
        tokens, server):
    base, seen = server
    _read_dep({"dep": {"repo": f"{base}/o/dep.git"}}, parent_private=True)
    assert only_the_header(seen, _basic(READ))


def test_a_private_dependency_of_a_public_vendor_is_read_with_the_read_token(
        tokens, server):
    base, seen = server
    _read_dep({"dep": {"repo": f"{base}/o/dep.git", "private": True}},
              parent_private=False)
    assert only_the_header(seen, _basic(READ))


def test_a_public_dependency_of_a_public_vendor_is_read_with_the_public_token(
        tokens, server):
    """The control: no private flag anywhere, the workflow's token."""
    base, seen = server
    _read_dep({"dep": {"repo": f"{base}/o/dep.git"}}, parent_private=False)
    assert only_the_header(seen, _basic(PUBLIC))
