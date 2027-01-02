"""templates/config.schema and the tool agree on what the tool's code adds to
the schema it reads: the code refuses nothing the schema allows, and a default
the schema declares is the tool's. The cases are made from the schema
(ci/pytest-plugins/schema_cases.py)."""

import copy
import json
import os

import jsonschema
import pytest
import schema_cases

from tests.conftest import ROOT, git_docs

SCHEMA = json.loads((ROOT / "templates/config.schema").read_text())
PLACES = schema_cases.places(SCHEMA)
OBJECTS = [p for p in PLACES if "properties" in p.node]


def by_pointer(place):
    return place.pointer


@pytest.fixture(autouse=True)
def files(repo, monkeypatch):
    """The files and programs the cases name."""
    defs = SCHEMA["$defs"]
    repo.script(defs["command"]["examples"][0][0])
    schemas, = defs["package"]["properties"]["schemas"]["examples"]
    for path in (*defs["file"]["examples"], *schemas, "other", "x"):
        repo.write(path)
    # what a string without an example is given, as a command
    repo.script("bin/x")
    monkeypatch.setenv("PATH", str(repo.path / "bin") + os.pathsep
                       + os.environ["PATH"])


def outcome(config):
    """What the tool makes of a config: the config as it runs with it, or the
    errors it refuses it with. bucket and endpoint need each other, which no
    schema of ours can say, so the other is added."""
    config = copy.deepcopy(config)
    for site in (config, config.get("state", {})):
        for key, other in (("bucket", "endpoint"), ("endpoint", "bucket")):
            if key in site:
                site.setdefault(other, schema_cases.minimal(
                    SCHEMA, {"$ref": f"#/$defs/{other}"}))
    errors, docs = git_docs._validate_docs(".", config)
    return errors or docs


def accepts(config):
    return isinstance(outcome(config), dict)


def test_the_schema_is_a_json_schema():
    jsonschema.Draft202012Validator.check_schema(SCHEMA)
    assert accepts(schema_cases.minimal(SCHEMA, SCHEMA))


def test_the_template_is_the_least_config():
    """What is not required is left out. The installer's user names the title and the packages."""
    template = json.loads((ROOT / "templates/config.json").read_text())
    assert set(template) == set(SCHEMA["required"])


@pytest.mark.parametrize("place", PLACES, ids=by_pointer)
def test_what_the_schema_allows_is_accepted(place):
    for value in schema_cases.allowed(SCHEMA, place.node):
        config = place.put(value)
        jsonschema.validate(config, SCHEMA)
        assert accepts(config), (value, outcome(config))


DEFAULTS = [(p, key) for p in OBJECTS for key, spec in
            p.node["properties"].items()
            if "default" in schema_cases.resolve(SCHEMA, spec)]


@pytest.mark.parametrize("place,key", DEFAULTS,
                         ids=[key for _, key in DEFAULTS])
def test_a_declared_default_is_the_tools(place, key):
    """The key left out and the key at its default give the same, and some
    other value does not."""
    spec = schema_cases.resolve(SCHEMA, place.node["properties"][key])
    least = schema_cases.minimal(SCHEMA, place.node)
    without = outcome(place.put(least))
    assert outcome(place.put({**least, key: spec["default"]})) == without
    assert any(outcome(place.put({**least, key: value})) != without
               for value in schema_cases.others(SCHEMA, spec))


JUNK = ["", " ", "a\nb", [], [""], ["x", "x"], [[]], {}, {"": {}}, {"x": 1},
        0, True, None]
