"""Where the repository lives is behind one adapter: a marked section of
git-docs, registered in HOSTS, that the core calls through the functions listed
above it. The form is that of the other packages.

Nothing outside the section names the host, the section reads nothing of the
core, and a stand-in host carries a publish.
"""

import ast
import base64
import os
import re
import subprocess

import pytest

from tests.conftest import SCRIPT, Repo, git, git_docs

SECTION = "host adapter: GitHub"
SOURCE = SCRIPT.read_text()
BEGIN = SOURCE.index(f"# ═══ BEGIN {SECTION} ═")
END = SOURCE.index("\n", SOURCE.index(f"# ═══ END {SECTION} ═")) + 1
CORE = SOURCE[:BEGIN] + SOURCE[END:]
FORBIDDEN = re.compile(
    r"github|GH_TOKEN|\bgh |x-access-token|jekyll|::(?:error|warning|notice)"
    r"::|actions/", re.I)


def named(text):
    return [line for line in text.splitlines() if FORBIDDEN.search(line)]


def test_one_section():
    assert re.findall(r"(?m)^# ═══ (BEGIN|END) (.*?) ═", SOURCE) == [
        ("BEGIN", SECTION), ("END", SECTION)]
    assert list(git_docs.HOSTS) == ["github.com"]


def test_nothing_outside_the_section_names_the_host():
    assert named(CORE) == []


@pytest.mark.parametrize("line", [
    "# on GitHub", 'env["GH_TOKEN"] = t', 'run("gh api x")',
    'f"x-access-token:{t}"', 'open(".nojekyll")', 'print("::error::x")',
    "# actions/checkout leaves one"])
def test_the_scan_finds_each_word(line):
    assert named(CORE + line) == [line]


def test_the_comment_lists_the_functions_and_the_core_calls_each():
    block = CORE[CORE.index("# ── Adapters: the host"):
                 CORE.index("\nHOSTS = {}")]
    (adapter,) = git_docs.HOSTS.values()
    assert re.findall(r"(?m)^#   ([a-z_]+)  +(?:given|returns)\b", block) == \
        list(adapter)
    for name, function in adapter.items():
        assert callable(function)
        assert f'["{name}"]' in CORE, name


def test_the_section_reads_nothing_of_the_core():
    first = SOURCE[:BEGIN].count("\n") + 1
    last = SOURCE[:END].count("\n")
    home, body = {}, ast.parse(SOURCE).body

    def inside(node):
        return first <= node.lineno <= last

    for node in body:
        names = [node.name] if isinstance(
            node, (ast.FunctionDef, ast.ClassDef)) else [
            t.id for t in getattr(node, "targets", [])
            if isinstance(t, ast.Name)]
        for name in names:
            assert name not in home, name
            home[name] = inside(node)
    crossed = {(inside(node), use.id) for node in body
               for use in ast.walk(node)
               if isinstance(use, ast.Name) and use.id in home
               and home[use.id] != inside(node)}
    assert crossed == {(True, "HOSTS")}


def test_the_host_is_the_one_in_the_address(monkeypatch):
    first, other = git_docs.HOSTS["github.com"], {}
    monkeypatch.setitem(git_docs.HOSTS, "forge.example", other)
    assert git_docs.host_adapter("https://forge.example/o/r.git") is other
    assert git_docs.host_adapter("git@forge.example:o/r.git") is other
    for url in ("https://github.com/o/r", "https://else.example/o/r",
                "/srv/r.git", "file:///srv/r.git", ""):
        assert git_docs.host_adapter(url) is first, url


def test_a_stand_in_carries_a_publish(tmp_path, monkeypatch, capsys):
    """Nothing of the GitHub section is registered: the token takes the
    stand-in's form, and the branch holds the stand-in's file."""
    url = "https://forge.example/team/thing.git"
    monkeypatch.setattr(git_docs, "HOSTS", {"forge.example": {
        "credentials": lambda token: f"me:{token}",
        "branch_files": lambda: [".serve-as-is"]}})
    monkeypatch.setenv("CICD_WRITE_TOKEN", "hidden")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    repo = Repo(tmp_path / "repo")
    repo.write("tool/contract.json",
               '{"format": 1, "name": "tool", "summary": "Does a thing."}')
    repo.config({"title": "t", "contracts": ["tool/contract.json"]})
    repo.commit()
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", remote],
                   check=True)
    repo.git("remote", "add", "origin", url)
    repo.git("config", f"url.{remote}.insteadOf", url)
    repo.git("push", "-q", "origin", "main")
    monkeypatch.chdir(repo.path)
    env = git_docs.token_git_env(url, "hidden")
    assert "Authorization: Basic " + base64.b64encode(
        b"me:hidden").decode() in env.values()
    assert git_docs.main(["publish"]) == 0
    assert capsys.readouterr().out.startswith("published the site of ")
    listed = git(remote, "ls-tree", "--name-only", "gh-pages").splitlines()
    assert ".serve-as-is" in listed and ".nojekyll" not in listed
