"""Tests for install.sh (run as git-vendored runs it)."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.conftest import Repo, git_cicd, vendor_check

ROOT = Path(__file__).parent.parent
REPO_ROOT = ROOT.parent  # the repository: .vendored/ is there
INSTALL_SH = ROOT / "install.sh"
SHIPPED = ["git-cicd", "git-host.requires.json", "templates/workflows/open.yml",
           "templates/workflows/merge.yml", "templates/workflows/cron.yml",
           "templates/workflows/manual.yml",
           "templates/config.json",
           "templates/config.schema"]
INSTALL_DIR = ".vendored/pkg/git-cicd"
CONFIG = ".vendored/configs/git-cicd.json"
WORKFLOW = ".github/workflows/git-cicd-open.yml"
MERGE = ".github/workflows/git-cicd-merge.yml"
# the single Manual workflow of git-cicd 0.4; each job that allows manual
# runs now has its own, git-cicd-manual-<job>.yml
MANUAL = ".github/workflows/git-cicd-manual.yml"


def manual_workflows(project):
    """Every manual workflow on disk, the single old one included."""
    return sorted(p.name for p in (project / ".github/workflows").glob(
        "git-cicd-manual*.yml"))
CRON = ".github/workflows/git-cicd-cron.yml"
WORKFLOWS_ALLOWED = ".github/workflows/git-cicd-*.yml"
LEGACY = ".github/workflows/git-cicd.yml"


def _shipped(rel, ref=None):
    """A shipped file of this checkout, or of the commit `ref`."""
    if ref is None:
        return (ROOT / rel).read_bytes()
    return subprocess.run(["git", "show", f"{ref}:{rel}"], cwd=ROOT,
                          capture_output=True, check=True).stdout


def _mirror(tmp_path, ref=None):
    """A local copy of the files install.sh fetches (of `ref` when given)."""
    repo_dir = tmp_path / ("mirror" if ref is None else f"mirror-{ref}")
    for rel in SHIPPED:
        dest = repo_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(_shipped(rel, ref))
    return repo_dir


def stub_install_sh(tmp_path, ref=None):
    """install.sh with fetch_file replaced by a copy from the local mirror
    (install.sh and the mirror of the commit `ref` when given)."""
    mirror = _mirror(tmp_path, ref)
    source = _shipped("install.sh", ref).decode()
    stub_fetch = f'''fetch_file() {{
    local repo_path="$1"
    local dest="$2"
    cp "{mirror}/$repo_path" "$dest"
}}'''
    modified = re.sub(r"^fetch_file\(\) \{.*?^\}", stub_fetch,
                      source, flags=re.MULTILINE | re.DOTALL)
    assert modified != source
    script = tmp_path / ("install.sh" if ref is None else f"install-{ref}.sh")
    script.write_text(modified)
    script.chmod(0o755)
    return script


@pytest.fixture
def project(tmp_path):
    p = tmp_path / "project"
    p.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=p, check=True)
    return p


def run_install(project, script, version="1.2.3", env=None, unset=()):
    run_env = os.environ.copy()
    for key in list(run_env):
        if key.startswith(("GITHUB_", "CICD_", "VENDOR_")) or key == "GH_TOKEN":
            del run_env[key]
    run_env["VENDOR_INSTALL_DIR"] = INSTALL_DIR
    if env:
        run_env.update(env)
    for key in unset:
        run_env.pop(key, None)
    return subprocess.run(["bash", str(script), version], cwd=project,
                          capture_output=True, text=True, env=run_env)


def test_code_lands_under_install_dir(tmp_path, project):
    result = run_install(project, stub_install_sh(tmp_path))
    assert result.returncode == 0, result.stdout + result.stderr
    tool = project / INSTALL_DIR / "git-cicd"
    assert tool.read_bytes() == (ROOT / "git-cicd").read_bytes()
    assert tool.stat().st_mode & 0o111
    assert (project / INSTALL_DIR / "templates" / "workflows" / "open.yml") \
        .read_bytes() == (ROOT / "templates" / "workflows" / "open.yml") \
        .read_bytes()
    for trigger in ("open", "merge", "cron", "manual"):
        assert (project / INSTALL_DIR / "templates" / "workflows"
                / f"{trigger}.yml").read_bytes() == \
            (ROOT / "templates" / "workflows" / f"{trigger}.yml").read_bytes()
    # the starter config declares no job: none is on merge, none allows a
    # manual run
    assert not (project / MERGE).exists()
    assert manual_workflows(project) == []
    assert "Installing git-cicd v1.2.3 from mangimangi/git-cicd" in result.stdout


def test_v_prefix_and_vendor_ref(tmp_path, project):
    result = run_install(project, stub_install_sh(tmp_path), version="x",
                         env={"VENDOR_REF": "v2.0.0"})
    assert result.returncode == 0
    assert "git-cicd v2.0.0" in result.stdout


def test_config_created_when_missing_and_valid(tmp_path, project):
    result = run_install(project, stub_install_sh(tmp_path))
    assert result.returncode == 0
    config = json.loads((project / CONFIG).read_text())
    assert config["jobs"] == {}
    assert config["needs_nothing"] == []
    assert config["_vendor"]["repo"] == "mangimangi/git-cicd"
    assert config["_vendor"]["install_branch"] == "chore/install-git-cicd"
    assert config["_vendor"]["protected"] == [".vendored/pkg/git-cicd/**"]
    assert config["_vendor"]["allowed"] == [CONFIG, WORKFLOWS_ALLOWED]
    validate = subprocess.run(
        ["python3", f"{INSTALL_DIR}/git-cicd", "validate"], cwd=project,
        capture_output=True, text=True)
    assert validate.returncode == 0, validate.stderr
    assert "config ok: 0 jobs" in validate.stdout


def test_config_preserved_on_reinstall(tmp_path, project):
    script = stub_install_sh(tmp_path)
    assert run_install(project, script).returncode == 0
    ci = project / "ci" / "test.sh"
    ci.parent.mkdir()
    ci.write_text("#!/bin/sh\n")
    ci.chmod(0o755)
    custom = {"jobs": {"test": {"on": ["open"], "branches": ["**"],
                                "steps": ["ci/test.sh"]},
                       "nightly": {"on": ["cron"], "branches": ["main"],
                                   "cron": "0 4 * * *",
                                   "steps": ["ci/test.sh"]}}}
    (project / CONFIG).write_text(json.dumps(custom))
    result = run_install(project, script, version="1.2.4")
    assert result.returncode == 0, result.stderr
    # every key of the repository's is kept; the registry block the version
    # ships (_vendor) is set (git-vendored strips it again afterwards)
    config = json.loads((project / CONFIG).read_text())
    assert config.pop("_vendor") == TEMPLATE_VENDOR
    assert config == custom


TEMPLATE_VENDOR = json.loads((ROOT / "templates" / "config.json")
                             .read_text())["_vendor"]


@pytest.mark.parametrize("given", ["git-cicd/v1.2.3", "v1.2.3", "1.2.3"])
@pytest.mark.parametrize("how", ["VENDOR_REF", "argument"])
def test_version_forms(tmp_path, project, given, how):
    """The package's tag (VENDOR_REF of a package vendor), a root tag
    (VENDOR_REF of a root install) and a bare version all install 1.2.3."""
    if how == "VENDOR_REF":
        result = run_install(project, stub_install_sh(tmp_path), version="x",
                             env={"VENDOR_REF": given})
    else:
        result = run_install(project, stub_install_sh(tmp_path),
                             version=given)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Installing git-cicd v1.2.3 from mangimangi/git-cicd" in \
        result.stdout
    assert "Done! git-cicd v1.2.3 installed." in result.stdout


def test_template_registry_names_the_package():
    """The registry git-cicd ships: the package of mangimangi/git-cicd, with
    its install branch, protected and allowed."""
    assert TEMPLATE_VENDOR == {
        "repo": "mangimangi/git-cicd", "package": "git-cicd",
        "install_branch": "chore/install-git-cicd",
        "protected": [".vendored/pkg/git-cicd/**"],
        "allowed": [CONFIG, WORKFLOWS_ALLOWED]}


@pytest.mark.parametrize("old_vendor", [None, {
    "repo": "mangimangi/git-cicd", "install_branch": "chore/install-git-cicd",
    "protected": [".vendored/pkg/git-cicd/**"], "allowed": [CONFIG]}])
def test_registry_written_into_an_existing_config(tmp_path, project,
                                                  old_vendor):
    """An existing config gets the template's _vendor block on every
    install, replacing an older one in place or added first, and every other
    key keeps its value and its order, so git-vendored sees the registry
    this version ships."""
    ci = project / "ci" / "t.sh"
    ci.parent.mkdir()
    ci.write_text("#!/bin/sh\n")
    ci.chmod(0o755)
    own = {"repository": "mine",
           "jobs": {"t": {"on": ["open"], "branches": ["**"],
                          "steps": ["ci/t.sh"]}},
           "needs_nothing": ["docs/**"], "max_parallel": 2}
    before = dict(own)
    if old_vendor is not None:
        before = {"repository": "mine", "_vendor": old_vendor,
                  **{k: v for k, v in own.items() if k != "repository"}}
    (project / ".vendored/configs").mkdir(parents=True)
    (project / CONFIG).write_text(json.dumps(before))
    result = run_install(project, stub_install_sh(tmp_path))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Created" not in result.stdout
    after = json.loads((project / CONFIG).read_text())
    assert after["_vendor"] == TEMPLATE_VENDOR
    if old_vendor is None:
        assert list(after) == ["_vendor", *own]
    else:
        assert list(after) == list(before)
    del after["_vendor"]
    assert after == own


def test_schema_installed(tmp_path, project):
    run_install(project, stub_install_sh(tmp_path))
    schema = json.loads(
        (project / ".vendored/manifests/git-cicd.schema").read_text())
    fields = schema["fields"]
    assert fields["jobs"]["type"] == "object" and fields["jobs"]["required"]
    assert fields["needs_nothing"]["type"] == "array"
    assert fields["max_parallel"]["type"] == "integer"
    for name, field in fields.items():
        extra = {"properties"} if name == "jobs" else \
            {"pattern", "items", "min_items", "default"} \
            if name == "runner" else set()
        assert set(field) == {"type", "required", "description"} | extra
    secrets = fields["jobs"]["properties"]["secrets"]
    assert secrets["items"]["enum"] == list(git_cicd.DECLARABLE_SECRETS)
    assert "deprecated" in secrets["description"]


def test_workflow_generated_and_regenerated(tmp_path, project):
    script = stub_install_sh(tmp_path)
    assert run_install(project, script).returncode == 0
    workflow = project / WORKFLOW
    text = workflow.read_text()
    assert f"python3 {INSTALL_DIR}/git-cicd decide" in text
    assert "schedule:" not in text
    # a hand edit (or an older version's file) is replaced on reinstall
    workflow.write_text("stale\n")
    ci = project / "ci" / "n.sh"
    ci.parent.mkdir()
    ci.write_text("#!/bin/sh\n")
    ci.chmod(0o755)
    (project / CONFIG).write_text(json.dumps({"jobs": {"n": {
        "on": ["cron"], "branches": ["main"], "cron": "0 4 * * *",
        "steps": ["ci/n.sh"]}}}))
    assert run_install(project, script).returncode == 0
    assert workflow.read_text() == text
    verify = subprocess.run(["python3", f"{INSTALL_DIR}/git-cicd", "verify"],
                            cwd=project, capture_output=True, text=True)
    assert verify.returncode == 0, verify.stdout


def test_manifest_lists_installed_files(tmp_path, project):
    """The manifest holds what git-cicd owns; the generated workflows are the
    repository's to commit, so they are on disk but not in it."""
    manifest = tmp_path / "manifest.txt"
    result = run_install(project, stub_install_sh(tmp_path),
                         env={"VENDOR_MANIFEST": str(manifest)})
    assert result.returncode == 0
    files = manifest.read_text().splitlines()
    assert files == [f"{INSTALL_DIR}/git-cicd",
                     f"{INSTALL_DIR}/git-host.requires.json",
                     f"{INSTALL_DIR}/templates/workflows/open.yml",
                     f"{INSTALL_DIR}/templates/workflows/merge.yml",
                     f"{INSTALL_DIR}/templates/workflows/cron.yml",
                     f"{INSTALL_DIR}/templates/workflows/manual.yml",
                     ".vendored/manifests/git-cicd.schema"]
    assert not any(f.startswith(".github/workflows/") for f in files)
    assert (project / WORKFLOW).is_file()
    assert not (project / MERGE).exists()
    assert not (project / CRON).exists()
    assert manual_workflows(project) == []
    assert CONFIG not in files
    for f in files:
        assert (project / f).is_file()


def test_host_requirements_copied_from_the_vendor_checkout(tmp_path, project):
    """The real install.sh, as git-vendored runs it with VENDOR_CHECKOUT set
    to a checkout of the vendor (here this one): git-host.requires.json lands
    next to the tool and is in the manifest, copied, nothing downloaded."""
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    for tool in ("curl", "gh"):
        stub = stubs / tool
        stub.write_text(f"#!/bin/sh\necho '{tool} called' >&2\nexit 99\n")
        stub.chmod(0o755)
    manifest = tmp_path / "manifest.txt"
    result = run_install(project, INSTALL_SH, env={
        "VENDOR_CHECKOUT": str(REPO_ROOT), "VENDOR_MANIFEST": str(manifest),
        "GH_TOKEN": "unused", "PATH": f"{stubs}:{os.environ['PATH']}"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert "called" not in result.stderr
    installed = project / INSTALL_DIR / "git-host.requires.json"
    assert installed.read_bytes() == (ROOT / "git-host.requires.json").read_bytes()
    files = manifest.read_text().splitlines()
    assert f"{INSTALL_DIR}/git-host.requires.json" in files
    for rel in ("git-cicd", "templates/workflows/open.yml"):
        assert ((project / INSTALL_DIR / rel).read_bytes()
                == (ROOT / rel).read_bytes())


def test_vendor_checkout_without_a_file_fails(tmp_path, project):
    """A checkout missing a shipped file fails the install, never a partial
    one that looks complete."""
    checkout = tmp_path / "checkout"
    (checkout / "git-cicd").mkdir(parents=True)
    (checkout / "git-cicd" / "git-cicd").write_bytes(
        (ROOT / "git-cicd").read_bytes())
    result = run_install(project, INSTALL_SH,
                         env={"VENDOR_CHECKOUT": str(checkout)})
    assert result.returncode != 0
    assert ("git-cicd/git-host.requires.json not found in the vendor "
            "checkout" in result.stderr)
    assert not (project / INSTALL_DIR / "git-host.requires.json").exists()


def test_upgrade_drops_workflows_from_an_older_manifest(tmp_path, project):
    """An upgrade from a version that listed the generated workflows: the new
    manifest lists none of them, cron included, and all the config
    generates are on disk (no merge job: no Merge workflow)."""
    ci = project / "ci" / "n.sh"
    ci.parent.mkdir()
    ci.write_text("#!/bin/sh\n")
    ci.chmod(0o755)
    (project / ".vendored/configs").mkdir(parents=True)
    (project / CONFIG).write_text(json.dumps({"jobs": {"n": {
        "on": ["cron"], "branches": ["main"], "cron": "0 4 * * *",
        "steps": ["ci/n.sh"]}}}))
    manifest = tmp_path / "manifest.txt"
    manifest.write_text("\n".join([f"{INSTALL_DIR}/git-cicd", WORKFLOW,
                                   MERGE, MANUAL]) + "\n")
    result = run_install(project, stub_install_sh(tmp_path),
                         env={"VENDOR_MANIFEST": str(manifest)})
    assert result.returncode == 0, result.stdout + result.stderr
    files = manifest.read_text().splitlines()
    assert files[-1] == ".vendored/manifests/git-cicd.schema"
    assert not any(f.startswith(".github/workflows/") for f in files)
    for workflow in (WORKFLOW, CRON):
        assert (project / workflow).is_file()
    assert manual_workflows(project) == ["git-cicd-manual-n.yml"]
    assert not (project / MERGE).exists()
    assert '    - cron: "0 4 * * *"' in (project / CRON).read_text()


ALLOWED_WORKFLOWS = [f".github/workflows/git-cicd-{trigger}.yml"
                     for trigger in ("open", "merge", "cron", "manual")]
OTHER_WORKFLOWS = [".github/workflows/version-bump.yml",
                   ".github/workflows/check-vendor.yml",
                   ".github/workflows/sub/git-cicd-open.yml"]


def test_allowed_covers_every_per_trigger_workflow(tmp_path):
    """The editable list covers the generated files, those still to come
    included, and nothing else under .github/workflows: in a scratch
    repository where a vendor's manifest protects each of them and its
    `allowed` is the template's, the installed `.vendored/check` command
    passes a change to the per-trigger files and fails a change to any
    other."""
    allowed = json.loads((ROOT / "templates" / "config.json").read_text())[
        "_vendor"]["allowed"]
    path = tmp_path / "scratch"
    path.mkdir()
    repo = Repo(path)
    (path / ".vendored").mkdir()
    shutil.copy2(REPO_ROOT / ".vendored" / "check", path / ".vendored" / "check")
    workflows = ALLOWED_WORKFLOWS + OTHER_WORKFLOWS
    repo.write(".vendored/configs/git-cicd.json", json.dumps({"_vendor": {
        "repo": "mangimangi/git-cicd",
        "install_branch": "chore/install-git-cicd",
        "allowed": allowed}}) + "\n")
    repo.write(".vendored/manifests/git-cicd.files",
               "".join(f"{w}\n" for w in workflows))
    for workflow in workflows:
        repo.write(workflow, "on: push\n")
    base = repo.commit("installed")

    def change(files, branch):
        repo.git("checkout", "-q", "-B", branch, base)
        for workflow in files:
            repo.write(workflow, "on: pull_request\n")
        repo.commit(branch)
        return vendor_check(path, base, branch)

    result = change(ALLOWED_WORKFLOWS, "owner/per-trigger")
    assert result.returncode == 0, result.stdout + result.stderr
    for other in OTHER_WORKFLOWS:
        result = change([other], "owner/other")
        assert result.returncode != 0, other
        assert other in result.stdout, other


def test_upgrade_from_the_single_workflow_file(tmp_path, project):
    """An install over an earlier version: the old single file and the old
    template go, the per-trigger file is written, verify passes."""
    script = stub_install_sh(tmp_path)
    (project / LEGACY).parent.mkdir(parents=True)
    (project / LEGACY).write_text("name: git-cicd\n")
    old_template = project / INSTALL_DIR / "templates" / "workflow.yml"
    old_template.parent.mkdir(parents=True)
    old_template.write_text("old\n")
    result = run_install(project, script)
    assert result.returncode == 0, result.stdout + result.stderr
    assert not (project / LEGACY).exists()
    assert not old_template.exists()
    assert f"removed {LEGACY}" in result.stdout
    assert (project / WORKFLOW).is_file()
    verify = subprocess.run(["python3", f"{INSTALL_DIR}/git-cicd", "verify"],
                            cwd=project, capture_output=True, text=True)
    assert verify.returncode == 0, verify.stdout


def test_no_manifest_without_env(tmp_path, project):
    result = run_install(project, stub_install_sh(tmp_path))
    assert result.returncode == 0
    assert not list(tmp_path.glob("*.manifest"))


def test_install_dir_required(tmp_path, project):
    result = run_install(project, stub_install_sh(tmp_path),
                         unset=("VENDOR_INSTALL_DIR",))
    assert result.returncode != 0
    assert "VENDOR_INSTALL_DIR is required" in result.stderr
    assert not (project / ".vendored").exists()


def test_version_required(tmp_path, project):
    script = stub_install_sh(tmp_path)
    run_env = {k: v for k, v in os.environ.items()
               if not k.startswith("VENDOR_")}
    run_env["VENDOR_INSTALL_DIR"] = INSTALL_DIR
    result = subprocess.run(["bash", str(script)], cwd=project,
                            capture_output=True, text=True, env=run_env)
    assert result.returncode != 0
    assert "Usage: install.sh <version>" in result.stderr


def test_invalid_config_fails_install(tmp_path, project):
    (project / ".vendored/configs").mkdir(parents=True)
    (project / CONFIG).write_text(json.dumps({"jobs": {"x": {
        "steps": ["ci/missing.sh"]}}}))
    result = run_install(project, stub_install_sh(tmp_path))
    assert result.returncode != 0
    assert "job x: missing required field branches" in result.stderr


def test_real_fetch_file_with_curl(tmp_path, project):
    """The unmodified install.sh, with curl on PATH served from the mirror."""
    mirror = _mirror(tmp_path)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    curl = bin_dir / "curl"
    curl.write_text(f"""#!/bin/bash
# curl -fsSL <url> -o <dest>
url="$2"; dest="$4"
prefix="https://raw.githubusercontent.com/owner/fork/refs/tags/git-cicd/v9.9.9/git-cicd/"
case "$url" in "$prefix"*) ;; *) echo "unexpected $url" >&2; exit 22;; esac
cp "{mirror}/${{url#$prefix}}" "$dest"
""")
    curl.chmod(0o755)
    result = run_install(project, INSTALL_SH, version="v9.9.9",
                         env={"PATH": f"{bin_dir}:{os.environ['PATH']}",
                              "VENDOR_REPO": "owner/fork"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert (project / INSTALL_DIR / "git-cicd").is_file()
    assert (project / WORKFLOW).is_file()


def test_real_fetch_file_with_gh(tmp_path, project):
    """With GH_TOKEN set, install.sh downloads through gh api."""
    mirror = _mirror(tmp_path)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "gh.log"
    gh = bin_dir / "gh"
    gh.write_text(f"""#!/bin/bash
# gh api repos/<repo>/contents/<path>?ref=<ref> --jq .content
echo "$2" >> "{log}"
path="${{2#repos/mangimangi/git-cicd/contents/git-cicd/}}"
path="${{path%%\\?ref=*}}"
base64 -w0 "{mirror}/$path"
""")
    gh.chmod(0o755)
    result = run_install(project, INSTALL_SH,
                         env={"PATH": f"{bin_dir}:{os.environ['PATH']}",
                              "GH_TOKEN": "t"})
    assert result.returncode == 0, result.stdout + result.stderr
    # the package's files (git-cicd/<path>) at its tag git-cicd/vX.Y.Z
    calls = log.read_text().splitlines()
    assert "repos/mangimangi/git-cicd/contents/git-cicd/git-cicd" \
        "?ref=git-cicd/v1.2.3" in calls
    assert all(c.startswith("repos/mangimangi/git-cicd/contents/git-cicd/")
               and c.endswith("?ref=git-cicd/v1.2.3") for c in calls), calls
    assert (project / INSTALL_DIR / "git-cicd").read_bytes() == \
        (ROOT / "git-cicd").read_bytes()


def test_upgrade_from_0_4_2_replaces_the_manual_workflow_by_one_per_job(
        tmp_path, project):
    """A repository on git-cicd 0.4.2 has the single git-cicd-manual.yml;
    installing this version regenerates the workflows, so the install pull
    request carries exactly the per-job files and not the single one."""
    if subprocess.run(["git", "rev-parse", "-q", "--verify",
                       "v0.4.2^{commit}"], cwd=ROOT,
                      capture_output=True).returncode != 0:
        pytest.skip("tag v0.4.2 is not in this checkout")
    for name in ("bump", "nightly", "lint"):
        ci = project / "ci" / f"{name}.sh"
        ci.parent.mkdir(exist_ok=True)
        ci.write_text("#!/bin/sh\n")
        ci.chmod(0o755)
    (project / ".vendored/configs").mkdir(parents=True)
    (project / CONFIG).write_text(json.dumps({"jobs": {
        "release": {"name": "Release", "on": ["merge"], "branches": ["main"],
                    "steps": ["ci/bump.sh"],
                    "inputs": {"bump_type": {"choices": ["patch", "minor"],
                                             "default": "patch"}}},
        "nightly": {"on": ["cron"], "branches": ["main"],
                    "cron": "0 4 * * *", "steps": ["ci/nightly.sh"],
                    "secrets": ["CICD_WRITE_TOKEN"]},
        "lint": {"on": ["open"], "branches": ["**"], "steps": ["ci/lint.sh"],
                 "manual": False}}}))
    old = run_install(project, stub_install_sh(tmp_path, "v0.4.2"),
                      version="0.4.2")
    assert old.returncode == 0, old.stdout + old.stderr
    assert manual_workflows(project) == ["git-cicd-manual.yml"]
    result = run_install(project, stub_install_sh(tmp_path))
    assert result.returncode == 0, result.stdout + result.stderr
    assert sorted(p.name for p in (project / ".github/workflows").iterdir()) \
        == ["git-cicd-cron.yml", "git-cicd-manual-nightly.yml",
            "git-cicd-manual-release.yml", "git-cicd-merge.yml",
            "git-cicd-open.yml"]
    assert f"removed {MANUAL} (the single Manual workflow" in result.stdout
    tool = project / INSTALL_DIR / "git-cicd"
    verify = subprocess.run(["python3", str(tool), "verify"], cwd=project,
                            capture_output=True, text=True)
    assert verify.returncode == 0, verify.stdout + verify.stderr


# ── The package and the handover, through the installed git-vendored ──────
#
# A local vendor repository stands in for mangimangi/git-cicd: a clone of
# this checkout (its history, so v0.5.2, the last root release before the
# move, is there) with the working tree under test committed on top and
# tagged v0.6.0 and git-cicd/v0.6.0 (every later tag removed). git reaches it
# by file://, and by the address mangimangi/git-cicd through a url.insteadOf
# of a scratch global git config (the registry the installer ships names
# mangimangi/git-cicd). The consumers run this repository's installed
# git-vendored (.vendored/install and .vendored/lib, copied). No network, no
# push, no token.

LAST_ROOT_RELEASE = "v0.5.2"
HANDOVER = ("git-cicd: this install now follows the git-cicd package "
            "(mangimangi/git-cicd:git-cicd)")


def _tracked_files(root):
    """The files of the working tree git would commit (deleted ones left
    out), relative to root."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "-co", "--exclude-standard"], cwd=root,
        capture_output=True, check=True).stdout.decode().split("\0")
    return sorted({rel for rel in listed if rel and (root / rel).is_file()})


@pytest.fixture(scope="module")
def vendor_world(tmp_path_factory):
    """(file URL of the vendor repository, environment for the consumers'
    commands, in which mangimangi/git-cicd is that repository)."""
    if subprocess.run(["git", "rev-parse", "-q", "--verify",
                       f"{LAST_ROOT_RELEASE}^{{commit}}"], cwd=REPO_ROOT,
                      capture_output=True).returncode != 0:
        pytest.skip(f"tag {LAST_ROOT_RELEASE} is not in this checkout")
    base = tmp_path_factory.mktemp("world")
    vendor = base / "vendor"
    gitconfig = base / "gitconfig"
    gitconfig.write_text(
        "[user]\n\temail = test@example.com\n\tname = Test\n"
        "[commit]\n\tgpgsign = false\n"
        f'[url "file://{vendor}"]\n'
        "\tinsteadOf = https://github.com/mangimangi/git-cicd.git\n")
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITHUB_", "CICD_", "VENDOR_", "GIT_CONFIG",
                                "VENDORED_", "GIT_DEPS_"))
           and k not in ("GH_TOKEN", "CICD_READ_TOKEN", "VENDOR_PAT")}
    env.update({"GIT_CONFIG_GLOBAL": str(gitconfig),
                "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"})
    subprocess.run(["git", "clone", "-q", "--no-checkout", str(REPO_ROOT),
                    str(vendor)], check=True, env=env)

    def vgit(*args):
        return subprocess.run(["git", *args], cwd=vendor, check=True,
                              capture_output=True, text=True, env=env).stdout

    vgit("checkout", "-q", "-B", "main", LAST_ROOT_RELEASE)
    vgit("rm", "-r", "-q", "--cached", ".")
    for rel in vgit("ls-files", "-o").split("\n"):
        if rel:
            (vendor / rel).unlink()
    for rel in _tracked_files(REPO_ROOT):
        dest = vendor / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel, dest)
    vgit("add", "-A")
    vgit("commit", "-q", "--allow-empty", "-m", "the change under test")
    for tag in vgit("tag", "-l").split():
        if tag != LAST_ROOT_RELEASE:
            vgit("tag", "-d", tag)
    vgit("tag", "v0.6.0")
    vgit("tag", "git-cicd/v0.6.0")
    return f"file://{vendor}", env


def consumer(path, env):
    """A repository with this repository's installed git-vendored and no
    vendor."""
    path.mkdir()
    for args in (["init", "-q", "-b", "main"],):
        subprocess.run(["git", *args], cwd=path, check=True, env=env)
    (path / ".vendored").mkdir()
    shutil.copy2(REPO_ROOT / ".vendored" / "install",
                 path / ".vendored" / "install")
    shutil.copytree(REPO_ROOT / ".vendored" / "lib", path / ".vendored" / "lib")
    (path / ".vendored" / "config.json").write_text('{"vendors": {}}\n')
    commit_all(path, env, "base")
    return path


def commit_all(path, env, message):
    subprocess.run(["git", "add", "-A"], cwd=path, check=True, env=env)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", message],
                   cwd=path, check=True, env=env)


def vendored_install(path, env, *args):
    result = subprocess.run(["python3", ".vendored/install", *args], cwd=path,
                            capture_output=True, text=True, env=env)
    assert result.returncode == 0, result.stdout + result.stderr
    return result


def installed(path, kind):
    """A git-cicd manifest of the consumer: files (list), version (str),
    registry (dict)."""
    text = (path / f".vendored/manifests/git-cicd.{kind}").read_text()
    if kind == "files":
        return text.splitlines()
    if kind == "registry":
        return json.loads(text)
    return text.strip()


def assert_verifies(path, env):
    result = subprocess.run(
        ["python3", f"{INSTALL_DIR}/git-cicd", "verify"], cwd=path,
        capture_output=True, text=True, env=env)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "workflows match config" in result.stdout


def test_add_installs_the_package_with_the_files_of_a_root_install(
        tmp_path, vendor_world):
    """(a) `.vendored/install <file-url>:git-cicd` installs the package: the
    manifest lists the same files as a root install of 0.5.2 does, the
    registry names the package, and (c) git-cicd verify passes."""
    url, env = vendor_world
    package = consumer(tmp_path / "package", env)
    result = vendored_install(package, env, f"{url}:git-cicd")
    assert "Installing git-cicd v0.6.0" in result.stdout
    assert installed(package, "version") == "0.6.0"
    assert installed(package, "registry") == TEMPLATE_VENDOR
    assert_verifies(package, env)

    root = consumer(tmp_path / "root", env)
    vendored_install(root, env, "mangimangi/git-cicd", "--version",
                     LAST_ROOT_RELEASE[1:])
    assert installed(root, "version") == LAST_ROOT_RELEASE[1:]
    assert "package" not in installed(root, "registry")
    assert_verifies(root, env)

    assert installed(package, "files") == installed(root, "files")
    assert len(installed(package, "files")) == 7
    for rel in installed(package, "files"):
        assert (package / rel).is_file(), rel


def test_a_root_install_follows_the_package_by_an_update(tmp_path,
                                                         vendor_world):
    """(b) A root install of the last release before the move, updated with
    `.vendored/install git-cicd`, ends at 0.6.0 with the registry naming the
    package and the handover said on stderr; a second update finds it
    current in the package series and changes nothing; (c) git-cicd verify
    passes after each."""
    _, env = vendor_world
    path = consumer(tmp_path / "consumer", env)
    vendored_install(path, env, "mangimangi/git-cicd", "--version",
                     LAST_ROOT_RELEASE[1:])
    assert installed(path, "version") == LAST_ROOT_RELEASE[1:]
    assert "package" not in installed(path, "registry")
    config_before = (path / CONFIG).read_bytes()
    commit_all(path, env, "git-cicd 0.5.2")

    update = vendored_install(path, env, "git-cicd")
    assert HANDOVER in update.stderr.splitlines()
    assert "new_version=0.6.0" in update.stdout
    assert installed(path, "version") == "0.6.0"
    assert installed(path, "registry") == TEMPLATE_VENDOR
    # the repository's config is its own: restored byte for byte
    assert (path / CONFIG).read_bytes() == config_before
    assert_verifies(path, env)
    commit_all(path, env, "git-cicd 0.6.0")

    again = vendored_install(path, env, "git-cicd")
    assert "already at git-cicd/v0.6.0" in again.stdout
    assert "changed=false" in again.stdout
    assert HANDOVER not in again.stderr
    status = subprocess.run(["git", "status", "--porcelain"], cwd=path,
                            capture_output=True, text=True, env=env)
    assert status.stdout == ""
    assert_verifies(path, env)
