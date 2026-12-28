"""The documents of this repository hold together: every relative link leads to
a file, and to a heading or an anchor when it names one (in a schema, to the
part a JSON pointer names), and every page under a package's docs/ is among its
`documents` in .vendored/configs/git-docs.json, so the site publishes it.
"""

import json
import re

from tests.conftest import REPO_ROOT

PACKAGES = ("git-cicd", "git-vendored", "git-semver", "git-docs")
LINK = re.compile(r"\]\(([^()\s]+)\)")


def documents():
    found = [REPO_ROOT / "README.md", REPO_ROOT / "AGENTS.md"]
    for package in PACKAGES:
        root = REPO_ROOT / package
        found += [root / "README.md", root / "CHANGELOG.md",
                  *sorted((root / "docs").glob("**/*.md"))]
    return found


def prose(path):
    """The text of a document without its code blocks."""
    return re.sub(r"(?ms)^ *```.*?^ *```$", "", path.read_text())


def anchors(path):
    """What a link can name in a document: its headings as GitHub slugs them,
    and its <a id> anchors."""
    text = prose(path)
    found = set(re.findall(r'<a id="([^"]+)">', text))
    for title in re.findall(r"(?m)^#+ (.+)$", text):
        found.add(re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-"))
    return found


def in_schema(path, pointer):
    """Whether a JSON pointer (/$defs/job) names a part of a schema."""
    part = json.loads(path.read_text())
    for key in pointer.split("/")[1:]:
        if key not in part:
            return False
        part = part[key]
    return pointer.startswith("/")


def names_nothing(target, anchor):
    if target.suffix == ".schema":
        return not in_schema(target, anchor)
    return anchor not in anchors(target)


def broken_links(path):
    broken = []
    for link in LINK.findall(prose(path)):
        if re.match(r"[a-z]+:", link):
            continue
        name, _, anchor = link.partition("#")
        target = (path.parent / name).resolve() if name else path
        if not target.exists() or anchor and names_nothing(target, anchor):
            broken.append(f"{path.relative_to(REPO_ROOT)}: {link}")
    return broken


def test_every_link_resolves_and_every_page_is_published():
    pages = documents()
    assert [b for path in pages for b in broken_links(path)] == []
    site = json.loads(
        (REPO_ROOT / ".vendored/configs/git-docs.json").read_text())
    listed = {p["name"]: p["documents"] for p in site["packages"]}
    assert list(listed) == list(PACKAGES)
    for package in PACKAGES:
        assert sorted(listed[package]) == sorted(
            str(p.relative_to(REPO_ROOT)) for p in pages
            if p.is_relative_to(REPO_ROOT / package)
            and p.name != "CHANGELOG.md"), package


def test_a_broken_link_is_found(tmp_path, monkeypatch):
    monkeypatch.setattr("tests.test_documents.REPO_ROOT", tmp_path)
    (tmp_path / "b.md").write_text('# The end\n\n<a id="x"></a>text\n')
    (tmp_path / "c.schema").write_text('{"$defs": {"job": {}}}')
    page = tmp_path / "a.md"
    page.write_text("[a](b.md#the-end) [b](b.md#x) [c](https://e.org/n)\n"
                    "```\n[d](none.md)\n```\n[e](none.md) [f](b.md#no)\n"
                    "[g](#here) [h](c.schema) [i](c.schema#/$defs/job)\n"
                    "[j](c.schema#/$defs/none) [k](c.schema#job)\n")
    assert broken_links(page) == [
        "a.md: none.md", "a.md: b.md#no", "a.md: #here",
        "a.md: c.schema#/$defs/none", "a.md: c.schema#job"]
