"""git-cicd docs build: the docs section's site, from contracts and steps.

Each test builds its own repository (the `repo` fixture) and its own output
directories under its tmp_path. markdown is a dependency of docs build only;
ci/setup.sh installs it, and the test of its absence removes it itself.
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

import markdown  # noqa: F401  (docs build needs it; ci/setup.sh installs it)
import pytest

from tests.conftest import REPO_ROOT, git_cicd

FONT_DIR = REPO_ROOT / "git-cicd" / "templates" / "fonts"
WOFF2 = ["bricolage-grotesque-latin-opsz-normal.woff2",
         *[f"ibm-plex-sans-latin-{w}-normal.woff2" for w in (400, 600)],
         *[f"ibm-plex-mono-latin-{w}-normal.woff2" for w in (400, 500, 600)]]
LICENCES = ["OFL-bricolage-grotesque.txt", "OFL-ibm-plex-sans.txt",
            "OFL-ibm-plex-mono.txt"]
SITE_FONTS = WOFF2 + LICENCES

JOBS = {"test": {"on": ["open"], "branches": ["**"],
                 "steps": ["ci/test.sh"]}}

FIELDS_SCHEMA = {"fields": {
    "jobs": {"type": "object", "required": True,
             "description": "Job name -> job. Each job runs its steps."},
    "level": {"type": ["string", "array"], "required": False,
              "default": "low",
              "description": "How loud. A longer explanation follows here."},
}}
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
JOBS_FILE = {"source": "tool-a", "jobs": {
    "check-thing": {"name": "Check Thing", "on": ["open", "cron"],
                    "cron": "0 6 * * 1", "branches": ["main"],
                    "secrets": ["CICD_READ_TOKEN"],
                    "steps": [".vendored/pkg/tool-a/check",
                              [".vendored/pkg/tool-a/run", "--all"]]},
    "by-hand": {"on": [], "branches": ["main"], "steps": ["x"]},
}}
CLI_MD = """\
# tool-a commands

Generated.

## tool-a

```text
usage: tool-a [-h] COMMAND

positional arguments:
  COMMAND
    sub       do it to x (and
              then to y) in the (tool-
              a.json) file
    a-long-name
              has its description
              below
    gone      described, but no command

options:
  -h, --help  show this help message and exit

FILES
  thing.json
      read

EXIT STATUS
  0  ok
```

## tool-a sub

```text
usage: tool-a sub [-h] <x> & "y"

positional arguments:
  {patch,minor}  How much
                 to raise
```

## tool-a a-long-name

```text
usage: tool-a a-long-name [-h] {deep} ...

positional arguments:
  {deep}
    deep      goes deeper
```

## tool-a a-long-name deep

```text
usage: tool-a a-long-name deep
```

## tool-a bare

```text
usage: tool-a bare
```

## tool-ab

```text
usage: tool-ab
```
"""
REQUIRES = {"format": 1, "tool": "tool-a", "requires": [
    {"fact": "branch.required_statuses", "pattern": "main",
     "is": ["Verdict"], "why": "A verdict must pass. More words here."},
    {"fact": "secret.present", "name": "CICD_READ_TOKEN", "is": True,
     "why": "reads"},
    {"fact": "ci.schedules_enabled", "is": True, "why": "cron"},
]}
README = """\
# tool-a

See [the guide](docs/guide.md#start), [the other tool](../tool-b/README.md),
[a file](templates/jobs.json), [a host](https://example.com/x),
[mail](mailto:a@example.com) and [here](#tool-a).

![logo](https://example.com/logo.png)

| a | b |
|---|---|
| 1 | 2 |
"""


def contract_a(**extra):
    doc = {
        "format": 1, "name": "tool-a", "summary": "Does a thing.",
        "config": [{"path": ".vendored/configs/tool-a.json",
                    "schema": "templates/config.schema",
                    "description": "settings"},
                   {"path": "labels.json", "schema": "templates/labels.schema"},
                   {"path": "plain.json"}],
        "jobs": "templates/jobs.json",
        "commands": [{"name": "tool-a", "help": "docs/cli.md"}],
        "files": [{"path": "thing.json", "access": "rw", "optional": True,
                   "format": "JSON", "description": "a thing"},
                  {"path": "other.json", "access": "r"},
                  {"path": "elsewhere.json", "owner": "tool-z",
                   "access": "r"}],
        "env": [{"name": "TOOL_A_TOKEN", "description": "a token"},
                {"name": "TOOL_A_SET", "access": "w"}],
        "requires": "git-host.requires.json",
        "docs": ["README.md", "docs/guide.md"],
    }
    doc.update(extra)
    return doc


def contract_b():
    return {"format": 1, "name": "tool-b", "summary": "Uses tool-a.",
            "files": [{"path": "thing.json", "owner": "tool-a",
                       "access": "r"}],
            "env": [{"name": "TOOL_A_TOKEN", "owner": "tool-a",
                     "access": "r"}],
            "docs": ["README.md"]}


def write_json(repo, rel, data):
    repo.write(rel, json.dumps(data, indent=2) + "\n")


@pytest.fixture
def site_repo(repo):
    """A repository with two packages, tool-a and tool-b, and a docs
    section naming their contracts."""
    repo.script("ci/test.sh")
    write_json(repo, "tool-a/contract.json", contract_a())
    write_json(repo, "tool-a/templates/config.schema", FIELDS_SCHEMA)
    write_json(repo, "tool-a/templates/labels.schema", JSON_SCHEMA)
    write_json(repo, "tool-a/templates/jobs.json", JOBS_FILE)
    write_json(repo, "tool-a/git-host.requires.json", REQUIRES)
    repo.write("tool-a/docs/cli.md", CLI_MD)
    repo.write("tool-a/VERSION", "1.2.3\n")
    repo.write("tool-a/README.md", README)
    repo.write("tool-a/docs/guide.md", "# Guide\n\n## Start\n\nBack to "
               "[the README](../README.md).\n")
    write_json(repo, "tool-b/contract.json", contract_b())
    repo.write("tool-b/README.md", "# tool-b\n\nSee [tool-a](../tool-a/"
               "README.md).\n")
    docs_config(repo)
    return repo


def docs_config(repo, **docs):
    section = {"title": "My tools",
               "contracts": ["tool-a/contract.json", "tool-b/contract.json"]}
    section.update(docs)
    repo.config({"jobs": JOBS, "docs": section})


def build(repo, out, *args):
    return repo.run("docs", "build", "--out", str(out), *args)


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
        ".git-cicd-docs", "index.html", "style.css", "shared.html",
        "tool-a/index.html", "tool-a/README.html", "tool-a/docs/guide.html",
        "tool-b/index.html", "tool-b/README.html"} | {
        f"fonts/{name}" for name in SITE_FONTS}
    index = (out / "index.html").read_text()
    assert "<h1>My tools</h1>" in index
    assert 'href="tool-a/index.html"' in index
    assert "Does a thing." in index
    assert 'href="shared.html"' in index


def test_default_out_is_the_docs_sections(site_repo):
    result = site_repo.run("docs", "build")
    assert result.returncode == 0, result.stderr
    assert (site_repo.path / "_site" / "index.html").is_file()
    docs_config(site_repo, out="build/site")
    assert site_repo.run("docs", "build").returncode == 0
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
    assert "holds no site of docs build (.git-cicd-docs)" in result.stderr
    assert (out / "keep.txt").read_text() == "mine"
    result = site_repo.run("docs", "build", "--out", ".")
    assert result.returncode == 2
    assert (site_repo.path / "tool-a" / "contract.json").is_file()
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


def test_contract_page_sections(site_repo, tmp_path):
    out = tmp_path / "site"
    assert build(site_repo, out).returncode == 0
    page = (out / "tool-a" / "index.html").read_text()
    # each section's title, and the path it comes from at its right
    for heading, path in (
            ("tool-a.json", ".vendored/configs/tool-a.json"),
            ("labels.json", "labels.json"), ("plain.json", "plain.json"),
            ("Jobs", "tool-a/templates/jobs.json"),
            ("Commands", "tool-a/docs/cli.md"),
            ("Files", "tool-a/contract.json"),
            ("Environment", "tool-a/contract.json"),
            ("Host requirements", "tool-a/git-host.requires.json"),
            ("Documents", "tool-a/contract.json")):
        assert (f'<header><h2>{heading}</h2><span class="path">{path}'
                "</span></header>") in page, heading
    # fields format and JSON Schema keys, with types
    assert '<code class="name">jobs</code>' in page
    assert '<code class="name">level</code>' in page
    assert "string|array" in page
    assert '<code class="name">format</code>' in page
    assert '<code class="name">kind</code>' in page
    assert "&quot;a&quot;|&quot;b&quot;" in page
    # jobs: steps in order, triggers, branches, secrets
    assert ("<li>.vendored/pkg/tool-a/check</li>\n"
            "<li>.vendored/pkg/tool-a/run --all</li>") in page
    assert "Check Thing" in page and "CICD_READ_TOKEN" in page
    assert "cron 0 6 * * 1" in page
    assert ">manual<" in page
    # the command's help and its subcommand's, escaped; not tool-ab's
    assert "<summary>tool-a sub --help</summary>" in page
    assert "&lt;x&gt; &amp; &quot;y&quot;" in page
    assert "tool-ab" not in page
    # files and variables, a reference to a package not rendered
    assert "<code>thing.json</code>" in page and "a thing" in page
    assert "defined by tool-z" in page
    assert '<code class="name">TOOL_A_TOKEN</code>' in page
    # host requirements
    assert "branch.required_statuses" in page and "A verdict must pass" in page
    assert ">CICD_READ_TOKEN<" in page
    assert 'href="docs/guide.html"' in page
    assert 'href="../shared.html"' in page


def test_shared_page_joins_definitions_and_references(site_repo, tmp_path):
    out = tmp_path / "site"
    assert build(site_repo, out).returncode == 0
    shared = (out / "shared.html").read_text()
    assert '<code class="name">thing.json</code>' in shared
    assert '<p class="comment"># JSON</p>' in shared
    assert '<code class="name">TOOL_A_TOKEN</code>' in shared
    assert "other.json" not in shared  # nobody references it
    b = (out / "tool-b" / "index.html").read_text()
    assert 'defined by <a href="../tool-a/index.html">tool-a</a>' in b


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
            target = link.partition("#")[0]
            if target:
                assert (path.parent / target).resolve().is_file(), \
                    (path, link)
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
    """templates/fonts/ holds the six fonts, the licences and SOURCES.md,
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
    for name in LICENCES:
        assert "SIL Open Font License, Version 1.1" in (
            FONT_DIR / name).read_text()


def test_the_site_carries_the_fonts_and_their_licences(site_repo, tmp_path):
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


@pytest.mark.parametrize("name", [WOFF2[0], LICENCES[2]])
def test_a_missing_font_fails_before_the_output_is_emptied(
        site_repo, tmp_path, name):
    """The tool copied with its templates, one font file taken away."""
    out = tmp_path / "site"
    assert build(site_repo, out).returncode == 0
    before = files_of(out)
    # an installed copy's path, which coverage counts as the tool's own
    tool = tmp_path / ".vendored" / "pkg" / "git-cicd"
    tool.mkdir(parents=True)
    shutil.copy(REPO_ROOT / "git-cicd" / "git-cicd", tool / "git-cicd")
    shutil.copytree(REPO_ROOT / "git-cicd" / "templates", tool / "templates")
    (tool / "templates" / "fonts" / name).unlink()
    result = subprocess.run(
        [sys.executable, str(tool / "git-cicd"), "docs", "build", "--out",
         str(out)], cwd=site_repo.path, capture_output=True, text=True)
    assert result.returncode == 2
    assert len(result.stderr.splitlines()) == 1
    assert "docs build: cannot read the font file" in result.stderr
    assert name in result.stderr
    assert files_of(out) == before


def real_site(repo, tmp_path):
    """The site of this checkout's three packages, copied in."""
    for package in ("git-cicd", "git-vendored", "git-semver"):
        shutil.copytree(REPO_ROOT / package, repo.path / package,
                        ignore=shutil.ignore_patterns("tests", "__pycache__",
                                                      ".coverage*"))
    repo.script("ci/test.sh")
    repo.config({"jobs": JOBS, "docs": {
        "title": "git-cicd",
        "contracts": ["git-cicd/contract.json", "git-vendored/contract.json",
                      "git-semver/contract.json"]}})
    out = tmp_path / "site"
    result = build(repo, out)
    assert result.returncode == 0, result.stderr
    return out


def test_the_real_contracts_build(repo, tmp_path):
    """A broken contract (or a path it names) fails the pull request
    here."""
    out = real_site(repo, tmp_path)
    page = (out / "git-semver" / "index.html").read_text()
    assert "<h2>git-semver.json</h2>" in page
    assert "<h2>labels.json</h2>" not in page  # headed by the path's file
    assert "<h2>release-labels.json</h2>" in page
    assert "<summary>git-semver check-bump --help</summary>" in page
    for package in ("git-cicd", "git-vendored", "git-semver"):
        contract = json.loads(
            (REPO_ROOT / package / "contract.json").read_text())
        for doc in contract["docs"]:
            assert (out / package / doc).with_suffix(".html").is_file(), doc


# ── Steps ───────────────────────────────────────────────────────────────────

STEP = """\
printf '%s\\n' "$@" > "$PWD/step-args"
cat > "$2/notes.md" <<'EOF'
---
name: Notes
description: release notes
---
# Notes

See [more](more.md) and [the tool](../tool-a/README.md).
EOF
cat > "$2/more.md" <<'EOF'
---
name: More
description: more notes
---
Back to [notes](notes.md).
EOF
"""


def test_steps_run_in_order_with_the_build_directory_last(site_repo,
                                                         tmp_path):
    site_repo.script("ci/pages.sh", STEP)
    site_repo.script("ci/second.sh",
                     'test -f "$1/notes.md" && echo second >> step-args\n')
    docs_config(site_repo, steps=[["ci/pages.sh", "--fixed"],
                                  "ci/second.sh"])
    out = tmp_path / "site"
    result = build(site_repo, out)
    assert result.returncode == 0, result.stderr
    args = (site_repo.path / "step-args").read_text().splitlines()
    assert args[0] == "--fixed"
    assert args[1] != str(out) and Path(args[1]).is_absolute()
    assert not Path(args[1]).exists()  # removed after the build
    assert args[2] == "second"
    index = (out / "index.html").read_text()
    assert index.index(">More<") < index.index(">Notes<")  # by file name
    assert "release notes" in index
    notes = (out / "pages" / "notes.html").read_text()
    assert "<title>Notes - My tools</title>" in notes
    assert 'href="more.html"' in notes
    assert "<span>the tool</span>" in notes  # no rendered page's source
    assert 'href="notes.html"' in (out / "pages" / "more.html").read_text()
    first = files_of(out)
    assert build(site_repo, out).returncode == 0
    assert files_of(out) == first


def test_a_failing_step_fails_the_build(site_repo, tmp_path):
    site_repo.script("ci/pages.sh", "exit 3\n")
    docs_config(site_repo, steps=[["ci/pages.sh", "a b"]])
    out = tmp_path / "site"
    result = build(site_repo, out)
    assert result.returncode == 1
    assert result.stderr.strip() == ("git-cicd docs build: step 1 "
                                     "(ci/pages.sh 'a b') failed (exit 3)")
    assert not out.exists()


def test_a_step_that_cannot_run_fails_the_build(site_repo, tmp_path):
    site_repo.write("ci/pages.sh", "no interpreter line\n", executable=True)
    docs_config(site_repo, steps=["ci/pages.sh"])
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 1
    assert "step 1 (ci/pages.sh) could not run" in result.stderr


@pytest.mark.parametrize("body,expected", [
    ("# no front matter\n", "notes.md: no front matter"),
    ("---\nname: Notes\n---\n", "notes.md: no front matter"),
    ("---\nname: Notes\ndescription: x\n", "notes.md: no front matter"),
])
def test_a_page_without_front_matter_fails(site_repo, tmp_path, body,
                                           expected):
    site_repo.write("pages/notes.md", body)
    site_repo.script("ci/pages.sh", 'cp pages/notes.md "$1/"\n')
    docs_config(site_repo, steps=["ci/pages.sh"])
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 1
    assert expected in result.stderr


@pytest.mark.parametrize("make", ['mkdir "$1/sub"', 'echo x > "$1/a.txt"',
                                  'echo x > "$1/Upper.md"'])
def test_a_step_writes_only_slug_pages(site_repo, tmp_path, make):
    site_repo.script("ci/pages.sh", make + "\n")
    docs_config(site_repo, steps=["ci/pages.sh"])
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 1
    assert "a step writes only Markdown files named <slug>.md" in \
        result.stderr


def test_front_matter_parsing():
    fields, body = git_cicd.parse_front_matter(
        "---\nname: A: b\ndescription: c\nignored line\n---\n# x\n")
    assert fields == {"name": "A: b", "description": "c"}
    assert body == "# x\n"
    assert git_cicd.parse_front_matter("") == (None, "")


# ── Broken contracts and config ─────────────────────────────────────────────

@pytest.mark.parametrize("change,expected", [
    (lambda c: c.update(extra=1), "tool-a/contract.json: unknown field extra"),
    (lambda c: c.update(format=2), "format must be 1"),
    (lambda c: c.pop("summary"), "missing required field summary"),
    (lambda c: c.update(name="a b"), "name must be a package name"),
    (lambda c: c.update(summary="a\nb"), "summary must be one line"),
    (lambda c: c.update(jobs="../x"), "jobs must be a package-relative path"),
    (lambda c: c.update(jobs="nope.json"),
     "jobs: nope.json is not a file of the package"),
    (lambda c: c.update(requires="nope.json"),
     "requires: nope.json is not a file of the package"),
    (lambda c: c.update(docs=["README.md", "README.md"]),
     "docs must be an array of distinct package-relative paths"),
    (lambda c: c.update(docs="README.md"), "docs must be an array"),
    (lambda c: c.update(docs=["missing.md"]),
     "docs: missing.md is not a file of the package"),
    (lambda c: c.update(files={}), "files must be an array"),
    (lambda c: c.update(files=["x"]), "files 1 must be an object"),
    (lambda c: c.update(files=[{"path": "a", "access": "x"}]),
     "files 1: access is not valid: 'x'"),
    (lambda c: c.update(files=[{"path": "a"}]),
     "files 1: missing required field access"),
    (lambda c: c.update(files=[{"path": "a", "access": "r", "owner": "b",
                                "format": "JSON"}]),
     "files 1: unknown field format (a reference to another package's "
     "entry holds only path, owner, access)"),
    (lambda c: c.update(files=[{"path": "a", "owner": "b"}]),
     "files 1: missing required field access"),
    (lambda c: c.update(files=[{"path": "a", "access": "r",
                                "optional": "yes"}]),
     "files 1: optional is not valid"),
    (lambda c: c.update(files=[{"path": "a", "access": "r",
                                "owner": "no good"}]),
     "files 1: owner is not valid"),
    (lambda c: c.update(env=[{"name": "lower"}]), "env 1: name is not valid"),
    (lambda c: c.update(env=[{"name": "A", "description": ""}]),
     "env 1: description is not valid"),
    (lambda c: c.update(commands=[{"name": "x", "help": "docs/none.md"}]),
     "commands 1 help: docs/none.md is not a file of the package"),
    (lambda c: c.update(commands=[{"name": "x y", "help": "docs/cli.md"}]),
     "commands 1: name is not valid"),
    (lambda c: c.update(config=[{"path": "/abs"}]),
     "config 1: path is not valid"),
    (lambda c: c.update(config=[{"path": "a", "schema": "none.schema"}]),
     "config 1 schema: none.schema is not a file of the package"),
])
def test_a_broken_contract_fails_with_one_line_each(site_repo, tmp_path,
                                                   change, expected):
    doc = contract_a()
    change(doc)
    write_json(site_repo, "tool-a/contract.json", doc)
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 2, result.stderr
    assert expected in result.stderr, result.stderr
    assert not (tmp_path / "site").exists()


def test_every_problem_of_every_contract_is_said(site_repo, tmp_path):
    write_json(site_repo, "tool-a/contract.json", contract_a(extra=1,
                                                              format=2))
    site_repo.write("tool-b/contract.json", "{not json")
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 2
    lines = result.stderr.splitlines()
    assert "tool-a/contract.json: unknown field extra" in lines
    assert "tool-a/contract.json: format must be 1" in lines
    assert any(line.startswith("tool-b/contract.json: not valid JSON")
               for line in lines)


@pytest.mark.parametrize("doc,expected", [
    ([], "tool-a/contract.json: the top level must be a JSON object"),
])
def test_a_contract_that_is_not_an_object(site_repo, tmp_path, doc,
                                          expected):
    write_json(site_repo, "tool-a/contract.json", doc)
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 2
    assert expected in result.stderr


def test_a_missing_contract(site_repo, tmp_path):
    (site_repo.path / "tool-b" / "contract.json").unlink()
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 2
    assert "tool-b/contract.json: cannot read it" in result.stderr


def test_two_contracts_of_one_name(site_repo, tmp_path):
    doc = contract_b()
    doc["name"] = "tool-a"
    write_json(site_repo, "tool-b/contract.json", doc)
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 2
    assert "config: docs: two contracts are named tool-a" in result.stderr


@pytest.mark.parametrize("rel,content,expected", [
    ("tool-a/templates/config.schema", {"type": "object"},
     "neither a fields-format schema"),
    ("tool-a/templates/config.schema", "{", "not valid JSON"),
    ("tool-a/templates/jobs.json", {"jobs": []}, "not a jobs file"),
    ("tool-a/templates/jobs.json", "[", "not valid JSON"),
    ("tool-a/git-host.requires.json", {"requires": [{}]},
     "not a requirements file"),
    ("tool-a/git-host.requires.json", "[", "not valid JSON"),
])
def test_a_broken_pointed_file_fails(site_repo, tmp_path, rel, content,
                                     expected):
    if isinstance(content, str):
        site_repo.write(rel, content)
    else:
        write_json(site_repo, rel, content)
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 2
    assert expected in result.stderr
    assert rel.split("/", 1)[1] in result.stderr


def test_schema_keys_of_odd_entries():
    keys, errors = git_cicd.schema_keys(
        {"fields": {"a": "not an object"}}, "w")
    assert errors == [] and keys == [{"key": "a", "type": "",
                                      "required": False, "description": ""}]
    keys, errors = git_cicd.schema_keys(
        {"$schema": "x", "properties": {"b": 1}}, "w")
    assert errors == [] and keys[0]["key"] == "b"


def test_short_line():
    assert git_cicd.short_line("One. Two.") == "One"
    assert git_cicd.short_line("A thing (with more)") == "A thing"
    long = "word " * 40
    line = git_cicd.short_line(long)
    assert len(line) <= 90 and line.endswith("...")


def test_no_docs_section(repo, tmp_path):
    repo.script("ci/test.sh")
    repo.config({"jobs": JOBS})
    result = build(repo, tmp_path / "site")
    assert result.returncode == 2
    assert "docs build: the config has no docs section" in result.stderr


def test_an_invalid_config_fails_before_anything(site_repo, tmp_path):
    site_repo.config({"jobs": JOBS, "docs": {"title": ""}})
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 2
    assert "config: docs: title must be a non-empty line of text" in \
        result.stderr


def test_without_markdown_one_line_and_exit_2(site_repo, tmp_path):
    """The condition is made here: a module named markdown that cannot be
    imported shadows the installed one."""
    shadow = tmp_path / "shadow"
    shadow.mkdir()
    (shadow / "markdown.py").write_text("raise ImportError('no markdown')\n")
    result = site_repo.run("docs", "build", "--out", str(tmp_path / "site"),
                           env={"PYTHONPATH": str(shadow)})
    assert result.returncode == 2
    assert result.stderr == ("git-cicd docs build: needs the Python package "
                             "markdown (pip install markdown)\n")
    assert result.stdout == ""
    # every other command is unaffected
    result = site_repo.run("validate", env={"PYTHONPATH": str(shadow)})
    assert result.returncode == 0, result.stderr


def test_docs_help_ends_in_files_and_exit_status():
    for argv in (["docs", "--help"], ["docs", "build", "--help"]):
        with pytest.raises(SystemExit) as e:
            git_cicd.main(argv)
        assert e.value.code == 0


def test_in_process_build(site_repo, tmp_path, monkeypatch):
    """The command as a function, so its lines are measured in-process
    too."""
    monkeypatch.chdir(site_repo.path)
    out = tmp_path / "site"
    assert git_cicd.main(["docs", "build", "--out", str(out)]) == 0
    assert (out / "index.html").is_file()
    assert sys.modules["markdown"] is not None


# ── The page form ───────────────────────────────────────────────────────────

def built_page(site_repo, tmp_path, rel="tool-a/index.html"):
    out = tmp_path / "site"
    result = build(site_repo, out)
    assert result.returncode == 0, result.stderr
    return out, (out / rel).read_text()


def pill(kind, text, form=""):
    icon = git_cicd.PILL_ICONS.get(kind)
    icon = (f'<svg viewBox="0 0 16 16" aria-hidden="true">{icon}</svg>'
            if icon else "")
    return (f'<span class="pill{form and " " + form}" title="{kind}">'
            f"{icon}{text}</span>")


def key_row(name, pills, body):
    return (f'<li class="key"><div><code class="name">{name}</code>'
            f'<div class="tags">{"".join(pills)}</div></div>\n'
            f"<div>{body}</div></li>\n")


STEP_PAGE = ('printf -- "---\\nname: Notes\\ndescription: news\\n---\\n'
             '# Notes\\n" > "$1/notes.md"\n')
FRONT = {"title": "my- tools",
         "intro": "Tools under `.vendored/` & [more](tool-a/README.md), "
                  "[a host](https://example.com/).",
         "flow": [{"label": "Change", "text": "A <pull> request opens."},
                  {"label": "Run", "text": "Only `needed` jobs run."},
                  {"label": "Verdict", "text": "One status."}]}
# every kind of page, and the package each belongs to
KINDS = {"index.html": None, "shared.html": None, "pages/notes.html": None,
         "tool-a/index.html": "tool-a", "tool-a/README.html": "tool-a",
         "tool-a/docs/guide.html": "tool-a", "tool-b/index.html": "tool-b",
         "tool-b/README.html": "tool-b"}


@pytest.fixture
def full_site(site_repo, tmp_path):
    """{path: text} of a site with every kind of page."""
    site_repo.script("ci/pages.sh", STEP_PAGE)
    docs_config(site_repo, steps=["ci/pages.sh"], **FRONT)
    out, _ = built_page(site_repo, tmp_path)
    return {str(p.relative_to(out)): p.read_text()
            for p in out.rglob("*") if p.suffix in (".html", ".css")}


def test_every_page_has_the_top_bar_and_the_footer(full_site):
    pages = {p: t for p, t in full_site.items() if p.endswith(".html")}
    assert set(pages) == set(KINDS)
    whose = {None: "my- tools", "tool-a": "tool-a 1.2.3", "tool-b": "tool-b"}
    for path, package in KINDS.items():
        bar = re.search(r'<header class="bar">\n(.*?)</header>', pages[path],
                        re.S).group(1)
        assert ('<a class="mark" href="' + "../" * path.count("/")
                + 'index.html">my<span class="dash">-</span> tools</a>') in bar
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
            "<span>Built by git-cicd docs build from contract.json</span>"
            f"<span>{whose[package]}</span>"), path


def test_a_package_page_has_a_head_and_lists_its_sections(full_site):
    page = full_site["tool-a/index.html"]
    head = page[page.index('<div class="pkg-head">'):
                page.index('<div class="cols">')]
    assert ('<p class="crumb"><a href="../index.html">my- tools</a> / package'
            "</p>\n<h1>tool-a</h1>\n<p class=\"sum\">Does a thing.</p>\n"
            '<div class="facts">') in head
    assert ('<div class="facts">' + pill("version", "v1.2.3", "solid")
            + pill("contract", "tool-a/contract.json")
            + "".join(pill("count", text, "quiet") for text in (
                "3 config files", "2 jobs", "4 commands")) + "</div>") in head
    toc = re.search(r'<aside class="toc" aria-label="On this page">(.*?)'
                    "</aside>", page, re.S).group(1)
    entries = re.findall(r'<a href="#([^"]+)">(.*?) <span>(\d+)</span></a>',
                         toc)
    contract = contract_a()
    commands = re.findall(r"^## tool-a .*$", CLI_MD, re.M)
    assert [(title, int(n)) for _, title, n in entries] == [
        ("tool-a.json", len(FIELDS_SCHEMA["fields"])),
        ("labels.json", len(JSON_SCHEMA["properties"])),
        ("plain.json", 0),
        ("Jobs", len(JOBS_FILE["jobs"])),
        ("Commands", len(commands)),
        ("Files", len(contract["files"])),
        ("Environment", len(contract["env"])),
        ("Host requirements", len(REQUIRES["requires"])),
        ("Documents", len(contract["docs"]))]
    assert [name for name, _, _ in entries] == re.findall(
        r'<section class="file" id="([^"]+)">', page)


def test_ids_are_unique_on_every_page(site_repo, tmp_path):
    """Also where two sections have one title."""
    write_json(site_repo, "tool-a/contract.json", contract_a(config=[
        {"path": "a/same.json"}, {"path": "b/same.json"},
        {"path": "same-json-2"}, {"path": "..."}]))
    out, page = built_page(site_repo, tmp_path)
    assert re.findall(r'<section class="file" id="([^"]+)">', page)[:4] == [
        "same-json", "same-json-2", "same-json-2-2", "s"]
    for path in out.rglob("*.html"):
        ids = re.findall(r' id="([^"]*)"', path.read_text())
        assert len(ids) == len(set(ids)), path


def test_a_config_key_shows_its_name_and_type_pill(site_repo, tmp_path):
    _, page = built_page(site_repo, tmp_path)
    assert key_row("jobs", [pill("type", "object"),
                            pill("required", "required", "solid")],
                   "<p>Job name -&gt; job.</p>\n<details><summary>More"
                   "</summary><p>Each job runs its steps.</p></details>\n") \
        in page
    assert "<details open" not in page


def test_a_schemas_default_is_a_pill(site_repo, tmp_path):
    """In both schema formats; a string as it is, anything else as JSON."""
    _, page = built_page(site_repo, tmp_path)
    assert (pill("type", "string|array") + pill("default", "default low",
                                                "quiet")) in page
    assert (pill("type", "&quot;a&quot;|&quot;b&quot;")
            + pill("default", "default a", "quiet")) in page
    assert page.count(">default ") == 2  # no other key has one
    for value, text in ((False, "false"), ("", '""'), (None, "null"),
                        (["é"], '["é"]'), ("x", "x")):
        keys, _ = git_cicd.schema_keys(
            {"fields": {"a": {"default": value}}}, "w")
        assert git_cicd._default_text(keys[0]["default"]) == f"default {text}"


def test_a_description_is_its_first_sentence_and_the_rest():
    assert git_cicd._desc("") == ""
    assert git_cicd._desc("One.") == "<p>One.</p>\n"
    assert git_cicd._desc("A <b> (or c)") == (
        "<p>A &lt;b&gt;</p>\n<details><summary>More</summary><p>(or c)</p>"
        "</details>\n")
    assert git_cicd._desc("One; two\n three") == (
        "<p>One</p>\n<details><summary>More</summary><p>two three</p>"
        "</details>\n")
    long = "word " * 40 + "end"  # cut: the whole text is under More
    assert git_cicd._desc(long).endswith(
        f"...</p>\n<details><summary>More</summary><p>{long}</p>"
        "</details>\n")


def test_a_job_shows_its_pills_and_numbered_steps(site_repo, tmp_path):
    _, page = built_page(site_repo, tmp_path)
    assert ('<article class="job">\n<header><b>check-thing</b><span>Check '
            'Thing</span></header>\n<div class="when">' + "".join([
                pill("trigger", "open"), pill("trigger", "cron"),
                pill("trigger", "cron 0 6 * * 1"), pill("branch", "main"),
                pill("secret", "CICD_READ_TOKEN", "quiet")]) + "</div>\n"
            "<ol>\n<li>.vendored/pkg/tool-a/check</li>\n") in page
    assert ('<header><b>by-hand</b></header>\n<div class="when">'
            + pill("trigger", "manual")) in page


def test_the_icons_are_the_ones_pills_use(full_site):
    """A trigger, a branch and a secret have an icon, nothing else has, and
    no icon is left that no pill uses."""
    assert set(git_cicd.PILL_ICONS) == {"trigger", "branch", "secret"}
    seen = set()
    for text in full_site.values():
        for kind, start in re.findall(
                r'<span class="pill[^"]*" title="([a-z]+)">(.{0,4})', text):
            assert (start == "<svg") == (kind in git_cicd.PILL_ICONS), kind
            seen.add(kind)
    assert seen >= set(git_cicd.PILL_ICONS) | set(git_cicd.PILL_FORMS)


def test_no_script_handler_or_style_on_any_page(full_site):
    for path, text in full_site.items():
        if path.endswith(".html"):
            assert "<script" not in text, path
            assert not re.search(r"<[^>]*\s(on[a-z]+|style)=", text), path


def test_every_class_is_styled_and_every_rule_is_used(full_site):
    """No rule of the stylesheet names a class no page has."""
    css = full_site.pop("style.css")
    rules = re.sub(r"/\*.*?\*/", "", css[css.index("* { box-sizing"):],
                   flags=re.S)
    selectors = " ".join(re.findall(r"([^{}]*)\{", rules))
    styled = set(re.findall(r"\.([a-z][a-z-]*)", selectors))
    used = {c for text in full_site.values()
            for names in re.findall(r' class="([^"]*)"', text)
            for c in names.split()}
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
    assert ('<div class="hero">\n<h1>my<span class="dash">-</span> tools</h1>'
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


def test_the_front_page_without_intro_and_steps(site_repo, tmp_path):
    _, index = built_page(site_repo, tmp_path, "index.html")
    assert ('<div class="hero">\n<h1>My tools</h1>\n</div>\n'
            '<h2 class="label">Packages</h2>\n') in index
    assert 'class="flow"' not in index


def test_versions_and_counts_follow_the_packages(site_repo, tmp_path):
    _, index = built_page(site_repo, tmp_path, "index.html")
    assert package_rows(index) == [
        ("tool-a", "Does a thing.", "1.2.3",
         "3 config files · 2 jobs · 4 commands"),
        ("tool-b", "Uses tool-a.", None, None)]
    site_repo.write("tool-a/VERSION", "2.0.0-rc.1")
    jobs = dict(JOBS_FILE["jobs"])
    del jobs["by-hand"]
    write_json(site_repo, "tool-a/templates/jobs.json", {"jobs": jobs})
    write_json(site_repo, "tool-a/contract.json", contract_a(
        config=[], commands=[{"name": "tool-ab", "help": "docs/cli.md"}]))
    out, index = built_page(site_repo, tmp_path, "index.html")
    assert package_rows(index)[0][2:] == ("2.0.0-rc.1", "1 job · 1 command")
    page = (out / "tool-a" / "index.html").read_text()
    assert ('<div class="facts">' + pill("version", "v2.0.0-rc.1", "solid")
            + pill("contract", "tool-a/contract.json")
            + pill("count", "1 job", "quiet")
            + pill("count", "1 command", "quiet") + "</div>") in page
    assert "<span>tool-a 2.0.0-rc.1</span></footer>" in page
    b = (out / "tool-b" / "index.html").read_text()  # no VERSION file
    assert '<div class="facts">' + pill("contract", "tool-b/contract.json") \
        + "</div>" in b
    assert "<span>tool-b</span></footer>" in b


@pytest.mark.parametrize("content", ["", "\n", "  \n", "1.2.3\n1.2.4\n"])
def test_a_version_file_that_is_not_one_line(site_repo, tmp_path, content):
    site_repo.write("tool-a/VERSION", content)
    result = build(site_repo, tmp_path / "site")
    assert result.returncode == 2
    assert result.stderr.splitlines() == [
        "tool-a/contract.json: the VERSION file beside it must hold one "
        "non-empty line"]
    assert not (tmp_path / "site").exists()


def test_the_front_page_lists_the_shared_pages(full_site, site_repo,
                                               tmp_path):
    shared = re.search(r'<h2 class="label">Shared</h2>\n<div class="shared">'
                       r"(.*?)</div>", full_site["index.html"], re.S).group(1)
    links = re.findall(r'<a href="([^"]*)"><b>([^<]*)</b><span>([^<]*)</span>',
                       shared)
    assert [(href, name) for href, name, _ in links] == [
        ("shared.html", "Shared files and variables"),
        ("pages/notes.html", "Notes")]
    assert all(sentence for _, _, sentence in links)
    # nothing shared and no step: no such part
    docs_config(site_repo, contracts=["tool-a/contract.json"])
    out = tmp_path / "one"
    assert build(site_repo, out).returncode == 0
    assert ">Shared</h2>" not in (out / "index.html").read_text()


@pytest.mark.parametrize("title,expected", [
    ("git- tools", 'git<span class="dash">-</span> tools'),
    ("tools of git-", 'tools of git<span class="dash">-</span>'),
    ("git-cicd", "git-cicd"),
    ("a - b & c", "a - b &amp; c"),
])
def test_a_hyphen_that_ends_a_word_of_the_title_is_a_bar(
        site_repo, tmp_path, title, expected):
    docs_config(site_repo, title=title)
    _, index = built_page(site_repo, tmp_path, "index.html")
    assert f"<h1>{expected}</h1>" in index
    assert f'href="index.html">{expected}</a>' in index
    assert f"<title>{html.escape(title)}</title>" in index


def test_a_second_build_with_intro_and_steps_is_byte_identical(site_repo,
                                                               tmp_path):
    docs_config(site_repo, **FRONT)
    for name in ("one", "two"):
        assert build(site_repo, tmp_path / name).returncode == 0
    assert files_of(tmp_path / "one") == files_of(tmp_path / "two")


def test_no_column_labels_anywhere(site_repo, tmp_path):
    out, _ = built_page(site_repo, tmp_path)
    for path in out.rglob("*.html"):
        assert not re.search(r"<th[ >]", path.read_text()), path


def tags(*pills):
    return f'<span class="tags">{"".join(pills)}</span></div>\n'


def test_files_are_a_tree_with_access_optional_and_format(site_repo,
                                                         tmp_path):
    write_json(site_repo, "tool-a/contract.json", contract_a(files=[
        {"path": ".vendored/configs/a.json", "access": "rw",
         "optional": True, "format": "JSON, config.schema",
         "description": "settings"},
        {"path": ".vendored/configs/b.json", "access": "r"},
        {"path": ".vendored/pkg/<vendor>/", "access": "w"},
        {"path": "top.json", "owner": "tool-b", "access": "r"}]))
    _, page = built_page(site_repo, tmp_path)
    assert (
        '<ul class="tree">\n'
        '<li><div class="entry"><code>.vendored/</code></div>\n'
        '<ul class="tree">\n'
        '<li><div class="entry"><code>configs/</code></div>\n'
        '<ul class="tree">\n'
        '<li><div class="entry"><code>a.json</code>'
        + tags(pill("access", "rw"), pill("optional", "optional", "quiet"))
        + '<p class="comment"># JSON, config.schema</p>\n'
        '<p>settings</p>\n</li>\n'
        '<li><div class="entry"><code>b.json</code>'
        + tags(pill("access", "r")) + '</li>\n</ul>\n</li>\n'
        '<li><div class="entry"><code>pkg/</code></div>\n'
        '<ul class="tree">\n'
        '<li><div class="entry"><code>&lt;vendor&gt;/</code>'
        + tags(pill("access", "w")) + '</li>\n</ul>\n</li>\n'
        '</ul>\n</li>\n'
        '<li><div class="entry"><code>top.json</code>'
        + tags(pill("access", "r")) + '<p>defined by <a href="../tool-b/index.html">tool-b'
        '</a></p>\n</li>\n</ul>\n') in page


def command_rows(page):
    """[(name, description or None)] of a page's commands table."""
    return [(html.unescape(name), html.unescape(text) if text else None)
            for name, text in re.findall(
                r"<li><code>([^<]*)</code>(?:<span>([^<]*)</span>)?</li>",
                "".join(re.findall(r'<ul class="cmds">(.*?)</ul>', page,
                                   re.S)))]


def help_texts(page):
    """({heading: text} of the closed ones, [text] of the open ones)."""
    closed = dict(re.findall(
        r'<details class="help"><summary>([^<]*) --help</summary>'
        r'<pre class="term">([^<]*)</pre></details>', page))
    opened = re.findall(r'</h3>\n<pre class="term">([^<]*)</pre>', page)
    return ({html.unescape(k): html.unescape(v) for k, v in closed.items()},
            [html.unescape(v) for v in opened])


def test_commands_are_rows_with_their_descriptions(site_repo, tmp_path):
    """In the order of docs/cli.md, nested ones too: a wrapped description
    joined, one broken after a hyphen without a space, one below a long
    name; a choices argument is no row, nor is a name without a heading."""
    _, page = built_page(site_repo, tmp_path)
    assert command_rows(page) == [
        ("sub", "do it to x (and then to y) in the (tool-a.json) file"),
        ("a-long-name", "has its description below"),
        ("a-long-name deep", "goes deeper"),
        ("bare", None)]


def test_the_full_help_is_closed_under_the_rows(site_repo, tmp_path):
    _, page = built_page(site_repo, tmp_path)
    closed, opened = help_texts(page)
    assert opened == []
    assert closed == {name: text for name, text in re.findall(
        r"^## (tool-a(?: [^\n]*)?)\n\n```text\n(.*?)\n```$", CLI_MD,
        re.M | re.S)}
    assert len(closed) == 5


def test_a_command_without_subcommands_shows_its_help(site_repo, tmp_path):
    write_json(site_repo, "tool-a/contract.json", contract_a(commands=[
        {"name": "tool-ab", "help": "docs/cli.md"}]))
    _, page = built_page(site_repo, tmp_path)
    assert help_texts(page) == ({}, ["usage: tool-ab"])
    assert command_rows(page) == []
    assert '<a href="#commands">Commands <span>1</span></a>' in page


def test_subcommand_descriptions():
    parse = git_cicd.subcommand_descriptions
    assert parse("usage: x\n\nno block\n") == {}
    # a dash of its own is no broken word; the argument after the group
    # and its wrapped text are no subcommand's
    assert parse("positional arguments:\n  {a}\n    a    this -\n"
                 "         that\n  name   an argument\n"
                 "         of its own") == {"a": "this - that"}


# The programs the three contracts name, by package.
PROGRAMS = {
    "git-cicd": {"git-cicd": "git-cicd"},
    "git-semver": {"git-semver": "git-semver", "release": "release"},
    "git-vendored": {
        **{name: f"templates/{name}" for name in (
            "install", "check", "remove", "audit",
            "update-vendored-workspace")},
        "check-vendor-contract": "check-vendor-contract"}}


def printed_subcommands(program, words=()):
    """[(name, description)] as the program's own --help prints them, at a
    width where argparse wraps nothing, nested ones after their parent."""
    result = subprocess.run(
        [sys.executable, str(program), *words, "--help"],
        env={**os.environ, "COLUMNS": "1000"}, capture_output=True,
        text=True)
    assert result.returncode == 0, result.stderr
    block = re.search(r"^positional arguments:\n(.*?)\n\n", result.stdout,
                      re.M | re.S)
    found = []
    for name, text in re.findall(
            r"^    (\S+)(?:\n {5,}| +)(\S.*)$", block.group(1) if block else "",
            re.M):
        found.append((" ".join([*words, name]), text))
        found += printed_subcommands(program, (*words, name))
    return found


def test_the_rows_are_what_the_programs_print(repo, tmp_path):
    """The three real packages: no row's name or description differs from
    the program's own --help, and the counts follow their docs/cli.md."""
    out = real_site(repo, tmp_path)
    counts = {}
    for package, programs in PROGRAMS.items():
        contract = json.loads(
            (REPO_ROOT / package / "contract.json").read_text())
        assert [c["name"] for c in contract["commands"]] == list(programs)
        page = (out / package / "index.html").read_text()
        printed = {name: printed_subcommands(REPO_ROOT / package / rel)
                   for name, rel in programs.items()}
        assert command_rows(page) == [
            row for rows in printed.values() for row in rows], package
        headings = re.findall(
            r"^## (.*)$", (REPO_ROOT / package / "docs" / "cli.md")
            .read_text(), re.M)
        parents = {name for name, rows in printed.items() if rows}
        counts[package] = int(re.search(
            r'<a href="#commands">Commands <span>(\d+)<', page).group(1))
        assert counts[package] == len(set(headings) - parents), package
    assert counts == {"git-cicd": 15, "git-semver": 13, "git-vendored": 6}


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
    assert "flex-wrap: wrap" in css  # pills wrap under the name
    assert not re.search(r"(?<![-\w])width:\s*\d+px", css)  # no fixed width
    # the columns, the job cards and the rows stack
    one = "{ grid-template-columns: minmax(0, 1fr);"
    wide, narrow = css.split("@media (max-width: 820px)")[1].split(
        "@media (max-width: 640px)")
    assert f".cols {one}" in wide and f".jobs {one}" in wide
    assert ".toc { position: static;" in wide
    assert f".key, .cmds li {one}" in narrow
    assert f".shared {one}" in narrow
    assert re.search(r"\.flow \{ grid-auto-flow: row;\s+grid-template-columns:"
                     r" repeat\(2, minmax\(0, 1fr\)\)", narrow)
