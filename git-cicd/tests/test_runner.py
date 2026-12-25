"""Tests for the top-level `runner`: the label the runner adapter (the
generated workflows) writes as runs-on of every generated runner job."""

import json
import re

import pytest

from tests.conftest import (REPO_ROOT, ROOT, WORKFLOW_TEMPLATES, git_cicd,
                            github_actions)
from tests.test_workflow import TOOL

PATHS = [".github/workflows/git-cicd-open.yml",
         ".github/workflows/git-cicd-merge.yml",
         ".github/workflows/git-cicd-cron.yml",
         ".github/workflows/git-cicd-manual-plain.yml",
         ".github/workflows/git-cicd-manual-deploy.yml"]
ERROR = ("config: runner must be a runner label (letters, digits, ., _ and "
         "-; for example ubuntu-latest) or a non-empty array of them; it is "
         "written as runs-on of every generated job")


@pytest.fixture
def tool_repo(repo):
    repo.script("ci/a.sh")
    repo.install_tool()
    return repo


def config(**top):
    data = {"jobs": {
        "plain": {"on": ["open", "merge", "cron"], "branches": ["main"],
                  "cron": "0 3 * * *", "steps": ["ci/a.sh"]},
        "deploy": {"on": ["open", "merge", "cron"], "branches": ["main"],
                   "cron": "0 3 * * *", "steps": ["ci/a.sh"],
                   "secrets": ["CICD_WRITE_TOKEN"]}}}
    data.update(top)
    return data


def generated(repo, data):
    repo.config(data)
    result = repo.run("generate")
    assert result.returncode == 0, result.stderr
    return {p: (repo.path / p).read_text() for p in PATHS}


def runs_on(text):
    return re.findall(r"(?m)^    runs-on: (.*)$", text)


def runner_jobs(path):
    """decide, the job of its own and the report job; the manual workflow
    of the job that holds nothing is decide alone."""
    return 1 if path.endswith("-manual-plain.yml") else 3


def test_default_is_ubuntu_latest(tool_repo):
    files = generated(tool_repo, config())
    for path, text in files.items():
        assert runs_on(text) == ["ubuntu-latest"] * runner_jobs(path), path
    assert git_cicd.load_config(str(tool_repo.path))["runner"] == \
        "ubuntu-latest"


@pytest.mark.parametrize("value,written", [
    ("self-hosted", "self-hosted"),
    ("ubuntu-24.04-arm", "ubuntu-24.04-arm"),
    (["self-hosted", "linux", "x64"], "[self-hosted, linux, x64]"),
    ("1.0", "'1.0'"),
    (["on", "_x"], "['on', '_x']"),
])
def test_a_label_or_a_list_is_every_jobs_runs_on(tool_repo, value, written):
    files = generated(tool_repo, config(runner=value))
    for path, text in files.items():
        assert runs_on(text) == [written] * runner_jobs(path), path
        assert "__RUNNER__" not in text
    assert tool_repo.run("verify").returncode == 0


INVALID = ["${{ vars.RUNNER }}", "ubuntu\nlatest", "", 3, {"a": "b"},
           ["ok", 3], [], ["${{ x }}"], ["ok", ""], True, None, "a b",
           "a:b"]


@pytest.mark.parametrize("value", INVALID)
def test_an_invalid_runner_is_a_config_error_naming_it(tool_repo, value):
    tool_repo.config(config(runner=value))
    result = tool_repo.run("validate")
    assert result.returncode == 2
    assert ERROR in result.stderr
    result = tool_repo.run("generate")
    assert result.returncode == 2
    assert not (tool_repo.path / PATHS[0]).exists()


def schema_accepts(field, value):
    """The checks templates/config.schema states for a field, applied to a
    value (the shape the schema file uses: type, pattern, items,
    min_items)."""
    types = field["type"] if isinstance(field["type"], list) \
        else [field["type"]]
    if isinstance(value, str) and "string" in types:
        return re.search(field["pattern"], value) is not None and \
            "\n" not in value
    if isinstance(value, list) and "array" in types:
        items = field["items"]
        return len(value) >= field.get("min_items", 0) and all(
            isinstance(v, str) and re.search(items["pattern"], v)
            and "\n" not in v for v in value)
    return False


@pytest.mark.parametrize("value", INVALID + [
    "ubuntu-latest", "self-hosted", "1.0", ["self-hosted", "linux"]])
def test_the_schema_accepts_what_validate_accepts(tool_repo, value):
    schema = json.loads((ROOT / "templates" / "config.schema").read_text())
    field = schema["fields"]["runner"]
    assert field["default"] == github_actions.DEFAULT_RUNNER
    tool_repo.config(config(runner=value))
    valid = tool_repo.run("validate").returncode == 0
    assert schema_accepts(field, value) is valid, value


def test_verify_fails_with_the_command_when_the_runner_changes(tool_repo):
    generated(tool_repo, config())
    tool_repo.config(config(runner="self-hosted"))
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert "-    runs-on: ubuntu-latest" in result.stdout
    assert "+    runs-on: self-hosted" in result.stdout
    assert f"run: {TOOL} generate" in result.stdout
    assert tool_repo.run("generate").returncode == 0
    assert tool_repo.run("verify").returncode == 0


def test_every_template_job_runs_on_the_runner():
    for template in sorted(WORKFLOW_TEMPLATES.glob("*.yml")):
        text = template.read_text()
        jobs = re.findall(r"(?m)^  [a-z-]+:\n", text.split("\njobs:\n", 1)[1])
        assert runs_on(text) == ["__RUNNER__"] * len(jobs), template
        assert "ubuntu-latest" not in text.split("\njobs:\n", 1)[1]


@pytest.mark.installed_tools
def test_this_repository_runs_on_the_default():
    config = git_cicd.load_config(str(REPO_ROOT))
    assert config["runner"] == "ubuntu-latest"
    for path in github_actions.generated_paths(config):
        text = (REPO_ROOT / path).read_text()
        assert set(runs_on(text)) == {"ubuntu-latest"}, path
