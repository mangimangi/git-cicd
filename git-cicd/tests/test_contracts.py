"""contract.json: the schema shipped in templates/contract.schema and each
package's contract at its root.

The schema is valid draft 2020-12; the three contracts of this repository
validate against it; every package-relative path a contract names exists;
a shared file or variable is defined (without owner) by one package only
and every owner reference names a package whose contract defines it.
"""

import copy
import json

import jsonschema
import pytest

from tests.conftest import REPO_ROOT, ROOT

SCHEMA = json.loads((ROOT / "templates/contract.schema").read_text())
PACKAGES = ("git-cicd", "git-vendored", "git-semver")


def contract(package):
    return json.loads((REPO_ROOT / package / "contract.json").read_text())


def validator():
    return jsonschema.Draft202012Validator(SCHEMA)


def test_schema_is_valid_draft_2020_12():
    jsonschema.Draft202012Validator.check_schema(SCHEMA)
    assert SCHEMA["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert SCHEMA["$id"] == "git-cicd.contract.schema"
    assert SCHEMA["title"] == "contract.json"
    assert SCHEMA["additionalProperties"] is False


@pytest.mark.parametrize("package", PACKAGES)
def test_contract_validates(package):
    doc = contract(package)
    errors = [e.message for e in validator().iter_errors(doc)]
    assert errors == []
    assert doc["name"] == package


def package_paths(doc):
    """Every package-relative path a contract names."""
    paths = [c["schema"] for c in doc.get("config", []) if "schema" in c]
    paths += [c["help"] for c in doc.get("commands", [])]
    paths += [doc[k] for k in ("jobs", "requires") if k in doc]
    paths += doc.get("docs", [])
    return paths


@pytest.mark.parametrize("package", PACKAGES)
def test_every_package_path_exists(package):
    doc = contract(package)
    # docs/cli.md is written by gcd-03f3.2.
    missing = [p for p in package_paths(doc) if p != "docs/cli.md"
               and not (REPO_ROOT / package / p).is_file()]
    assert missing == []


@pytest.mark.parametrize("package", PACKAGES)
def test_every_package_document_is_named(package):
    """README.md and every docs/*.md (but the generated cli.md) are in docs."""
    root = REPO_ROOT / package
    expected = {"README.md"} | {
        f"docs/{p.name}" for p in (root / "docs").glob("*.md")
        if p.name != "cli.md"}
    assert set(contract(package)["docs"]) == expected


def definitions(section, key):
    """{path or name: [packages defining it without owner]}."""
    found = {}
    for package in PACKAGES:
        for entry in contract(package).get(section, []):
            if "owner" not in entry:
                found.setdefault(entry[key], []).append(package)
    return found


@pytest.mark.parametrize("section,key", [("files", "path"), ("env", "name")])
def test_shared_entries_defined_once(section, key):
    twice = {k: v for k, v in definitions(section, key).items()
             if len(v) > 1}
    assert twice == {}


@pytest.mark.parametrize("section,key", [("files", "path"), ("env", "name")])
def test_every_reference_names_its_definition(section, key):
    defined = definitions(section, key)
    wrong = []
    for package in PACKAGES:
        for entry in contract(package).get(section, []):
            owner = entry.get("owner")
            if owner is None:
                continue
            if owner == package or defined.get(entry[key]) != [owner]:
                wrong.append((package, entry[key], owner))
    assert wrong == []


@pytest.mark.parametrize("name,owner", [
    (".vendored/configs/git-cicd.json", "git-cicd"),
    ("CICD_READ_TOKEN", "git-cicd"),
    ("CICD_WRITE_TOKEN", "git-cicd"),
    (".vendored/configs/git-semver.json", "git-semver"),
    ("release-labels.json", "git-semver"),
    (".vendored/config.json", "git-vendored"),
    (".vendored/manifests/<vendor>.version", "git-vendored"),
    ("VENDORED_OVERRIDES", "git-vendored"),
])
def test_owners(name, owner):
    defined = definitions("files", "path")
    defined.update(definitions("env", "name"))
    assert defined[name] == [owner]


def minimal():
    return {"format": 1, "name": "tool-a", "summary": "Does one thing."}


@pytest.mark.parametrize("change", [
    lambda d: d.update(unknown=1),
    lambda d: d.update(format=2),
    lambda d: d.pop("summary"),
    lambda d: d.update(summary="two\nlines"),
    lambda d: d.update(files=[{"path": "a", "access": "x"}]),
    lambda d: d.update(files=[{"path": "a"}]),
    lambda d: d.update(files=[{"path": "a", "owner": "b", "access": "r",
                               "format": "JSON"}]),
    lambda d: d.update(files=[{"path": "a", "owner": "b", "access": "r",
                               "description": "x"}]),
    lambda d: d.update(files=[{"path": "a", "owner": "b", "access": "r",
                               "optional": True}]),
    lambda d: d.update(files=[{"path": "/abs", "access": "r"}]),
    lambda d: d.update(files=[{"path": "a/../b", "access": "r"}]),
    lambda d: d.update(env=[{"name": "lower", "access": "r"}]),
    lambda d: d.update(env=[{"name": "A", "owner": "b"}]),
    lambda d: d.update(env=[{"name": "A", "access": "r", "extra": 1}]),
    lambda d: d.update(jobs="../jobs.json"),
    lambda d: d.update(commands=[{"name": "x"}]),
    lambda d: d.update(config=[{"schema": "templates/config.schema"}]),
    lambda d: d.update(docs=["README.md", "README.md"]),
])
def test_invalid_contracts_rejected(change):
    doc = minimal()
    assert validator().is_valid(doc)
    bad = copy.deepcopy(doc)
    change(bad)
    assert not validator().is_valid(bad)


def test_full_contract_accepted():
    doc = minimal()
    doc.update({
        "config": [{"path": ".vendored/configs/tool-a.json",
                    "schema": "templates/config.schema",
                    "description": "settings"}],
        "jobs": "templates/jobs.json",
        "commands": [{"name": "tool-a", "help": "docs/cli.md"}],
        "files": [{"path": "a.json", "access": "rw", "optional": True,
                   "format": "JSON", "description": "a file"},
                  {"path": "b.json", "owner": "tool-b", "access": "r"}],
        "env": [{"name": "A_TOKEN"}, {"name": "CICD_INPUT_<NAME>",
                                      "access": "w"},
                {"name": "B", "owner": "tool-b", "access": "r"}],
        "requires": "git-host.requires.json",
        "docs": ["README.md"],
    })
    assert list(validator().iter_errors(doc)) == []
