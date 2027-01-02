"""The config, .vendored/configs/git-docs.json: what it may say, and one line
for every problem."""

import json

import pytest

from tests.conftest import git_docs


def docs(**fields):
    return {"title": "My tools", "packages": [package()], **fields}


def package(**fields):
    return {"name": "tool", "summary": "Does a thing.", **fields}


def refused(repo, config, expected):
    repo.config(config)
    result = repo.run("build")
    assert result.returncode == 2
    assert expected in result.stderr, result.stderr
    assert result.stdout == ""


def without(*names):
    return {k: v for k, v in docs().items() if k not in names}


def test_a_full_config(repo):
    repo.script("ci/reference.sh")
    for path in ("tool/VERSION", "tool/a.schema", "tool/README.md"):
        repo.write(path)
    flow = [{"label": "Change", "text": "A pull request opens."},
            {"label": "Verdict", "text": "One status."}]
    full = package(version_file="tool/VERSION", schemas=["tool/a.schema"],
                   commands=[["ci/reference.sh", "--x"], ["sh"]],
                   documents=["tool/README.md"])
    state = {"tools": [{"name": "tool", "command": ["sh", "-c"]}],
             "out": "build/state", "branch": "site/v1.x",
             "bucket": "s3://sites/state",
             "endpoint": "https://store.example",
             "directory": "on/state", "links": [
                 {"label": "Docs", "url": "../../"}]}
    links = [{"label": "State", "url": "on/state/"}]
    repo.config(docs(out="build/site", intro="Tools under `.vendored/`.",
                     flow=flow, license="tool/README.md", branch="site/v1.x",
                     host="github.com", state=state, directory="on",
                     links=links, bucket="s3://sites/docs",
                     endpoint="https://store.example",
                     packages=[full]))
    assert git_docs.load_config(str(repo.path)) == {
        "title": "My tools", "intro": "Tools under `.vendored/`.",
        "flow": flow, "packages": [full], "license": "tool/README.md",
        "out": "build/site",
        "branch": "site/v1.x", "bucket": "s3://sites/docs",
        "endpoint": "https://store.example", "directory": "on", "links": links,
        "host": "github.com", "state": state}


def test_the_defaults(repo):
    repo.config(docs())
    assert git_docs.load_config(str(repo.path)) == {
        "title": "My tools", "intro": None, "flow": [],
        "packages": [package(version_file=None, schemas=[], commands=[],
                             documents=[])],
        "license": None, "out": "_site", "branch": "docs",
        "bucket": None, "endpoint": None,
        "directory": ".", "links": [], "host": None,
        "state": {"tools": [], "out": "_state", "branch": None,
                  "bucket": None, "endpoint": None,
                  "directory": ".", "links": []}}


@pytest.mark.parametrize("branch", [
    "a b", "a..b", "-f", "HEAD", "a:b", "@{-1}", "a.lock",
    "a/", "a\nb", "a\0b", "\ud800"])
def test_branch_refused(repo, branch):
    refused(repo, docs(branch=branch), "config: branch must be a "
            "branch name git takes")
    refused(repo, docs(state={"branch": branch}), "config: state.branch must "
            "be a branch name git takes")


@pytest.mark.parametrize("directory,state,inner,outer", [
    (".", {"branch": "docs"}, "the top", "the top"),
    ("./a", {"branch": "docs", "directory": "a/"}, "a", "a"),
    *[(".", {"branch": "docs", "directory": name}, name, "the top")
      for name in ("tool", "tool/state", "fonts", "index.html", "style.css",
                   "license.html", ".git-docs")],
    ("a", {"branch": "docs", "directory": "a/tool"}, "a/tool", "a"),
    ("t", {"branch": "docs"}, "t", "the top"),
    ("a/t/x", {"branch": "docs", "directory": "a"}, "a/t/x", "a"),
])
def test_two_sites_in_one_place_are_refused(repo, directory, state, inner,
                                            outer):
    """One in the directory of the other, or below a name the other writes,
    whichever of the two is further down."""
    repo.config(docs(directory=directory, state={
        "tools": [{"name": "t", "command": ["sh"]}], **state}))
    result = repo.run("build")
    assert (result.returncode, result.stdout, result.stderr) == (
        2, "", f"config: state.directory: in the branch docs, {inner} is "
        f"where the site in {outer} has its own files\n")


@pytest.mark.parametrize("directory,state", [
    (".", {"branch": "docs", "directory": "state"}),
    (".", {"branch": "docs", "directory": "tools/tool"}),
    ("tool", {"branch": "docs"}),
    ("a", {"branch": "docs", "directory": "ab"}),
    (".", {"branch": "other"}),
    (".", {"directory": "tool"}),
])
def test_two_sites_beside_each_other(repo, directory, state):
    repo.config(docs(directory=directory, state=state))
    assert git_docs.load_config(str(repo.path))["directory"] == directory


STORE = {"endpoint": "https://store.example"}


@pytest.mark.parametrize("site,state,inner,outer", [
    ({"bucket": "s3://bb"}, {"bucket": "s3://bb"}, "the top", "the top"),
    ({"bucket": "s3://bb/x"}, {"bucket": "s3://bb", "directory": "x/tool"},
     "x/tool", "x"),
    ({"bucket": "s3://bb/t"}, {"bucket": "s3://bb"}, "t", "the top"),
    ({"bucket": "s3://bb", "branch": "docs"},
     {"bucket": "s3://bb/fonts", "branch": "other"}, "fonts", "the top"),
])
def test_two_sites_in_one_place_of_a_bucket_are_refused(repo, site, state,
                                                        inner, outer):
    repo.config(docs(**site, **STORE, state={
        "tools": [{"name": "t", "command": ["sh"]}], **state, **STORE}))
    result = repo.run("build")
    assert (result.returncode, result.stdout, result.stderr) == (
        2, "", "config: state.directory: in the bucket bb of "
        f"https://store.example, {inner} is where the site in {outer} has its "
        "own files\n")


@pytest.mark.parametrize("state", [
    {"bucket": "s3://bb/state", **STORE},
    {"bucket": "s3://bb", "directory": "state", **STORE},
    {"bucket": "s3://other", **STORE},
    {"bucket": "s3://bb", "endpoint": "https://other.example"},
    {"branch": "docs"},
    {},
])
def test_two_sites_beside_each_other_and_a_bucket(repo, state):
    repo.config(docs(bucket="s3://bb", **STORE, state=state))
    assert git_docs.load_config(str(repo.path))["branch"] is None


def test_a_branch_is_kept_beside_a_bucket_when_it_is_written(repo):
    repo.config(docs(bucket="s3://bb", branch="docs", **STORE))
    assert git_docs.load_config(str(repo.path))["branch"] == "docs"


@pytest.mark.parametrize("site,said", [
    ({"bucket": "s3://bb"}, "endpoint is missing: bucket needs it"),
    (STORE, "bucket is missing: endpoint needs it")])
def test_a_bucket_and_its_endpoint_go_together(repo, site, said):
    refused(repo, docs(**site), f"config: {said}")
    refused(repo, docs(state=site), f"config: state.{said}")


@pytest.mark.parametrize("site", [
    *[{"bucket": bucket, **STORE} for bucket in (
        "b", "https://b", "s3://", "s3://B", "s3://bb/", "s3://bb//x",
        "s3://bb/../x", "s3://bb/.", "s3://bb/a b", "s3://bb?x")],
    *[{"bucket": "s3://bb", "endpoint": endpoint} for endpoint in (
        "http://store.example", "http://127.0.0.1:9000", "store.example",
        "https://store.example/", "https://me:pw@store.example")]])
def test_a_bucket_and_an_endpoint_of_another_form_are_refused(site):
    for config in (docs(**site), docs(state=site)):
        errors, _ = git_docs._validate_docs(".", config)
        assert len(errors) == 1 and "expected text that matches ^" in errors[0]


LINE = "expected text that matches ^[^\\n\\r]*[^\\s][^\\n\\r]*$ (A line of text)"
STEP = {"label": "Change", "text": "It opens."}


@pytest.mark.parametrize("config,expected", [
    ([], "config: expected object, got []"),
    (docs(extra=1), "config: unknown field extra (allowed: title, "
     "intro, flow, packages, license, out, branch, bucket, endpoint, "
     "directory, links, host, "
     "state)"),
    (without("title"), "config: title is missing"),
    (docs(title=""), f'config: title: {LINE}, got ""'),
    (docs(title=3), "config: title: expected string, got 3"),
    *[(docs(intro=value), f"config: intro: {LINE}, got {said}")
      for value, said in ((" ", '" "'), ("a\nb", r'"a\nb"'),
                          ("a\rb", r'"a\rb"'))],
    (docs(flow=[]), "config: flow: expected at least 1 item, got []"),
    (docs(flow=[STEP, "x"]), 'config: flow[1]: expected object, got "x"'),
    (docs(flow=[{**STEP, "icon": "x"}]),
     "config: flow[0]: unknown field icon (allowed: label, text)"),
    (without("packages"), "config: packages is missing"),
    (docs(packages=[]), "config: packages: expected at least 1 item, got []"),
    (docs(license=""),
     'config: license: expected at least 1 character, got ""'),
    (docs(license="none"), "config: license: none is not a file in the "
     "repository"),
    (docs(license="../LICENSE"), "config: license: ../LICENSE contains a "
     "'..' segment"),
    (docs(license="/LICENSE"), "config: license: /LICENSE is an absolute "
     "path; use a path relative to the repository root"),
    (docs(out=1), "config: out: expected string, got 1"),
    (docs(branch=""), 'config: branch: expected at least 1 character, got ""'),
    (docs(out="."), "config: out cannot be the repository's root"),
    (docs(out="../site"), "config: out: ../site contains a '..' segment"),
    (docs(state=[]), "config: state: expected object, got []"),
    (docs(state={"host": "x"}), "config: state: unknown field host "
     "(allowed: tools, out, branch, bucket, "
     "endpoint, directory, links)"),
    (docs(directory="../x"), "config: directory: ../x contains a '..' "
     "segment"),
    (docs(state={"directory": "/x"}), "config: state.directory: /x is an "
     "absolute path"),
    (docs(directory="a/.git"), "config: directory: git keeps no file below "
     ".git"),
    (docs(links=[{"label": "a"}]), "config: links[0]: url is missing"),
    (docs(state={"links": [{"label": "a", "url": "a b"}]}),
     "config: state.links[0].url: expected text that matches"),
    (docs(state={"tools": [{"name": "a"}]}),
     "config: state.tools[0]: command is missing"),
    (docs(state={"tools": [{"name": "a", "command": ["ci/none.sh"]}]}),
     "config: state.tools[0].command: ci/none.sh is not a file in the "
     "repository"),
    (docs(state={"tools": [{"name": "a", "command": ["sh"]}] * 2}),
     "config: state.tools[1]: another tool is named a"),
    (docs(state={"out": "."}),
     "config: state.out cannot be the repository's root"),
    (docs(state={"out": "../x"}),
     "config: state.out: ../x contains a '..' segment"),
    (docs(state={"out": "./_site"}),
     "config: state.out cannot be _site, which is out"),
    (docs(out="_state", state={}),
     "config: state.out cannot be _state, which is out"),
])
def test_refused(repo, config, expected):
    refused(repo, config, expected)


@pytest.mark.parametrize("fields,expected", [
    ({"jobs": "a"}, ": unknown field jobs (allowed: name, summary, "
     "version_file, schemas, commands, documents)"),
    *[({"name": value}, ".name: expected text that matches "
       f"^[A-Za-z0-9][A-Za-z0-9._-]*$ (A name), got {json.dumps(value)}")
      for value in ("", "a b", "../a", ".a", "a\n")],
    ({"version_file": 3}, ".version_file: expected string, got 3"),
    ({"schemas": "a"}, '.schemas: expected array, got "a"'),
    ({"schemas": [""]}, '.schemas[0]: expected at least 1 character, got ""'),
    ({"documents": ["a", "a"]},
     '.documents[1]: "a" is there already, at [0]'),
    ({"commands": [[]]}, ".commands[0]: expected at least 1 item, got []"),
    ({"commands": [["ci/a.sh", 1]]}, ".commands[0][1]: expected string, got 1"),
    ({"version_file": "none"}, ".version_file: none is not a file in the "
     "repository"),
    ({"schemas": ["/abs"]}, ".schemas[0]: /abs is an absolute path; use a path "
     "relative to the repository root"),
    ({"documents": ["../a.md"]}, ".documents[0]: ../a.md contains a '..' "
     "segment"),
    ({"documents": ["ci"]}, ".documents[0]: ci is not a file in the "
     "repository"),
    ({"documents": ["notes.txt", "./notes.txt"]},
     ".documents[1]: ./notes.txt is named twice"),
    ({"commands": [["ci/none.sh"]]}, ".commands[0]: ci/none.sh is not a file in "
     "the repository"),
    ({"commands": [["../x.sh"]]}, ".commands[0]: ../x.sh contains a '..' "
     "segment"),
    ({"commands": [["/bin/sh"]]}, ".commands[0]: /bin/sh is an absolute path; "
     "use a path relative to the repository root"),
    ({"commands": [["./notes.txt"]]}, ".commands[0]: ./notes.txt is not "
     "executable (chmod +x it)"),
    # a file at the root is no command on the path
    ({"commands": [["notes.txt"]]}, ".commands[0]: notes.txt is not a command on "
     "the path (a file of the repository is named with a slash: ./name)"),
])
def test_a_package_refused(repo, fields, expected):
    repo.write("notes.txt")
    repo.write("ci/a.sh")
    repo.config(docs(packages=[package(), package(name="b", **{
        k: v for k, v in fields.items() if k != "name"})
        if "name" not in fields else package(**fields)]))
    result = repo.run("build")
    assert (result.returncode, result.stdout) == (2, "")
    assert result.stderr == f"config: packages[1]{expected}\n"


def test_every_problem_is_said(repo):
    """What the schema says of the whole config, then, when it allows it, the
    rest."""
    repo.config(docs(packages=[{}, 3, package()], branch="a b"))
    where = "config: packages"
    assert repo.run("build").stderr.splitlines() == [
        f"{where}[0]: name is missing", f"{where}[0]: summary is missing",
        f"{where}[1]: expected object, got 3"]
    repo.config(docs(packages=[package(), package(documents=["none.md"])],
                     branch="a b"))
    assert repo.run("build").stderr.splitlines() == [
        f"{where}[1].documents[0]: none.md is not a file in the repository",
        f"{where}[1]: another package is named tool",
        "config: branch must be a branch name git takes"]


def test_a_config_that_cannot_be_read(repo, tmp_path):
    result = repo.run("build")
    assert result.returncode == 2
    assert result.stderr == (
        f"config: cannot read {repo.path}/.vendored/configs/git-docs.json: "
        "No such file or directory\n")
    repo.write(".vendored/configs/git-docs.json", "{")
    assert "is not valid JSON" in repo.run("build").stderr
    config = repo.path / ".vendored/configs/git-docs.json"
    config.write_bytes(b'{"title": "caf\xe9"}')
    result = repo.run("build")
    assert (result.returncode, result.stderr) == (
        2, f"config: {config} is not UTF-8 text\n")
    other = tmp_path / "other.json"
    other.write_text("[]")
    result = repo.run("publish", "--config", str(other))
    assert result.returncode == 2
    assert "config: expected object, got []" in result.stderr


def test_outside_a_repository(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert git_docs.main(["build"]) == 2
    assert capsys.readouterr().err.startswith(
        "git-docs: not inside a git repository: ")
