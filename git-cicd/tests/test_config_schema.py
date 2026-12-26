"""templates/config.schema and the tool agree, in both directions: every key,
value and default the schema declares is the tool's, and the tool takes no key
or value the schema lacks. The cases are made from the schema
(ci/pytest-plugins/schema_cases.py)."""

import json

import jsonschema
import pytest
import schema_cases

from tests.conftest import ROOT, git_cicd

SCHEMA = json.loads((ROOT / "templates/config.schema").read_text())
PLACES = schema_cases.places(SCHEMA)
OBJECTS = [p for p in PLACES if "properties" in p.node]
WORDS = schema_cases.words(
    ROOT / "git-cicd", ROOT / "runners/github-actions.py")
LINE = SCHEMA["$defs"]["include_line"]["properties"]["path"]["examples"][0]
JOB = SCHEMA["$defs"]["job_name"]["examples"][0]
SCRIPT = SCHEMA["$defs"]["script"]["examples"][0]


def by_pointer(place):
    return place.pointer


@pytest.fixture(autouse=True)
def files(repo):
    """The script and the included file the schema's examples name."""
    repo.script(SCRIPT)
    repo.script("x")  # what a string without an example is given
    include(repo)
    return repo


def include(repo, **fields):
    """The included file, with a job on a schedule, so that a limit can
    change all it may."""
    repo.write(LINE, json.dumps({"jobs": {JOB: {
        "on": ["cron"], "cron": "0 6 * * 1", "branches": ["main"],
        "steps": [SCRIPT], **fields}}}))


def complete(config):
    """The config with what a rule between two fields asks for, which the
    schema says in a description: a schedule goes with cron in on and with
    literal branches, a secret a check can do without is a declared one, a job
    nobody may start by hand has a trigger."""
    if not isinstance(config, dict):
        return config
    jobs = config.get("jobs")
    for job in jobs.values() if isinstance(jobs, dict) else []:
        if not isinstance(job, dict):
            continue
        if "cron" in job:
            job.setdefault("on", ["cron"])
        if job.get("manual") is False:
            job.setdefault("on", ["open"])
        if job.get("on") == ["cron"]:
            job.setdefault("cron", "0 6 * * 1")
            job["branches"] = ["main"]
        if "secrets_optional_locally" in job:
            job.setdefault("secrets", job["secrets_optional_locally"])
    lines = config.get("include")
    for line in lines if isinstance(lines, list) else []:
        taken = line.get("jobs") if isinstance(line, dict) else None
        for limit in taken.values() if isinstance(taken, dict) else []:
            if isinstance(limit, dict) and "branches" in limit:
                limit.setdefault("on", ["open"])
    return config


def outcome(config):
    """What the tool makes of a config: the config as it runs with it, or the
    errors it refuses it with."""
    # a copy: complete() must not change what a place's function holds
    config = complete(json.loads(json.dumps(config)))
    try:
        return git_cicd.validate_config(config, ".")
    except git_cicd.ConfigError as e:
        return e.errors


def accepts(config):
    return isinstance(outcome(config), dict)


def test_the_schema_is_a_json_schema():
    jsonschema.Draft202012Validator.check_schema(SCHEMA)
    assert accepts(schema_cases.minimal(SCHEMA, SCHEMA))


@pytest.mark.parametrize("place", PLACES, ids=by_pointer)
def test_what_the_schema_allows_is_accepted(place):
    for value in schema_cases.allowed(SCHEMA, place.node):
        config = place.put(value)
        jsonschema.validate(config, SCHEMA)
        assert accepts(config), (value, outcome(config))


@pytest.mark.parametrize("place", OBJECTS, ids=by_pointer)
def test_a_key_the_schema_lacks_is_refused(place):
    """Every word of the tool's source is tried, so a key the tool reads and
    the schema lacks is found without anyone listing it."""
    assert place.node["additionalProperties"] is False
    least = schema_cases.minimal(SCHEMA, place.node)
    taken = [word for word in [*WORDS, "not_a_key"]
             if word not in place.node["properties"]
             and accepts(place.put({**least, word: least.get(word, "x")}))]
    assert taken == []


CLOSED = [p for p in PLACES if schema_cases.choices(p.node)]


@pytest.mark.parametrize("place", CLOSED, ids=by_pointer)
def test_a_value_the_schema_lacks_is_refused(place):
    taken = [word for word in [*WORDS, "not_a_value"]
             if word not in schema_cases.choices(place.node)
             and accepts(place.put(word))]
    assert taken == []


DEFAULTS = [(p, key) for p in OBJECTS for key, spec in
            p.node["properties"].items()
            if "default" in schema_cases.resolve(SCHEMA, spec)]


@pytest.mark.parametrize("place,key", DEFAULTS,
                         ids=[f"{p.pointer}: {key}" for p, key in DEFAULTS])
def test_a_declared_default_is_the_tools(files, place, key):
    """The key left out and the key at its default give the same, and some
    other value does not."""
    # a job that asks for all a limit can allow, so that a limit shows
    include(files, secrets=["CICD_WRITE_TOKEN"],
            permissions={"packages": "read"})
    spec = schema_cases.resolve(SCHEMA, place.node["properties"][key])
    least = schema_cases.minimal(SCHEMA, place.node)
    without = outcome(place.put(least))
    assert outcome(place.put({**least, key: spec["default"]})) == without
    assert any(outcome(place.put({**least, key: value})) != without
               for value in schema_cases.others(SCHEMA, spec))


JUNK = ["", " ", "x y", "${{ x }}", [], [""], ["x", "x"], [[]], {}, {"": {}},
        {"x": 1}, 0, 1, True, None]


@pytest.mark.parametrize("place", PLACES, ids=by_pointer)
def test_what_the_schema_refuses_the_tool_refuses(place):
    """The schema is nowhere stricter than the tool: a wrong type, an empty
    list, a name out of its pattern, a missing required key."""
    schema = jsonschema.Draft202012Validator(SCHEMA)
    node = place.node
    values = JUNK + [{k: v for k, v in
                      schema_cases.minimal(SCHEMA, node).items() if k != key}
                     for key in node.get("required", [])]
    values += [[item, item] for item in [
        schema_cases.minimal(SCHEMA, node["items"])]] if "items" in node \
        else []
    taken = [value for value in values
             if not schema.is_valid(place.put(value))
             and accepts(place.put(value))]
    assert taken == []
