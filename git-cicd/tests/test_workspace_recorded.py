"""`git-cicd workspace check` gives, byte for byte, the report git-host 0.1.2
gives for the same workspace, requirement files and host facts.

The outputs compared against were recorded once from git-host 0.1.2's
script (mangimangi/git-host main, commit 6cdbe44, from a read-only clone
outside this repository) by tests/fixtures/workspace/world.py, and are
committed beside it (git-host-0.1.2.*.out): the suite never runs git-host
and never reaches a clone or the network. The same module builds the same
world here for git-cicd: the covered repositories as local git repositories
their URLs are rewritten to, and the stand-in host as the GitHub reader's
transport serving the answers of world.json. Only the tool's name
(git-host -> git-cicd) and the workspace file's name (git-host.json ->
git-cicd.workspace.json) are replaced in the recording before comparing, and
the reason for a host without an adapter, which here names its file.

Also `workspace list`: it round-trips the file's repositories.
"""

import importlib.machinery
import importlib.util
import json

import pytest

import git_cicd
from tests.conftest import ROOT, answering, answering_query, github_facts, source_git

FIXTURES = ROOT / "tests" / "fixtures" / "workspace"


def _world():
    path = str(FIXTURES / "world.py")
    loader = importlib.machinery.SourceFileLoader("workspace_world", path)
    spec = importlib.util.spec_from_loader("workspace_world", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


world = _world()


def recorded(key):
    text = (FIXTURES / f"git-host-0.1.2.{key}.out").read_text()
    for old, new in world.NAMES.values():
        text = text.replace(old, new)
    host = "git.example.org"
    return text.replace(f"no host adapter for {host}",
                        git_cicd.ADAPTERS["host"].missing(host))


class Reader:
    """github_facts as world.build sees a reader: it puts its two functions, of
    an address and headers, in place."""
    _GITHUB_CLIENTS = github_facts._GITHUB_CLIENTS

    def __setattr__(self, name, value):
        setattr(github_facts, name, {
            "github_transport": answering, "github_query": answering_query,
        }[name](value))


@pytest.fixture(scope="module")
def outputs(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("recorded")
    real_transport = github_facts.github_transport
    real_query = github_facts.github_query
    try:
        return world.build(
            git_cicd, tmp,
            ["workspace", "check", "--file", world.NAMES["file"][1]],
            "CICD_READ_TOKEN", world.NAMES["file"][1], Reader())
    finally:
        github_facts.github_transport = real_transport
        github_facts.github_query = real_query
        github_facts._GITHUB_CLIENTS.clear()


@pytest.mark.parametrize("key", ["text", "json", "error", "error.json"])
def test_the_report_is_git_hosts_byte_for_byte(outputs, key):
    assert outputs[key] == recorded(key)


def test_the_recording_shows_every_outcome_and_no_token():
    text = recorded("text")
    for outcome in ("met", "differs", "unknown", "conflict", "error",
                    "note"):
        assert f"\n  {outcome} " in text
    assert text.startswith("2\n")
    for key in ("text", "json", "error", "error.json"):
        assert world.WORLD["token"] not in recorded(key)


def test_the_token_is_read_from_cicd_read_token_only(outputs):
    """The world sets CICD_READ_TOKEN: repo-a's merge settings, missing from
    the REST answer, come from GraphQL, which is asked only with a token, and
    the reports above never carry its value."""
    assert "GIT_HOST_TOKEN" not in (ROOT / "git-cicd").read_text()
    data = json.loads(outputs["json"].split("\n", 1)[1])
    repo_a = data["repositories"][0]["results"]
    auto = [r for r in repo_a if r["fact"] == "merge.auto_merge_allowed"]
    assert auto[0]["outcome"] == "met"
    assert all(world.WORLD["token"] not in out for out in outputs.values())


# ── workspace list ──────────────────────────────────────────────────────────

REPOSITORIES = {"repo-a": {"url": "https://github.com/acme/repo-a"},
                "b": {"url": "git@example.org:acme/b.git"},
                "local": {"url": "/srv/git/local"}}


@pytest.fixture
def ws(tmp_path, monkeypatch):
    """A workspace repository (cwd: its root) holding the file."""
    source_git("init", "--quiet", cwd=tmp_path)
    (tmp_path / "git-cicd.workspace.json").write_text(json.dumps({
        "format": 1, "repositories": REPOSITORIES,
        "requirements": [], "policy": []}))
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_list_prints_name_and_url_per_line(ws, capsys):
    assert git_cicd.main(["workspace", "list"]) == 0
    out = capsys.readouterr().out
    assert out == "".join(f"{n} {r['url']}\n"
                          for n, r in REPOSITORIES.items())


def test_list_json_round_trips_the_files_repositories(ws, capsys):
    assert git_cicd.main(["workspace", "list", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == REPOSITORIES


def test_list_reads_the_smallest_file(ws, capsys):
    (ws / "git-cicd.workspace.json").write_text(json.dumps({
        "format": 1, "repositories": REPOSITORIES}))
    assert git_cicd.main(["workspace", "list"]) == 0
    assert capsys.readouterr().out == "".join(
        f"{n} {r['url']}\n" for n, r in REPOSITORIES.items())
    assert git_cicd.main(["workspace", "list", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == REPOSITORIES


def test_list_reads_the_file_named_by_file(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)   # not a checkout: --file is enough
    (tmp_path / "other.json").write_text(json.dumps({
        "format": 1, "repositories": {"x": {"url": "u"}},
        "requirements": [], "policy": []}))
    assert git_cicd.main(["workspace", "list", "--file", "other.json"]) == 0
    assert capsys.readouterr().out == "x u\n"


def test_list_from_a_subdirectory_reads_the_checkouts_root(ws, capsys,
                                                           monkeypatch):
    (ws / "sub").mkdir()
    monkeypatch.chdir(ws / "sub")
    assert git_cicd.main(["workspace", "list", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == REPOSITORIES


@pytest.mark.parametrize("command", ["check", "list"])
def test_a_missing_file_is_a_named_error(command, tmp_path, monkeypatch,
                                         capsys):
    source_git("init", "--quiet", cwd=tmp_path)
    monkeypatch.chdir(tmp_path)
    assert git_cicd.main(["workspace", command]) == 2
    assert capsys.readouterr().err == (
        "git-cicd: git-cicd.workspace.json: cannot be read: No such file or "
        "directory\n")
    assert git_cicd.main(["workspace", command, "--json"]) == 2
    data = json.loads(capsys.readouterr().out)
    assert data == {"format": 1, "repositories": [],
                    "error": "git-cicd.workspace.json: cannot be read: No "
                             "such file or directory", "exit": 2}


@pytest.mark.parametrize("command", ["check", "list"])
def test_outside_a_checkout_file_is_needed(command, tmp_path, monkeypatch,
                                           capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert git_cicd.main(["workspace", command]) == 2
    assert "not inside a git repository: pass --file PATH" in \
        capsys.readouterr().err


def test_an_invalid_file_is_an_error_for_list(ws, capsys):
    (ws / "git-cicd.workspace.json").write_text("{")
    assert git_cicd.main(["workspace", "list"]) == 2
    assert capsys.readouterr().err.startswith(
        "git-cicd: git-cicd.workspace.json: not valid JSON")
