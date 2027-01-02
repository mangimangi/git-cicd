"""The state site of this repository, built by the source git-docs with
.vendored/configs/git-docs.json: what the source's four tools say of the real
configs, the installed jobs files and the manifests, and the issues and
sessions there are. Needs the Python package markdown (ci/setup.sh installs it)
and node, which runs the viewer."""

import json
import shutil
import subprocess
import sys

import adapter_cases
import pytest

from tests.conftest import CI, GIT_ENV, git

REPO_ROOT = CI.parent
ISSUES = [REPO_ROOT / ".pearls/issues.jsonl",
          *sorted((REPO_ROOT / ".pearls/archive").glob("*.jsonl"))]
SESSIONS = [REPO_ROOT / ".madreperla/sessions.jsonl"]
# git-cicd takes jobs from the installed jobs files, and git-vendored's vendors
# are those in .vendored/manifests/.
pytestmark = pytest.mark.installed_tools


def records(files):
    return [json.loads(line) for file in files
            for line in file.read_text(encoding="utf-8").split("\n") if line]


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    repo, out = (tmp_path_factory.mktemp("state") / name
                 for name in ("repo", "site"))
    # the config names files of every package
    for package in REPO_ROOT.glob("git-*/"):
        shutil.copytree(package, repo / package.name,
                        ignore=shutil.ignore_patterns(
                            "tests", "__pycache__", ".coverage*"))
    adapter_cases.copy_beside(repo)
    shutil.copytree(CI, repo / "ci", ignore=shutil.ignore_patterns(
        "tests", "__pycache__", ".coverage*"))
    for copied in (".vendored", ".pearls", ".madreperla"):
        shutil.copytree(REPO_ROOT / copied, repo / copied)
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
        "-m", "state")
    result = subprocess.run(
        [sys.executable, "git-docs/git-docs", "build-state", "--out", out],
        cwd=repo, capture_output=True, text=True, env=GIT_ENV)
    assert (result.returncode, result.stdout, result.stderr) == (
        0, f"wrote the site to {out}\n", "")
    return out


def viewed(site, kind, *steps, tool="tracker"):
    result = subprocess.run(
        ["node", REPO_ROOT / "git-docs/tests/viewer_page.js", site,
         f"{tool}/{kind}.records.html", *map(json.dumps, steps)],
        cwd=site, capture_output=True, text=True)
    assert (result.returncode, result.stderr) == (0, "")
    return result.stdout


@pytest.mark.parametrize("kind,files", [("issues", ISSUES),
                                        ("sessions", SESSIONS)])
def test_every_record_is_on_the_site(site, kind, files):
    there = sorted((site / f"tracker/{kind}.records").iterdir())
    assert [p.name for p in there] == sorted(p.name for p in files)
    for file in files:
        assert (site / f"tracker/{kind}.records" / file.name).read_bytes() \
            == file.read_bytes()
    count = len(records(files))
    page = (site / f"tracker/{kind}.records.html").read_text()
    assert f"<h1>{kind}</h1>" in page and f">{count} records</p>" in page
    assert f"<p>{count} of {count}</p>" in viewed(site, kind)


def test_an_issue_and_its_session_link_to_each_other(site):
    sessions = {s["id"]: s for s in records(SESSIONS)}
    issue = next(i for i in records(ISSUES) if i.get("body")
                 and sessions.get(i.get("impl_session"), {}).get("unit")
                 == i["id"])
    shown = viewed(site, "issues", {"hash": f"#{issue['id']}"})
    assert f"sessions.records.html#{issue['impl_session']}" in shown
    assert "<tr><td>Text</td><td><div><" in shown
    shown = viewed(site, "sessions", {"hash": f"#{issue['impl_session']}"})
    assert f"issues.records.html#{issue['id']}" in shown
    assert "<td>cache_read</td>" in shown


def handed(site, tool, kind):
    return records([site / f"{tool}/{kind}.records/{kind}.jsonl"])


def test_each_package_says_its_state(site):
    """A section for each tool of the config, with its settings and its
    records, of the real data. A count is of what the files here have."""
    config = json.loads((REPO_ROOT / ".vendored/configs/git-docs.json")
                        .read_text())
    tools = [tool["name"] for tool in config["state"]["tools"]]
    packages = sorted(p.parent.name for p in REPO_ROOT.glob("git-*/VERSION"))
    assert sorted(tools) == [*packages, "tracker"]
    for name in packages:
        assert (site / name / "config.json.html").is_file(), name
    kinds = {str(p.relative_to(site).with_suffix("").with_suffix(""))
             for p in site.glob("*/*.records.html")}
    assert kinds == {"git-cicd/jobs", "git-vendored/vendors",
                     "git-semver/components", "tracker/issues",
                     "tracker/sessions"}
    cicd = json.loads((REPO_ROOT / ".vendored/configs/git-cicd.json")
                      .read_text())
    jobs = [*cicd["jobs"],
            *(name for line in cicd["include"] for name in line["jobs"])]
    assert [job["name"] for job in handed(site, "git-cicd", "jobs")] == jobs
    assert [v["name"] for v in handed(site, "git-vendored", "vendors")] == \
        sorted(p.stem for p in (REPO_ROOT / ".vendored/manifests").glob(
            "*.registry"))
    assert {c["name"]: c["version"] for c in handed(
        site, "git-semver", "components")} == {
        name: (REPO_ROOT / name / "VERSION").read_text().strip()
        for name in packages}


def test_a_taken_job_links_to_the_vendor_it_is_from(site):
    job = next(job for job in handed(site, "git-cicd", "jobs")
               if "source" in job)
    shown = viewed(site, "jobs", {"hash": f"#{job['name']}"}, tool="git-cicd")
    assert f"../git-vendored/vendors.records.html#{job['source']}" in shown


def test_the_two_sites_link_to_each_other(site):
    """By the places the config gives them in one branch."""
    config = json.loads((REPO_ROOT / ".vendored/configs/git-docs.json")
                        .read_text())
    state = config["state"]
    assert state["branch"] == config["branch"]
    assert [link["url"] for link in config["links"]] == [
        f"{state['directory']}/"]
    assert [link["url"] for link in state["links"]] == ["../"]
    assert '<a href="../../">' in (site / "tracker/index.html").read_text()
