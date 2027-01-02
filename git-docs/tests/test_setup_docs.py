"""The setup of the job publish-docs, templates/setup-docs.sh: it installs the
Python package markdown where python3 has none."""

import os
import subprocess

import pytest

from tests.conftest import ROOT

SETUP = ROOT / "templates" / "setup-docs.sh"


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
                   CICD_READ_TOKEN="r-secret", GITHUB_TOKEN="g-secret",
                   DOCS_BUCKET_KEY_ID="k-secret",
                   DOCS_BUCKET_SECRET="b-secret")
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
