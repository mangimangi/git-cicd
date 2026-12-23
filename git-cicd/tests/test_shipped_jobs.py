"""The jobs git-cicd ships (templates/jobs.json, installed as
.vendored/pkg/git-cicd/jobs.json): check-host, which a workspace takes with an
include line, and publish-docs, which a repository with a documentation site
takes, with its setup script (templates/setup-docs.sh, installed beside it).

Each test builds the installed layout in a scratch repository of its own
(the script and the shipped jobs copied under .vendored/pkg/git-cicd/, as
install.sh puts them), never this repository's .vendored/ (rule 13).
"""

import json
import os
import subprocess

import pytest

from tests.conftest import ROOT

JOBS = ROOT / "templates" / "jobs.json"
SETUP = ROOT / "templates" / "setup-docs.sh"
INSTALLED = ".vendored/pkg/git-cicd/jobs.json"
INCLUDE = {"path": INSTALLED,
           "jobs": {"check-host": {"secrets": ["CICD_READ_TOKEN"]}}}


def shipped():
    return json.loads(JOBS.read_text())


@pytest.fixture
def workspace(repo):
    """A scratch repository with git-cicd installed and the shipped jobs
    next to it, and a config that runs nothing of its own."""
    repo.install_tool()
    repo.write(INSTALLED, JOBS.read_text())
    repo.write(".vendored/pkg/git-cicd/setup-docs.sh", SETUP.read_text(),
               executable=True)
    return repo


def test_the_file_and_its_job_check_host():
    data = shipped()
    assert list(data) == ["source", "jobs"]
    # the rows of its jobs name git-cicd: <name> / git-cicd:<job>
    assert data["source"] == "git-cicd"
    assert list(data["jobs"]) == ["check-host", "publish-docs"]
    job = data["jobs"]["check-host"]
    assert job == {
        "name": "Check Host",
        "on": ["cron"],
        "cron": "0 6 * * 1",
        "branches": ["main"],
        "secrets": ["CICD_READ_TOKEN"],
        "steps": [[".vendored/pkg/git-cicd/git-cicd", "workspace", "check"]]}
    # weekly: one day of the week, every week
    minute, hour, day, month, weekday = job["cron"].split()
    assert (day, month) == ("*", "*") and weekday.isdigit()
    assert "manual" not in job   # manual runs are allowed


def test_included_it_is_chosen_on_its_schedule(workspace):
    workspace.config({"jobs": {}, "include": [INCLUDE]})
    head = workspace.commit()
    # a cron run's checkout: the branch as origin/main
    workspace.git("update-ref", "refs/remotes/origin/main", head)
    result = workspace.run("decide", "--trigger", "cron", "--cron",
                           "0 6 * * 1", "--json")
    assert result.returncode == 0, result.stderr
    decision = json.loads(result.stdout)
    assert decision["trigger"] == "cron"
    assert decision["jobs"] == [{
        "name": "check-host", "title": "Check Host", "needed": True,
        "reason": "scheduled 0 6 * * 1", "blocking": True}]
    assert decision["heads"] == {"main": head}
    assert decision["runs"] == [{"key": "check-host-1", "job": "check-host",
                                 "branch": "main", "sha": head}]
    assert decision["missing"] == []
    other = workspace.run("decide", "--trigger", "cron", "--cron",
                          "0 7 * * 1", "--json")
    assert other.returncode == 0, other.stderr
    other = json.loads(other.stdout)
    assert [(j["name"], j["needed"]) for j in other["jobs"]] == [
        ("check-host", False)]
    assert other["runs"] == []


def test_included_it_generates_and_verifies(workspace):
    workspace.config({"jobs": {}, "include": [INCLUDE]})
    workspace.commit()
    result = workspace.run("generate")
    assert result.returncode == 0, result.stdout + result.stderr
    workflows = workspace.path / ".github" / "workflows"
    cron = (workflows / "git-cicd-cron.yml").read_text()
    assert "0 6 * * 1" in cron
    assert "CICD_READ_TOKEN: ${{ secrets.CICD_READ_TOKEN }}" in cron
    manual = workflows / "git-cicd-manual-check-host.yml"
    assert manual.is_file()
    assert "CICD_READ_TOKEN" in manual.read_text()
    # the rows name where the job comes from, git-cicd, in every repository
    assert '    name: "Check Host / git-cicd:check-host"\n' in cron
    assert '\nname: "Check Host / git-cicd:check-host"\n' in \
        manual.read_text()
    workspace.commit("generate")
    verify = workspace.run("verify")
    assert verify.returncode == 0, verify.stdout + verify.stderr


def test_a_limit_without_the_token_is_refused(workspace):
    workspace.config({"jobs": {}, "include": [
        {"path": INSTALLED, "jobs": {"check-host": {}}}]})
    result = workspace.run("validate")
    assert result.returncode == 2
    assert (f"include {INSTALLED}: job check-host: secret CICD_READ_TOKEN "
            "is not in the include line's limit") in result.stderr


def test_without_the_include_nothing_runs_it(workspace):
    workspace.config({"jobs": {}})
    workspace.commit()
    result = workspace.run("decide", "--trigger", "cron", "--cron",
                           "0 6 * * 1", "--json")
    assert result.returncode == 0, result.stderr
    assert "check-host" not in result.stdout
    assert workspace.run("generate").returncode == 0
    assert not (workspace.path / ".github" / "workflows" /
                "git-cicd-manual-check-host.yml").exists()


def test_its_row_in_the_report_names_git_cicd(workspace):
    """A cron run's report (decide, then report) shows the job's row as
    Check Host / git-cicd:check-host, whatever the repository is called."""
    workspace.config({"repository": "medici", "jobs": {},
                      "include": [INCLUDE]})
    head = workspace.commit()
    workspace.git("update-ref", "refs/remotes/origin/main", head)
    decided = workspace.run("decide", "--trigger", "cron", "--cron",
                            "0 6 * * 1", "--json")
    assert decided.returncode == 0, decided.stderr
    decisions = workspace.path / "decisions.json"
    decisions.write_text(decided.stdout)
    result = workspace.run("report", "--decisions", str(decisions),
                           "--results", str(workspace.path / "none"))
    assert "Check Host / git-cicd:check-host" in result.stdout, \
        result.stdout + result.stderr
    assert "medici:check-host" not in result.stdout


def test_it_can_be_taken_without_its_schedule(workspace):
    """`"on": []` in the limit keeps it as a manual job only: no cron
    workflow, its manual workflow still there."""
    workspace.config({"jobs": {}, "include": [{"path": INSTALLED, "jobs": {
        "check-host": {"secrets": ["CICD_READ_TOKEN"], "on": []}}}]})
    workspace.commit()
    assert workspace.run("generate").returncode == 0
    workflows = workspace.path / ".github" / "workflows"
    assert not (workflows / "git-cicd-cron.yml").exists()
    assert (workflows / "git-cicd-manual-check-host.yml").is_file()
    workspace.commit("generate")
    assert workspace.run("verify").returncode == 0


# ── publish-docs ────────────────────────────────────────────────────────────

def test_the_job_publish_docs():
    assert shipped()["jobs"]["publish-docs"] == {
        "name": "Publish Docs",
        "on": ["merge"],
        "branches": ["main"],
        "secrets": ["CICD_WRITE_TOKEN"],
        "setup": ".vendored/pkg/git-cicd/setup-docs.sh",
        "steps": [[".vendored/pkg/git-cicd/git-cicd", "docs", "publish"]]}
    # no "manual": manual runs are allowed; no "paths": the README says which
    # a repository gives on its include line


def taking_publish_docs(**limit):
    """A config with a docs section that takes publish-docs, and a job of its
    own whose paths cover src/**."""
    return {"jobs": {"test": {"on": ["merge"], "branches": ["main"],
                              "paths": ["src/**"], "steps": ["ci/test.sh"]}},
            "docs": {"title": "tools", "contracts": ["tool/contract.json"]},
            "include": [{"path": INSTALLED, "jobs": {"publish-docs": {
                "secrets": ["CICD_WRITE_TOKEN"], **limit}}}]}


def test_publish_docs_included_generates_and_verifies(workspace):
    workspace.script("ci/test.sh")
    workspace.config(taking_publish_docs())
    result = workspace.run("validate")
    assert result.returncode == 0, result.stderr
    assert workspace.run("generate").returncode == 0
    workflows = workspace.path / ".github" / "workflows"
    assert sorted(p.name for p in workflows.iterdir()) == [
        "git-cicd-manual-publish-docs.yml", "git-cicd-manual-test.yml",
        "git-cicd-merge.yml"]
    for name in ("git-cicd-merge.yml", "git-cicd-manual-publish-docs.yml"):
        text = (workflows / name).read_text()
        assert '"Publish Docs / git-cicd:publish-docs"' in text
        assert "CICD_WRITE_TOKEN: ${{ secrets.CICD_WRITE_TOKEN }}" in text
    workspace.commit("generate")
    verify = workspace.run("verify")
    assert verify.returncode == 0, verify.stdout + verify.stderr


def needed_on_merge(workspace, config, changed):
    workspace.script("ci/test.sh")
    workspace.config(config)
    base = workspace.commit("base")
    workspace.write(changed, "changed\n")
    head = workspace.commit("change")
    result = workspace.run("decide", "--trigger=merge", "--target=main",
                           "--source=main", f"--base={base}",
                           f"--head={head}", "--json")
    assert result.returncode == 0, result.stderr
    return [j["name"] for j in json.loads(result.stdout)["jobs"]
            if j["needed"]]


@pytest.mark.parametrize("changed,needed", [
    ("tool/contract.json", ["publish-docs"]), ("src/a", ["test"])])
def test_publish_docs_with_paths(workspace, changed, needed):
    config = taking_publish_docs(paths=["tool/**"])
    assert needed_on_merge(workspace, config, changed) == needed


def test_publish_docs_without_paths_is_needed_by_any_change(workspace):
    assert needed_on_merge(workspace, taking_publish_docs(), "src/a") == [
        "test", "publish-docs"]


# ── setup-docs.sh ───────────────────────────────────────────────────────────

@pytest.fixture
def setup_docs(tmp_path):
    """Run setup-docs.sh with a python3 of the test's own on PATH: it imports
    markdown once the file `markdown` is there, and its pip records how it is
    run and makes that file (unless PIP says otherwise). No network."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "pip.log"
    there = tmp_path / "markdown"
    fake = bin_dir / "python3"
    fake.write_text(f"""#!/bin/sh
if [ "$1" = -c ]; then
    [ -e '{there}' ]
    exit
fi
echo "$@" >> '{log}'
env >> '{log}'
case "$PIP" in
    fails) exit 7 ;;
    elsewhere) exit 0 ;;
esac
touch '{there}'
""")
    fake.chmod(0o755)

    def run(present=False, pip=""):
        if present:
            there.touch()
        env = dict(os.environ, PATH=f"{bin_dir}{os.pathsep}/usr/bin:/bin",
                   PIP=pip, CICD_WRITE_TOKEN="w-secret",
                   CICD_READ_TOKEN="r-secret", GITHUB_TOKEN="g-secret")
        env.pop("PIP_BREAK_SYSTEM_PACKAGES", None)
        result = subprocess.run([str(SETUP)], env=env, cwd=tmp_path,
                                capture_output=True, text=True)
        return result, log.read_text() if log.exists() else ""
    return run


def test_setup_docs_runs_no_pip_when_markdown_imports(setup_docs):
    result, log = setup_docs(present=True)
    assert result.returncode == 0, result.stderr
    assert log == ""


def test_setup_docs_installs_a_pinned_markdown(setup_docs):
    result, log = setup_docs()
    assert result.returncode == 0, result.stderr
    lines = log.splitlines()
    words = lines[0].split()
    assert words[:3] == ["-m", "pip", "install"] and "--user" in words
    package, _, version = words[-1].partition("==")
    assert package == "markdown" and version.replace(".", "").isdigit()
    assert "PIP_BREAK_SYSTEM_PACKAGES=1" in lines
    assert "secret" not in log


@pytest.mark.parametrize("pip,said", [
    ("fails", ""), ("elsewhere", "python3 still cannot import it")])
def test_setup_docs_fails_when_pip_does(setup_docs, pip, said):
    result, log = setup_docs(pip=pip)
    assert result.returncode != 0
    assert "pip install" in log
    assert said in result.stderr
