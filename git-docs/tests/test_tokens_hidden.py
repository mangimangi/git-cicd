"""No token in what git-docs prints or raises: a made-up one goes through each
place that shows what git or a package's command said, an address or a value of
the config, in each form it could have there."""

import base64
import subprocess
import sys
import urllib.parse

import pytest

from tests.conftest import git_docs

# Made up; its / + and = are what an address percent-encodes.
TOKEN = "made/up+token=0123456789"
BASIC = base64.b64encode(f"x-access-token:{TOKEN}".encode()).decode()
FORMS = {
    "value": TOKEN,
    "bearer": f"Authorization: Bearer {TOKEN}",
    "basic": f"Authorization: Basic {BASIC}",
    "percent": urllib.parse.quote(TOKEN, safe=""),
    "percent, lower case": urllib.parse.quote(TOKEN, safe="").lower(),
    "address": f"https://x-access-token:{TOKEN}@host.example/r",
    "address, percent": "https://me:" + urllib.parse.quote(TOKEN, safe="")
                        + "@host.example/r",
}
SAID = "\n".join(FORMS.values())
URL = f"https://me:{TOKEN}@github.com/o/r.git"


def clean(*texts):
    """None of the forms is in the texts, and something was hidden."""
    text = "\n".join(map(str, texts))
    for left in (TOKEN, BASIC, FORMS["percent"], "0123456789"):
        assert left.lower() not in text.lower(), text
    assert "***" in text
    return text


@pytest.fixture(autouse=True)
def tokens(monkeypatch):
    monkeypatch.setenv("CICD_WRITE_TOKEN", TOKEN)


@pytest.mark.parametrize("variable", ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN",
                                      "GITHUB_TOKEN", "GH_TOKEN",
                                      "DOCS_BUCKET_KEY_ID",
                                      "DOCS_BUCKET_SECRET"])
def test_every_token_a_run_holds_is_hidden(variable, monkeypatch):
    monkeypatch.delenv("CICD_WRITE_TOKEN")
    monkeypatch.setenv(variable, TOKEN)
    clean(git_docs.hide(SAID))


@pytest.fixture
def git_says(monkeypatch):
    """Every git command fails, with the text in `said`."""
    said = [SAID]

    def run(cmd, **kwargs):
        text = said[0] if kwargs.get("text") else said[0].encode()
        return subprocess.CompletedProcess(cmd, 1, text[:0], text)
    monkeypatch.setattr(git_docs.subprocess, "run", run)
    return said


@pytest.mark.parametrize("form", FORMS)
def test_gits_reason(git_says, tmp_path, form):
    git_says[0] = f"fatal: {FORMS[form]}\n"
    for call in (lambda: git_docs._publish_git(tmp_path, "could not", "push"),
                 lambda: git_docs.default_branch(tmp_path, URL),
                 lambda: git_docs.refuse_docs_branch(
                     tmp_path, "branch", "site", URL)):
        with pytest.raises((git_docs.PublishError, git_docs.UsageError)) as e:
            call()
        said = str(e.value)
        assert "fatal: " in said
        for left in (TOKEN, BASIC, FORMS["percent"], "0123456789"):
            assert left.lower() not in said.lower()


@pytest.fixture
def published(repo, monkeypatch):
    """A repository whose publish gets as far as the test says."""
    repo.config({"title": "t", "packages": [
        {"name": "tool", "summary": "Does a thing."}]})
    repo.commit("init")
    repo.git("remote", "add", "origin", URL)
    monkeypatch.chdir(repo.path)
    monkeypatch.setattr(git_docs, "refuse_docs_branch", lambda *args: None)
    return repo


def fails(error):
    def call(*args, **kwargs):
        raise error
    return call


def test_publish(published, monkeypatch, capsys):
    monkeypatch.setattr(git_docs, "publish_site",
                        fails(git_docs.PublishError(SAID)))
    assert git_docs.main(["publish"]) == 1
    clean(capsys.readouterr().err)
    monkeypatch.setattr(git_docs, "publish_site", lambda *args: SAID)
    assert git_docs.main(["publish"]) == 0
    clean(capsys.readouterr().out)
    monkeypatch.setattr(git_docs, "build_docs", lambda *args: (1, [SAID]))
    for command in ("publish", "build"):
        assert git_docs.main([command]) == 1
        clean(capsys.readouterr().err)


@pytest.mark.parametrize("error", [git_docs.ConfigError([SAID]),
                                   git_docs.UsageError(SAID)])
def test_an_error_that_ends_a_command(monkeypatch, capsys, error):
    monkeypatch.setattr(git_docs, "repo_root", fails(error))
    assert git_docs.main(["build"]) == 2
    clean(capsys.readouterr().err)


def test_what_a_packages_command_prints(repo, capsys):
    repo.write("said", SAID + "\n")
    repo.write("ci/docs", "#!/bin/sh\ncat said\ncat said >&2\nexit 3\n",
               executable=True)
    assert git_docs.run_command(str(repo.path), ["ci/docs"], "out", "it") == \
        "it failed (exit 3)"
    out, err = capsys.readouterr()
    assert clean(out) == clean(err)


@pytest.mark.parametrize("form", FORMS)
def test_an_argument_that_is_not_known(tmp_path, form):
    """argparse's own line, which git-docs does not word."""
    result = subprocess.run(
        [sys.executable, git_docs.__file__, "build", FORMS[form]],
        cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 2
    assert "unrecognized arguments: " in result.stderr
    for left in (TOKEN, BASIC, FORMS["percent"], "0123456789"):
        assert left.lower() not in result.stderr.lower()
