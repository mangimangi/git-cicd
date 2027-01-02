"""This repository's documentation site, built from this tree by the source
git-docs with .vendored/configs/git-docs.json: the config and the documents are
the source's. The installed git-docs may be a release behind them, so the site
is built in a copy of the tree that has no installed tool. Needs the Python
package markdown (ci/setup.sh installs it)."""

import json
import shutil
import subprocess
import sys

import adapter_cases

from tests.conftest import CI, GIT_ENV, git

REPO_ROOT = CI.parent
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


def test_the_source_git_docs_builds_this_repositorys_site(tmp_path):
    repo, out = tmp_path / "repo", tmp_path / "site"
    for package in PACKAGES:
        shutil.copytree(REPO_ROOT / package["name"], repo / package["name"],
                        ignore=shutil.ignore_patterns(
                            "tests", "__pycache__", ".coverage*"))
    adapter_cases.copy_beside(repo)
    config = repo / CONFIG.relative_to(REPO_ROOT)
    # a command of the other site, which has to be there
    (repo / "ci").mkdir()
    shutil.copy(CI / "state.sh", repo / "ci")
    config.parent.mkdir(parents=True)
    shutil.copy(CONFIG, config)
    git(repo, "init", "-q")
    result = subprocess.run(
        [sys.executable, "git-docs/git-docs", "build", "--out", str(out)],
        cwd=repo, capture_output=True, text=True, env=GIT_ENV)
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
