"""templates/config.schema and the tool agree, in both directions: every key,
value and default the schema declares is the tool's, and the tool takes no key
the schema lacks. The cases are made from the schema
(ci/pytest-plugins/schema_cases.py)."""

import json

import pytest
import schema_cases

import git_semver
from tests.conftest import ROOT

SCHEMA = json.loads((ROOT / "templates" / "config.schema").read_text())
PLACES = schema_cases.places(SCHEMA)
OBJECTS = [p for p in PLACES if "properties" in p.node]
WORDS = schema_cases.words(ROOT / "git-semver")


def by_pointer(place):
    return place.pointer


def load(config):
    path = git_semver.Path("config.json")
    path.write_text(json.dumps(config))
    return git_semver.load_config(path)


def accepts(config):
    try:
        load(config)
    except git_semver.SemverError:
        return False
    return True


@pytest.fixture(autouse=True)
def files(tmp_path, monkeypatch):
    """The files the cases name, each holding a version."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(git_semver, "get_latest_tag_version",
                        lambda subdir=None: None)


def reads(config):
    """What the tool does with a config: of each component a bump of its
    version, to files written anew, and whether a change to a file needs one;
    and what the root's own settings decide."""
    config = load(config)
    seen = [git_semver.resolve_fix_mode(None, config),
            git_semver.wants_release_page(config),
            git_semver.stated_default_branch(config)]
    for name, part in git_semver.get_components(config):
        written = {}
        for path in ("VERSION", "frontend/VERSION", "other", "x", "a-name", "CHANGELOG.md",
                     "CHANGES.md", "frontend/CHANGELOG.md"):
            git_semver.Path(path).parent.mkdir(exist_ok=True)
            git_semver.Path(path).write_text("0.1.0")
            written[path] = None
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(git_semver, "get_commits_since_tag",
                          lambda subdir=None: ["chore: a", "x b", "c"])
            git_semver.bump_component(config, name)
        for path in written:
            written[path] = git_semver.Path(path).read_text()
        _, lines, _ = git_semver.check_bump_component(
            [], "HEAD", "HEAD", part, name)
        seen.append((name, written, lines,
                     git_semver.bump_written_paths(config, name)))
    return seen


def test_the_shipped_config_holds_what_the_schema_declares():
    template = json.loads((ROOT / "templates" / "config.json").read_text())
    assert set(template) <= set(SCHEMA["properties"])
    assert accepts(template)


@pytest.mark.parametrize("place", PLACES, ids=by_pointer)
def test_what_the_schema_allows_is_accepted(place):
    for value in schema_cases.allowed(SCHEMA, place.node):
        assert accepts(place.put(value)), value
        reads(place.put(value))


@pytest.mark.parametrize("place", OBJECTS, ids=by_pointer)
def test_a_key_the_schema_lacks_is_refused(place):
    """Every word of the tool's source is tried, so a key the tool reads and
    the schema lacks is found without anyone listing it. At the top level a
    key that holds an object is a component, so none is given one."""
    least = schema_cases.minimal(SCHEMA, place.node)
    taken = [word for word in [*WORDS, "not_a_key", "_comment"]
             if word not in place.node["properties"]
             and accepts(place.put({**least, word: "x"}))]
    assert taken == []


def test_what_is_no_components_name_is_refused():
    component = {"version_file": "frontend/VERSION"}
    assert accepts({"frontend": component})
    assert not accepts({"_frontend": component})
    assert not accepts({"frontend": {}})


DEFAULTS = [(p, key) for p in OBJECTS for key, spec in
            p.node["properties"].items()
            if "default" in schema_cases.resolve(SCHEMA, spec)]


@pytest.mark.parametrize("place,key", DEFAULTS,
                         ids=[f"{p.pointer}: {key}" for p, key in DEFAULTS])
def test_a_declared_default_is_the_tools(place, key):
    """The key left out and the key at its default do the same, and some
    other value does not."""
    spec = schema_cases.resolve(SCHEMA, place.node["properties"][key])
    least = schema_cases.minimal(SCHEMA, place.node)
    without = reads(place.put(least))
    assert reads(place.put({**least, key: spec["default"]})) == without
    assert any(reads(place.put({**least, key: value})) != without
               for value in schema_cases.others(SCHEMA, spec))


def test_the_error_names_every_key_and_the_remedy():
    with pytest.raises(git_semver.SemverError) as error:
        load({"_comment_files": "x", "web": {"push_bump": True},
              "changelog": {"enable": False}})
    assert str(error.value).startswith(
        "config.json: unknown keys _comment_files, changelog.enable, "
        "web.push_bump: delete or correct them.")
    with pytest.raises(git_semver.SemverError, match="unknown key bump_on: "
                       "delete or correct it"):
        load({"bump_on": "pull_request"})
