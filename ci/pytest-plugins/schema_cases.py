"""Test cases made from a config's schema, so that no test lists its fields.

A package's tests/test_config_schema.py walks its templates/config.schema with
`places`: every place in a config a schema describes, each with a function
that puts a value there in an otherwise minimal config. What a tool must do
with the config then follows from the schema: accept each value it allows
(`allowed`), and
treat a default like a key left out (`others` are values that differ).
`WORD_CASES` are the words themselves, for the reader of a schema.

A string's cases are its `examples`, which are also what the reference shows:
a field whose type alone gives no valid value needs one in the schema. A rule
that ties two fields together, which no schema of ours can say, is completed
by the package's test.
"""

from typing import Callable, NamedTuple


class Place(NamedTuple):
    pointer: str    # where in the config, for a message: jobs.*.on[]
    node: dict      # the schema of what is there, its $ref followed
    put: Callable   # value -> a whole config with the value there


def resolve(schema, node):
    """A node with its $ref followed; its own words win."""
    while "$ref" in node:
        own = {k: v for k, v in node.items() if k != "$ref"}
        node = {**schema["$defs"][node["$ref"].rpartition("/")[2]], **own}
    return node


def forms(node):
    return node.get("oneOf", []) + node.get("anyOf", [])


def key_name(schema, node):
    """The name an entry of a map gets."""
    names = resolve(schema, node.get("propertyNames", {}))
    return names.get("examples", ["a-name"])[0]


def kind_of(node, default=None):
    """The type of a node, the first of several: what is not null."""
    kind = node.get("type", default)
    return kind[0] if isinstance(kind, list) else kind


def minimal(schema, node):
    """The least value a node allows."""
    node = resolve(schema, node)
    if "const" in node:
        return node["const"]
    for values in ("examples", "enum"):
        if values in node:
            return node[values][0]
    if "default" in node:
        return node["default"]
    if forms(node):
        return minimal(schema, forms(node)[0])
    kind = kind_of(node, "string")
    if kind == "object":
        made = {key: minimal(schema, node["properties"][key])
                for key in node.get("required", [])}
        if node.get("minProperties"):
            made[key_name(schema, node)] = minimal(
                schema, node["additionalProperties"])
        return made
    if kind == "array":
        return [minimal(schema, node["items"])] * node.get("minItems", 0)
    return {"boolean": True, "string": "x"}[kind]


def places(schema, node=None, put=lambda value: value, pointer=""):
    """Every place of a config, the config itself first."""
    node = resolve(schema, schema if node is None else node)
    found = [Place(pointer or "the config", node, put)]
    for form in forms(node):
        if "const" not in form:
            found += places(schema, form, put, pointer)
    least = minimal(schema, node) if node.get("type") == "object" else None
    for key, spec in node.get("properties", {}).items():
        found += places(
            schema, spec, lambda value, key=key: put({**least, key: value}),
            f"{pointer}.{key}".lstrip("."))
    if isinstance(node.get("additionalProperties"), dict):
        name = key_name(schema, node)
        found += places(schema, node["additionalProperties"],
                        lambda value: put({**least, name: value}),
                        f"{pointer}.*".lstrip("."))
    if "items" in node:
        found += places(schema, node["items"], lambda value: put([value]),
                        f"{pointer}[]")
    return found


def choices(node):
    """The values a node allows and no other, or [] when it is open."""
    listed = node.get("enum", []) + [f["const"] for f in forms(node)
                                     if "const" in f]
    return listed if "enum" in node or all(
        "const" in f for f in forms(node)) else []


def allowed(schema, node):
    """Values a node allows: each it lists, its default and examples, and one
    of its type."""
    values = [*node.get("enum", []),
              *(f["const"] for f in forms(node) if "const" in f),
              *([node["default"]] if "default" in node else []),
              *node.get("examples", [])]
    kind = kind_of(node)
    if kind != node.get("type"):
        values += [None]
    if kind == "boolean":
        values += [True, False]
    elif kind == "integer":
        values += [node["minimum"], node["minimum"] + 7]
    elif not values or kind in ("array", "object"):
        values.append(minimal(schema, node))
    return [v for i, v in enumerate(values) if v not in values[:i]
            or isinstance(v, bool)]


def others(schema, node):
    """Values unlike a node's default, to show that a default is read."""
    values = allowed(schema, node)
    for form in map(lambda f: resolve(schema, f), forms(node)):
        if "const" not in form:
            values += others(schema, form)
    if "items" in node:
        values.append([minimal(schema, node["items"])])
    held = node.get("additionalProperties")
    if isinstance(held, dict):
        values.append({key_name(schema, node): minimal(schema, held)})
    for key, spec in node.get("properties", {}).items():
        spec = resolve(schema, spec)
        values += [{key: value} for value in allowed(schema, spec)]
    if kind_of(node) == "string" and not choices(node):
        values.append("other")
    default = node.get("default")
    return [v for v in values
            if (v, type(v)) != (default, type(default))]


# Each word of a schema that allows or refuses a value: a schema with it, a
# value it allows, one it refuses, and what is said of that one.
WORD_CASES = {
    "type": ({"type": ["string", "integer"]}, 1, 1.5,
             "f: expected string or integer, got 1.5"),
    "const": ({"const": 1}, 1, True, "f: expected 1, got true"),
    "enum": ({"enum": ["a", None]}, None, "b",
             'f: expected "a" or null, got "b"'),
    "oneOf": ({"oneOf": [{"const": "a"}, {"const": "b"}]}, "a", "c",
              'f: expected "a" or "b", got "c"'),
    "anyOf": ({"anyOf": [{"type": "boolean"}, {
        "type": "array", "description": "All of them. In order."}]},
        [], "x", 'f: expected boolean or array (All of them), got "x"'),
    "$ref": ({"$ref": "#/$defs/d"}, "a", 3, "f: expected string, got 3"),
    "pattern": ({"pattern": "^a$"}, "a", "a\n",
                'f: expected text that matches ^a$, got "a\\n"'),
    "minLength": ({"minLength": 1}, "a", "",
                  'f: expected at least 1 character, got ""'),
    "maxLength": ({"maxLength": 2}, "ab", "abc",
                  'f: expected at most 2 characters, got "abc"'),
    "minItems": ({"minItems": 1}, [0], [],
                 "f: expected at least 1 item, got []"),
    "maxItems": ({"maxItems": 1}, [0], [0, 1],
                 "f: expected at most 1 item, got [0, 1]"),
    "minProperties": ({"minProperties": 1}, {"a": 0}, {},
                      "f: expected at least 1 entry, got {}"),
    "maxProperties": ({"maxProperties": 1}, {"a": 0}, {"a": 0, "b": 0},
                      'f: expected at most 1 entry, got {"a": 0, "b": 0}'),
    "minimum": ({"minimum": 1}, 1, 0.5, "f: expected at least 1, got 0.5"),
    "maximum": ({"maximum": 1}, 1, 2, "f: expected at most 1, got 2"),
    "uniqueItems": ({"uniqueItems": True}, [1, True], ["a", "b", "a"],
                    'f[2]: "a" is there already, at [0]'),
    "items": ({"items": {"type": "string"}}, ["a"], ["a", 1],
              "f[1]: expected string, got 1"),
    "required": ({"properties": {"a": {}}, "required": ["a"]}, {"a": 0}, {},
                 "f: a is missing"),
    "properties": ({"properties": {"a": {"type": "string"}}}, {"a": "x"},
                   {"a": 1}, "f.a: expected string, got 1"),
    "additionalProperties": (
        {"properties": {"a": {}}, "additionalProperties": False}, {"a": 0},
        {"b": 0}, "f: unknown field b (allowed: a)"),
    "propertyNames": ({"propertyNames": {"pattern": "^a"}}, {"a": 0},
                      {"b": 0}, "f: a key: expected text that matches ^a, "
                      'got "b"'),
}


def with_word(node):
    """A whole schema whose field f is `node`."""
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
            "properties": {"f": node}, "$defs": {"d": {"type": "string"}}}
