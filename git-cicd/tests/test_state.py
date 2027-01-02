"""`git-cicd state`: the config, the jobs it resolves to and the workspace's
policy, as files for the state site. That git-docs accepts them is tested in
ci/tests/test_package_states.py."""

import json

import pytest

import git_cicd
from tests.conftest import ROOT, Repo

CONFIG_FILES = {"config.json", "config.schema"}


def kind_files(kind):
    return {f"{kind}.records", f"{kind}.schema", f"{kind}.view.json"}


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A repository with a job of its own and one taken under a limit, and no
    way to a host or to another repository."""
    repo = Repo(tmp_path / "repo")
    for script in ("ci/setup", "ci/own", "ci/taken"):
        repo.script(script)
    repo.write("shared/jobs.json", json.dumps({"source": "tool", "jobs": {
        "taken": {"on": ["open", "cron"], "cron": "0 4 * * *",
                  "branches": ["**"], "steps": ["ci/taken"],
                  "secrets": ["ONE", "TWO"], "secrets_optional": ["TWO"]},
        "left": {"on": ["open"], "branches": ["**"], "steps": ["ci/taken"]}}}))
    repo.config({
        "needs_nothing": ["*.md"], "runner_branches": ["main", "release/*"],
        "jobs": {
            "own": {"name": "Its own", "on": ["open", "merge"],
                    "branches": ["main"], "steps": ["ci/own"],
                    "setup": "ci/setup", "manual": False},
            "by-hand": {"branches": ["main"], "steps": [["ci/own", "x"]],
                        "blocking": False, "local": False}},
        "include": [{"path": "shared/jobs.json", "jobs": {"taken": {
            "on": ["merge"], "branches": ["release/*"], "paths": ["src/**"],
            "secrets": ["ONE"]}}}]})
    monkeypatch.chdir(repo.path)
    for name in ("host_adapter", "facts_file", "Fetched", "platform_token"):
        monkeypatch.setattr(git_cicd, name, None)
    return repo


def state(tmp_path):
    """{name: the file's path} of what the command writes."""
    assert git_cicd.main(["state", str(tmp_path / "out")]) == 0
    return {path.name: path for path in (tmp_path / "out").iterdir()}


def records(files, kind):
    data, = files[f"{kind}.records"].iterdir()
    return [json.loads(line) for line in data.read_text().splitlines()]


def test_the_config_and_the_jobs_with_their_limits(repo, tmp_path, capsys):
    files = state(tmp_path)
    assert capsys.readouterr() == ("", "")
    assert set(files) == CONFIG_FILES | kind_files("jobs")
    assert json.loads(files["config.json"].read_text()) == json.loads(
        (repo.path / Repo.CONFIG).read_text())
    for name in ("config.schema", "jobs.schema", "jobs.view.json"):
        assert files[name].read_bytes() == (
            ROOT / "templates" / name).read_bytes()
    runners = {"runner_branches": ["main", "release/*"]}
    assert records(files, "jobs") == [
        {"name": "own", "title": "Its own", "on": ["open", "merge"],
         "branches": ["main"], **runners, "needs_nothing": ["*.md"],
         "scripts": ["ci/own", "ci/setup"], "secrets": [], "manual": False,
         "blocking": True, "local": True},
        {"name": "by-hand", "title": "By Hand", "on": [], "branches": ["main"],
         "scripts": ["ci/own"], "secrets": [], "manual": True,
         "blocking": False, "local": False},
        # the limit's triggers, and so no schedule; the secret it grants
        {"name": "taken", "title": "Taken", "source": "tool",
         "included_from": "shared/jobs.json", "on": ["merge"],
         "branches": ["release/*"], **runners, "paths": ["src/**"],
         "scripts": ["ci/taken"], "secrets": ["ONE"], "manual": True,
         "blocking": True, "local": True}]


def test_a_schedule_is_in_the_record(repo, tmp_path):
    config = json.loads((repo.path / Repo.CONFIG).read_text())
    config["include"][0]["jobs"]["taken"] = {
        "on": ["cron"], "branches": ["main"], "secrets": ["ONE"]}
    repo.config(config)
    taken = records(state(tmp_path), "jobs")[-1]
    assert (taken["on"], taken["cron"]) == (["cron"], "0 4 * * *")
    assert not {"paths", "needs_nothing", "runner_branches"} & set(taken)


def test_the_policy_of_a_workspace(repo, tmp_path):
    bypass = {"fact": "branch.bypass", "pattern": "main", "is": [],
              "why": "Nobody passes."}
    repo.write("git-cicd.workspace.json", json.dumps({
        "format": 1, "requirements": ["tools/*/needs.json"],
        "repositories": {"a": {"url": "https://host.example/o/a"}},
        "policy": [bypass, {**bypass, "repositories": ["a"]}]}))
    for path in ("tools/one/needs.json", "other/needs.json"):
        repo.write(path, json.dumps({
            "format": 1, "tool": "one", "requires": [
                {"fact": "access.write", "is": ["user:x"], "why": "W."}]}))
    repo.commit()
    # not tracked, so it is no file of the repository
    repo.write("tools/two/needs.json", "")
    files = state(tmp_path)
    assert set(files) == CONFIG_FILES | kind_files("jobs") | kind_files(
        "policy")
    owner = {"file": "git-cicd.workspace.json", "fact": "branch.bypass",
             "scope": "main", "expected": [], "why": "Nobody passes."}
    assert records(files, "policy") == [
        {"id": "git-cicd.workspace.json: policy[0]", **owner},
        {"id": "git-cicd.workspace.json: policy[1]", **owner,
         "repositories": ["a"]},
        {"id": "tools/one/needs.json: requires[0]",
         "file": "tools/one/needs.json", "tool": "one",
         "fact": "access.write", "expected": ["user:x"], "why": "W.",
         "exactly": False}]


@pytest.mark.parametrize("path, content, said", [
    (Repo.CONFIG, '{"jobs": {}, "job": {}}', "unknown field job"),
    ("git-cicd.workspace.json", "{}", '"format" is missing'),
    ("git-cicd.workspace.json", '{"format": 1, "repositories": {}, '
     '"requirements": ["shared/*"]}',
     "shared/jobs.json: unknown keys")])
def test_a_file_that_is_refused_fails_the_command(
        repo, tmp_path, capsys, path, content, said):
    repo.write(path, content)
    repo.commit()
    assert git_cicd.main(["state", str(tmp_path / "out")]) == 2
    assert said in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_a_directory_that_cannot_be_written_is_an_error(repo, capsys):
    assert git_cicd.main(["state", "ci/own"]) == 2
    assert capsys.readouterr().err == (
        "git-cicd: cannot write the state: ci/own: File exists\n")
