"""The config, .vendored/configs/git-docs.json: what it may say, and one line
for every problem."""

import json

import pytest

from tests.conftest import ROOT, git_docs


def docs(**fields):
    return {"title": "My tools", "contracts": ["a/contract.json"], **fields}


def refused(repo, config, expected):
    repo.config(config)
    result = repo.run("build")
    assert result.returncode == 2
    assert expected in result.stderr, result.stderr
    assert result.stdout == ""


def without(*names):
    return {k: v for k, v in docs().items() if k not in names}


def test_a_full_config(repo):
    repo.script("ci/pages.sh")
    flow = [{"label": "Change", "text": "A pull request opens."},
            {"label": "Verdict", "text": "One status."}]
    repo.config(docs(out="build/site", intro="Tools under `.vendored/`.",
                     flow=flow, branch="site/v1.x", _vendor={"repo": "x"},
                     steps=["ci/pages.sh", ["ci/pages.sh", "--x"]]))
    assert git_docs.load_config(str(repo.path)) == {
        "title": "My tools", "intro": "Tools under `.vendored/`.",
        "flow": flow, "contracts": ["a/contract.json"], "out": "build/site",
        "steps": [["ci/pages.sh"], ["ci/pages.sh", "--x"]],
        "branch": "site/v1.x"}


def test_the_defaults(repo):
    repo.config(docs())
    assert git_docs.load_config(str(repo.path)) == {
        "title": "My tools", "intro": None, "flow": [],
        "contracts": ["a/contract.json"], "out": "_site", "steps": [],
        "branch": "gh-pages"}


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
     "contracts, out, steps, branch)"),
    (docs(extra=1), "config: unknown field extra (allowed: title, "
     "intro, flow, contracts, out, steps, branch)"),
    (without("title"), "config: missing required field title"),
    (docs(title=""), "config: title must be a non-empty line of text"),
    (docs(title="a\nb"), "config: title must be a non-empty line"),
    (docs(title=3), "config: title must be a non-empty line"),
    (without("contracts"), "config: missing required field contracts"),
    (docs(contracts=[]), "config: contracts must be a non-empty array "
     "of repository paths to contract.json files"),
    (docs(contracts="a/contract.json"), "contracts must be a non-empty"),
    (docs(contracts=[""]), "config: contract 1: empty path"),
    (docs(contracts=["/abs/contract.json"]),
     "config: contract 1: /abs/contract.json is an absolute path"),
    (docs(contracts=["../x/contract.json"]),
     "config: contract 1: ../x/contract.json contains a '..' segment"),
    (docs(contracts=["a/contract.json", "./a/contract.json"]),
     "config: contract 2: ./a/contract.json is named twice"),
    (docs(out=1), "config: out must be a repository path"),
    (docs(out="."), "config: out cannot be the repository's root"),
    (docs(out="../site"), "config: out: ../site contains a '..' segment"),
    (docs(steps="ci/pages.sh"), "config: steps must be an array"),
    (docs(steps=["ci/missing.sh"]), "config: step 1: ci/missing.sh is "
     "not a file in the repository"),
    (docs(steps=["../x.sh"]), "config: step 1: ../x.sh contains a '..'"),
    (docs(steps=["notes.txt"]), "config: step 1: notes.txt is not "
     "executable (chmod +x it)"),
    (docs(steps=["ci/pages.sh --x"]), "config: step 1: 'ci/pages.sh "
     "--x' contains whitespace"),
    (docs(steps=[[]]), "config: step 1: empty array"),
    (docs(steps=[["ci/pages.sh", 1]]), "config: step 1: every element of an "
     "array step must be a string"),
    (docs(steps=[1]), "config: step 1: a step must be a file (string) or an "
     "array"),
])
def test_refused(repo, config, expected):
    repo.write("notes.txt")
    refused(repo, config, expected)


def test_a_config_that_cannot_be_read(repo, tmp_path):
    result = repo.run("build")
    assert result.returncode == 2
    assert result.stderr == (
        f"config: cannot read {repo.path}/.vendored/configs/git-docs.json: "
        "No such file or directory\n")
    repo.write(".vendored/configs/git-docs.json", "{")
    assert "is not valid JSON" in repo.run("build").stderr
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


def test_the_schema_and_the_template_name_the_fields_the_tool_reads():
    fields = json.loads(
        (ROOT / "templates/config.schema").read_text())["fields"]
    assert set(fields) == set(git_docs.DOCS_FIELDS)
    required = {k for k, f in fields.items() if f["required"]}
    assert required == {"title", "contracts"}
    template = json.loads((ROOT / "templates/config.json").read_text())
    assert set(template) == required | {"_vendor"}
    assert fields["out"]["default"] == git_docs.DEFAULT_DOCS_OUT
    assert fields["branch"]["default"] == git_docs.DEFAULT_DOCS_BRANCH
