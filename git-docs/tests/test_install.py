"""What git-vendored installs by git-docs's install.json, at work in a
repository that holds nothing else: git-docs needs no git-cicd, and git-cicd
runs its job through an include line alone."""

import json
import os
import shutil
import subprocess
import sys

import adapter_cases
import pytest

from tests.conftest import REPO_ROOT, ROOT, git
from tests.test_bucket import certificate, store  # noqa: F401

INSTALL_DIR = ".vendored/pkg/git-docs"
CONFIG = ".vendored/configs/git-docs.json"
MANIFESTS = ".vendored/manifests/git-docs"
CICD_DIR = ".vendored/pkg/git-cicd"
FONTS = sorted(p.name for p in (ROOT / "templates/fonts").iterdir())


@pytest.fixture
def project(repo, tmp_path):
    """An empty repository; project.install() installs git-docs in it from a
    repository that holds this checkout's, and returns the manifest."""
    source = tmp_path / "source"
    shutil.copytree(ROOT, source / "git-docs", ignore=shutil.ignore_patterns(
        "tests", "__pycache__", ".coverage*"))
    adapter_cases.copy_beside(source)
    git(source, "init", "-q", "-b", "main")
    git(source, "add", "-A")
    git(source, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
        "-m", "git-docs")
    git(source, "tag", "git-docs/v1.2.3")

    def install():
        address = [] if (repo.path / ".vendored").exists() else [
            f"{source.as_uri()}:git-docs"]
        result = subprocess.run(
            [sys.executable,
             str(REPO_ROOT / "git-vendored/templates/install"),
             *(address or ["git-docs", "--force"])], cwd=repo.path,
            capture_output=True, text=True, env=dict(os.environ))
        assert result.returncode == 0, result.stdout + result.stderr
        return (repo.path / f"{MANIFESTS}.files").read_text().splitlines()
    repo.install = install
    return repo


def tool(repo, *args, **env):
    """The installed git-docs, run from a shell."""
    return subprocess.run([sys.executable, f"{INSTALL_DIR}/git-docs", *args],
                          cwd=repo.path, capture_output=True, text=True,
                          env=dict(os.environ, **env))


def test_what_is_installed(project):
    files = project.install()
    assert sorted(files) == sorted([
        f"{INSTALL_DIR}/git-docs", f"{INSTALL_DIR}/jobs.json",
        f"{INSTALL_DIR}/common.py", f"{INSTALL_DIR}/LICENSE",
        f"{INSTALL_DIR}/hosts/github.com.py",
        f"{INSTALL_DIR}/setup-docs.sh",
        f"{INSTALL_DIR}/templates/config.schema",
        *(f"{INSTALL_DIR}/templates/fonts/{name}" for name in FONTS)])
    for rel, source in (("git-docs", "git-docs"),
                        ("LICENSE", "../LICENSE"),
                        ("jobs.json", "templates/jobs.json"),
                        ("setup-docs.sh", "templates/setup-docs.sh"),
                        ("templates/config.schema",) * 2,
                        *((f"templates/fonts/{n}",) * 2 for n in FONTS)):
        assert (project.path / INSTALL_DIR / rel).read_bytes() == \
            (ROOT / source).read_bytes(), rel
    for rel in ("git-docs", "setup-docs.sh"):
        assert os.access(project.path / INSTALL_DIR / rel, os.X_OK), rel
    written = {str(p.relative_to(project.path))
               for p in project.path.rglob("*")
               if p.is_file() and ".git" not in p.parts}
    assert written == {*files, CONFIG, *(
        f"{MANIFESTS}.{kind}" for kind in (
            "commit", "files", "registry", "version"))}


def test_the_config_is_made_once_with_the_registry(project):
    project.install()
    assert (project.path / CONFIG).read_bytes() == \
        (ROOT / "templates/config.json").read_bytes()
    registry = json.loads((project.path / f"{MANIFESTS}.registry").read_text())
    assert registry.pop("repo").startswith("file://")
    assert registry == {
        "package": "git-docs",
        "install_branch": "chore/install-git-docs",
        "allowed": [CONFIG], "generates": None}
    # it says what is still to be filled in
    assert "config: packages: expected at least 1 item, got []" in \
        tool(project, "build").stderr
    project.config({"title": "mine", "packages": []})
    before = (project.path / CONFIG).read_bytes()
    project.install()
    assert (project.path / CONFIG).read_bytes() == before


def test_build_and_publish_run_without_git_cicd(project, tmp_path):
    project.install()
    project.config({"title": "tools", "packages": [
        {"name": "tool", "summary": "Does a thing."}]})
    project.commit()
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    project.git("remote", "add", "origin", str(remote))
    project.git("push", "-q", "origin", "main")
    # nothing of git-cicd, or of any other package, is there
    assert os.listdir(project.path / ".vendored/pkg") == ["git-docs"]

    result = tool(project, "build")
    assert result.returncode == 0, result.stderr
    site = project.path / "_site"
    assert "Does a thing." in (site / "index.html").read_text()
    assert {p.name for p in (site / "fonts").iterdir()} == {
        name for name in FONTS if name != "SOURCES.md"}

    result = tool(project, "publish", CICD_WRITE_TOKEN="t")
    assert result.returncode == 0, result.stderr
    assert "Does a thing." in git(remote, "show", "docs:index.html")


# ── The job, taken by git-cicd ──────────────────────────────────────────────

def taking(**limit):
    return {"jobs": {}, "include": [{
        "path": f"{INSTALL_DIR}/jobs.json", "jobs": {"publish-docs": {
            "secrets": ["CICD_WRITE_TOKEN"], **limit}}}]}


@pytest.fixture
def cicd(project):
    """The project with git-docs installed, and git-cicd's tool with its
    adapters beside it."""
    project.install()
    for rel in ("git-cicd", "templates/config.schema",
                "runners/github-actions.py",
                *(f"runners/github-actions/{t}.yml"
                  for t in ("open", "merge", "cron", "manual")),
                "facts/github.com.py"):
        project.write(f"{CICD_DIR}/{rel}",
                      (REPO_ROOT / "git-cicd" / rel).read_text())
    adapter_cases.copy_shared(project.path / CICD_DIR, "hosts")

    def run(*args):
        return subprocess.run(
            [sys.executable, f"{CICD_DIR}/git-cicd", *args], cwd=project.path,
            capture_output=True, text=True, env=dict(os.environ))
    project.cicd = run
    project.take = lambda config: project.write(
        ".vendored/configs/git-cicd.json", json.dumps(config))
    return project


def test_the_include_line_is_all_it_takes(cicd):
    cicd.take(taking())
    cicd.git("add", "-A")   # validate asks git for the setup
    assert cicd.cicd("generate").returncode == 0
    result = cicd.cicd("validate")
    assert (result.returncode, result.stdout) == (0, "config ok: 1 job\n"), \
        result.stderr
    workflows = cicd.path / ".github/workflows"
    assert sorted(p.name for p in workflows.iterdir()) == [
        "git-cicd-manual-publish-docs.yml", "git-cicd-merge.yml"]
    for path in workflows.iterdir():
        text = path.read_text()
        assert '"Publish Docs / git-docs:publish-docs"' in text
        assert "CICD_WRITE_TOKEN: ${{ secrets.CICD_WRITE_TOKEN }}" in text
    cicd.commit()
    assert cicd.cicd("verify").returncode == 0


def test_the_state_is_published_by_a_job_of_its_own(cicd):
    """publish-state is publish-docs but for its name and its command."""
    shipped = json.loads((cicd.path / INSTALL_DIR / "jobs.json").read_text())
    docs, state = (shipped["jobs"][name]
                   for name in ("publish-docs", "publish-state"))
    assert state == {**docs, "name": "Publish State", "steps": [
        [f"{INSTALL_DIR}/git-docs", "publish-state"]]}
    both = taking()
    limits = both["include"][0]["jobs"]
    limits["publish-state"] = limits["publish-docs"]
    cicd.take(both)
    cicd.git("add", "-A")
    assert cicd.cicd("generate").returncode == 0
    result = cicd.cicd("validate")
    assert (result.returncode, result.stdout) == (0, "config ok: 2 jobs\n"), \
        result.stderr


def test_a_line_without_the_secret_is_refused(cicd):
    cicd.take(taking(secrets=[]))
    result = cicd.cicd("validate")
    assert result.returncode == 2
    assert "job publish-docs: secret CICD_WRITE_TOKEN is not in the " \
        "include line's limit" in result.stderr


@pytest.mark.parametrize("branch", [None, "docs"])
def test_a_job_of_the_repositorys_own_publishes_to_a_bucket(
        cicd, store, tmp_path, branch):  # noqa: F811
    """docs/publishing.md, "A job for a bucket": it declares the secrets its
    destinations need, and is run with more in the environment."""
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    cicd.git("remote", "add", "origin", str(remote))
    cicd.config({"title": "tools", "packages": [
        {"name": "tool", "summary": "Does a thing."}],
        "bucket": "s3://sites", "endpoint": store.endpoint,
        **({"branch": branch} if branch else {})})
    cicd.take({"jobs": {"publish-docs": {
        "on": ["merge"], "branches": ["main"],
        "secrets": [*(["CICD_WRITE_TOKEN"] if branch else []),
                    "DOCS_BUCKET_KEY_ID", "DOCS_BUCKET_SECRET"],
        "setup": f"{INSTALL_DIR}/setup-docs.sh",
        "steps": [[f"{INSTALL_DIR}/git-docs", "publish"]]}}})
    head = cicd.commit()
    cicd.git("push", "-q", "origin", "main")
    result = subprocess.run(
        [sys.executable, f"{CICD_DIR}/git-cicd", "run-job", "publish-docs",
         "--setup", "--trigger=merge", "--target=main", "--source=main",
         f"--base={head}", f"--head={head}"],
        cwd=cicd.path, capture_output=True, text=True, env={
            **os.environ, **store.env, **(
                {"CICD_WRITE_TOKEN": "a-token"} if branch else {}),
            "PATH": os.pathsep.join([os.path.dirname(sys.executable),
                                     os.environ["PATH"]])})
    said = result.stdout + result.stderr
    assert result.returncode == 0, said
    assert b"Does a thing." in store.objects["/sites/index.html"]
    assert bool(git(remote, "branch", "--list", "docs")) == bool(branch)
    for name in ("DOCS_BUCKET_KEY_ID", "DOCS_BUCKET_SECRET"):
        assert store.env[name] not in said


@pytest.mark.parametrize("limit,changed,needed", [
    ({"paths": ["tool/**"]}, "tool/README.md", True),
    ({"paths": ["tool/**"]}, "src/a", False), ({}, "src/a", True)])
def test_the_lines_paths_decide_when_it_runs(cicd, limit, changed, needed):
    cicd.script("ci/test.sh")
    cicd.take({**taking(**limit), "jobs": {"test": {
        "on": ["merge"], "branches": ["main"], "paths": ["src/**"],
        "steps": ["ci/test.sh"]}}})
    base = cicd.commit("base")
    cicd.write(changed, "changed\n")
    head = cicd.commit("change")
    result = cicd.cicd("decide", "--trigger=merge", "--target=main",
                       "--source=main", f"--base={base}", f"--head={head}",
                       "--json")
    assert result.returncode == 0, result.stderr
    decided = {j["name"]: j["needed"]
               for j in json.loads(result.stdout)["jobs"]}
    assert decided["publish-docs"] is needed


def test_a_repository_adds_another_tools_renderer(cicd, tmp_path):
    """docs/site.md, "Adding another tool's renderer", from end to end: the
    include line's setup installs a program git-docs knows nothing of, a
    package's command calls it, and the job publishes what it wrote."""
    there = tmp_path / "bin"        # on the machine's path, empty at first
    there.mkdir()
    cicd.write("api/openapi.json", '{"paths": {"/words": {}}}')
    cicd.script("ci/setup-docs-tools.sh", f"""\
cat > '{there}/openapi-doc' <<'EOF'
#!/bin/sh
printf -- '---\\nname: The API\\ndescription: Requests.\\n---\\n' > "$2/api.md"
cat "$1" >> "$2/api.md"
EOF
chmod +x '{there}/openapi-doc'
""")
    cicd.config({"title": "tools", "packages": [{
        "name": "tool", "summary": "Does a thing.",
        "commands": [["openapi-doc", "api/openapi.json"]]}]})

    def publish(**limit):
        cicd.take(taking(**limit))
        head = cicd.commit()
        return subprocess.run(
            [sys.executable, f"{CICD_DIR}/git-cicd", "run-job",
             "publish-docs", "--setup", "--trigger=merge", "--target=main",
             "--source=main", f"--base={head}", f"--head={head}"],
            cwd=cicd.path, capture_output=True, text=True, env=dict(
                os.environ, CICD_WRITE_TOKEN="t", PATH=os.pathsep.join(
                    [str(there), os.path.dirname(sys.executable),
                     os.environ["PATH"]])))

    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    cicd.commit()
    cicd.git("remote", "add", "origin", str(remote))
    cicd.git("push", "-q", "origin", "main")
    result = publish()
    assert result.returncode == 1
    assert "openapi-doc is not a command on the path" in result.stdout
    result = publish(setup="ci/setup-docs-tools.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.index("setup-docs.sh") < result.stdout.index(
        "setup-docs-tools.sh")
    page = git(remote, "show", "docs:tool/api.html")
    assert "The API" in page and "/words" in page
