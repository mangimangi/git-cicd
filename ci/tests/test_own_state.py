"""The state site of this repository, built by the source git-docs with
.vendored/configs/git-docs.json from the issues and sessions there are, in a
copy that has no installed tool. Needs the Python package markdown (ci/setup.sh
installs it) and node, which runs the viewer."""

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
OTHERS = [REPO_ROOT / ".vendored/configs/git-docs.json", CI / "state.sh",
          *sorted((CI / "state").iterdir())]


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
    for file in (*ISSUES, *SESSIONS, *OTHERS):
        copy = repo / file.relative_to(REPO_ROOT)
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(file, copy)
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


def viewed(site, kind, *steps):
    result = subprocess.run(
        ["node", REPO_ROOT / "git-docs/tests/viewer_page.js", site,
         f"tracker/{kind}.records.html", *map(json.dumps, steps)],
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
