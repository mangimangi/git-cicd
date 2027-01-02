"""git-docs build-state: the site of how a repository is set up, from what the
commands of its tools write. The tools here are small scripts."""

import json
import re
import shlex

import pytest

from tests.conftest import ROOT, git_docs

PAGE = "---\nname: %s\ndescription: About %s.\n---\n# %s\n\n"
SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object", "required": ["jobs"], "additionalProperties": False,
    "properties": {
        "level": {"description": "How <loud>.", "default": "low",
                  "enum": ["low", "high"]},
        "count": {"type": ["integer", "string"], "default": 1},
        "note": {"$ref": "#/$defs/note"},
        "host": {"type": "string", "description": "Where it is."},
        "jobs": {"description": "By name.", "type": "object",
                 "additionalProperties": {"$ref": "#/$defs/job"}},
        "open": {"type": "object", "properties": {"a": {}}}},
    "$defs": {
        "note": {"description": "A word.", "type": "string", "default": "-"},
        "job": {"type": "object", "additionalProperties": False, "properties": {
            "steps": {"type": "array", "items": {"oneOf": [
                {"type": "string"}, {"$ref": "#/$defs/step"}]}},
            "env": {"type": "object",
                    "additionalProperties": {"type": "string"}}}},
        "step": {"type": "object", "required": ["run"], "properties": {
            "run": {"type": "string", "description": "What runs."}}}},
}


def writes(**files):
    """A script that writes files: each name's `__` is its dot."""
    return "".join(
        f"printf %s {shlex.quote(held if isinstance(held, str) else json.dumps(held))}"
        f" > \"$1/{name.replace('__', '.')}\"\n"
        for name, held in files.items())


@pytest.fixture
def state(repo):
    """Commit a repository whose tools have these scripts as their commands,
    and build its state."""
    def run(*args, **scripts):
        for name, script in scripts.items():
            repo.script(f"ci/{name}.sh", script)
        repo.config({
            "title": "my-repo", "packages": [{"name": "p", "summary": "P."}],
            "state": {"tools": [{"name": name, "command": [f"ci/{name}.sh"]}
                                for name in scripts]}})
        repo.commit()
        return repo.run("build-state", *args)
    return run


def refused(result, *lines):
    """Exit 1 and these lines on stderr."""
    assert (result.returncode, result.stdout) == (1, "")
    assert result.stderr.splitlines() == list(lines)


def label(name):
    return f"git-docs build-state: tool {name} (ci/{name}.sh): "


def rows(page):
    """[(setting, value, from, meaning)] of a settings page."""
    return re.findall(r'<tr><td><code class="name">(.*?)</code></td><td>(.*?)'
                      r"</td><td>(.*?)</td><td>(.*?)</td></tr>", page, re.S)


def test_two_tools_in_the_order_written(repo, state):
    result = state(
        zeta=writes(b__md=PAGE % (("Bee",) * 3) + "[a](a.md)\n\n|x|\n|-|\n|1|\n",
                    a__md=PAGE % (("Ay",) * 3), config__json={"jobs": {}},
                    config__schema=SCHEMA) + 'echo zeta >> order; ls "$1"\n',
        alpha="ls -A \"$1\"; echo alpha >> order\n"
              + writes(c__md=PAGE % (("Sea",) * 3)))
    assert (result.returncode, result.stderr) == (0, "")
    # alpha's directory was empty: nothing of zeta's is in it
    assert result.stdout == (
        "a.md\nb.md\nconfig.json\nconfig.schema\n"
        f"wrote the site to {repo.path}/_state\n")
    assert (repo.path / "order").read_text() == "zeta\nalpha\n"
    out = repo.path / "_state"
    assert sorted(str(p.relative_to(out)) for p in out.rglob("*.html")) == [
        "alpha/c.html", "alpha/index.html", "index.html", "zeta/a.html",
        "zeta/b.html", "zeta/config.json.html", "zeta/index.html"]
    front = (out / "index.html").read_text()
    assert "<h1>Repository state</h1>" in front
    assert ">Tools</h2>" in front and "ackage" not in front
    assert re.findall(r"<h3>(.*?)</h3>", front) == ["zeta", "alpha"]
    section = (out / "zeta/index.html").read_text()
    assert re.findall(r'<li><a href="([^"#]*)">(.*?)</a>', section) == [
        ("config.json.html", "Settings"), ("a.html", "Ay"), ("b.html", "Bee")]
    page = (out / "zeta/b.html").read_text()
    assert '<a href="a.html">a</a>' in page and "<td>1</td>" in page
    assert '<article class="doc">' in page
    assert (out / "style.css").read_text() == (
        git_docs.font_faces() + git_docs.DOCS_CSS)


def test_every_page_says_its_commit_and_when(repo, state):
    assert state(t=writes(a__md=PAGE % (("A",) * 3), config__schema=SCHEMA,
                          config__json={"jobs": {}})).returncode == 0
    commit = git_docs.git_out(str(repo.path), "rev-parse", "--short", "HEAD")
    pages = list((repo.path / "_state").rglob("*.html"))
    assert len(pages) == 4
    for page in pages:
        assert re.search("<footer><span>Built by git-docs build-state from "
                         f"commit {commit} on "
                         r"\d{4}-\d\d-\d\d \d\d:\d\d UTC</span>",
                         page.read_text()), page


def test_the_settings_page(repo, state):
    config = {"level": "high", "count": "1", "note": "-", "jobs": {
        "a b": {"steps": ["make", {"run": "x"}], "env": {"K": "<v>"}}},
        "open": {"a": 1, "more": [2]}}
    result = state(t=writes(config__json=config, config__schema=SCHEMA))
    assert result.returncode == 0, result.stderr
    page = (repo.path / "_state/t/config.json.html").read_text()
    link = '<a href="#jobs.a%20b">jobs.a b</a>'
    step = '<a href="#jobs.a%20b.steps%5B1%5D">jobs.a b.steps[1]</a>'
    assert rows(page) == [
        ("level", "<code>high</code>", "set here", "How &lt;loud&gt;."),
        # the text "1" is not the default, the number
        ("count", "<code>1</code>", "set here", ""),
        ("note", "<code>-</code>", "set here, as the default", "A word."),
        ("host", "", "not set", "Where it is."),
        ("jobs", f'<ul class="values">\n<li><code>a b</code>: {link}</li>\n'
         "</ul>\n", "set here", "By name."),
        ("open", '<a href="#open">open</a>', "set here", ""),
        ("steps", '<ul class="values">\n<li><code>make</code></li>\n'
         f"<li>{step}</li>\n</ul>\n", "set here", ""),
        ("env", "<code>{&quot;K&quot;: &quot;&lt;v&gt;&quot;}</code>",
         "set here", ""),
        ("run", "<code>x</code>", "set here", "What runs."),
        ("a", "<code>1</code>", "set here", ""),
        ("more", "<code>[2]</code>", "set here",
         "The schema does not describe it.")]
    for place in re.findall(r'href="#(.*?)"', page):
        assert page.count(f' id="{place}"') == 1, place
    # what the config leaves out
    assert state(t=writes(config__json={"jobs": {}}, config__schema=SCHEMA)
                 ).returncode == 0
    page = (repo.path / "_state/t/config.json.html").read_text()
    assert [(row[0], row[1], row[2]) for row in rows(page)] == [
        ("level", "<code>low</code>", "default"),
        ("count", "<code>1</code>", "default"),
        ("note", "<code>-</code>", "default"), ("host", "", "not set"),
        ("jobs", "<code>{}</code>", "set here"), ("open", "", "not set")]


def test_keys_of_a_form_are_described_beside_the_objects_own():
    form = {"properties": {"b": {"description": "B."}}, "required": ["b"]}
    schema = {"$schema": "x", "type": "object",
              "properties": {"a": {"description": "A."}},
              "oneOf": [{"type": "string"}, form]}
    reference, errors = git_docs.read_schema(schema, "s", "s")
    assert errors == []
    found = git_docs.Settings(reference, {"b": 1})
    assert found.findings == []
    assert rows(found.html) == [
        ("b", "<code>1</code>", "set here", "B."), ("a", "", "not set", "A.")]


def test_a_config_that_does_not_fit_its_schema(repo, state):
    """The site is written and shows what is wrong, and the build fails."""
    findings = ["config.json: jobs is missing",
                'config.json: level: expected "low" or "high", got 3',
                "config.json: unknown field extra (allowed: "
                "level, count, note, host, jobs, open)"]
    refused(state(t=writes(config__json={"level": 3, "extra": "x"},
                           config__schema=SCHEMA)),
            *[label("t") + line for line in findings],
            "git-docs build-state: the site is written all the same, and "
            "shows these settings as wrong")
    page = (repo.path / "_state/t/config.json.html").read_text()
    for line in findings:
        assert f"<li>{git_docs._e(line)}</li>" in page
    found = {row[0]: row[1:] for row in rows(page)}
    assert found["level"][:2] == (
        "<code>3</code>", "set here, <strong>wrong</strong>")
    assert found["jobs"][1] == "<strong>missing</strong>"
    assert found["extra"] == (
        "<code>x</code>", "set here, <strong>wrong</strong>",
        "The schema does not describe it.")


def test_a_config_that_is_no_object(repo, state):
    assert state(t=writes(config__json=[1], config__schema=SCHEMA)
                 ).returncode == 1
    page = (repo.path / "_state/t/config.json.html").read_text()
    assert "<li>config.json: expected object, got [1]</li>" in page
    assert "<p><code>[1]</code></p>" in page


KINDS = ("a command writes only Markdown files named <slug>.md (a-z, 0-9, -), "
         "config.json with config.schema, and <kind>.records, <kind>.schema, "
         "<kind>.view.json together")


@pytest.mark.parametrize("script,said", [
    *[(writes(ok__md=PAGE % (("A",) * 3)) + f'echo x > "$1/{name}"\n',
       f"{name}: {KINDS}")
      for name in ("a.html", "style.css", "a.js", "a.woff2", "a.png",
                   "a.json", "A.md")],
    ('mkdir "$1/sub"\n', f"sub: {KINDS}"),
    (writes(a__md="# A\n"), "a.md: no front matter (--- / name: ... / "
     "description: ... / ---)"),
    (writes(config__json={}), "config.json: a command writes both config.json "
     "and config.schema, or neither"),
    (writes(config__schema=SCHEMA), "config.schema: a command writes both "
     "config.json and config.schema, or neither"),
    (writes(config__json="{", config__schema=SCHEMA), "config.json: not valid "
     "JSON: Expecting property name enclosed in double quotes: line 1 column 2 "
     "(char 1)"),
    (writes(config__json={}, config__schema={}),
     'config.schema: not a JSON Schema (it has no "$schema")'),
    ("true\n", "it wrote no document"),
])
def test_what_a_tool_may_not_write(repo, state, script, said):
    refused(state(good=writes(a__md=PAGE % (("A",) * 3)), bad=script),
            label("bad") + said)
    assert not (repo.path / "_state").exists()


def test_a_document_in_the_place_of_the_sections_page(repo, state):
    refused(state(t=writes(index__md=PAGE % (("A",) * 3))),
            "config: tool t: index.md, which a command writes would be the "
            "page t/index.html, as the tool's own page is")
    assert not (repo.path / "_state").exists()


def test_a_failing_command(repo, state):
    refused(state(t="echo no such luck >&2\nexit 3\n"), "no such luck",
            "git-docs build-state: tool t (ci/t.sh) failed (exit 3)")
    assert not (repo.path / "_state").exists()


NOTHING = ("git-docs: build-state: the config names no tool in state.tools, "
           "so there is nothing to build\n")


@pytest.mark.parametrize("fields", [{}, {"state": {}},
                                    {"state": {"tools": []}}])
def test_without_a_tool_there_is_nothing_to_build(repo, fields):
    repo.config({"title": "T", "packages": [{"name": "p", "summary": "P."}],
                 **fields})
    result = repo.run("build-state")
    assert (result.returncode, result.stdout, result.stderr) == (
        2, "", NOTHING)


def test_without_a_commit(repo):
    repo.config({"title": "T", "packages": [{"name": "p", "summary": "P."}],
                 "state": {"tools": [{"name": "t", "command": ["sh"]}]}})
    result = repo.run("build-state")
    assert (result.returncode, result.stderr) == (
        2, "git-docs: build-state: the repository has no commit, which every "
        "page names\n")


def test_out(repo, state, tmp_path):
    script = writes(a__md=PAGE % (("A",) * 3))
    assert state("--out", str(tmp_path / "site"), t=script).returncode == 0
    assert (tmp_path / "site/t/a.html").is_file()
    assert not (repo.path / "_state").exists()
    repo.write("_state/mine.txt")
    result = state(t=script)
    assert result.returncode == 2
    assert "is not empty and holds no site" in result.stderr
    assert (repo.path / "_state/mine.txt").is_file()


def test_the_documented_example(repo):
    """The files of docs/state.md, as it shows them, build."""
    (config, schema, script, setting, runs, runs_schema, runs_view,
     more) = re.findall(
        r"(?ms)^```(?:jsonl?|bash)\n(.*?)^```$",
        (ROOT / "docs/state.md").read_text())
    repo.write("my-tool/config.json", config)
    repo.write("my-tool/config.schema", schema)
    repo.write("my-tool/state.sh", script + more)
    repo.write("my-tool/runs.jsonl", runs)
    repo.write("my-tool/runs.schema", runs_schema)
    repo.write("my-tool/runs.view.json", runs_view)
    (repo.path / "my-tool/state.sh").chmod(0o755)
    repo.config({"title": "T", "packages": [{"name": "p", "summary": "P."}],
                 **json.loads("{" + setting + "}")})
    repo.commit()
    result = repo.run("build-state")
    assert (result.returncode, result.stderr) == (0, "")
    section = (repo.path / "_state/my-tool/index.html").read_text()
    assert section.index("Settings") < section.index(
        'href="runs.records.html"') < section.index("Last changes")


def test_links_in_the_footer_of_every_page(repo):
    """Each site has its own, as written, a relative one from the site's
    top."""
    repo.script("ci/t.sh", writes(a__md=PAGE % (("A",) * 3)))
    repo.write("README.md", "# R\n")
    links = [{"label": "State & more", "url": "state/?a=1&b=2"},
             {"label": "Home", "url": "https://example.com/x/"},
             {"label": "Root", "url": "/up"}]
    config = {"title": "T", "packages": [
        {"name": "p", "summary": "P.", "documents": ["README.md"]}],
        "state": {"tools": [{"name": "t", "command": ["ci/t.sh"]}]}}
    repo.config(config)
    repo.commit()
    assert repo.run("build").returncode == 0
    assert "State &amp; more" not in (repo.path / "_site/index.html").read_text()
    config["links"] = links
    config["state"]["links"] = [{"label": "Docs", "url": "../index.html"}]
    repo.config(config)
    for command in ("build", "build-state"):
        result = repo.run(command)
        assert result.returncode == 0, result.stderr

    def footers(site):
        out = repo.path / site
        return {str(p.relative_to(out)): re.search(
            "<footer>.*</footer>", p.read_text())[0] for p in out.rglob("*.html")}
    pages = footers("_site")
    assert set(pages) == {"index.html", "p/index.html", "p/README.html"}
    for path, footer in pages.items():
        up = "../" * path.count("/")
        assert (f'<span><a href="{up}state/?a=1&amp;b=2">State &amp; more</a> · '
                '<a href="https://example.com/x/">Home</a> · '
                '<a href="/up">Root</a></span>') in footer, path
    pages = footers("_state")
    assert '<a href="../index.html">Docs</a>' in pages["index.html"]
    for path in ("t/index.html", "t/a.html"):
        assert '<a href="../../index.html">Docs</a>' in pages[path]
        assert "Home" not in pages[path]
