"""git-docs publish: the site in a bucket.

The store is a stand-in: an HTTPS server of the test's own on this machine,
whose certificate the tool is told to trust by OpenSSL's variable
SSL_CERT_FILE. So the tool has no setting for a store without https. It
refuses a request whose signature is not the one of its key. No real store is
used by any test.
"""

import http.server
import os
import ssl
import subprocess
import threading
from types import SimpleNamespace

import pytest

from tests.conftest import git, git_docs
from tests.test_publish import (  # noqa: F401
    TOKEN, built, configure, site, tree, write_config)

# AWS's published examples, whose key and secret these are ("Authenticating
# Requests: Using the Authorization Header", Amazon S3 API Reference).
KEY_ID = "AKIAIOSFODNN7EXAMPLE"
SECRET = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
VECTORS = {
    "GET Object": ("GET", "/test.txt", {
        "host": "examplebucket.s3.amazonaws.com", "range": "bytes=0-9",
        "x-amz-content-sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b"
                                "934ca495991b7852b855",
        "x-amz-date": "20130524T000000Z"},
        "AWS4-HMAC-SHA256 Credential=AKIAIOSFODNN7EXAMPLE/20130524/us-east-1/"
        "s3/aws4_request,SignedHeaders=host;range;x-amz-content-sha256;"
        "x-amz-date,Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48"
        "dd91039c6036bdb41"),
    "PUT Object": ("PUT", "/test%24file.text", {
        "date": "Fri, 24 May 2013 00:00:00 GMT",
        "host": "examplebucket.s3.amazonaws.com",
        "x-amz-content-sha256": "44ce7dd67c959e0d3524ffac1771dfbba87d2b6b4b4e"
                                "99e42034a8b803f8b072",
        "x-amz-date": "20130524T000000Z",
        "x-amz-storage-class": "REDUCED_REDUNDANCY"},
        "AWS4-HMAC-SHA256 Credential=AKIAIOSFODNN7EXAMPLE/20130524/us-east-1/"
        "s3/aws4_request,SignedHeaders=date;host;x-amz-content-sha256;"
        "x-amz-date;x-amz-storage-class,Signature=98ad721746da40c64f1a55b78f1"
        "4c238d841ea1380cd77a1b5971af0ece108bd"),
}


@pytest.mark.parametrize("name", VECTORS)
def test_the_signature_of_the_published_examples(name):
    method, path, headers, expected = VECTORS[name]
    assert git_docs.bucket_authorization(
        method, path, headers, KEY_ID, SECRET) == expected


@pytest.mark.parametrize("path,kind", [
    ("index.html", "text/html; charset=utf-8"),
    ("style.css", "text/css; charset=utf-8"),
    ("fonts/OFL-ibm-plex-sans.txt", "text/plain; charset=utf-8"),
    ("fonts/ibm-plex-sans-latin-400-normal.woff2", "font/woff2"),
    ("records.js", "text/javascript; charset=utf-8"),
    (".git-docs", "text/plain; charset=utf-8")])
def test_the_content_type_of_each_kind_of_file(path, kind):
    assert git_docs.content_type(path) == kind


# ── The stand-in store ─────────────────────────────────────────────────────

class Requests(http.server.BaseHTTPRequestHandler):
    """What the store does with a request."""

    def answer(self):
        store = self.server.store
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        store.requests.append((self.command, self.path))
        store.headers.append(dict(self.headers))
        said = self.headers["Authorization"]
        names = said.partition("SignedHeaders=")[2].partition(",")[0]
        signed = git_docs.bucket_authorization(
            self.command, self.path,
            {name: self.headers[name] for name in names.split(";")}, KEY_ID,
            SECRET)
        if said != signed:
            # a real store quotes the key and what it signed
            return self.reply(403, b"<Error><Code>SignatureDoesNotMatch</Code>"
                              b"<Id>" + said.encode() + b"</Id></Error>")
        if store.fails(self.command, self.path):
            return self.reply(503, b"no XML")
        if self.command == "PUT":
            store.objects[self.path] = body
            store.types[self.path] = self.headers["Content-Type"]
            return self.reply(200)
        if self.path not in store.objects:
            return self.reply(404, b"<Error><Code>NoSuchKey</Code></Error>")
        if self.command == "DELETE":
            del store.objects[self.path]
            return self.reply(204)
        return self.reply(200, store.objects[self.path])

    do_GET = do_PUT = do_DELETE = answer

    def reply(self, status, body=b""):
        self.send_response(status)
        if status != 204:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def certificate(tmp_path_factory):
    """(certificate, key) of 127.0.0.1, signed by itself."""
    at = tmp_path_factory.mktemp("certificate")
    cert, key = at / "cert.pem", at / "key.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days",
         "2", "-subj", "/CN=127.0.0.1", "-addext",
         "subjectAltName=IP:127.0.0.1", "-keyout", str(key), "-out",
         str(cert)], check=True, capture_output=True)
    return cert, key


@pytest.fixture
def store(certificate):
    """A store: its objects by path, the requests it saw, and `fails`, which
    says of a method and a path whether it answers with an error."""
    cert, key = certificate
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Requests)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    server.store = SimpleNamespace(
        objects={}, types={}, requests=[], headers=[],
        fails=lambda method, path: False,
        endpoint=f"https://127.0.0.1:{server.server_port}",
        env={"SSL_CERT_FILE": str(cert), "no_proxy": "127.0.0.1",
             "DOCS_BUCKET_KEY_ID": KEY_ID, "DOCS_BUCKET_SECRET": SECRET})
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server.store
    server.shutdown()
    thread.join()
    server.server_close()


def publish(site, store, command="publish", **env):  # noqa: F811
    """Run a publish without the write token, unless `env` has it. No secret
    is in what it prints."""
    store.requests.clear()
    env = {**store.env, **env}
    result = site.repo.run(command, env=env)
    for name in ("DOCS_BUCKET_KEY_ID", "DOCS_BUCKET_SECRET"):
        if env[name]:
            assert env[name] not in result.stdout + result.stderr
    return result


def to_bucket(site, store, bucket="s3://sites", **docs):  # noqa: F811
    write_config(site.repo, bucket=bucket, endpoint=store.endpoint, **docs)


def at(path, files):
    return {path + name: data for name, data in files.items()}


def methods(store):
    return [method for method, _ in store.requests]


# ── What the bucket holds ──────────────────────────────────────────────────

def test_a_first_publish(site, store):  # noqa: F811
    """A bucket alone: no write token, and no branch is made. The list is read
    first and put last."""
    to_bucket(site, store, "s3://sites/a/b", directory="c")
    result = publish(site, store)
    source = site.repo.git("rev-parse", "--short", "HEAD")
    assert (result.returncode, result.stdout, result.stderr) == (
        0, f"published the site of {source} to s3://sites/a/b\n", "")
    files = built(site)
    assert store.objects == at("/sites/a/b/c/", files)
    assert store.requests[0] == ("GET", "/sites/a/b/c/.git-docs")
    assert store.requests[-1] == ("PUT", "/sites/a/b/c/.git-docs")
    assert methods(store) == ["GET"] + ["PUT"] * len(files)
    assert store.types["/sites/a/b/c/index.html"] == "text/html; charset=utf-8"
    assert not [name for sent in store.headers for name in sent
                if "acl" in name.lower()]
    assert git(site.remote, "branch", "--list", "docs") == ""


def test_an_origin_is_not_needed(site, store):  # noqa: F811
    site.repo.git("remote", "remove", "origin")
    to_bucket(site, store)
    assert publish(site, store).returncode == 0


def test_a_page_added_and_a_page_removed(site, store):  # noqa: F811
    """With an object of somebody else under the same prefix, which stays."""
    foreign = {"/sites/p/tool/docs/theirs.html": b"theirs",
               "/sites/p/notes.txt": b"theirs", "/sites/other": b"theirs"}
    store.objects.update(foreign)
    to_bucket(site, store, "s3://sites/p")
    assert publish(site, store).returncode == 0
    assert store.objects == {**foreign, **at("/sites/p/", built(site))}
    site.repo.write("tool/docs/new page.md", "# New\n")
    configure(site, documents=["tool/README.md", "tool/docs/new page.md"],
              bucket="s3://sites/p", endpoint=store.endpoint)
    assert publish(site, store).returncode == 0
    files = built(site)
    assert "tool/docs/guide.html" not in files
    assert {path.replace("%20", " "): data for path, data
            in store.objects.items()} == {**foreign, **at("/sites/p/", files)}
    assert [path for method, path in store.requests if method == "DELETE"] == [
        "/sites/p/tool/docs/guide.html"]


def two_sites(site, store, **docs):  # noqa: F811
    place = {"bucket": "s3://sites/p", "endpoint": store.endpoint}
    configure(site, state={**place, "directory": "state"}, **place, **docs)


def test_two_sites_under_one_prefix(site, store):  # noqa: F811
    two_sites(site, store)
    assert publish(site, store).returncode == 0
    docs = dict(store.objects)
    assert publish(site, store, "publish-state").returncode == 0
    state = {path: data for path, data in store.objects.items()
             if path.startswith("/sites/p/state/")}
    assert store.objects == {**docs, **state}
    assert "/sites/p/state/t/a.html" in state
    two_sites(site, store, documents=["tool/README.md"])
    assert publish(site, store).returncode == 0
    assert "/sites/p/tool/docs/guide.html" not in store.objects
    assert state.items() <= store.objects.items()


def test_what_the_list_of_a_site_further_down_names_stays(
        site, store):  # noqa: F811
    """A package named state is gone and the state site has its directory: the
    old list of the outer site names index.html there, and so does the new
    site's own."""
    packages = [{"name": name, "summary": "S."} for name in ("tool", "state")]
    to_bucket(site, store, packages=packages)
    assert publish(site, store).returncode == 0
    configure(site, bucket="s3://sites", endpoint=store.endpoint, state={
        "bucket": "s3://sites/state", "endpoint": store.endpoint})
    assert publish(site, store, "publish-state").returncode == 0
    page = store.objects["/sites/state/index.html"]
    assert publish(site, store).returncode == 0
    assert store.objects["/sites/state/index.html"] == page


@pytest.mark.parametrize("method,part", [
    ("PUT", "/tool/index.html"), ("PUT", "/.git-docs"),
    ("DELETE", "/tool/docs/guide.html")])
def test_a_publish_that_fails_half_way_is_repaired(
        site, store, method, part):  # noqa: F811
    """The page guide was there and the new site has not got it. Wherever the
    publish breaks off, the next one leaves the new site and nothing more."""
    to_bucket(site, store)
    assert publish(site, store).returncode == 0
    site.repo.write("tool/docs/more.md", "# More\n")
    to_bucket(site, store, packages=[{
        "name": "tool", "summary": "S.",
        "documents": ["tool/docs/more.md"]}])
    store.fails = lambda *asked: asked == (method, "/sites" + part)
    result = publish(site, store)
    assert (result.returncode, result.stdout, result.stderr) == (
        1, "", f"git-docs publish: the bucket s3://sites: {method} "
        f"/sites{part}: HTTP 503\n")
    assert "/sites/tool/docs/guide.html" in store.objects
    store.fails = lambda *asked: False
    assert publish(site, store).returncode == 0
    assert store.objects == at("/sites/", built(site))


def test_what_is_gone_already_need_not_be_deleted(site, store):  # noqa: F811
    to_bucket(site, store)
    assert publish(site, store).returncode == 0
    del store.objects["/sites/tool/docs/guide.html"]
    to_bucket(site, store, packages=[{"name": "tool", "summary": "S."}])
    assert publish(site, store).returncode == 0
    assert store.objects == at("/sites/", built(site))


# ── Failures and secrets ───────────────────────────────────────────────────

def test_a_store_that_refuses_the_key(site, store):  # noqa: F811
    """publish() sees to it that neither secret is in the message."""
    to_bucket(site, store)
    result = publish(site, store, DOCS_BUCKET_SECRET="another/secret")
    assert (result.returncode, result.stdout, result.stderr) == (
        1, "", "git-docs publish: the bucket s3://sites: GET /sites/.git-docs:"
        " HTTP 403 SignatureDoesNotMatch\n")
    assert store.objects == {}


def test_a_key_that_is_no_header_is_not_shown(site, store):  # noqa: F811
    to_bucket(site, store)
    result = publish(site, store, DOCS_BUCKET_KEY_ID="first-half\nsecond-half")
    assert result.returncode == 1
    assert "the bucket s3://sites: GET " in result.stderr
    assert "half" not in result.stderr


def test_a_store_that_cannot_be_reached(site, store):  # noqa: F811
    """Its certificate is not one this machine trusts."""
    to_bucket(site, store)
    result = publish(site, store, SSL_CERT_FILE=os.devnull)
    assert result.returncode == 1
    assert result.stderr.startswith("git-docs publish: the bucket s3://sites: "
                                    "GET /sites/.git-docs: ")
    assert store.requests == []


@pytest.mark.parametrize("unset", [
    ["DOCS_BUCKET_KEY_ID"], ["DOCS_BUCKET_SECRET"],
    ["DOCS_BUCKET_KEY_ID", "DOCS_BUCKET_SECRET"]])
def test_without_the_access_key(site, store, unset):  # noqa: F811
    to_bucket(site, store)
    result = publish(site, store, **dict.fromkeys(unset, ""))
    assert (result.returncode, result.stdout, result.stderr) == (
        1, "", "git-docs publish: the bucket s3://sites: no access key: not "
        f"set: {', '.join(unset)} (a git-cicd job gets only the secrets that "
        "its include line grants in \"secrets\", or that a job of your own "
        "declares)\n")
    assert store.requests == []


# ── A branch and a bucket ──────────────────────────────────────────────────

def test_both_destinations(site, store):  # noqa: F811
    """What the host needs in the branch is not put in the bucket."""
    to_bucket(site, store, branch="docs")
    result = publish(site, store, CICD_WRITE_TOKEN=TOKEN)
    assert (result.returncode, result.stderr) == (0, "")
    assert [line.split(" to ")[1].split()[0] for line
            in result.stdout.splitlines()] == ["docs", "s3://sites"]
    assert tree(site) == {**built(site), ".nojekyll": b""}
    assert store.objects == at("/sites/", built(site))


@pytest.mark.parametrize("branch,token,code,said", [
    ("docs", "", 1, "the branch docs: no token: CICD_WRITE_TOKEN"),
    ("trunk", TOKEN, 2, "the branch trunk: refused: it is the repository's "
     "default branch")])
def test_the_branch_fails_and_the_bucket_gets_the_site(
        site, store, branch, token, code, said):  # noqa: F811
    to_bucket(site, store, branch=branch)
    result = publish(site, store, CICD_WRITE_TOKEN=token)
    assert result.returncode == code
    assert result.stderr.startswith(f"git-docs publish: {said}")
    assert result.stderr.count("\n") == 1
    assert store.objects == at("/sites/", built(site))


def test_the_push_fails_and_the_bucket_gets_the_site(site, store):  # noqa: F811
    hook = site.remote / "hooks" / "pre-receive"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    to_bucket(site, store, branch="docs")
    result = publish(site, store, CICD_WRITE_TOKEN=TOKEN)
    assert result.returncode == 1
    assert result.stderr.startswith("git-docs publish: the branch docs: ")
    assert store.objects == at("/sites/", built(site))


@pytest.mark.parametrize("env", [
    {"DOCS_BUCKET_SECRET": ""}, {"DOCS_BUCKET_SECRET": "another/secret"}])
def test_the_bucket_fails_and_the_branch_gets_the_site(
        site, store, env):  # noqa: F811
    to_bucket(site, store, branch="docs")
    result = publish(site, store, CICD_WRITE_TOKEN=TOKEN, **env)
    assert result.returncode == 1
    assert result.stderr.startswith("git-docs publish: the bucket s3://sites: ")
    assert result.stderr.count("\n") == 1
    assert tree(site) == {**built(site), ".nojekyll": b""}
    assert store.objects == {}
