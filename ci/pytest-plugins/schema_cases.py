"""Test cases made from a config's schema, so that no test lists its fields.

A package's tests/test_config_schema.py walks its templates/config.schema with
`places`: every place in a config a schema describes, each with a function
that puts a value there in an otherwise minimal config. What a tool must do
with the config then follows from the schema: accept each value it allows
(`allowed`), refuse a key it lacks (`words` finds keys a tool may read), and
treat a default like a key left out (`others` are values that differ).

A string's cases are its `examples`, which are also what the reference shows:
a field whose type alone gives no valid value needs one in the schema. A rule
that ties two fields together, which no schema of ours can say, is completed
by the package's test.
"""

import ast
import re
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
    kind = node.get("type", "string")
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
    kind = node.get("type")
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
    if node.get("type") == "string" and not choices(node):
        values.append("other")
    default = node.get("default")
    return [v for v in values
            if (v, type(v)) != (default, type(default))]


def words(*sources):
    """Every word a tool's source holds as a string, in order: among them is
    any key or value it reads by name, also one no schema has yet."""
    found = {}
    for source in sources:
        for node in ast.walk(ast.parse(source.read_text())):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                    and re.fullmatch(r"[A-Za-z_][\w.-]{0,40}", node.value):
                found[node.value] = None
    assert len(found) > 100, "the words of the tool were not found"
    return list(found)
