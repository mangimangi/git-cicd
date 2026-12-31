"""The tests that use the tools installed under .vendored/: none escapes the
marker (ci/pytest-plugins/installed_tools.py), and
ci/check-installed-tools.sh runs them with the commit under test installed.

Every test builds a small repository of its own; no network."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import CI, GIT_ENV, git

REPO_ROOT = CI.parent
PLUGIN = "ci/pytest-plugins/installed_tools.py"
STEP = "ci/check-installed-tools.sh"
SUITES = sorted(path.parent.name for path in REPO_ROOT.glob("*/pyproject.toml")
                if (path.parent / "tests").is_dir())

CONFTEST = """\
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ci" / "pytest-plugins"))
import installed_tools
pytest_plugins = ["installed_tools"]
"""
HEAD = """\
import os, shutil, subprocess, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[2]
"""


def write(path, text, executable=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    if executable:
        path.chmod(0o755)


@pytest.fixture
def project(tmp_path):
    """A repository with an installed tool, a config, and one suite."""
    root = tmp_path / "project"
    write(root / ".vendored/tool", "print('released')\n")
    write(root / ".vendored/configs/tool.json", "{}\n")
    write(root / "tool", "print('source')\n")
    write(root / "suite/pyproject.toml",
          "[project]\nrequires-python = \">=3.11\"\n")
    write(root / "suite/tests/conftest.py", CONFTEST)
    for path in (PLUGIN, STEP):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / path, root / path)
    git(tmp_path, "init", "-q", "-b", "main", str(root))
    return root


def run_pytest(root, *args):
    return subprocess.run(
        [sys.executable, "-m", "pytest", "tests/", "-q",
         "-p", "no:cacheprovider", *args],
        cwd=root / "suite", env=GIT_ENV, capture_output=True, text=True)


# ── The guard ───────────────────────────────────────────────────────────────

READERS = {
    "open": "def test_it():\n    (ROOT / '.vendored/tool').read_text()\n",
    "relative": "def test_it(monkeypatch):\n    monkeypatch.chdir(ROOT)\n"
                "    open('.vendored/tool').close()\n",
    "copy": "def test_it(tmp_path):\n"
            "    shutil.copytree(ROOT / '.vendored', tmp_path / 'v')\n",
    "fixture": "@pytest.fixture\ndef tool():\n"
               "    return (ROOT / '.vendored/tool').read_text()\n"
               "def test_it(tool):\n    pass\n",
    "import": "TOOL = (ROOT / '.vendored/tool').read_text()\n"
              "def test_it():\n    pass\n",
    "command": "def test_it():\n    subprocess.run([sys.executable, "
               "str(ROOT / '.vendored/tool')], check=True)\n",
    "shell": "def test_it():\n    subprocess.run("
             "\"cat '.vendored/tool'\", shell=True, cwd=ROOT, check=True)\n",
    "git": "def test_it():\n    subprocess.run(['git', '-C', str(ROOT), "
           "'ls-files', '.vendored'], check=True)\n",
    "at the root": "def test_it():\n    subprocess.run([sys.executable, "
                   "'tool'], cwd=ROOT, check=True)\n",
}


@pytest.mark.parametrize("how", READERS)
def test_a_test_that_reads_the_installed_tools_unmarked_fails(project, how):
    path = project / "suite/tests/test_new.py"
    write(path, HEAD + READERS[how])
    result = run_pytest(project)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "tests/test_new.py::test_it reads the installed tools (" in \
        result.stdout
    assert "is not marked installed_tools" in result.stdout

    write(path, HEAD + "pytestmark = pytest.mark.installed_tools\n"
          + READERS[how])
    result = run_pytest(project, "-m", "installed_tools")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout


def test_a_conftest_that_reads_the_installed_tools_marks_the_suite(project):
    write(project / "suite/tests/conftest.py",
          CONFTEST + "TOOL = (ROOT / '.vendored/tool').read_text()\n")
    write(project / "suite/tests/test_new.py", "def test_it():\n    pass\n")
    result = run_pytest(project)
    assert result.returncode == 1
    assert "test_it reads the installed tools (.vendored/tool)" in \
        result.stdout


def test_what_does_not_read_the_installed_tools_needs_no_marker(project):
    """This repository's configs, a scratch repository's own .vendored/, git
    at the root, the source; and one test's reads are not another's."""
    write(project / "suite/tests/test_new.py", HEAD + """
@pytest.mark.installed_tools
def test_marked():
    (ROOT / ".vendored/tool").read_text()

def test_it(tmp_path):
    (ROOT / ".vendored/configs/tool.json").read_text()
    (ROOT / "tool").read_text()
    (tmp_path / ".vendored").mkdir()
    (tmp_path / ".vendored/tool").write_text("")
    subprocess.run(["git", "ls-files", "tool"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, ".vendored/tool"], cwd=tmp_path,
                   check=True)
""")
    result = run_pytest(project)
    assert result.returncode == 0, result.stdout + result.stderr


def test_every_suite_loads_the_guard():
    assert {"ci", "git-cicd", "git-semver", "git-vendored", "git-docs"} <= set(SUITES)
    for suite in SUITES:
        text = (REPO_ROOT / suite / "tests/conftest.py").read_text()
        assert re.search(r"\nfrom suite import \([^)]*\bpytest_plugins\b",
                         text), suite


# A path from the checkout ($ROOT, $REPO_ROOT, $BATS_TEST_DIRNAME) into
# .vendored/, but for .vendored/configs/.
BATS_READS = re.compile(
    r"(ROOT|BATS_TEST_DIRNAME)\}?\"?[^\s\"]*/\.vendored(?!/configs)")


def test_no_bats_test_reads_the_installed_tools():
    """The step selects pytest tests only, so a shell test may not use the
    installed tools: write it in pytest."""
    assert BATS_READS.search('cp "$REPO_ROOT/.vendored/install" x')
    assert BATS_READS.search('cp "${ROOT}"/../.vendored/check x')
    assert not BATS_READS.search('cat "$REPO_ROOT/.vendored/configs/a.json"')
    assert not BATS_READS.search('cat .vendored/install "$ROOT/install.sh"')
    files = [path for path in REPO_ROOT.glob("*/tests/bats/**/*")
             if path.is_file()]
    assert files
    for path in files:
        found = BATS_READS.search(path.read_text(errors="replace"))
        assert not found, f"{path.relative_to(REPO_ROOT)}: {found.group()}"


# ── The step ────────────────────────────────────────────────────────────────

# A stand-in for .vendored/install: installs the source's tool, fetched with
# git from the address the registries name, at the commit the override names,
# which has to be at the address the packages have moved to as well.
INSTALLER = """\
import os, subprocess, sys
from pathlib import Path
assert sys.argv[1:] in (["all"], ["mangimangi/git-tools:git-docs"])
assert not [k for k in os.environ if k.startswith(("CICD_", "GITHUB_"))]
source, sha = os.environ["VENDORED_OVERRIDES"].split("=")
moved = os.environ.get("MOVED_TO", source)
for address in (source, source + ".git", moved, moved + ".git"):
    subprocess.run(["git", "fetch", "-q", f"https://github.com/{address}",
                    sha], check=True)
Path(".vendored/tool").write_bytes(subprocess.run(
    ["git", "show", "FETCH_HEAD:tool"], check=True, capture_output=True).stdout)
names = [sys.argv[1].rpartition(":")[2]]
if names == ["all"]:
    names = [p.stem for p in Path(".vendored/manifests").glob("*.registry")]
for name in names:
    Path(f".vendored/manifests/{name}.commit").write_text(sha + "\\n")
print("installed")
"""
USES_TOOL = HEAD + """
@pytest.mark.installed_tools
def test_the_tool_answers():
    out = subprocess.run([sys.executable, str(ROOT / ".vendored/tool")],
                         check=True, capture_output=True, text=True).stdout
    assert out in ("source\\n", "released\\n")
    print("ran with", out)

def test_unmarked():
    assert False, "not selected"
"""


@pytest.fixture
def step(project, tmp_path, tmpdir_env):
    write(project / ".vendored/install", INSTALLER)
    for name in ("git-vendored", "git-semver", "git-cicd"):  # not git-docs
        write(project / f".vendored/manifests/{name}.registry",
              '{"repo": "mangimangi/git-tools"}\n')
    write(project / "git-vendored/install.json", "{}\n")
    write(project / "suite/tests/test_tool.py", USES_TOOL)
    write(project / "git-cicd/pyproject.toml",
          "[project]\nrequires-python = \">=3.11\"\n")

    def run(commit=True, **env):
        if commit:
            git(project, "add", "-A")
            git(project, "commit", "-q", "-m", "the change")
        before = git(project, "status", "--porcelain", "--ignored")
        path = os.pathsep.join([os.path.dirname(sys.executable),
                                os.environ["PATH"]])
        result = subprocess.run(
            ["bash", STEP], cwd=project, capture_output=True, text=True,
            env=dict(GIT_ENV, PATH=path, TMPDIR=str(tmpdir_env),
                     XDG_CACHE_HOME=str(tmp_path / "cache"), **env))
        # the caller is only read, and the scratch directory is removed
        assert git(project, "status", "--porcelain", "--ignored") == before
        assert (project / ".vendored/tool").read_text() == \
            "print('released')\n"
        assert [p for p in tmpdir_env.iterdir()
                if not p.name.startswith("pytest-of-")] == []
        result.said = result.stdout + result.stderr
        return result
    return run


def test_the_step_runs_the_marked_tests_only(step, project):
    result = step(CICD_WRITE_TOKEN="secret", GITHUB_TOKEN="secret")
    assert result.returncode == 0, result.said
    assert "1 passed" in result.said
    assert git(project, "rev-parse", "HEAD") in result.said


def test_the_commit_under_test_is_at_the_address_it_moved_to(step, project):
    write(project / "git-vendored/install.json",
          '{"moved_to": "elsewhere/git-tools"}\n')
    result = step(MOVED_TO="elsewhere/git-tools")
    assert result.returncode == 0, result.said


def test_the_step_fails_a_test_the_commit_under_test_breaks(step, project):
    """Released, the tool answers what the test expects; the commit under
    test changes that, which only its installation shows."""
    write(project / "tool", "print('refused')\n")
    assert run_pytest(project, "-m", "installed_tools").returncode == 0
    result = step()
    assert result.returncode == 1
    assert "FAILED tests/test_tool.py::test_the_tool_answers" in result.said


def test_the_step_takes_the_commit_under_test_from_cicd_head(step, project):
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "good")
    good = git(project, "rev-parse", "HEAD")
    write(project / "tool", "print('refused')\n")
    assert step(CICD_HEAD=good).returncode == 0
    result = step(commit=False, CICD_HEAD="0" * 40)
    assert result.returncode == 1
    assert "is not in this checkout" in result.said


@pytest.mark.parametrize("old,new,said", [
    ('print("installed")', 'sys.exit("refused by the installer")',
     "refused by the installer"),
    ('write_text(sha', 'write_text("other"',
     "git-vendored is installed at other"),
])
def test_an_install_that_does_not_happen_fails(step, project, old, new, said):
    write(project / ".vendored/install", INSTALLER.replace(old, new))
    result = step()
    assert result.returncode == 1
    assert said in result.said
    assert "1 passed" not in result.said


def test_a_package_that_cannot_be_added_fails(step, project):
    write(project / ".vendored/install", INSTALLER + (
        'if sys.argv[1] != "all":\n    sys.exit("no such package")\n'))
    result = step()
    assert result.returncode == 1
    assert "no such package" in result.said
    assert "git-docs could not be added at the commit under test" in \
        result.said


def test_no_marked_test_at_all_fails(step, project):
    (project / "suite/tests/test_tool.py").unlink()
    result = step()
    assert result.returncode == 1
    assert "no suite has a test marked installed_tools" in result.said


def test_a_temporary_directory_inside_the_checkout_is_refused(step, project):
    write(project / ".gitignore", "inside/\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "good")
    (project / "inside").mkdir()
    result = subprocess.run(
        ["bash", STEP], cwd=project, capture_output=True, text=True,
        env=dict(GIT_ENV, TMPDIR=str(project / "inside"), PATH=os.pathsep.join(
            [os.path.dirname(sys.executable), os.environ["PATH"]])))
    assert result.returncode == 1
    assert "is inside the checkout" in result.stderr
    assert list((project / "inside").iterdir()) == []
