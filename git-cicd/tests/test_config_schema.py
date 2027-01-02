"""templates/config.schema and the tool agree on what the tool's code adds to
the schema it reads: the code refuses nothing the schema allows, and a default
the schema declares is the tool's. The cases are made from the schema
(ci/pytest-plugins/schema_cases.py)."""

import json

import jsonschema
import pytest
import schema_cases

from tests.conftest import ROOT, git_cicd

SCHEMA = json.loads((ROOT / "templates/config.schema").read_text())
PLACES = schema_cases.places(SCHEMA)
OBJECTS = [p for p in PLACES if "properties" in p.node]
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
    literal branches, a secret a line or a check can do without is a declared one, a job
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
        for key in ("secrets_optional", "secrets_optional_locally"):
            if key in job:
                job.setdefault("secrets", job[key])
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


DEFAULTS = [(p, key) for p in OBJECTS for key, spec in
            p.node["properties"].items()
            if "default" in schema_cases.resolve(SCHEMA, spec)]


@pytest.mark.parametrize("place,key", DEFAULTS,
                         ids=[f"{p.pointer}: {key}" for p, key in DEFAULTS])
def test_a_declared_default_is_the_tools(files, place, key):
    """The key left out and the key at its default give the same, and some
    other value does not."""
    # a job that asks for all a limit can allow, so that a limit shows
    include(files, secrets=["CICD_WRITE_TOKEN"])
    spec = schema_cases.resolve(SCHEMA, place.node["properties"][key])
    least = schema_cases.minimal(SCHEMA, place.node)
    without = outcome(place.put(least))
    assert outcome(place.put({**least, key: spec["default"]})) == without
    assert any(outcome(place.put({**least, key: value})) != without
               for value in schema_cases.others(SCHEMA, spec))


JUNK = ["", " ", "x y", "${{ x }}", [], [""], ["x", "x"], [[]], {}, {"": {}},
        {"x": 1}, 0, 1, True, None]
