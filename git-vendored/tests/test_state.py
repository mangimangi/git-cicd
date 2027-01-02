"""`install state`: git-vendored's config and the vendors that are installed, as
files for the state site. That git-docs accepts them is tested in
ci/tests/test_package_states.py."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import copy_git_vendored, install_json, scratch_git

TEMPLATES = Path(__file__).parent.parent / "templates"


def run(script, *args, cwd):
    """A command of the installer, which finds no network and no token."""
    return subprocess.run([sys.executable, str(script), *args], cwd=cwd,
                          env={**os.environ, "GIT_ALLOW_PROTOCOL": "none"
                               if args[0] == "state" else "file"},
                          capture_output=True, text=True, timeout=120)


def handed(out):
    """(the config, the records) in the directory, and nothing else."""
    assert {path.name for path in out.iterdir()} == {
        "config.json", "config.schema", "vendors.records", "vendors.schema",
        "vendors.view.json"}
    for name in ("config.schema", "vendors.schema", "vendors.view.json"):
        assert (out / name).read_bytes() == (TEMPLATES / name).read_bytes()
    data, = (out / "vendors.records").iterdir()
    return json.loads((out / "config.json").read_text()), [
        json.loads(line) for line in data.read_text().splitlines()]


@pytest.fixture
def repository(tmp_path):
    path = tmp_path / "repository"
    path.mkdir()
    scratch_git(path, "init", "-q", "-b", "main")
    return path


def test_two_vendors_by_an_installed_copy(vendor_repo, repository, tmp_path):
    """git-vendored installed by itself, and a tool that may write outside its
    directory."""
    suite, tool = vendor_repo("suite"), vendor_repo("tool")
    copy_git_vendored(suite.path / "git-vendored")
    suite.commit("one")
    suite.tag("git-vendored/v1.0.0")
    program = ".vendored/pkg/tool/tool.sh"
    tool.write("install.json", install_json(
        ("tool.sh", program, True), registry={"allowed": ["docs/*.md"]},
        generates={"paths": ["docs/made.md"], "command": [program]}))
    tool.write("tool.sh", "#!/bin/sh\nmkdir -p docs; echo made > docs/made.md\n")
    tool.commit("one")
    tool.tag("v2.1.0")
    for address in (f"{suite.url}:git-vendored", tool.url):
        result = run(TEMPLATES / "install", address, cwd=repository)
        assert result.returncode == 0, result.stdout + result.stderr
    result = run(repository / ".vendored/install", "state",
                 str(tmp_path / "out"), cwd=repository)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    config, vendors = handed(tmp_path / "out")
    assert config == {}
    assert vendors == [
        {"name": "git-vendored", "version": "1.0.0", "repo": suite.url,
         "package": "git-vendored",
         "commit": suite.rev("git-vendored/v1.0.0"),
         "allowed": [".vendored/configs/git-vendored.json"], "generates": []},
        {"name": "tool", "version": "2.1.0", "repo": tool.url,
         "commit": tool.rev("v2.1.0"), "allowed": ["docs/*.md"],
         "generates": ["docs/made.md"]}]


@pytest.fixture
def registered(repository):
    """A vendor whose address has a credential, with no version recorded."""
    (repository / ".vendored/configs").mkdir(parents=True)
    (repository / ".vendored/manifests").mkdir()
    (repository / ".vendored/configs/tool.json").write_text("{}")
    (repository / ".vendored/manifests/tool.registry").write_text(json.dumps({
        "repo": "https://someone:s3cret@host.example/o/tool.git"}))
    return repository


def test_no_credential_is_handed_over(registered):
    (registered / ".vendored/configs/git-vendored.json").write_text(
        '{"host": "host.example"}')
    (registered / "below").mkdir()
    result = run(TEMPLATES / "install", "state", "out",
                 cwd=registered / "below")
    assert result.returncode == 0, result.stderr
    config, vendors = handed(registered / "below/out")
    assert config == {"host": "host.example"}
    assert vendors == [{
        "name": "tool", "repo": "https://host.example/o/tool.git",
        "allowed": [], "generates": []}]


def test_what_cannot_be_done_is_refused(registered, tmp_path):
    def refused(directory, cwd=registered):
        result = run(TEMPLATES / "install", "state", directory, cwd=cwd)
        assert result.returncode == 2
        return result.stderr

    config = registered / ".vendored/configs/tool.json"
    assert f"cannot write the state: {config}: File exists" in refused(
        str(config))
    (registered / ".vendored/configs/git-vendored.json").write_text("{")
    assert "git-vendored.json is not valid JSON" in refused("out")
    assert not (registered / "out").exists()
    shutil.rmtree(registered / ".git")
    assert "not inside a git repository" in refused("out")
