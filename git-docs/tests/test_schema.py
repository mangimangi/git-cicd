"""The reference a schema becomes: every word it knows is shown, any other is
an error, and the same schema gives the same bytes."""

import json
import re

import pytest

from tests.conftest import REPO_ROOT, git_docs

DIALECT = "https://json-schema.org/draft/2020-12/schema"
PACKAGES = ("git-cicd", "git-vendored", "git-semver", "git-docs")


def reference(schema):
    made, errors = git_docs.read_schema({"$schema": DIALECT, **schema}, "w",
                                        "t")
    assert errors == []
    return made


def errors_of(schema):
    made, errors = git_docs.read_schema({"$schema": DIALECT, **schema}, "w",
                                        "t")
    return errors


def text(markup):
    """What a reader sees of the markup, on one line."""
    return " ".join(git_docs.html.unescape(
        re.sub(r"<[^>]+>", " ", markup)).split())


def rows(markup):
    """{field: (type, default, meaning)} of the tables, as text."""
    return {text(cells[0]): tuple(text(c) for c in cells[1:]) for cells in (
        re.findall(r"<td>(.*?)</td>", row, re.S)
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", markup, re.S))}


def field(spec, **root):
    """The row of one field with this schema."""
    return rows(reference({"properties": {"f": spec}, **root}).html())["f"]


@pytest.mark.parametrize("spec,shown", [
    ({"type": "string", "description": "A <b>."}, ("string", "", "A <b>.")),
    ({}, ("any value", "", "")),
    ({"type": ["string", "null"]}, ("string or null", "", "")),
    # defaults: a string as it is, anything else as JSON
    ({"type": "string", "default": "low"}, ("string", "low", "")),
    ({"type": "string", "default": ""}, ("string", '""', "")),
    ({"type": "boolean", "default": False}, ("boolean", "false", "")),
    ({"default": None}, ("any value", "null", "")),
    ({"type": "array", "default": ["é"]}, ("array", '["é"]', "")),
    # allowed values
    ({"const": 1}, ("1", "", "")),
    ({"enum": ["a", 2, 2.5, True, None, [], {}]}, (
        "string or integer or number or boolean or null or array or object",
        "", "a 2 2.5 true null [] {}")),
    ({"oneOf": [{"const": "a", "description": "One."}, {"const": "b"}]},
     ("string", "", "a : One. b")),
    ({"type": "array", "items": {"enum": ["a"]}},
     ("array of string", "", "a")),
    ({"type": "object", "additionalProperties": {"enum": ["a"]}},
     ("object: name → string", "", "a")),
    # forms
    ({"anyOf": [{"const": "file", "description": "All of it."},
                {"type": "array", "items": {"type": "string"},
                 "minItems": 1, "default": ["x"], "description": "Texts."},
                {"type": "boolean"}]},
     ('"file" or array of string or boolean', "",
      "file : All of it. array of string: Texts. At least 1 item; default "
      '["x"] .')),
    ({"type": "string", "anyOf": [{"pattern": "a"}, {"pattern": "b"}]},
     ("string", "", "any value: Matches a . any value: Matches b .")),
    ({"anyOf": [{"type": "array", "items": {"enum": ["a"]}}]},
     ("array of string", "", "a")),
    # limits, also those of what it holds
    ({"type": "string", "pattern": "^a$", "minLength": 1, "maxLength": 2},
     ("string", "", "Matches ^a$ ; at least 1 character; at most 2 "
      "characters.")),
    ({"type": "integer", "minimum": 0, "maximum": 9},
     ("integer", "", "At least 0; at most 9.")),
    ({"type": "array", "uniqueItems": True, "maxItems": 3,
      "items": {"type": "string", "minLength": 1, "description": "A name.",
                "examples": ["n"]}},
     ("array of string", "", "At most 3 items; no two the same; each item: A "
      "name; each item: at least 1 character; each item: for example n .")),
    ({"type": "object", "minProperties": 1, "maxProperties": 2,
      "propertyNames": {"pattern": "^a"},
      "additionalProperties": {"type": "string", "minLength": 2}},
     ("object: name → string", "", "At least 1 entry; at most 2 entries; "
      "each name: matches ^a ; each value: at least 2 characters.")),
    ({"type": "string", "examples": ["a", ""]},
     ("string", "", 'For example a , "" .')),
    # a type its other words say
    ({"items": {"type": "string"}}, ("array of string", "", "")),
    ({"additionalProperties": {"type": "string"}},
     ("object: name → string", "", "")),
])
def test_a_field(spec, shown):
    assert field(spec) == shown


def test_a_required_field_says_so_in_place_of_a_default():
    assert field({"type": "string"}, required=["f"])[1] == "required"


def test_a_definition_is_a_section_linked_where_it_is_used():
    made = reference({
        "properties": {
            "a": {"$ref": "#/$defs/a_name", "description": "Its own."},
            "b": {"type": "object", "propertyNames": {"$ref": "#/$defs/a_name"},
                  "additionalProperties": {"$ref": "#/$defs/part"}},
            "c": {"$ref": "#/$defs/a_name"}},
        "$defs": {
            "a_name": {"title": "A name", "type": "string", "default": "x",
                       "description": "Of a thing."},
            "part": {"type": "object", "properties": {"deep": {
                "$ref": "#/$defs/dotted.name_here"}}},
            "dotted.name_here": {"title": "dotted.name_here",
                                 "type": "string"}}})
    page = made.html()
    assert rows(page)["a"] == ("a name", "x", "Its own.")
    assert rows(page)["b"][0] == "object: a name → part"
    assert rows(page)["c"] == ("a name", "x", "Of a thing.")
    assert rows(page)["deep"][0] == "dotted.name_here"
    # the objects come first, then the values
    assert re.findall(r'<h3 id="([^"]*)">([^<]*)', page) == [
        ("t.part", "part"), ("t.a_name", "A name"),
        ("t.dotted.name_here", "dotted.name_here")]
    assert text(page[page.index('<h3 id="t.a_name"'):
                     page.index('<h3 id="t.dotted')]) == \
        "A name Of a thing. Type: string. Default: x ."
    assert text(re.search(r'<ul class="parts">.*?</ul>', page, re.S)
                .group(0)) == "part A name dotted.name_here"
    assert made.ids["/$defs/part/properties/deep"] == "t.part.deep"
    assert made.count == 4


def test_an_object_within_a_field_has_a_section_of_its_own():
    made = reference({"properties": {
        "a": {"type": "object", "description": "Outer.", "properties": {
            "b": {"type": "array", "items": {"properties": {
                "c": {"type": "string"}}}}}}}})
    page = made.html()
    assert rows(page) == {
        "Field": ("Type", "Default", "Meaning"), "a": ("object", "", "Outer."),
        "b": ("array of object", "", ""), "c": ("string", "", "")}
    assert re.findall(r"<h3[^>]*>([^<]*)", page) == ["a", "a: b"]
    ids = re.findall(r' id="([^"]*)"', page)
    assert len(ids) == len(set(ids))


def test_two_parts_that_would_have_one_id_get_two():
    made = reference({"properties": {"a": {"$ref": "#/$defs/a"},
                                     "a b": {}, "a-b": {}},
                      "$defs": {"a": {"type": "string"}}})
    assert len(set(made.ids.values())) == len(made.ids) == 5


@pytest.mark.parametrize("words,note", [
    ({"additionalProperties": False}, "Any other key is refused."),
    ({"additionalProperties": True}, "Other keys are allowed."),
    ({}, "Other keys are allowed."),
    ({"additionalProperties": False,
      "anyOf": [{"required": ["f"]}, {"required": ["f", "g"]}]},
     "At least one of these is required: f, f and g. Any other key is "
     "refused."),
    ({"additionalProperties": False,
      "oneOf": [{"required": ["f"]}, {"required": ["g"]}]},
     "Exactly one of these is required: f, g. Any other key is refused."),
])
def test_what_an_object_says_of_its_keys(words, note):
    page = reference({"properties": {"f": {}, "g": {}}, **words}).html()
    assert text(page[:page.index("<table")]) == note


def test_a_schema_for_any_other_key_is_a_row():
    page = reference({"properties": {"f": {}}, "additionalProperties": {
        "type": "string", "description": "A part.", "minLength": 1}}).html()
    assert rows(page)["<any other key>"] == (
        "string", "", "A part. At least 1 character.")
    assert "Other keys" not in page and "each value" not in page


def test_an_object_of_several_forms_lists_them():
    page = reference({
        "properties": {"list": {"type": "array",
                                "items": {"$ref": "#/$defs/fact"}}},
        "$defs": {
            "fact": {"type": "object", "required": ["kind"],
                     "properties": {"kind": {"enum": ["x", "y"]}},
                     "oneOf": [{"$ref": "#/$defs/x"}, {"$ref": "#/$defs/y"}]},
            "x": {"description": "The x.", "properties": {"kind": {}}},
            "y": {"properties": {"kind": {}}}}}).html()
    fact = page[page.index('<h3 id="t.fact"'):page.index('<h3 id="t.x"')]
    assert re.findall(r"<li>(.*?)</li>", fact) == [
        '<a href="#t.x">x</a>: The x.', "<code>x</code>", "<code>y</code>"]
    assert "Other keys" not in fact


@pytest.mark.parametrize("schema,expected", [
    ({"if": {}}, "the top level: git-docs does not know if, so it would "
     "be neither shown nor checked"),
    ({"properties": {"a": {"items": {"format": "date"}}}},
     "/properties/a/items: git-docs does not know format, so it would be "
     "neither shown nor checked"),
    ({"$defs": {"a": {"$defs": {}}}, "properties": {
        "a": {"$ref": "#/$defs/a"}}},
     "/$defs/a: git-docs does not know $defs, so it would be neither "
     "shown nor checked"),
    ({"properties": {"a": {"$ref": "other.json"}}},
     "/properties/a: $ref other.json is no definition of the schema "
     "(#/$defs/<name>)"),
    ({"$defs": {"a": {}}}, "/$defs/a: nothing refers to it, so the site "
     "would not show it"),
    ({"required": ["a"]}, "the top level: required names a, which properties "
     "does not describe"),
    ({"properties": {"b": {}}, "anyOf": [{"required": ["a"]}]},
     "the top level: required names a, which properties does not describe"),
    ({"properties": {"a": {"title": "A"}}}, "/properties/a: a title is shown "
     "only for a definition"),
    ({"properties": {"a": True}}, "/properties/a: a schema must be an "
     "object"),
    ({"items": [{}]}, "/items: a schema must be an object"),
    ({"properties": {"a": {"anyOf": [{"allOf": []}]}}},
     "/properties/a/anyOf/0: git-docs does not know allOf, so it would be "
     "neither shown nor checked"),
    *[({word: value}, f"the top level: {word} is not valid: "
       f"{json.dumps(value)}") for word, value in [
        ("type", "text"), ("type", []), ("type", 3), ("enum", []),
        ("minLength", -1), ("minItems", True), ("minimum", "0"),
        ("pattern", "("), ("pattern", 1),
        ("required", "a"), ("uniqueItems", 1), ("properties", []),
        ("$defs", []), ("description", 1)]],
])
def test_what_the_site_cannot_show_is_an_error(schema, expected):
    assert errors_of(schema) == [f"w: {expected}"]


@pytest.mark.parametrize("schema", [[], {"type": "object"},
                                    {"fields": {"a": {"type": "string"}}}])
def test_what_is_no_json_schema(schema):
    assert git_docs.read_schema(schema, "w", "t") == (
        None, ['w: not a JSON Schema (it has no "$schema")'])


SHIPPED = [path for package in PACKAGES for path in
           sorted((REPO_ROOT / package / "templates").glob("*.schema"))]


@pytest.mark.parametrize("path", SHIPPED,
                         ids=lambda p: f"{p.parts[-3]}/{p.name}")
def test_the_packages_schemas_are_shown_whole(path):
    """Every description, default, example, field and value of each is on the
    page, twice the same, and each field has a meaning."""
    schema = json.loads(path.read_text())
    made, errors = git_docs.read_schema(schema, "w", "t")
    assert errors == []
    page = made.html()
    assert git_docs.read_schema(schema, "w", "t")[0].html() == page
    seen = text(page)
    missing = []

    def look(node, at):
        """Collect what the node says and the page does not."""
        for word, value in node.items():
            said = []
            if word in ("properties", "$defs"):
                for key, spec in value.items():
                    said += [key] if word == "properties" else []
                    look(spec, f"{at}/{word}/{key}")
            elif word in ("oneOf", "anyOf"):
                for i, spec in enumerate(value):
                    look(spec, f"{at}/{word}/{i}")
            elif word in ("items", "additionalProperties", "propertyNames") \
                    and isinstance(value, dict):
                look(value, f"{at}/{word}")
            elif word == "description":
                said = [value.rstrip(".")]
            elif word in ("title", "pattern"):
                said = [value]
            elif word in ("enum", "examples", "required"):
                said = [v if isinstance(v, str) else json.dumps(v)
                        for v in value]
            elif word in ("const", "default"):
                said = [value if isinstance(value, str) and value
                        else json.dumps(value)]
            missing.extend(f"{at}: {word}: {s}" for s in said
                           if " ".join(s.split()) not in seen)

    # the file's title is the heading above the reference
    look({k: v for k, v in schema.items() if k != "title"}, "")
    assert missing == []
    # a fact's table names the fact itself, which its section describes
    assert {key for key, row in rows(page).items() if not row[2]} <= {"fact"}
