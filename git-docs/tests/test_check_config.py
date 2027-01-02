"""git-docs check-config, and the words of a schema: those the site shows are
those a config is checked against."""

import json
import subprocess
import sys

import jsonschema
import pytest
import schema_cases

from tests.conftest import SCRIPT, git_docs

CASES = schema_cases.WORD_CASES
SCHEMA = schema_cases.with_word({"type": "string"})


@pytest.fixture
def check(tmp_path):
    """Run it outside any repository, on a schema and a config that are
    written as they are when they are text."""
    def run(schema, config, *args, stdin=None):
        for name, held in (("a.schema", schema), ("c.json", config)):
            if held is not None:
                (tmp_path / name).write_text(
                    held if isinstance(held, str) else json.dumps(held))
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "check-config",
             *(args or ("a.schema", "c.json"))], cwd=tmp_path, input=stdin,
            capture_output=True, text=True)
        return result.returncode, result.stdout, result.stderr
    return run


def test_a_config_that_is_allowed(check):
    assert check(SCHEMA, {"f": "x"}) == (0, "", "")


def test_the_findings(check):
    assert check(SCHEMA, {"f": 1}) == (
        1, "c.json: f: expected string, got 1\n", "")
    assert check(SCHEMA, None, "a.schema", "-", stdin='{"f": 1}') == (
        1, "standard input: f: expected string, got 1\n", "")


def test_a_token_is_not_printed(check, monkeypatch):
    monkeypatch.setenv("CICD_READ_TOKEN", "made-up-token")
    assert check(SCHEMA, {"f": ["made-up-token"]})[1] == (
        'c.json: f: expected string, got ["***"]\n')


@pytest.mark.parametrize("schema,config,said", [
    (SCHEMA, None, "c.json: cannot read it: No such file or directory"),
    (SCHEMA, "f: x", "c.json: not valid JSON: "),
    (None, {}, "a.schema: cannot read it: No such file or directory"),
    ("{", {}, "a.schema: not valid JSON: "),
    ({}, {}, 'a.schema: not a JSON Schema (it has no "$schema")'),
    ({**SCHEMA, "allOf": []}, {"f": 1}, "a.schema: the top level: git-docs "
     "does not know allOf, so it would be neither shown nor checked"),
])
def test_what_cannot_be_checked(check, schema, config, said):
    code, out, err = check(schema, config)
    assert (code, out) == (2, "")
    line, = err.splitlines()
    assert line.startswith(said)


# ── One list of words ───────────────────────────────────────────────────────

SILENT = {"title", "description", "default", "examples"}
NODES = [case[0] for case in CASES.values()] + [
    {"description": "D.", "default": 1, "examples": [2]}]


class Asked(dict):
    """An object of a schema that notes the words it is asked for."""
    words = set()

    def get(self, key, default=None):
        self.words.add(key)
        return super().get(key, default)

    def __contains__(self, key):
        self.words.add(key)
        return super().__contains__(key)

    def __getitem__(self, key):
        self.words.add(key)
        return super().__getitem__(key)


def asked(use):
    """The words `use` asks a schema for, over all there are; the names in the
    cases are single letters."""
    Asked.words = set()
    for node in NODES:
        use(json.loads(json.dumps(schema_cases.with_word(node)),
                       object_hook=Asked))
    return {word for word in Asked.words if len(word) > 1}


def test_a_word_is_known_to_the_site_and_the_check_or_to_neither():
    common = git_docs.common
    words = set(common.SCHEMA_WORDS)
    assert words == {*CASES, *SILENT}

    def read(schema):
        for value in [{"f": v} for case in CASES.values() for v in case[1:3]]:
            common.schema_findings(value, schema, "c", str)

    root = set(common.SCHEMA_ROOT_WORDS)
    assert asked(read) - root == words - {"default", "examples"}
    assert asked(lambda schema: git_docs.SchemaReference(schema, "t").html()
                 ) - root == words | set(git_docs.FIELD_WORDS)


@pytest.mark.parametrize("word", [*CASES, *sorted(SILENT)])
def test_each_word_is_shown_and_checked_as_json_schema_has_it(word):
    def page(node, **definition):
        schema = schema_cases.with_word(node)
        schema["$defs"]["d"].update(definition)
        if "$ref" not in node:
            del schema["$defs"]
        reference, errors = git_docs.read_schema(schema, "w", "t")
        assert errors == []
        return reference.html()

    if word == "title":     # shown for a definition
        ref = CASES["$ref"][0]
        assert page(ref, title="Its title") != page(ref)
        return
    if word in SILENT:
        assert page({word: ["x"] if word == "examples" else "x"}) != page({})
        return
    node, fine, refused, _ = CASES[word]
    assert page(node) != page({k: v for k, v in node.items() if k != word})
    judge = jsonschema.Draft202012Validator(schema_cases.with_word(node))
    assert judge.is_valid({"f": fine})
    # but for its `$`, which is Python's
    assert word == "pattern" or not judge.is_valid({"f": refused})
