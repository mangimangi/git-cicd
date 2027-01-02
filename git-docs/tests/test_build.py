"""git-docs build: the site of the config, from the schemas, the
commands and the documents of its packages.

Each test builds its own repository (the `repo` fixture) and its own output
directories under its tmp_path. ci/setup.sh installs markdown, and the test of its absence removes it itself.
"""

import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import adapter_cases
import pytest

from tests.conftest import REPO_ROOT, ROOT, git_docs

FONT_DIR = ROOT / "templates" / "fonts"
WOFF2 = ["bricolage-grotesque-latin-opsz-normal.woff2",
         *[f"ibm-plex-sans-latin-{w}-normal.woff2" for w in (400, 600)],
         *[f"ibm-plex-mono-latin-{w}-normal.woff2" for w in (400, 500, 600)]]
LICENSES = ["OFL-bricolage-grotesque.txt", "OFL-ibm-plex-sans.txt",
            "OFL-ibm-plex-mono.txt"]
SITE_FONTS = WOFF2 + LICENSES

DIALECT = "https://json-schema.org/draft/2020-12/schema"
CONFIG_SCHEMA = {
    "$schema": DIALECT, "type": "object", "required": ["jobs"],
    "additionalProperties": False,
    "properties": {
        "jobs": {"description": "Job name -> job. Each runs its steps.",
                 "type": "object",
                 "additionalProperties": {"$ref": "#/$defs/job"}},
        "level": {"type": ["string", "array"], "default": "low",
                  "description": "How loud."}},
    "$defs": {"job": {"title": "A job", "type": "object", "properties": {
        "steps": {"type": "array", "items": {"type": "string"}}}}},
}
JSON_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "labels.json", "type": "object",
    "required": ["format"],
    "properties": {
        "format": {"const": 1, "description": "Format version"},
        "kind": {"enum": ["a", "b"], "default": "a",
                 "description": "Which kind"},
        "versions": {"type": "object"},
    },
}
README = """\
# tool-a

[The config](templates/config.schema), [a job](templates/config.schema#/$defs/job).

See [the guide](docs/guide.md#start), [the other tool](../tool-b/README.md),
[a file](templates/jobs.json), [a host](https://example.com/x),
[mail](mailto:a@example.com) and [here](#tool-a).

![logo](https://example.com/logo.png)

| a | b |
|---|---|
| 1 | 2 |
"""


PACKAGES = ("git-cicd", "git-vendored", "git-semver", "git-docs")


# What tool-a's command writes: <slug>.md, given the directory last.
COMMAND = """\
printf '%s\\n' "$PWD" "$@" > "$PWD/command-args"
cat > "$2/notes.md" <<'EOF'
---
name: Notes <a>
description: release notes
---
# Notes

See [more](more.md#end), [the tool](../tool-a/README.md) and
[the config](../../tool-a/templates/config.schema).
EOF
cat > "$2/more.md" <<'EOF'
---
name: More
description: more notes
---
# End

Back to [notes](notes.md).
EOF
"""


def tool_a(**fields):
    return {"name": "tool-a", "summary": "Does a thing.",
            "version_file": "tool-a/VERSION",
            "schemas": ["tool-a/templates/config.schema",
                        "tool-a/templates/labels.schema"],
            "commands": [["ci/reference.sh", "--fixed"]],
            "documents": ["tool-a/README.md", "tool-a/docs/guide.md"],
            **fields}


def tool_b(**fields):
    return {"name": "tool-b", "summary": "Uses tool-a.",
            "documents": ["tool-b/README.md"], **fields}


def write_json(repo, rel, data):
    repo.write(rel, json.dumps(data, indent=2) + "\n")


@pytest.fixture
def site_repo(repo):
    """A repository with two packages, tool-a and tool-b, and a config that
    says what to show of each."""
    write_json(repo, "tool-a/templates/config.schema", CONFIG_SCHEMA)
    write_json(repo, "tool-a/templates/labels.schema", JSON_SCHEMA)
    repo.script("ci/reference.sh", COMMAND)
    repo.write("tool-a/VERSION", "1.2.3\n")
    repo.write("tool-a/README.md", README)
    repo.write("tool-a/docs/guide.md", "# Guide\n\n## Start\n\nBack to "
               "[the README](../README.md).\n")
    repo.write("tool-b/README.md", "# tool-b\n\nSee [tool-a](../tool-a/"
               "README.md).\n")
    docs_config(repo)
    return repo


def docs_config(repo, *packages, **docs):
    repo.config({"title": "My tools",
                 "packages": list(packages) or [tool_a(), tool_b()], **docs})


def build(repo, out, *args):
    return repo.run("build", "--out", str(out), *args)


def files_of(out):
    return {str(p.relative_to(out)): p.read_bytes()
            for p in sorted(Path(out).rglob("*")) if p.is_file()}


# ── The site ────────────────────────────────────────────────────────────────

def test_build_writes_the_site(site_repo, tmp_path):
    out = tmp_path / "site"
    result = build(site_repo, out)
    assert result.returncode == 0, result.stderr
    assert result.stdout == f"wrote the site to {out}\n"
    assert set(files_of(out)) == {
        ".git-docs", "index.html", "style.css",
        "tool-a/index.html", "tool-a/notes.html", "tool-a/more.html",
        "tool-a/README.html", "tool-a/docs/guide.html",
        "tool-b/index.html", "tool-b/README.html"} | {
        f"fonts/{name}" for name in SITE_FONTS}
    index = (out / "index.html").read_text()
    assert "<h1>My tools</h1>" in index
    assert 'href="tool-a/index.html"' in index
    assert "Does a thing." in index


def test_default_out_is_the_configs(site_repo):
    result = site_repo.run("build")
    assert result.returncode == 0, result.stderr
    assert (site_repo.path / "_site" / "index.html").is_file()
    docs_config(site_repo, out="build/site")
    assert site_repo.run("build").returncode == 0
    assert (site_repo.path / "build/site/index.html").is_file()


def test_a_second_build_is_byte_identical(site_repo, tmp_path):
    out = tmp_path / "site"
    assert build(site_repo, out).returncode == 0
    first = files_of(out)
    assert build(site_repo, out).returncode == 0
    assert files_of(out) == first
    other = tmp_path / "elsewhere" / "site"
    assert build(site_repo, other).returncode == 0
    assert files_of(other) == first


def test_the_output_directory_is_emptied(site_repo, tmp_path):
    out = tmp_path / "site"
    assert build(site_repo, out).returncode == 0
    (out / "stale.html").write_text("old")
    assert build(site_repo, out).returncode == 0
    assert not (out / "stale.html").exists()


def test_a_directory_that_holds_no_site_is_refused(site_repo, tmp_path):
    out = tmp_path / "mine"
    out.mkdir()
    (out / "keep.txt").write_text("mine")
    result = build(site_repo, out)
    assert result.returncode == 2
    assert "holds no site of git-docs build (.git-docs)" in result.stderr
    assert (out / "keep.txt").read_text() == "mine"
    result = site_repo.run("build", "--out", ".")
    assert result.returncode == 2
    assert (site_repo.path / "tool-a" / "README.md").is_file()
    file = tmp_path / "a-file"
    file.write_text("x")
    result = build(site_repo, file)
    assert result.returncode == 2
    assert "is not a directory" in result.stderr


def test_an_empty_directory_is_used(site_repo, tmp_path):
    out = tmp_path / "empty"
    out.mkdir()
    assert build(site_repo, out).returncode == 0
    assert (out / "index.html").is_file()


def test_the_sections_of_a_packages_page(site_repo, tmp_path):
    _, page = built_page(site_repo, tmp_path)
    # each schema under its title, with the file it is at its right
    for heading, path in (
            ("config.schema", "tool-a/templates/config.schema"),  # no title
            ("labels.json", "tool-a/templates/labels.schema")):
        assert (f'<header><h2>{heading}</h2><span class="path">{path}'
                "</span></header>") in page, heading
    # the fields of each schema (test_schema.py)
    for name in ("jobs", "level", "steps", "format", "kind", "versions"):
        assert f'<code class="name">{name}</code>' in page
    # what the command wrote, by file name, then the documents as listed
    assert ('<h2>Reference</h2></header>\n<ul class="links">\n'
            '<li><a href="more.html">More</a><span>more notes</span></li>\n'
            '<li><a href="notes.html">Notes &lt;a&gt;</a>'
            "<span>release notes</span></li>\n</ul>") in page
    assert ('<h2>Guides</h2></header>\n<ul class="links">\n'
            '<li><a href="README.html">README.md</a></li>\n'
            '<li><a href="docs/guide.html">docs/guide.md</a></li>\n'
            "</ul>") in page


def test_a_package_of_which_nothing_is_shown(site_repo, tmp_path):
    docs_config(site_repo, {"name": "bare", "summary": "Has nothing."})
    out, page = built_page(site_repo, tmp_path, "bare/index.html")
    assert "Has nothing." in page
    assert "<section" not in page and "<aside" not in page
    assert package_rows((out / "index.html").read_text()) == [
        ("bare", "Has nothing.", None, None)]


def test_a_document_outside_its_packages_directory(site_repo, tmp_path):
    """It keeps its whole path, under the package's; links still reach it."""
    site_repo.write("docs/b.md", "[a](../tool-a/README.md)\n")
    site_repo.write("tool-b/README.md", "[b](../docs/b.md)\n")
    docs_config(site_repo, tool_a(), tool_b(
        documents=["./tool-b/README.md", "docs/b.md"]))
    out, page = built_page(site_repo, tmp_path, "tool-b/docs/b.html")
    assert 'href="../../tool-a/README.html"' in page
    assert 'href="docs/b.html"' in (out / "tool-b/README.html").read_text()


def test_documents_are_pages_with_their_links_rewritten(site_repo, tmp_path):
    out = tmp_path / "site"
    assert build(site_repo, out).returncode == 0
    readme = (out / "tool-a" / "README.html").read_text()
    assert 'href="docs/guide.html#start"' in readme
    assert 'href="../tool-b/README.html"' in readme
    assert 'href="#tool-a"' in readme
    # a link to a file that is no page, to another host, and an image:
    # their text
    assert "<span>a file</span>" in readme
    assert "<span>a host</span>" in readme
    assert "<span>mail</span>" in readme
    assert "<span>logo</span>" in readme
    assert not re.search(r"<th[ >]", readme) and "<td>a</td>" in readme
    guide = (out / "tool-a" / "docs" / "guide.html").read_text()
    assert 'href="../README.html"' in guide
    assert 'href="../../style.css"' in guide
    assert 'id="start"' in guide


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ("href", "src"):
                self.links.append(value)


def test_a_link_to_a_schema_reaches_its_reference(site_repo, tmp_path):
    out, _ = built_page(site_repo, tmp_path)
    readme = (out / "tool-a/README.html").read_text()
    assert ('<a href="index.html#config-schema">The config</a>, '
            '<a href="index.html#config-schema.job">a job</a>') in readme


def test_a_link_to_no_part_of_a_schema_fails(site_repo, tmp_path):
    """Nothing is written, and every such link is named."""
    site_repo.write("tool-b/README.md", "[a](../tool-a/templates/config.schema"
                    "#/$defs/none) [b](../tool-a/templates/labels.schema#x)\n")
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 2
    assert result.stderr.splitlines() == [
        f"tool-b/README.md: the link ../tool-a/templates/{link} names "
        "nothing in the schema"
        for link in ("config.schema#/$defs/none", "labels.schema#x")]
    assert not (tmp_path / "site").exists()


def test_links_are_relative_and_resolve(site_repo, tmp_path):
    out = tmp_path / "site"
    assert build(site_repo, out).returncode == 0
    for path in out.rglob("*.html"):
        parser = Links()
        parser.feed(path.read_text())
        assert parser.links, path
        for link in parser.links:
            assert not re.match(r"^[a-z]+:", link), (path, link)
            assert not link.startswith("/"), (path, link)
            target, _, part = link.partition("#")
            page = (path.parent / target).resolve() if target else path
            assert page.is_file(), (path, link)
            if part:
                assert f' id="{part}"' in page.read_text(), (path, link)
    for path in list(out.rglob("*.html")) + [out / "style.css"]:
        text = path.read_text()
        assert not re.search(
            r"""((src|href)=|url\(|@import)\s*["']?\s*(https?:)?//""",
            text), path
        assert "@import" not in text
        for url in re.findall(r"url\(([^)]*)\)", text):
            assert re.fullmatch(r"fonts/[a-z0-9-]+\.woff2", url), url
            assert (path.parent / url).is_file(), url


# ── The fonts ───────────────────────────────────────────────────────────────

def test_the_shipped_fonts_are_the_recorded_ones():
    """templates/fonts/ holds the six fonts, the licenses and SOURCES.md,
    which records where each font came from and its sha256."""
    assert {p.name for p in FONT_DIR.iterdir()} == {*SITE_FONTS,
                                                    "SOURCES.md"}
    recorded = {}
    for line in (FONT_DIR / "SOURCES.md").read_text().splitlines():
        cells = [c.strip().strip("`") for c in line.strip("|").split("|")]
        if len(cells) == 6 and cells[0].endswith(".woff2"):
            recorded[cells[0]] = cells[1:]
    assert set(recorded) == {p.name for p in FONT_DIR.glob("*.woff2")}
    total = 0
    for name, (package, version, path, size, sha256) in recorded.items():
        data = (FONT_DIR / name).read_bytes()
        assert package.startswith("@fontsource"), name
        assert re.fullmatch(r"\d+\.\d+\.\d+", version), name
        assert path == f"files/{name}"
        assert (int(size), sha256) == (
            len(data), hashlib.sha256(data).hexdigest()), name
        total += len(data)
    assert total < 200_000
    for name in LICENSES:
        assert "SIL Open Font License, Version 1.1" in (
            FONT_DIR / name).read_text()


def test_the_site_carries_the_fonts_and_their_licenses(site_repo, tmp_path):
    out = tmp_path / "site"
    assert build(site_repo, out).returncode == 0
    assert {p.name for p in (out / "fonts").iterdir()} == set(SITE_FONTS)
    for name in SITE_FONTS:
        assert (out / "fonts" / name).read_bytes() == \
            (FONT_DIR / name).read_bytes(), name
    css = (out / "style.css").read_text()
    faces = re.findall(r"@font-face \{([^}]*)\}", css)
    assert [re.search(r"url\(([^)]*)\)", f).group(1) for f in faces] == [
        f"fonts/{name}" for name in WOFF2]
    assert all("font-display: swap" in f for f in faces)
    assert "font-weight: 200 800" in faces[0]


@pytest.mark.parametrize("name", [WOFF2[0], LICENSES[2]])
def test_a_missing_font_fails_before_the_output_is_emptied(
        site_repo, tmp_path, name):
    """The tool copied with its templates, one font file taken away."""
    out = tmp_path / "site"
    assert build(site_repo, out).returncode == 0
    before = files_of(out)
    # an installed copy's path, which coverage counts as the tool's own
    tool = tmp_path / ".vendored" / "pkg" / "git-docs"
    tool.mkdir(parents=True)
    shutil.copy(ROOT / "git-docs", tool / "git-docs")
    adapter_cases.copy_shared(tool, "hosts")
    shutil.copytree(ROOT / "templates", tool / "templates")
    (tool / "templates" / "fonts" / name).unlink()
    result = subprocess.run(
        [sys.executable, str(tool / "git-docs"), "build", "--out",
         str(out)], cwd=site_repo.path, capture_output=True, text=True)
    assert result.returncode == 2
    assert len(result.stderr.splitlines()) == 1
    assert "build: cannot read " in result.stderr
    assert name in result.stderr
    assert files_of(out) == before


OWN = json.loads((REPO_ROOT / ".vendored/configs/git-docs.json").read_text())


def real_site(repo, tmp_path):
    """The site of this repository's own config, with the packages of this
    checkout copied in."""
    for package in PACKAGES:
        shutil.copytree(REPO_ROOT / package, repo.path / package,
                        ignore=shutil.ignore_patterns("tests", "__pycache__",
                                                      ".coverage*"))
    adapter_cases.copy_beside(repo.path)
    # a command of the other site, which has to be there
    repo.script("ci/state.sh", (REPO_ROOT / "ci/state.sh").read_text())
    repo.config(OWN)
    out = tmp_path / "site"
    result = build(repo, out)
    assert result.returncode == 0, result.stderr
    return out


def test_this_repositorys_site_has_each_package_together(repo, tmp_path):
    """Its schemas, what its commands wrote and its documents, all under the
    package: a file its config names that is not there, or a document no page
    of the config names, fails the pull request here."""
    out = real_site(repo, tmp_path)
    assert [p["name"] for p in OWN["packages"]] == list(PACKAGES)
    for package in OWN["packages"]:
        name = package["name"]
        root = REPO_ROOT / name
        shipped = {str(p.relative_to(REPO_ROOT))
                   for p in (root / "templates").glob("*.schema")}
        assert set(package.get("schemas", [])) == shipped
        assert set(package["documents"]) == {f"{name}/README.md"} | {
            str(p.relative_to(REPO_ROOT))
            for p in (root / "docs").glob("**/*.md")}
        page = (out / name / "index.html").read_text()
        for path in shipped:
            title = json.loads((REPO_ROOT / path).read_text())["title"]
            assert f'<h2>{title}</h2><span class="path">{path}<' in page
        made = [f"{name}-commands", f"{name}-jobs"]
        if (root / "git-host.requires.json").is_file():
            made.append(f"{name}-requires")
        for slug in made:
            assert f'href="{slug}.html"' in page
            assert (out / name / f"{slug}.html").is_file()
        commands = html.unescape(
            (out / f"{name}/{name}-commands.html").read_text())
        assert commands.count("EXIT STATUS\n") == len(
            re.findall(r"<h2 ", commands)), name
    assert {p.name for p in out.iterdir() if p.is_dir()} == {
        "fonts", *PACKAGES}
    for name in ("git-docs", "git-semver"):     # their READMEs link to it
        assert '<a href="../license.html">MIT</a>' in (
            out / name / "README.html").read_text()


def test_every_link_of_the_real_site_resolves(repo, tmp_path):
    """Those from a document to a part of a schema among them. Not the entries
    of the config's `links`, and no other: they are the author's and may lead
    anywhere, as the one to the state site does, which another build makes."""
    out, parts = real_site(repo, tmp_path), 0
    pages = {p.resolve(): p.read_text() for p in out.rglob("*.html")}
    for path, text in pages.items():
        up = "../" * (len(path.relative_to(out.resolve()).parts) - 1)
        for link in OWN["links"]:
            entry = f'<a href="{up}{link["url"]}">{link["label"]}</a>'
            assert text.count(entry) == 1, path
            text = text.replace(entry, "")
        for link in re.findall(r'<a [^>]*href="([^"]*)"', text):
            target, _, part = html.unescape(link).partition("#")
            page = (path.parent / target).resolve() if target else path
            assert page in pages, (path, link)
            if part:
                assert f' id="{part}"' in pages[page], (path, link)
                parts += ".html#" in link
    assert parts > 10


# ── The license ─────────────────────────────────────────────────────────────

MIT = "\n  MIT <License> \n\nCopyright (c) 2027 A & B\n\n* not *a list*\n"


@pytest.mark.parametrize("path", ["LICENSE", "./tool-a/COPYING.md"])
def test_the_license_has_a_page_and_every_footer_links_to_it(
        site_repo, tmp_path, path):
    """Also where a package has the file among its documents."""
    site_repo.write(path, MIT)
    site_repo.write("tool-b/README.md", f"[MIT](../{path}) [no](../AGENTS.md)\n")
    docs_config(site_repo, tool_a(documents=[path]), tool_b(),
                intro=f"Under [a license]({path}).", license=path)
    out, page = built_page(site_repo, tmp_path, "license.html")
    # a parser drops the first line break of a <pre>
    assert html.unescape(re.search(r"<pre>\n(.*?)</pre>", page, re.S)[1]) == MIT
    assert "<title>MIT &lt;License&gt; - My tools</title>" in page
    for path in out.rglob("*.html"):
        up = "../" * (len(path.relative_to(out).parts) - 1)
        footer = re.search(r"<footer>(.*?)</footer>", path.read_text())[1]
        assert (f'</span><span><a href="{up}license.html">MIT &lt;License&gt;'
                "</a></span><span>") in footer, path
    assert ('<a href="../license.html">MIT</a> <span>no</span>'
            in (out / "tool-b/README.html").read_text())
    assert ('<a href="license.html">a license</a>'
            in (out / "index.html").read_text())


def test_a_license_the_config_does_not_name_is_not_shown(site_repo, tmp_path):
    site_repo.write("LICENSE", MIT)
    site_repo.write("tool-b/README.md", "[MIT](../LICENSE)\n")
    out, page = built_page(site_repo, tmp_path, "tool-b/README.html")
    assert "<span>MIT</span>" in page
    assert not (out / "license.html").exists()
    for path in out.rglob("*.html"):
        assert "license" not in path.read_text().lower(), path


@pytest.mark.parametrize("content,expected", [
    (b"", "a license file must hold text"),
    (b" \n\n", "a license file must hold text"),
    (b"MIT \xe9\n", "it is not UTF-8 text")])
def test_a_license_that_cannot_be_shown(site_repo, tmp_path, content,
                                        expected):
    (site_repo.path / "LICENSE").write_bytes(content)
    docs_config(site_repo, license="LICENSE")
    result = build(site_repo, tmp_path / "site")
    assert (result.returncode, result.stderr) == (2, f"LICENSE: {expected}\n")
    assert not (tmp_path / "site").exists()


# ── Commands ────────────────────────────────────────────────────────────────

def test_a_command_is_given_a_directory_last(site_repo, tmp_path):
    out, notes = built_page(site_repo, tmp_path, "tool-a/notes.html")
    cwd, fixed, made = (site_repo.path / "command-args").read_text() \
        .splitlines()
    assert (cwd, fixed) == (str(site_repo.path), "--fixed")
    assert made != str(out) and Path(made).is_absolute()
    assert not Path(made).exists()  # removed after the build
    assert "<title>Notes &lt;a&gt; - My tools</title>" in notes
    assert '<p class="sum">release notes</p>' in notes
    assert 'href="more.html#end"' in notes
    # neither a page's source nor a schema's: its paths are its own
    assert "<span>the tool</span>" in notes
    assert "<span>the config</span>" in notes
    assert 'href="notes.html"' in (out / "tool-a/more.html").read_text()


WRITE = ('printf -- "---\\nname: $1\\ndescription: x\\n---\\n" '
         '> "$2/$1.md"\n')


def test_commands_run_in_order_each_in_a_directory_of_its_own(
        site_repo, tmp_path):
    site_repo.script("ci/write.sh", 'ls "$2" >> seen\n' + WRITE)
    docs_config(site_repo, tool_b(commands=[
        ["ci/write.sh", "z"], ["ci/write.sh", "a"]]))
    _, page = built_page(site_repo, tmp_path, "tool-b/index.html")
    assert page.index('href="z.html"') < page.index('href="a.html"')
    assert (site_repo.path / "seen").read_text() == ""


def test_a_program_without_a_slash_is_looked_up_on_the_path(site_repo,
                                                            tmp_path):
    """However it was installed; one with a slash is the repository's, also
    when the path has another of its name."""
    there = tmp_path / "bin"
    there.mkdir()
    for path, said in ((there / "renderer", "installed"),
                       (site_repo.path / "renderer", "own")):
        path.write_text(f"#!/bin/sh\nset -- {said} \"$1\"\n" + WRITE)
        path.chmod(0o755)
    docs_config(site_repo, tool_b(commands=[["renderer"], ["./renderer"]]))
    out = tmp_path / "site"
    result = site_repo.run("build", "--out", str(out), env={
        "PATH": f"{there}{os.pathsep}{os.environ['PATH']}"})
    assert result.returncode == 0, result.stderr
    assert (out / "tool-b/installed.html").is_file()
    assert (out / "tool-b/own.html").is_file()


def one_command(repo, tmp_path, body, *args):
    """The result of a build whose one command has this body."""
    repo.script("ci/one.sh", body)
    docs_config(repo, tool_b(commands=[["ci/one.sh", *args]]))
    result = build(repo, tmp_path / "site")
    assert not (tmp_path / "site").exists()
    return result.returncode, result.stderr


def test_a_failing_command_fails_the_build(site_repo, tmp_path):
    assert one_command(site_repo, tmp_path, "exit 3\n", "a b") == (
        1, "git-docs build: package tool-b: command 1 (ci/one.sh 'a b') "
        "failed (exit 3)\n")


def test_a_command_that_cannot_run_fails_the_build(site_repo, tmp_path):
    site_repo.write("ci/pages.sh", "no interpreter line\n", executable=True)
    docs_config(site_repo, tool_b(commands=[["ci/pages.sh"]]))
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 1
    assert "command 1 (ci/pages.sh) could not run: " in result.stderr


@pytest.mark.parametrize("body", [
    "# no front matter\n", "---\nname: Notes\n---\n",
    "---\nname: Notes\ndescription: x\n"])
def test_a_document_without_front_matter_fails(site_repo, tmp_path, body):
    site_repo.write("notes.md", body)
    code, said = one_command(site_repo, tmp_path, 'cp notes.md "$1/"\n')
    assert code == 1
    assert "command 1 (ci/one.sh): notes.md: no front matter" in said


def test_a_generated_file_whose_name_ends_in_a_newline_fails(site_repo,
                                                              tmp_path):
    site_repo.write("notes.md", "---\nname: N\ndescription: x\n---\n# N\n")
    code, said = one_command(site_repo, tmp_path,
                             'cp notes.md "$1/notes.md\n"\n')
    assert code == 1
    assert "a command writes only Markdown files named <slug>.md" in said


@pytest.mark.parametrize("body,expected", [
    *[(make, "a command writes only Markdown files named <slug>.md")
      for make in ('mkdir "$1/sub"\n', 'echo x > "$1/a.txt"\n',
                   'echo x > "$1/Upper.md"\n')],
    ("exit 0\n", "command 1 (ci/one.sh): it wrote no document")])
def test_what_a_command_must_write(site_repo, tmp_path, body, expected):
    code, said = one_command(site_repo, tmp_path, body)
    assert code == 1 and expected in said


def test_a_document_that_is_not_utf_8_is_named(site_repo, tmp_path):
    """One a command writes, and a hand-written one."""
    (site_repo.path / "notes.md").write_bytes(
        b"---\nname: N\ndescription: d\n---\ncaf\xe9\n")
    code, said = one_command(site_repo, tmp_path, 'cp notes.md "$1/"\n')
    assert (code, said) == (
        1, "git-docs build: package tool-b: command 1 (ci/one.sh): notes.md: "
        "it is not UTF-8 text\n")
    docs_config(site_repo, tool_b(documents=["notes.md"]))
    result = build(site_repo, tmp_path / "site")
    assert (result.returncode, result.stderr) == (
        2, "notes.md: it is not UTF-8 text\n")


def test_two_documents_of_one_page_are_refused(site_repo, tmp_path):
    """Neither replaces the other unseen: two commands' files, a command's
    and a hand-written one, the package's own page."""
    site_repo.script("ci/write.sh", WRITE)
    site_repo.write("tool-b/a.md", "# a\n")
    docs_config(site_repo, tool_b(
        commands=[["ci/write.sh", n] for n in ("a", "a", "index")],
        documents=["tool-b/a.md"]))
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 2
    made = "which a command writes"
    assert result.stderr.splitlines() == [
        f"config: package tool-b: {what} would be the page tool-b/{page}, as "
        f"{other} is" for what, page, other in (
            (f"a.md, {made}", "a.html", f"a.md, {made}"),
            (f"index.md, {made}", "index.html", "the package's own page"),
            ("tool-b/a.md", "a.html", f"a.md, {made}"))]
    assert not (tmp_path / "site").exists()


def test_front_matter_parsing():
    fields, body = git_docs.parse_front_matter(
        "---\nname: A: b\ndescription: c\nignored line\n---\n# x\n")
    assert fields == {"name": "A: b", "description": "c"}
    assert body == "# x\n"
    assert git_docs.parse_front_matter("") == (None, "")


# ── Broken files and config ─────────────────────────────────────────────────

@pytest.mark.parametrize("content,expected", [
    ({"fields": {"a": {}}}, 'not a JSON Schema (it has no "$schema")'),
    ([], 'not a JSON Schema (it has no "$schema")'),
    ({"$schema": DIALECT, "title": 3}, "the top level: title is not valid: 3"),
    ({"$schema": DIALECT, "allOf": [{}]}, "the top level: git-docs does not "
     "know allOf, so it would be neither shown nor checked"),
    ("{", "not valid JSON: Expecting property name")])
def test_a_broken_schema_fails_before_a_command_runs(site_repo, tmp_path,
                                                     content, expected):
    site_repo.write("tool-a/templates/config.schema", content if isinstance(
        content, str) else json.dumps(content))
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 2
    assert result.stderr.startswith(
        f"tool-a/templates/config.schema: {expected}")
    assert not (tmp_path / "site").exists()
    assert not (site_repo.path / "command-args").exists()


def test_a_file_that_cannot_be_read(site_repo):
    path = str(site_repo.path / "none.schema")
    assert git_docs._read_json(path, "none.schema") == (
        None, ["none.schema: cannot read it: No such file or directory"])


def test_every_broken_file_is_said(site_repo, tmp_path):
    for name in ("config", "labels"):
        site_repo.write(f"tool-a/templates/{name}.schema", "{not json")
    site_repo.write("tool-a/VERSION", "")
    lines = build(site_repo, tmp_path / "site").stderr.splitlines()
    assert [line.split(":")[0] for line in lines] == [
        "tool-a/VERSION", "tool-a/templates/config.schema",
        "tool-a/templates/labels.schema"]


def test_an_invalid_config_fails_before_anything(site_repo, tmp_path):
    site_repo.config({"title": ""})
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 2
    assert "config: title: expected text that matches" in result.stderr


def test_without_markdown_one_line_and_exit_2(site_repo, tmp_path):
    """The condition is made here: a module named markdown that cannot be
    imported shadows the installed one."""
    shadow = tmp_path / "shadow"
    shadow.mkdir()
    (shadow / "markdown.py").write_text("raise ImportError('no markdown')\n")
    result = site_repo.run("build", "--out", str(tmp_path / "site"),
                           env={"PYTHONPATH": str(shadow)})
    assert result.returncode == 2
    assert result.stderr == ("git-docs build: needs the Python package "
                             "markdown (pip install markdown)\n")
    assert result.stdout == ""


def test_in_process_build(site_repo, tmp_path, monkeypatch):
    """The command as a function, so its lines are measured in-process
    too."""
    monkeypatch.chdir(site_repo.path)
    out = tmp_path / "site"
    assert git_docs.main(["build", "--out", str(out)]) == 0
    assert (out / "index.html").is_file()
    assert sys.modules["markdown"] is not None


# ── The page form ───────────────────────────────────────────────────────────

def built_page(site_repo, tmp_path, rel="tool-a/index.html"):
    out = tmp_path / "site"
    result = build(site_repo, out)
    assert result.returncode == 0, result.stderr
    return out, (out / rel).read_text()


def pill(kind, text, form):
    return f'<span class="pill {form}" title="{kind}">{text}</span>'


FRONT = {"title": "my-tools",
         "intro": "Tools under `.vendored/` & [more](tool-a/README.md), "
                  "[a host](https://example.com/).",
         "flow": [{"label": "Change", "text": "A <pull> request opens."},
                  {"label": "Run", "text": "Only `needed` jobs run."},
                  {"label": "Verdict", "text": "One status."}]}
# every kind of page, and the package each belongs to
KINDS = {"index.html": None, "tool-a/notes.html": "tool-a",
         "tool-a/more.html": "tool-a",
         "tool-a/index.html": "tool-a", "tool-a/README.html": "tool-a",
         "tool-a/docs/guide.html": "tool-a", "tool-b/index.html": "tool-b",
         "tool-b/README.html": "tool-b"}


@pytest.fixture
def full_site(site_repo, tmp_path):
    """{path: text} of a site with every kind of page."""
    docs_config(site_repo, **FRONT)
    out, _ = built_page(site_repo, tmp_path)
    return {str(p.relative_to(out)): p.read_text()
            for p in out.rglob("*") if p.suffix in (".html", ".css")}


def test_every_page_has_the_top_bar_and_the_footer(full_site):
    pages = {p: t for p, t in full_site.items() if p.endswith(".html")}
    assert set(pages) == set(KINDS)
    whose = {None: "my-tools", "tool-a": "tool-a 1.2.3", "tool-b": "tool-b"}
    for path, package in KINDS.items():
        bar = re.search(r'<header class="bar">\n(.*?)</header>', pages[path],
                        re.S).group(1)
        assert ('<a class="mark" href="' + "../" * path.count("/")
                + 'index.html">my<span class="dash">-</span>tools</a>') in bar
        links = re.findall(r'<a href="([^"]*)"'
                           r'( aria-current="page")?>([^<]*)</a>', bar)
        at = Path(path).parent
        targets = [(os.path.normpath(at / href), bool(current), text)
                   for href, current, text in links]
        assert targets == [
            (f"{name}/index.html", name == package, name)
            for name in ("tool-a", "tool-b")], path
        footer = re.search(r"<footer>(.*?)</footer>", pages[path]).group(1)
        assert footer == (
            "<span>Built by git-docs build</span>"
            f"<span>{whose[package]}</span>"), path


def test_a_package_page_has_a_head_and_lists_its_sections(full_site):
    page = full_site["tool-a/index.html"]
    head = page[page.index('<div class="pkg-head">'):
                page.index('<div class="cols">')]
    assert ('<p class="crumb"><a href="../index.html">my-tools</a> / package'
            "</p>\n<h1>tool-a</h1>\n<p class=\"sum\">Does a thing.</p>\n"
            '<div class="facts">') in head
    assert ('<div class="facts">' + pill("version", "v1.2.3", "solid")
            + "".join(pill("count", text, "quiet") for text in (
                "2 schemas", "2 references", "2 guides")) + "</div>") in head
    toc = re.search(r'<aside class="toc" aria-label="On this page">(.*?)'
                    "</aside>", page, re.S).group(1)
    entries = re.findall(r'<a href="#([^"]+)">(.*?) <span>(\d+)</span></a>',
                         toc)
    assert [(title, int(n)) for _, title, n in entries] == [
        ("config.schema", 3),  # those of the file and of a job
        ("labels.json", len(JSON_SCHEMA["properties"])),
        ("Reference", 2), ("Guides", 2)]
    assert [name for name, _, _ in entries] == re.findall(
        r'<section class="file" id="([^"]+)">', page)


def test_ids_are_unique_on_every_page(site_repo, tmp_path):
    """Also where two sections have one title."""
    schemas = []
    for i, title in enumerate(("same.json", "same.json", "same-json-2",
                               "...", "Guides")):
        schemas.append(f"tool-a/{i}.schema")
        write_json(site_repo, schemas[-1], {**JSON_SCHEMA, "title": title})
    site_repo.write("tool-a/README.md", "# tool-a\n")
    docs_config(site_repo, tool_a(schemas=schemas))
    out, page = built_page(site_repo, tmp_path)
    assert re.findall(r'<section class="file" id="([^"]+)">', page) == [
        "same-json", "same-json-2", "same-json-2-2", "s", "guides",
        "reference", "guides-2"]
    for path in out.rglob("*.html"):
        ids = re.findall(r' id="([^"]*)"', path.read_text())
        assert len(ids) == len(set(ids)), path


def test_no_script_handler_or_style_on_any_page(full_site):
    for path, text in full_site.items():
        if path.endswith(".html"):
            assert "<script" not in text, path
            assert not re.search(r"<[^>]*\s(on[a-z]+|style)=", text), path


def test_every_class_is_styled_and_every_rule_is_used(full_site):
    """No rule of the stylesheet names a class that no page has and the viewer
    does not draw."""
    css = full_site.pop("style.css")
    rules = re.sub(r"/\*.*?\*/", "", css[css.index("* { box-sizing"):],
                   flags=re.S)
    selectors = " ".join(re.findall(r"([^{}]*)\{", rules))
    styled = set(re.findall(r"\.([a-z][a-z-]*)", selectors))
    used = {c for text in full_site.values()
            for names in re.findall(r' class="([^"]*)"', text)
            for c in names.split()}
    used |= set(re.findall(r'className: "([a-z-]+)"',
                           (ROOT / "templates/records.js").read_text()))
    assert styled <= used, styled - used


def package_rows(index):
    """[(name, summary, version or None, counts or None)] of a front
    page."""
    return [tuple(html.unescape(v) if v else None for v in row)
            for row in re.findall(
                r'<li><a href="[^"]*">\n<h3>([^<]*)</h3>\n<p>([^<]*)</p>\n'
                r'(?:<span class="ver">([^<]*)</span>\n)?'
                r'(?:<span class="counts">([^<]*)</span>\n)?</a></li>',
                index)]


def test_the_front_page_has_the_intro_and_the_steps(full_site):
    index = full_site["index.html"]
    assert ('<div class="hero">\n<h1>my<span class="dash">-</span>tools</h1>'
            "\n<p>Tools under <code>.vendored/</code> &amp; "
            '<a href="tool-a/README.html">more</a>, <span>a host</span>.</p>'
            "\n</div>\n"
            '<ol class="flow">\n'
            "<li><b>Change</b><span>A &lt;pull&gt; request opens.</span></li>"
            "\n<li><b>Run</b><span>Only `needed` jobs run.</span></li>\n"
            "<li><b>Verdict</b><span>One status.</span></li>\n</ol>\n"
            '<h2 class="label">Packages</h2>\n<ul class="pkgs">\n') in index
    css = full_site["style.css"]  # the last step is the inverted one
    assert re.search(r"\.flow li:last-child \{ background: var\(--ink\);\s+"
                     r"color: var\(--paper\);", css)


def test_the_front_page_without_intro_and_flow(site_repo, tmp_path):
    _, index = built_page(site_repo, tmp_path, "index.html")
    assert ('<div class="hero">\n<h1>My tools</h1>\n</div>\n'
            '<h2 class="label">Packages</h2>\n') in index
    assert 'class="flow"' not in index


def test_versions_and_counts_follow_the_packages(site_repo, tmp_path):
    _, index = built_page(site_repo, tmp_path, "index.html")
    assert package_rows(index) == [
        ("tool-a", "Does a thing.", "1.2.3",
         "2 schemas · 2 references · 2 guides"),
        ("tool-b", "Uses tool-a.", None, "1 guide")]
    site_repo.write("tool-a/VERSION", "2.0.0-rc.1")
    docs_config(site_repo, tool_a(commands=[], schemas=[
        "tool-a/templates/config.schema"]), tool_b())
    out, index = built_page(site_repo, tmp_path, "index.html")
    assert package_rows(index)[0][2:] == ("2.0.0-rc.1",
                                          "1 schema · 2 guides")
    page = (out / "tool-a" / "index.html").read_text()
    assert ('<div class="facts">' + pill("version", "v2.0.0-rc.1", "solid")
            + pill("count", "1 schema", "quiet")
            + pill("count", "2 guides", "quiet") + "</div>") in page
    assert "<span>tool-a 2.0.0-rc.1</span></footer>" in page
    # a package whose version file the config does not name shows none
    b = (out / "tool-b" / "index.html").read_text()
    assert '<div class="facts">' + pill("count", "1 guide", "quiet") \
        + "</div>" in b
    assert "<span>tool-b</span></footer>" in b


@pytest.mark.parametrize("content", ["1.2.3\n\n", "\n 1.2.3"])
def test_white_space_around_a_version_is_not_its(site_repo, tmp_path, content):
    site_repo.write("tool-a/VERSION", content)
    out = tmp_path / "site"
    assert build(site_repo, out).returncode == 0
    assert "<span>tool-a 1.2.3</span></footer>" in (
        out / "tool-a" / "index.html").read_text()


@pytest.mark.parametrize("content", ["", "\n", "  \n", "1.2.3\n1.2.4\n"])
def test_a_version_file_that_is_not_one_line(site_repo, tmp_path, content):
    site_repo.write("tool-a/VERSION", content)
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 2
    assert result.stderr.splitlines() == [
        "tool-a/VERSION: a version file must hold one non-empty line"]
    assert not (tmp_path / "site").exists()


@pytest.mark.parametrize("title,expected", [
    ("git-tools", 'git<span class="dash">-</span>tools'),
    ("tools of git-", 'tools of git<span class="dash">-</span>'),
    ("a - b & c-d", 'a <span class="dash">-</span> b &amp; '
                    'c<span class="dash">-</span>d'),
    ("tools", "tools"),
])
def test_every_hyphen_of_the_title_is_a_bar(
        site_repo, tmp_path, title, expected):
    docs_config(site_repo, title=title)
    _, index = built_page(site_repo, tmp_path, "index.html")
    assert f"<h1>{expected}</h1>" in index
    assert f'href="index.html">{expected}</a>' in index
    assert f"<title>{html.escape(title)}</title>" in index


def test_a_second_build_with_intro_and_flow_is_byte_identical(site_repo,
                                                               tmp_path):
    docs_config(site_repo, **FRONT)
    for name in ("one", "two"):
        assert build(site_repo, tmp_path / name).returncode == 0
    assert files_of(tmp_path / "one") == files_of(tmp_path / "two")


def test_no_column_labels_anywhere(site_repo, tmp_path):
    out, _ = built_page(site_repo, tmp_path)
    for path in out.rglob("*.html"):
        assert not re.search(r"<th[ >]", path.read_text()), path


def colours(css):
    """Every colour value the stylesheet names, as (r, g, b)."""
    found = []
    for value in re.findall(r"#[0-9a-fA-F]{3,8}\b", css):
        h = value[1:]
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h[:3])
        found.append(tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)))
    for value in re.findall(r"rgba?\(([^)]*)\)", css):
        found.append(tuple(int(float(v)) for v in
                           re.split(r"[ ,/]+", value.strip())[:3]))
    return found


def test_black_white_and_greys_only_light_and_dark(site_repo, tmp_path):
    out, _ = built_page(site_repo, tmp_path)
    css = (out / "style.css").read_text()
    used = colours(css)
    assert used
    assert all(r == g == b for r, g, b in used), used
    assert not re.search(r"\b(hsla?|oklch|lab|lch|color)\(", css)
    named = re.findall(r":\s*([a-z]+)\s*;", css)
    for word in named:
        assert word not in ("red", "blue", "green", "orange", "purple",
                            "navy", "teal"), word
    assert "@media (prefers-color-scheme: dark)" in css
    light, _, dark = css.partition("@media (prefers-color-scheme: dark)")
    for part, values in (
            (light, "#ffffff #0a0a0a #5c5c5c #d9d9d9 #f3f3f3"),
            (dark, "#0a0a0a #f5f5f5 #a3a3a3 #2e2e2e #161616")):
        for name, value in zip(("paper", "ink", "soft", "hair", "wash"),
                               values.split()):
            assert f"--{name}: {value};" in part, name
    # no colour in any page either: icons draw in the text's colour
    for path in out.rglob("*.html"):
        text = path.read_text()
        assert "style=" not in text and "fill=\"#" not in text


def test_readable_at_phone_width(site_repo, tmp_path):
    out, page = built_page(site_repo, tmp_path)
    assert ('<meta name="viewport" content="width=device-width, '
            'initial-scale=1">') in page
    css = (out / "style.css").read_text()
    assert "overflow-wrap: anywhere" in css  # long names wrap
    # only a code block and a table scroll sideways
    assert re.findall(r"([^{}]*)\{[^{}]*overflow-x: auto", re.sub(
        r"/\*.*?\*/", "", css, flags=re.S)) == ["\npre ", "\ntable "]
    assert "flex-wrap: wrap" in css  # pills wrap
    assert not re.search(r"(?<![-\w])width:\s*\d+px", css)  # no fixed width
    # the columns stack
    one = "{ grid-template-columns: minmax(0, 1fr);"
    wide, narrow = css.split("@media (max-width: 820px)")[1].split(
        "@media (max-width: 640px)")
    assert f".cols {one}" in wide
    assert ".toc { position: static;" in wide
    assert re.search(r"\.flow \{ grid-auto-flow: row;\s+grid-template-columns:"
                     r" repeat\(2, minmax\(0, 1fr\)\)", narrow)
