"""This repository's documentation site, built from this tree by the installed
git-docs with .vendored/configs/git-docs.json, as the job publish-docs does
on a merge. Needs the Python package markdown (ci/setup.sh installs it)."""

import json
import os
import subprocess
import sys

import pytest

from tests.conftest import CI

REPO_ROOT = CI.parent
TOOL = REPO_ROOT / ".vendored/pkg/git-docs/git-docs"
CONFIG = REPO_ROOT / ".vendored/configs/git-docs.json"


def named_pages():
    """The pages the config names: each package's own page, one per document,
    and the pages its tool writes, which the steps run."""
    pages = {"index.html"}
    for path in json.loads(CONFIG.read_text())["contracts"]:
        package = os.path.dirname(path)
        contract = json.loads((REPO_ROOT / path).read_text())
        pages.add(f"{package}/index.html")
        pages |= {f"pages/{package}-commands.html",
                  f"pages/{package}-jobs.html"}
        for document in contract["docs"]:
            pages.add(f"{package}/{document.removesuffix('.md')}.html")
    return pages


def test_every_package_with_a_contract_is_on_the_site():
    contracts = {str(path.relative_to(REPO_ROOT))
                 for path in REPO_ROOT.glob("git-*/contract.json")}
    assert contracts == set(json.loads(CONFIG.read_text())["contracts"])


@pytest.mark.installed_tools
def test_the_installed_git_docs_builds_this_repositorys_site(tmp_path):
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
    pages |= {"pages/git-cicd-rules.html", "pages/git-cicd-report.html",
              "pages/git-cicd-facts-github-com.html"}
    assert pages - {str(p.relative_to(out)) for p in out.rglob("*.html")} \
        == set()
