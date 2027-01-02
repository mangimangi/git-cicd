"""The jobs that git-cicd, git-vendored and git-semver ship, taken together in
one config: it is valid and `git-cicd verify` passes, also when a scheduled job
is taken by hand only and when git-docs is added.

Each test builds its world in a scratch repository of its own (rule 13): the
files each package's install.json names, from this checkout's working tree, and
a config that takes the shipped jobs with the include lines ci/check-upgrade's
scratch config uses (jobs_of). The real `.vendored/install` of the packages
is test_install_and_update.py's. No network.
"""

import json
import shutil
import subprocess
import sys

import pytest

from tests.conftest import CI, GIT_ENV, check_upgrade, git

REPO_ROOT = CI.parent
PACKAGES = ("git-cicd", "git-vendored", "git-semver")
CONFIG = ".vendored/configs/git-cicd.json"
TOOL = ".vendored/pkg/git-cicd/git-cicd"
CRON = ".github/workflows/git-cicd-cron.yml"


class Scratch:
    def __init__(self, path):
        self.path = path
        path.mkdir()
        git(path, "init", "--quiet", "--initial-branch=main")
        script = path / "ci" / "own.sh"
        script.parent.mkdir()
        script.write_text("#!/bin/sh\nexit 0\n")
        script.chmod(0o755)

    def install(self, package):
        """Copy the files the package's install.json names."""
        source = REPO_ROOT / package
        for entry in json.loads((source / "install.json").read_text())["files"]:
            target = self.path / entry["to"]
            target.parent.mkdir(parents=True, exist_ok=True)
            if (source / entry["from"]).is_dir():
                shutil.copytree(source / entry["from"], target)
            else:
                shutil.copyfile(source / entry["from"], target)
                target.chmod(0o755 if entry.get("executable") else 0o644)

    def config(self, data):
        target = self.path / CONFIG
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(data, indent=2) + "\n")

    def cicd(self, *args):
        return subprocess.run([sys.executable, TOOL, *args], cwd=self.path,
                              capture_output=True, text=True, env=GIT_ENV)

    def ok(self, *args):
        result = self.cicd(*args)
        assert result.returncode == 0, (args, result.stdout + result.stderr)
        return result

    def commit(self, message):
        git(self.path, "add", "-A")
        git(self.path, "commit", "--quiet", "--allow-empty", "-m", message)

    def workflows(self):
        folder = self.path / ".github" / "workflows"
        return "".join(p.read_text() for p in sorted(folder.iterdir()))


def scratch_config(repo, limits=None, packages=PACKAGES):
    """A job of its own and the jobs the installed packages ship, with the
    include lines ci/check-upgrade's scratch config gives them (limits
    replaces some)."""
    include = []
    for package in packages:
        path, jobs = check_upgrade.jobs_of(repo.path, package).values()
        jobs = {name: dict(limit, **(limits or {}).get(name, {}))
                for name, limit in jobs.items()}
        include.append({"path": path, "jobs": jobs})
    return {"repository": "medici",
            "jobs": {"own": {"on": ["open"], "branches": ["**"],
                             "steps": ["ci/own.sh"]}},
            "include": include}


@pytest.fixture
def repo(tmp_path):
    """A scratch repository with the packages and their jobs, its workflows
    generated and committed."""
    repo = Scratch(tmp_path / "scratch")
    for package in PACKAGES:
        repo.install(package)
    repo.config(scratch_config(repo))
    git(repo.path, "add", "-A")   # validate asks git for a job's setup
    repo.ok("generate")
    repo.commit("the packages")
    return repo


def test_the_jobs_of_the_packages_together(repo):
    assert repo.ok("validate").stdout.strip() == "config ok: 7 jobs"
    repo.ok("verify")
    text = repo.workflows()
    for row in ("Check Version / git-semver:check-version",
                "Release / git-semver:release",
                "Update Vendored / git-vendored:update-vendored",
                "Remove Vendored / git-vendored:remove-vendored",
                "Update Vendored Workspace / "
                "git-vendored:update-vendored-workspace",
                "Check Host / git-cicd:check-host",
                "Verdict / git-cicd:verdict"):
        assert row in text, row


def test_a_scheduled_job_can_be_taken_by_hand_only(repo):
    assert (repo.path / CRON).is_file()
    # medici-dev's line, and check-host without its weekly schedule
    repo.config(scratch_config(repo, {
        "update-vendored-workspace": {"on": []},
        "check-host": {"on": []}}))
    repo.ok("validate")
    result = repo.ok("generate")
    assert f"removed {CRON}" in result.stdout
    repo.commit("by hand only")
    repo.ok("verify")
    folder = repo.path / ".github" / "workflows"
    assert (folder / "git-cicd-manual-update-vendored-workspace.yml"
            ).is_file()
    assert (folder / "git-cicd-manual-check-host.yml").is_file()


def test_git_docs_can_be_added(repo):
    """With all it ships, one of them with the line its docs/publishing.md
    gives."""
    repo.install("git-docs")
    repo.config(scratch_config(repo, {"publish-docs": {
        "secrets": ["CICD_WRITE_TOKEN"],
        "paths": ["tool/README.md", "tool/docs/**"]}},
        (*PACKAGES, "git-docs")))
    git(repo.path, "add", "-A")   # validate asks git for a job's setup
    repo.ok("generate")
    assert repo.ok("validate").stdout.strip() == "config ok: 9 jobs"
    repo.commit("add git-docs")
    repo.ok("verify")
    for title in ("Publish Docs", "Publish State"):
        name = title.lower().replace(" ", "-")
        assert f"{title} / git-docs:{name}" in repo.workflows()
        assert (repo.path / ".github" / "workflows" /
                f"git-cicd-manual-{name}.yml").is_file()
