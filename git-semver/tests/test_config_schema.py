"""templates/config.schema describes `changelog` as the code accepts it.

The schema is in git-vendored's audit format: per field an optional
`type`, one of string, number, boolean, array, object, checked against the
JSON value; a field with no `type` is not type-checked (there is no union
type). git-semver accepts `changelog` as an object (enabled, file,
ignore_prefixes) or a boolean (deprecated), so the schema must accept both
(gcd-86ca.3; headache audit-changelog-bool-vs-schema.md).
"""

import json
from pathlib import Path

import pytest

import git_semver

ROOT = Path(__file__).parent.parent
SCHEMA = json.loads((ROOT / "templates" / "config.schema").read_text())

# The audit format's types, as JSON values.
FORMAT_TYPES = {
    "string": str, "number": (int, float), "boolean": bool,
    "array": list, "object": dict,
}


def accepted(field, value):
    """Whether a field definition of the audit format accepts `value`."""
    expected = field.get("type")
    if expected is None:
        return True
    if expected == "number" and isinstance(value, bool):
        return False
    return isinstance(value, FORMAT_TYPES[expected])


@pytest.mark.parametrize("value", [
    True,
    False,
    {"enabled": True, "file": "CHANGES.md", "ignore_prefixes": ["chore:"]},
    {"enabled": False},
])
def test_changelog_values_the_code_accepts_pass_the_schema(value):
    # The code accepts it ...
    enabled, _, _ = git_semver._parse_changelog_value(value)
    assert isinstance(enabled, bool)
    # ... and so does the schema's field definition.
    assert accepted(SCHEMA["fields"]["changelog"], value)


def test_changelog_description_says_object_or_deprecated_boolean():
    description = SCHEMA["fields"]["changelog"]["description"]
    assert "object" in description
    assert "boolean" in description and "deprecated" in description


def test_changelog_type_left_out_only_there():
    """Only changelog goes without a type: the other fields keep theirs."""
    untyped = [name for name, field in SCHEMA["fields"].items()
               if "type" not in field]
    assert untyped == ["changelog"]
