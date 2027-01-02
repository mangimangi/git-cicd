"""`git-semver state`: the config and each component's version, as files for the
state site. That git-docs accepts them is tested in
ci/tests/test_package_states.py."""

import json
import sys
from pathlib import Path

import pytest

import git_semver

TEMPLATES = Path(__file__).parent.parent / "templates"


@pytest.fixture
def config(tmp_repo, monkeypatch):
    """Write the repository's config. Nothing asks a host or reads a tag."""
    monkeypatch.setattr(git_semver, "run_git", None)
    monkeypatch.setattr(git_semver, "host_adapter", None)

    def write(data):
        path = tmp_repo / git_semver.CONFIG_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
    return write


def main(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["git-semver", *args])
    git_semver.main()


def handed(out):
    """(the config, the records) in the directory, and nothing else."""
    assert {path.name for path in out.iterdir()} == {
        "config.json", "config.schema", "components.records",
        "components.schema", "components.view.json"}
    for name in ("config.schema", "components.schema",
                 "components.view.json"):
        assert (out / name).read_bytes() == (TEMPLATES / name).read_bytes()
    data, = (out / "components.records").iterdir()
    return json.loads((out / "config.json").read_text()), [
        json.loads(line) for line in data.read_text().splitlines()]


def test_components_and_no_root_version(tmp_repo, config, make_version_file,
                                        monkeypatch, capsys):
    held = {"release_page": False, "a": {"version_file": "a/VERSION"},
            "b": {"version_file": "b/version.txt"}}
    config(held)
    make_version_file("1.2.3", "a/VERSION")
    make_version_file("0.4.0", "b/version.txt")
    monkeypatch.chdir(tmp_repo / "a")    # the directory is from here
    main(monkeypatch, "state", "out")
    assert capsys.readouterr() == ("", "")
    written, records = handed(tmp_repo / "a/out")
    assert written == held
    assert records == [
        {"name": "a", "version": "1.2.3", "version_file": "a/VERSION"},
        {"name": "b", "version": "0.4.0", "version_file": "b/version.txt"}]
    for record in records:
        main(monkeypatch, "version", "--subdir", record["name"])
        assert capsys.readouterr().out == record["version"] + "\n"


@pytest.mark.parametrize("held, file", [
    ({}, "VERSION"), ({"version_file": "app/version"}, "app/version")])
def test_a_root_version_only(tmp_repo, config, make_version_file, monkeypatch,
                             capsys, held, file):
    config(held)
    make_version_file("3.0.1", file)
    main(monkeypatch, "state", "out")
    assert handed(tmp_repo / "out") == (held, [
        {"name": "_root", "version": "3.0.1", "version_file": file}])
    main(monkeypatch, "version")
    assert capsys.readouterr().out == "3.0.1\n"


@pytest.mark.parametrize("held, said", [
    ({"version_file": "gone"}, "Version file not found: gone"),
    ({"_a": {"version_file": "VERSION"}}, "a key"),
    ({}, "cannot write the state: file: File exists")])
def test_what_cannot_be_done_is_an_error(tmp_repo, config, monkeypatch, capsys,
                                         held, said):
    config(held)
    (tmp_repo / "file").write_text("")
    with pytest.raises(SystemExit) as stopped:
        main(monkeypatch, "state", "file")
    assert stopped.value.code == 1
    assert said in capsys.readouterr().err
