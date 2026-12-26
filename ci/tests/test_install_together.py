"""git-cicd, git-vendored and git-semver are updated together: one
`.vendored/install all` from the released git-cicd 0.8.2, git-vendored 0.7.2
and git-semver 0.7.2 to the commit under test ends with a valid config and a
passing `git-cicd verify`, whatever order the installer takes the packages
in (gcd-e73d.4).

The commit under test's job files name their source (git-cicd 0.9.0's
`source`), which git-cicd 0.8.2 refuses; so between two installs of one run
the config may be invalid, and only the end matters. Each test builds its
world in a scratch repository of its own (rule 13): the files each package's
installer puts under `.vendored/pkg/<package>/`, read at the released tags
from this checkout's git (`git show <tag>:<path>`; the workflows check out
with every tag) and, for the commit under test, from this checkout's working
tree; a config that takes the shipped jobs with the include lines
ci/check-upgrade's scratch config uses (SHIPPED_JOBS). An install of
git-cicd runs its `generate`, as its install.json says, and after the run
`generate` runs again unless git-cicd was the last package installed, as
git-vendored's `regenerate_after_install` does. The real `.vendored/install
all` is proved by `python3 ci/check-upgrade` (baseline `released`). No
network.
"""

import itertools
import json
import re
import subprocess
import sys

import pytest

from tests.conftest import CI, GIT_ENV, check_upgrade, git

REPO_ROOT = CI.parent
RELEASED = {"git-cicd": "0.8.2", "git-vendored": "0.7.2",
            "git-semver": "0.7.2"}
CONFIG = ".vendored/configs/git-cicd.json"
TOOL = ".vendored/pkg/git-cicd/git-cicd"
CRON = ".github/workflows/git-cicd-cron.yml"
WORKFLOWS = ["open", "merge", "cron"]


def installed_files(package, ref):
    """{path in the repository: (bytes, executable)} that the package's
    installer writes, at ref (a tag) or, with None, as the working tree
    holds them."""
    source = {
        "git-cicd": {"git-cicd/git-cicd": "git-cicd",
                     "git-cicd/templates/jobs.json": "jobs.json"},
        "git-vendored": {
            "git-vendored/templates/jobs.json": "jobs.json",
            "git-vendored/templates/update-vendored.sh": "update-vendored.sh",
            "git-vendored/templates/remove-vendored.sh": "remove-vendored.sh",
            "git-vendored/templates/update-vendored-workspace":
                "update-vendored-workspace"},
        "git-semver": {"git-semver/git-semver": "git-semver",
                       "git-semver/templates/jobs.json": "jobs.json"},
        "git-docs": {"git-docs/git-docs": "git-docs",
                     "git-docs/templates/jobs.json": "jobs.json",
                     "git-docs/templates/setup-docs.sh": "setup-docs.sh"},
    }[package]
    if package == "git-semver" and ref is not None:  # a command since 0.9.0
        source["git-semver/release"] = "release"
    if package == "git-cicd":
        # the adapters are files of their own since 0.21.0
        split = ref is None or subprocess.run(
            ["git", "cat-file", "-e", f"{ref}:git-cicd/runners"],
            cwd=REPO_ROOT, capture_output=True, env=GIT_ENV).returncode == 0
        templates = "runners/github-actions" if split else \
            "templates/workflows"
        for name in WORKFLOWS + ["manual"]:
            source[f"git-cicd/{templates}/{name}.yml"] = \
                f"{templates}/{name}.yml"
        if split:
            source["git-cicd/runners/github-actions.py"] = \
                "runners/github-actions.py"
        if split and ref is not None:   # the host's is shared since 0.31.0
            source["git-cicd/hosts/github.com.py"] = "hosts/github.com.py"
    if ref is None:  # the helpers the tools load, since 0.30.0 and its like
        source["shared/common.py"] = "common.py"
        source["shared/hosts/github.com.py"] = "hosts/github.com.py"
        if package == "git-cicd":
            source["git-cicd/facts/github.com.py"] = "facts/github.com.py"
        else:
            source["shared/runners/github-actions.py"] = \
                "runners/github-actions.py"
    files = {}
    for path, dest in source.items():
        if ref is None:
            data = (REPO_ROOT / path).read_bytes()
        else:
            shown = subprocess.run(["git", "show", f"{ref}:{path}"],
                                   cwd=REPO_ROOT, capture_output=True,
                                   env=GIT_ENV)
            assert shown.returncode == 0, (
                f"cannot read {path} at {ref} from this checkout (fetch the "
                f"tags: git fetch --tags): {shown.stderr.decode()}")
            data = shown.stdout
        files[f".vendored/pkg/{package}/{dest}"] = (
            data, not dest.endswith((".json", ".yml", ".py")))
    return files


class Scratch:
    def __init__(self, path):
        self.path = path
        path.mkdir()
        git(path, "init", "--quiet", "--initial-branch=main")
        script = path / "ci" / "own.sh"
        script.parent.mkdir()
        script.write_text("#!/bin/sh\nexit 0\n")
        script.chmod(0o755)

    def install(self, package, ref):
        """Write the package's files at ref (None: the commit under test)."""
        for path, (data, executable) in installed_files(package,
                                                        ref).items():
            target = self.path / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o755 if executable else 0o644)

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


def scratch_config(limits=None):
    """A job of its own and the shipped jobs, with the include lines
    ci/check-upgrade's scratch config gives them (limits replaces some)."""
    include = []
    for package in RELEASED:
        path, jobs = check_upgrade.jobs_of(package).values()
        jobs = {name: dict(limit, **(limits or {}).get(name, {}))
                for name, limit in jobs.items()}
        include.append({"path": path, "jobs": jobs})
    return {"repository": "medici",
            "jobs": {"own": {"on": ["open"], "branches": ["**"],
                             "steps": ["ci/own.sh"]}},
            "include": include}


@pytest.fixture
def released(tmp_path):
    """A scratch repository at the released versions, its workflows
    generated by git-cicd 0.8.2 and committed: verify passes."""
    repo = Scratch(tmp_path / "scratch")
    for package, version in RELEASED.items():
        repo.install(package, f"{package}/v{version}")
    repo.config(scratch_config())
    assert "0.8.2" in subprocess.run(
        ["git", "show", "git-cicd/v0.8.2:git-cicd/VERSION"], cwd=REPO_ROOT,
        capture_output=True, text=True, env=GIT_ENV).stdout
    repo.ok("generate")
    repo.commit("released")
    repo.ok("verify")
    # the released rows name the repository
    assert "Check Version / medici:check-version" in repo.workflows()
    return repo


def version_numbers(text):
    """X.Y.Z as three numbers."""
    assert re.fullmatch(r"\d+\.\d+\.\d+", text), text
    return tuple(int(part) for part in text.split("."))


@pytest.mark.parametrize("package", RELEASED)
def test_the_commit_under_test_is_later_than_the_released(package):
    """Each package's VERSION is a later release than the one the scratch
    repository starts from."""
    version = (REPO_ROOT / package / "VERSION").read_text().strip()
    assert version_numbers(version) > version_numbers(RELEASED[package])


@pytest.mark.parametrize("order", list(itertools.permutations(RELEASED)),
                         ids="-".join)
def test_install_all_in_any_order_ends_valid(released, order):
    for done, package in enumerate(order, 1):
        released.install(package, None)
        if package == "git-cicd":
            released.ok("generate")      # git-cicd's generates
        elif "git-cicd" not in order[:done]:
            # a new job file beside git-cicd 0.8.2: not supported, refused
            result = released.cicd("validate")
            assert result.returncode == 2
            assert "unknown field source in the file" in result.stderr
    if order[-1] != "git-cicd":
        released.ok("generate")          # regenerate_after_install
    released.commit("install all")
    assert released.ok("validate").stdout.strip() == "config ok: 7 jobs"
    released.ok("verify")
    text = released.workflows()
    for row in ("Check Version / git-semver:check-version",
                "Release / git-semver:release",
                "Update Vendored / git-vendored:update-vendored",
                "Remove Vendored / git-vendored:remove-vendored",
                "Update Vendored Workspace / "
                "git-vendored:update-vendored-workspace",
                "Check Host / git-cicd:check-host"):
        assert row in text, row
    assert "Check Version / medici:check-version" not in text
    assert "Verdict / git-cicd:verdict" in text


def test_after_the_update_a_scheduled_job_can_be_taken_by_hand_only(
        released):
    for package in RELEASED:
        released.install(package, None)
    released.ok("generate")
    released.commit("install all")
    assert (released.path / CRON).is_file()
    # medici-dev's line, and check-host without its weekly schedule
    released.config(scratch_config({
        "update-vendored-workspace": {"on": []},
        "check-host": {"on": []}}))
    released.ok("validate")
    result = released.ok("generate")
    assert f"removed {CRON}" in result.stdout
    released.commit("by hand only")
    released.ok("verify")
    folder = released.path / ".github" / "workflows"
    assert (folder / "git-cicd-manual-update-vendored-workspace.yml"
            ).is_file()
    assert (folder / "git-cicd-manual-check-host.yml").is_file()


def test_after_the_update_git_docs_can_be_added(released):
    """The package that did not exist at the released versions, added with the
    include line its docs/publishing.md gives."""
    for package in RELEASED:
        released.install(package, None)
    released.ok("generate")
    released.commit("install all")
    released.install("git-docs", None)
    config = scratch_config()
    config["include"].append({
        "path": ".vendored/pkg/git-docs/jobs.json",
        "jobs": {"publish-docs": {
            "secrets": ["CICD_WRITE_TOKEN"],
            "paths": ["tool/README.md", "tool/docs/**"]}}})
    released.config(config)
    git(released.path, "add", "-A")   # validate asks git for a job's setup
    assert released.ok("validate").stdout.strip() == "config ok: 8 jobs"
    released.ok("generate")
    released.commit("add git-docs")
    released.ok("verify")
    assert "Publish Docs / git-docs:publish-docs" in released.workflows()
    assert (released.path / ".github" / "workflows" /
            "git-cicd-manual-publish-docs.yml").is_file()
