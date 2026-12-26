"""This repository's documentation site, built from this tree by the installed
git-docs with .vendored/configs/git-docs.json, as the job publish-docs does
on a merge. Needs the Python package markdown (ci/setup.sh installs it)."""

import json
import subprocess
import sys

import pytest

from tests.conftest import CI

REPO_ROOT = CI.parent
TOOL = REPO_ROOT / ".vendored/pkg/git-docs/git-docs"
INSTALLED = REPO_ROOT / ".vendored/manifests/git-docs.schema"
SOURCE = REPO_ROOT / "git-docs/templates/config.schema"
CONFIG = REPO_ROOT / ".vendored/configs/git-docs.json"


PACKAGES = json.loads(CONFIG.read_text())["packages"]


def named_pages():
    """The pages the config names: each package's own page, one per document,
    and those its commands write."""
    pages = {"index.html"}
    for package in PACKAGES:
        name = package["name"]
        pages.add(f"{name}/index.html")
        pages |= {f"{name}/{name}-commands.html", f"{name}/{name}-jobs.html"}
        if any("requires-doc" in command for command in package["commands"]):
            pages.add(f"{name}/{name}-requires.html")
        pages |= {f"{document.removesuffix('.md')}.html"
                  for document in package["documents"]}
    return pages


def test_every_package_is_on_the_site():
    assert {package["name"] for package in PACKAGES} == {
        path.parent.name for path in REPO_ROOT.glob("git-*/VERSION")}


@pytest.mark.installed_tools
def test_the_installed_git_docs_builds_this_repositorys_site(tmp_path):
    behind = [key for key in json.loads(CONFIG.read_text())
              if key not in json.loads(INSTALLED.read_text())["properties"]]
    if behind and INSTALLED.read_text() != SOURCE.read_text():
        pytest.skip(f"the installed git-docs is behind the source and has no "
                    f"{', '.join(behind)}; the job check-upgrade runs this "
                    "with the commit under test installed")
    out = tmp_path / "site"
    result = subprocess.run(
        [sys.executable, str(TOOL), "build", "--out", str(out)],
        cwd=REPO_ROOT, capture_output=True, text=True)
    # nothing but the one line: no warning
    assert (result.returncode, result.stdout, result.stderr) == (
        0, f"wrote the site to {out}\n", "")
    pages = named_pages()
    assert {"git-cicd/docs/shipping-a-job.html", "git-docs/index.html",
            "git-docs/docs/site.html"} <= pages
    pages |= {f"git-cicd/git-cicd-{slug}.html" for slug in (
        "rules", "report", "facts-github-com")}
    assert pages - {str(p.relative_to(out)) for p in out.rglob("*.html")} \
        == set()
