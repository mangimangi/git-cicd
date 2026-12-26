"""The config, .vendored/configs/git-docs.json: what it may say, and one line
for every problem."""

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
    repo.config(docs(out="build/site", intro="Tools under `.vendored/`.",
                     flow=flow, branch="site/v1.x", host="github.com",
                     packages=[full]))
    assert git_docs.load_config(str(repo.path)) == {
        "title": "My tools", "intro": "Tools under `.vendored/`.",
        "flow": flow, "packages": [full], "out": "build/site",
        "branch": "site/v1.x", "host": "github.com"}


def test_the_defaults(repo):
    repo.config(docs())
    assert git_docs.load_config(str(repo.path)) == {
        "title": "My tools", "intro": None, "flow": [],
        "packages": [package(version_file=None, schemas=[], commands=[],
                             documents=[])],
        "out": "_site", "branch": "gh-pages", "host": None}


STEP = {"label": "Change", "text": "It opens."}


@pytest.mark.parametrize("fields,expected", [
    *[({"intro": value}, ["intro must be a non-empty line of text"])
      for value in ("", " ", "a\nb", "a\rb", None, 3)],
    *[({"flow": value}, ["flow must be a non-empty array of steps (each an "
                         "object with label and text)"])
      for value in ([], {}, "Change", None)],
    ({"flow": [STEP, "x"]}, ["flow 2 must be an object (label, text)"]),
    ({"flow": [STEP, {"label": "Run"}]},
     ["flow 2: missing required field text"]),
    ({"flow": [{"text": "It opens."}]},
     ["flow 1: missing required field label"]),
    ({"flow": [{**STEP, "icon": "x"}]},
     ["flow 1: unknown field icon (allowed: label, text)"]),
    ({"flow": [{"label": "", "text": "a\nb"}]},
     ["flow 1: label must be a non-empty line of text",
      "flow 1: text must be a non-empty line of text"]),
    ({"intro": "", "flow": [{}]},
     ["intro must be a non-empty line of text",
      "flow 1: missing required field label",
      "flow 1: missing required field text"]),
])
def test_intro_and_flow_refused(repo, fields, expected):
    """One line per problem, naming the field."""
    repo.config(docs(**fields))
    result = repo.run("build")
    assert result.returncode == 2
    assert result.stderr.splitlines() == [f"config: {e}" for e in expected]


@pytest.mark.parametrize("branch", [
    "", None, 3, ["a"], "a b", "a..b", "-f", "HEAD", "a:b", "@{-1}", "a.lock",
    "a/", "a\nb", "a\0b", "\ud800"])
def test_branch_refused(repo, branch):
    refused(repo, docs(branch=branch), "config: branch must be a "
            "branch name git takes (the branch publish pushes the site "
            "to; default gh-pages)")


@pytest.mark.parametrize("config,expected", [
    ([], "config: the top level must be an object (title, intro, flow, "
     "packages, out, branch, host)"),
    (docs(extra=1), "config: unknown field extra (allowed: title, "
     "intro, flow, packages, out, branch, host)"),
    (without("title"), "config: missing required field title"),
    (docs(title=""), "config: title must be a non-empty line of text"),
    (docs(title="a\nb"), "config: title must be a non-empty line"),
    (docs(title=3), "config: title must be a non-empty line"),
    (without("packages"), "config: missing required field packages"),
    *[(docs(packages=value), "config: packages must be a non-empty array of "
       "packages (each an object: name, summary, version_file, schemas, "
       "commands, documents)") for value in ([], {}, "tool", None)],
    # what git-docs 0.3 took
    (docs(contracts=["a/contract.json"]), "config: unknown field contracts"),
    (docs(out=1), "config: out must be a repository path"),
    (docs(out="."), "config: out cannot be the repository's root"),
    (docs(out="../site"), "config: out: ../site contains a '..' segment"),
])
def test_refused(repo, config, expected):
    refused(repo, config, expected)


@pytest.mark.parametrize("fields,expected", [
    ({"jobs": "a"}, "unknown field jobs (allowed: name, summary, "
     "version_file, schemas, commands, documents)"),
    *[({"name": value}, "name must be letters, digits, ., - and _, the first "
       "a letter or a digit") for value in ("", "a b", "../a", ".a", "a\n", 3,
                                            None)],
    *[({"summary": value}, "summary must be a non-empty line of text")
      for value in ("", "a\nb", 3)],
    ({"version_file": 3}, "version_file must be a repository path"),
    ({"version_file": "none"}, "version_file: none is not a file in the "
     "repository"),
    *[({key: value}, f"{key} must be an array of repository paths")
      for key in ("schemas", "documents") for value in ("a", [3], None, {})],
    ({"schemas": [""]}, "schemas 1: empty path"),
    ({"schemas": ["/abs"]}, "schemas 1: /abs is an absolute path; use a path "
     "relative to the repository root"),
    ({"documents": ["../a.md"]}, "documents 1: ../a.md contains a '..' "
     "segment"),
    ({"documents": ["ci"]}, "documents 1: ci is not a file in the "
     "repository"),
    ({"documents": ["notes.txt", "./notes.txt"]},
     "documents 2: ./notes.txt is named twice"),
    ({"commands": "a"}, "commands must be an array of commands (each an array "
     "of a program and its fixed arguments)"),
    *[({"commands": [value]}, "command 1 must be a non-empty array of "
       "strings: a program and its fixed arguments")
      for value in ("ci/a.sh", [], [""], ["ci/a.sh", 1], 1)],
    ({"commands": [["ci/none.sh"]]}, "command 1: ci/none.sh is not a file in "
     "the repository"),
    ({"commands": [["../x.sh"]]}, "command 1: ../x.sh contains a '..' "
     "segment"),
    ({"commands": [["/bin/sh"]]}, "command 1: /bin/sh is an absolute path; "
     "use a path relative to the repository root"),
    ({"commands": [["./notes.txt"]]}, "command 1: ./notes.txt is not "
     "executable (chmod +x it)"),
    # a file at the root is no command on the path
    ({"commands": [["notes.txt"]]}, "command 1: notes.txt is not a command on "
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
    assert result.stderr == f"config: package 2: {expected}\n"


def test_every_problem_of_every_package_is_said(repo):
    repo.config(docs(packages=[{}, 3, package(), package(summary="")]))
    where = "config: package"
    assert repo.run("build").stderr.splitlines() == [
        f"{where} 1: missing required field name",
        f"{where} 1: missing required field summary",
        f"{where} 2 must be an object (name, summary, version_file, schemas, "
        "commands, documents)",
        f"{where} 4: summary must be a non-empty line of text",
        f"{where} 4: another package is named tool"]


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
    assert "config: the top level must be an object" in result.stderr


def test_outside_a_repository(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert git_docs.main(["build"]) == 2
    assert capsys.readouterr().err.startswith(
        "git-docs: not inside a git repository: ")
