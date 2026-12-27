"""schema_findings, the one reader of a config's schema: a line for each thing
that is wrong, at the path of the keys to it."""

import json

import pytest
import schema_cases

from tests.conftest import common


def findings(value, schema, hide=str):
    return common.schema_findings(value, schema, "c.json", hide)


@pytest.mark.parametrize("word", schema_cases.WORD_CASES)
def test_each_word(word):
    node, fine, refused, said = schema_cases.WORD_CASES[word]
    schema = schema_cases.with_word(node)
    assert findings({"f": fine}, schema) == []
    assert findings({"f": refused}, schema) == [f"c.json: {said}"]


A_OR_B = {"properties": {"a": {}, "b": {}}, "type": "object"}
FORMS = [{"type": "string", "pattern": "^\\S+$", "title": "A file"},
         {"type": "array", "items": {"type": "string"}, "minItems": 1}]


@pytest.mark.parametrize("node,value,said", [
    # the one form a value can be meant as says what is wrong with it
    ({"anyOf": FORMS}, "a b",
     'expected text that matches ^\\S+$ (A file), got "a b"'),
    ({"anyOf": FORMS}, [], "expected at least 1 item, got []"),
    ({"anyOf": FORMS}, 3, "expected string (A file) or array, got 3"),
    # a listed value is a form too, and is not left unsaid
    ({"oneOf": [{"const": "all"}, FORMS[1]]}, "al",
     'expected "all" or array, got "al"'),
    ({"oneOf": [{"enum": ["a", "b"]}, {"const": 1}, {"minLength": 9}]}, "c",
     'expected "a" or "b" or 1 or a value, got "c"'),
    # forms that only name keys
    ({**A_OR_B, "anyOf": [{"required": ["a"]}, {"required": ["a", "b"]}]},
     {}, "expected object with a or object with a and b, got {}"),
    ({**A_OR_B, "oneOf": [{"required": ["a"]}, {"required": ["b"]}]},
     {"a": 1, "b": 2}, "expected only one of object with a or object with b, "
     'got {"a": 1, "b": 2}'),
    # numbers
    ({"type": "number"}, True, "expected number, got true"),
    ({"type": "integer"}, 3.0, "expected integer, got 3.0"),
    # a key of another type beside known ones is a slip in one of them
    ({**A_OR_B, "additionalProperties": {"type": "object"}}, {"c": 1},
     "unknown field c (allowed: a, b, any other that holds object)"),
    ({**A_OR_B, "additionalProperties": False}, {"x\ny": 1},
     r'unknown field "x\ny" (allowed: a, b)'),
])
def test_one_line_a_person_can_act_on(node, value, said):
    assert findings(value, node) == [f"c.json: {said}"]


def test_what_is_allowed():
    for node, value in [
            ({"type": "number"}, 3), ({"const": 1}, 1.0), ({}, None),
            ({"enum": [[1, {"a": 2}]]}, [1, {"a": 2}]),
            ({"anyOf": FORMS}, ["a"]), ({"pattern": "[$]|\\$"}, "a$b"),
            ({"minLength": 3, "minItems": 3, "minimum": 3}, {}),
            ({"additionalProperties": {"type": "object"}}, {"a": {}})]:
        assert findings(value, node) == [], (node, value)


def test_the_path_and_every_finding():
    schema = {"required": ["name"], "properties": {"jobs": {
        "additionalProperties": {"$ref": "#/$defs/job"}}}, "$defs": {
        "job": {"type": "object", "properties": {"steps": {
            "items": {"$ref": "#/$defs/step"}}}}, "step": {"type": "string"}}}
    assert findings({"jobs": {"a.b": {"steps": ["x", 1]}, "": 2, "c": 3}},
                    schema) == [
        "c.json: name is missing",
        "c.json: jobs.a.b.steps[1]: expected string, got 1",
        'c.json: jobs."": expected object, got 2',
        "c.json: jobs.c: expected object, got 3"]


def test_a_token_is_hidden_before_its_value_is_cut():
    token = "s3cret" * 20
    line, = findings([token], {"type": "string"},
                     lambda text: text.replace(token, "***"))
    assert line == 'c.json: expected string, got ["***"]'
    line, = findings("x" * 99, {"type": "integer"})
    assert line == 'c.json: expected integer, got "' + "x" * 59


def test_a_tools_own_schema_is_beside_it(tmp_path):
    (tmp_path / "templates").mkdir()
    (tmp_path / "templates/config.schema").write_text(json.dumps({"a": 1}))
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin/tool").symlink_to(tmp_path / "tool")
    assert common.own_schema(str(tmp_path / "bin/tool")) == {"a": 1}
    (tmp_path / "templates/config.schema").unlink()
    with pytest.raises(common.ConfigError, match="config: cannot read .*"
                       "templates/config.schema: No such file"):
        common.own_schema(str(tmp_path / "tool"))


@pytest.mark.parametrize("word,right,wrong", [
    ("type", ["string", ["string", "null"]], ["text", [], ["text"], 3]),
    ("pattern", ["^a$", ""], ["(", 1]), ("minimum", [0, 0.5], ["0", True]),
    ("enum", [["a"]], [[], "a"]), ("minItems", [0], [-1, True]),
    ("required", [[], ["a"]], ["a"]), ("title", ["T"], [1]),
    ("properties", [{}], [[]]), ("uniqueItems", [True], [1]),
    ("items", [{}], []), ("const", [None], [])])
def test_what_the_value_of_a_word_must_be(word, right, wrong):
    fits = common.SCHEMA_WORDS[word]
    assert [fits(value) for value in [*right, *wrong]] == [
        *[True] * len(right), *[False] * len(wrong)]
