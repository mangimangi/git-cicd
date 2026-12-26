"""Where the repository lives is behind one adapter: a file of hosts/ beside
common.py, which git-docs loads by the host of origin's address and calls
through the functions of HOST_NEEDS.

The program names no host, a file that lacks a function is refused by its name,
a host without a file is an error of publish, and a stand-in
(shared/tests/stand_ins/) carries a publish.
"""

import base64
import os
import re
import subprocess
from pathlib import Path

import adapter_cases
import pytest

from tests.conftest import ROOT, SCRIPT, Repo, git, git_docs

SOURCE = SCRIPT.read_text()
SETUP = "templates/setup-docs.sh"
SCANNED = {"git-docs": SOURCE, SETUP: (ROOT / SETUP).read_text()}

# (file, line) -> why it stays.
ALLOWED = {
    ("git-docs", 'DEFAULT_DOCS_BRANCH = "gh-pages"  # a config default, fixed '
     "for good"):
        "the default of the config's branch, as its schema has it: sites are "
        "on that branch",
    (SETUP, r"env -u CICD_WRITE_TOKEN -u CICD_READ_TOKEN -u GITHUB_TOKEN "
     "-u GH_TOKEN \\"):
        "takes every token out of the environment pip runs in, before "
        "anything of git-docs could be asked for their names",
}


def test_the_program_names_no_host_and_no_runner():
    assert adapter_cases.named(SCANNED, ALLOWED) == []
    assert adapter_cases.unneeded(SCANNED, ALLOWED) == []


@pytest.mark.parametrize("line", adapter_cases.LINES)
def test_the_scan_finds_each_word(line):
    sources = {**SCANNED, "git-docs": SOURCE + line}
    assert adapter_cases.named(sources, ALLOWED) == [("git-docs", line)]


def test_it_declares_what_it_calls_and_nothing_else():
    assert git_docs.HOSTS.needs == tuple(git_docs.HOST_NEEDS)
    assert all(git_docs.HOST_NEEDS.values())
    assert set(re.findall(r'\bhost\["(\w+)"\]', SOURCE)) == \
        set(git_docs.HOST_NEEDS)
    assert git_docs.HOSTS.every()


@pytest.mark.parametrize("name", git_docs.HOST_NEEDS)
def test_a_file_that_lacks_a_function_is_refused_by_its_name(
        name, monkeypatch, tmp_path):
    file = adapter_cases.stand_in(monkeypatch, tmp_path, git_docs.HOSTS,
                                  after=f'\ndel ADAPTER["{name}"]\n')["host"]
    with pytest.raises(git_docs.UsageError) as e:
        git_docs.HOSTS.serving("https://forge.example/o/r")
    assert str(e.value) == f"the host adapter {file} lacks {name}"


UNKNOWN = "https://nowhere.example/team/thing.git"


@pytest.fixture
def published(tmp_path, monkeypatch):
    """publish(url, config): the run's code, for a repository whose origin is
    at `url`, which git's config sends to a local one."""
    monkeypatch.setenv("CICD_WRITE_TOKEN", "hidden")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    remote = tmp_path / "remote.git"

    def publish(url, **config):
        repo = Repo(tmp_path / "repo")
        repo.config({"title": "t", "packages": [
            {"name": "tool", "summary": "Does a thing."}], **config})
        repo.commit()
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", remote],
                       check=True)
        repo.git("remote", "add", "origin", url)
        repo.git("config", f"url.{remote}.insteadOf", url)
        repo.git("push", "-q", "origin", "main")
        repo.git("remote", "set-head", "origin", "main")
        repo.git("branch", "origin/main")   # its short form is another now
        monkeypatch.chdir(repo.path)
        return git_docs.main(["publish"])
    publish.remote = remote
    return publish


def test_a_host_without_an_adapter_is_an_error_that_names_the_file(
        published, capsys):
    assert published(UNKNOWN) == 2
    path = Path(git_docs.common.__file__).parent / "hosts/nowhere.example.py"
    assert capsys.readouterr() == ("", (
        f"git-docs: publish: no host adapter for nowhere.example: {path} does "
        'not exist (installed: github.com); "host" in the config names the '
        "adapter of the platform it is an instance of\n"))
    assert git(published.remote, "branch", "--list") == "* main"


def test_the_config_says_what_the_host_is_an_instance_of(published, capsys):
    assert published(UNKNOWN, host="github.com") == 0
    assert capsys.readouterr().out.startswith("published the site of ")
    assert ".nojekyll" in git(published.remote, "ls-tree", "--name-only",
                              "gh-pages").splitlines()


@pytest.mark.parametrize("stated", ["nowhere.example", 5, None])
def test_a_config_that_names_no_adapter_is_refused(published, capsys, stated):
    assert published(UNKNOWN, host=stated) == 2
    assert capsys.readouterr().err.startswith(
        "config: host must be the name of a host adapter that is installed "
        "(github.com), not ")


def test_an_origin_without_a_host_is_published_to_as_it_is(published):
    """A path: no token has a form there, and no page is served."""
    assert published(str(published.remote)) == 0
    assert ".nojekyll" not in git(published.remote, "ls-tree", "--name-only",
                                  "gh-pages").splitlines()


def test_a_stand_in_carries_a_publish(published, tmp_path, monkeypatch, capsys):
    """The token takes the stand-in's form, and the branch holds its file."""
    url = "https://forge.example/team/thing.git"
    adapter_cases.stand_in(monkeypatch, tmp_path, git_docs.HOSTS)
    sent = []
    real = git_docs.token_git_env
    monkeypatch.setattr(git_docs, "token_git_env", lambda *given: (
        sent.append(given), real(*given))[1])
    assert published(url) == 0
    assert sent == [(f"http.{url}.extraHeader", "me:hidden")]
    assert "Authorization: Basic " + base64.b64encode(
        b"me:hidden").decode() in real(*sent[0]).values()
    assert capsys.readouterr().out.startswith("published the site of ")
    listed = git(published.remote, "ls-tree", "--name-only",
                 "gh-pages").splitlines()
    assert ".serve-as-is" in listed and ".nojekyll" not in listed
