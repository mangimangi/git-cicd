"""Records on the site of git-docs build-state: what a tool hands over, what is
refused, and the viewer, which node runs here over a built site with a stand-in
of a document (viewer_page.js). No browser draws it."""

import json
import re
import subprocess

import pytest

from tests.conftest import ROOT, git_docs
from tests.test_build_state import (  # noqa: F401
    KINDS, label, refused, state, writes)

SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object", "required": ["id"], "properties": {
        "id": {"title": "Id", "type": "string", "description": "Its name."},
        "name": {"type": "string"},
        "state": {"title": "State", "type": "string"},
        "size": {"title": "Size", "type": ["number", "null"]},
        "parent": {"type": "string"},
        "run": {"type": "string"},
        "text": {"title": "Text", "type": "string",
                 "contentMediaType": "text/markdown"},
        "parts": {"title": "Parts", "type": "array"}}}
VIEW = {"id": "id", "title": "name", "columns": ["id", "state", "size"],
        "filters": ["state"], "sort": {"field": "size"}, "group": "parent",
        "totals": ["size"], "links": [{"field": "parent", "to": "things"},
                                      {"field": "run", "to": "runs"}]}
A = {"id": "a", "name": "Ay", "state": "open", "size": 10,
     "text": "# Big\n\n- *one* <img src=x>\n\n<script>1</script>\n\n"
             "[a](#b) [b](http://x.y/)\n\n`<k>`\n",
     "parts": [{"n": 1, "of": {"x": None}}, {"more": ["p", "q"]}]}
B = {"id": "b 1", "name": "</script>", "state": "done", "size": 9,
     "parent": "a", "run": "r1", "extra": True}
C = {"id": "c", "state": "open", "parent": "a", "parts": ["p", 2]}


def kind(name="things", view=VIEW, schema=SCHEMA, **files):
    """A script that writes a kind of record: each data file a list of records
    or its text."""
    files = {file: held if isinstance(held, str) else "".join(
        json.dumps(record) + "\n" for record in held)
        for file, held in (files or {"one": [A, B], "two": [C]}).items()}
    return f'mkdir "$1/{name}.records"\n' + writes(**{
        f"{name}__schema": schema, f"{name}__view__json": view}) + writes(**{
            f"{name}.records/{file}__jsonl": held
            for file, held in files.items()})


def page_of(repo, kind="things", tool="t"):
    return (repo.path / f"_state/{tool}/{kind}.records.html").read_text()


def viewed(repo, *steps, kind="things", tool="t"):
    """What the viewer shows on a kind's page after the steps."""
    result = subprocess.run(
        ["node", ROOT / "tests/viewer_page.js", repo.path / "_state",
         f"{tool}/{kind}.records.html", *map(json.dumps, steps)],
        capture_output=True, text=True)
    assert (result.returncode, result.stderr) == (0, "")
    return result.stdout


def rows(shown):
    """The cells of each row of the list, without the tags but those of links."""
    return [[re.sub(r"</?button>", "", cell) for cell in re.findall(
        r"<td>(.*?)</td>", row)] for row in re.findall(
            r"<tr>(.*?)</tr>", shown)]


# ── What the build writes ───────────────────────────────────────────────────

def test_the_page_of_a_kind_without_the_script(repo, state):
    result = state(t=kind())
    assert (result.returncode, result.stderr) == (0, "")
    page = page_of(repo)
    assert "<h1>things</h1>" in page and ">3 records</p>" in page
    for file in ("one", "two"):
        assert f'<a href="things.records/{file}.jsonl">{file}.jsonl</a>' in page
    assert '<a href="things.schema.html">Schema</a>' in page
    assert "<noscript><p>The list needs a script." in page
    assert '<nav aria-label="Tools">' in page and "<footer>" in page
    out = repo.path / "_state"
    assert (out / "t/things.records/two.jsonl").read_text() == \
        json.dumps(C) + "\n"
    assert (out / "records.js").read_bytes() == (
        ROOT / "templates/records.js").read_bytes()
    section = (out / "t/index.html").read_text()
    assert ('<a href="things.records.html">things</a><span>3 records.</span>'
            in section)
    listed = (out / ".git-docs").read_text().splitlines()
    assert {"records.js", "t/things.records/one.jsonl",
            "t/things.texts.json"} <= set(listed)


def test_the_page_loads_only_what_the_site_has(repo, state):
    assert state(t=kind()).returncode == 0
    page = page_of(repo)
    policy, = re.findall('Content-Security-Policy" content="(.*?)"', page)
    assert policy.startswith("default-src 'none'; ")
    assert set(re.findall(r"-src (.*?);", policy)) == {"'none'", "'self'"}
    # before what it is about
    assert page.index(policy) < page.index("<script") < page.index("<link")
    assert page.count("<script") == 2
    assert "Content-Security" not in (
        repo.path / "_state/t/index.html").read_text()


def test_the_schemas_page(repo, state):
    assert state(t=kind()).returncode == 0
    page = (repo.path / "_state/t/things.schema.html").read_text()
    assert "<p><b>Id</b></p>\n<p>Its name.</p>" in page
    assert "<p><b>Text</b></p>\n<p>Markdown.</p>" in page


def test_the_views_schema_is_shown_whole():
    schema = json.loads((ROOT / "templates/view.schema").read_text())
    reference, errors = git_docs.read_schema(schema, "view.schema", "view")
    assert errors == []
    assert list(schema["properties"]) == [
        "id", "title", "columns", "filters", "sort", "group", "totals",
        "links"]
    assert "direction" in reference.html()


def test_a_tool_without_records_gets_no_script(repo, state):
    assert state(t=writes(
        a__md="---\nname: A\ndescription: B.\n---\n")).returncode == 0
    assert not (repo.path / "_state/records.js").exists()


def test_an_empty_file_has_no_record(repo, state):
    result = state(t=kind(one=""))
    assert (result.returncode, result.stderr) == (0, "")
    assert ">0 records</p>" in page_of(repo)
    assert "<p>0 of 0 · Size: 0</p>" in viewed(repo)


# ── What it refuses ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("end", ["records", "schema", "view.json"])
def test_the_three_go_together(repo, state, end):
    refused(state(t=kind() + f'rm -r "$1/things.{end}"\n'), label("t")
            + f"things.{end}: it is missing; a command writes all of "
            "things.records, things.schema, things.view.json, or none")
    assert not (repo.path / "_state").exists()


def test_two_tools_with_one_kind(repo, state):
    refused(state(one=kind(), two=kind()), label("two") + "things.records: "
            "tool one writes this kind too; a kind is of one tool")
    assert not (repo.path / "_state").exists()


def test_no_kind_is_named_config(repo, state):
    refused(state(t=kind("config")),
            f"{label('t')}config.records: {KINDS}",
            f"{label('t')}config.view.json: {KINDS}",
            f"{label('t')}config.schema: a command writes both config.json "
            "and config.schema, or neither")


@pytest.mark.parametrize("files,said", [
    ({"one": [{"id": "a"}, {"id": "b", "state": 3}]},
     ["one.jsonl:2: state: expected string, got 3"]),
    ({"one": [{"id": "a"}], "two": [{"id": "b"}, {"id": "a"}]},
     ["two.jsonl:2: the id a is there already, at records/one.jsonl:1"]),
    ({"one": [{}, [], {"id": ""}]},
     ["one.jsonl:1: id is missing",
      "one.jsonl:1: id, the id, must be text or a whole number",
      "one.jsonl:2: expected object, got []",
      "one.jsonl:2: id, the id, must be text or a whole number",
      "one.jsonl:3: id, the id, must be text or a whole number"]),
    ({"one": '{"id": "a"}\n\n{"id": "b", "size": NaN}\n'},
     ["one.jsonl:2: not valid JSON: Expecting value: line 1 column 1 "
      "(char 0)", "one.jsonl:3: not valid JSON: NaN is no JSON"]),
])
def test_a_record_that_is_refused(repo, state, files, said):
    refused(state(t=kind(**files)),
            *[f"{label('t')}things.records/{line}" for line in said])
    assert not (repo.path / "_state").exists()


def test_what_the_directory_of_records_holds(repo, state):
    refused(state(t=kind() + 'echo {} > "$1/things.records/a.json"\n'),
            f"{label('t')}things.records/a.json: only files named "
            f"<name>.jsonl go there ({git_docs.common.NAME_RULE})")
    empty = f"{label('t')}things.records: it is no directory with a file"
    refused(state(t=kind() + 'rm "$1"/things.records/*\n'), empty)
    refused(state(t=kind() + 'rm -r "$1/things.records"\n'
                  'touch "$1/things.records"\n'), empty)


@pytest.mark.parametrize("change,said", [
    ({"id": "x"}, "id: the schema describes no field x"),
    ({"title": "x"}, "title: the schema describes no field x"),
    ({"group": "x"}, "group: the schema describes no field x"),
    ({"columns": ["id", "x"]}, "columns[1]: the schema describes no field x"),
    ({"filters": ["x"]}, "filters[0]: the schema describes no field x"),
    ({"totals": ["x"]}, "totals[0]: the schema describes no field x"),
    ({"sort": {"field": "x"}}, "sort.field: the schema describes no field x"),
    ({"links": [{"field": "x", "to": "things"}]},
     "links[0].field: the schema describes no field x"),
    ({"totals": ["size", "name"]},
     "totals[1]: the schema does not say that name is a number"),
    ({"tree": "id"}, "unknown field tree (allowed: id, title, columns, "
     "filters, sort, group, totals, links)"),
])
def test_a_view_that_is_refused(repo, state, change, said):
    refused(state(t=kind(view={**VIEW, **change})),
            f"{label('t')}things.view.json: {said}")


def test_a_schema_that_is_refused(repo, state):
    """A title and a media type are words of a record's own fields only."""
    inner = {"type": "object", "properties": {
        "a": {"title": "A"}, "b": {"contentMediaType": "text/markdown"}}}
    schema = {**SCHEMA, "properties": {
        **SCHEMA["properties"], "in": inner,
        "text": {"contentMediaType": "text/html"}}}
    at = f"{label('t')}things.schema: /properties/"
    refused(state(t=kind(schema=schema)),
            f"{at}text: contentMediaType is not valid: \"text/html\"",
            f"{at}in/properties/a: a title is shown only for a definition",
            f"{at}in/properties/b: git-docs does not know contentMediaType, "
            "so it would be neither shown nor checked")


def test_files_that_are_not_json(repo, state):
    refused(state(t=kind(schema="{", view="[")), *[
        f"{label('t')}things.{end}: not valid JSON: {said}" for end, said in (
            ("schema", "Expecting property name enclosed in double quotes: "
             "line 1 column 2 (char 1)"),
            ("view.json", "Expecting value: line 1 column 2 (char 1)"))])


# ── The viewer ──────────────────────────────────────────────────────────────

HEADS = ["name", "Id", "State", "Size ↑"]
ROW_A = ['<a href="#a">Ay</a>', "a", "open", "10"]
ROW_B = ['<a href="#b%201">&lt;/script></a>', "b 1", "done", "9"]
ROW_C = ['<a href="#c">c</a>', "c", "open", ""]
OF_A = 'parent: <a href="things.records.html#a">a</a> (%d)'


def test_the_list(repo, state):
    """Ordered by a number, grouped, with the sum; a record without the field
    it is ordered by is last, and one without a title shows its id."""
    assert state(t=kind()).returncode == 0
    shown = viewed(repo)
    assert "<p>3 of 3 · Size: 19</p>" in shown
    assert rows(shown) == [HEADS, [OF_A % 2], ROW_B, ROW_C,
                           ["parent: (none) (1)"], ROW_A]


def test_filters_and_totals(repo, state):
    assert state(t=kind()).returncode == 0
    shown = viewed(repo)
    assert ("<label>State<select><option>all</option><option>done</option>"
            "<option>open</option></select></label>") in shown
    shown = viewed(repo, {"filter": 0, "choice": 2})
    assert "<p>2 of 3 · Size: 10</p>" in shown
    assert rows(shown)[1:] == [["parent: (none) (1)"], ROW_A, [OF_A % 1],
                               ROW_C]
    # kept while a record is looked at, and taken back
    assert viewed(repo, {"filter": 0, "choice": 2}, {"hash": "#a"},
                  {"hash": ""}) == shown
    assert viewed(repo, {"filter": 0, "choice": 2},
                  {"filter": 0, "choice": 0}) == viewed(repo)


def test_a_click_on_a_head_sorts(repo, state):
    view = {"id": "id", "columns": ["id", "size"]}
    assert state(t=kind(view=view)).returncode == 0
    size = {"sort": 1}

    def order(*steps):
        return [row[1] for row in rows(viewed(repo, *steps))]
    assert order() == ["Size", "10", "9", ""]
    assert order(size) == ["Size ↑", "9", "10", ""]
    assert order(size, size) == ["Size ↓", "10", "9", ""]
    assert order(size, size, size) == ["Size ↑", "9", "10", ""]
    assert order({"sort": 0}) == ["Size", "10", "9", ""]


def test_one_record_in_full(repo, state):
    assert state(t=kind()).returncode == 0
    shown = viewed(repo, {"hash": "#a"})
    assert "<h2>Ay</h2>" in shown
    for field, value in (("Id", "a"), ("name", "Ay"), ("parent", "")):
        assert f"<tr><td>{field}</td><td>{value}</td></tr>" in shown
    # the Markdown: its HTML is text, its links are their text
    assert "<h1>Big</h1>" in shown and "<em>one</em> &lt;img src=x&gt;" in shown
    assert "&lt;script&gt;1&lt;/script&gt;" in shown
    assert "<span>a</span> <span>b</span>" in shown
    assert "<code>&lt;k&gt;</code>" in shown
    # a list of objects, and an object in it
    assert ("<td>Parts</td><td><table><thead><tr><td>n</td><td>of</td>"
            "<td>more</td></tr></thead><tbody><tr><td>1</td><td><table><tbody>"
            "<tr><td>x</td><td></td></tr></tbody></table></td><td></td></tr>"
            "<tr><td></td><td></td><td>p, q</td></tr></tbody></table>") in shown


def test_a_record_without_markdown_and_with_more(repo, state):
    assert state(t=kind()).returncode == 0
    shown = viewed(repo, {"hash": "#b%201"})
    assert "<h2>&lt;/script></h2>" in shown
    assert "<tr><td>extra</td><td>true</td></tr>" in shown
    assert '<td><a href="things.records.html#a">a</a></td>' in shown
    # no tool has the kind runs
    assert "<tr><td>run</td><td>r1</td></tr>" in shown
    assert "<td>p, 2</td>" in viewed(repo, {"hash": "#c"})


def test_links_to_another_tools_records(repo, state):
    """Whichever of the two comes first."""
    runs = kind("runs", {"id": "id", "links": [
        {"field": "name", "to": "things"}]}, a=[{"id": "r1", "name": "b 1"}])
    assert state(t=kind(), u=runs).returncode == 0
    assert ('<td><a href="../u/runs.records.html#r1">r1</a></td>'
            in viewed(repo, {"hash": "#b%201"}))
    assert ('<td><a href="../t/things.records.html#b%201">b 1</a></td>'
            in viewed(repo, {"hash": "#r1"}, kind="runs", tool="u"))


def test_an_address_of_no_record(repo, state):
    assert state(t=kind()).returncode == 0
    assert viewed(repo, {"hash": "#zz"}) == (
        '<p>No record has the id zz. <a href="#">The list</a></p>\n')


def test_data_that_cannot_be_read(repo, state):
    assert state(t=kind()).returncode == 0
    (repo.path / "_state/t/things.records/two.jsonl").unlink()
    assert "could not be read (things.records/two.jsonl: 404)" in viewed(repo)
