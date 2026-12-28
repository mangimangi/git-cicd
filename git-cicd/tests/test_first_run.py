"""docs/getting-started.md: its commands, run in a scratch repository with its
config, print the output it shows. Regenerate the output, from the package
directory:

    FIRST_RUN_WRITE=1 python3 -m pytest tests/test_first_run.py
"""

import os
import re
import subprocess

from tests.conftest import ROOT

PAGE = ROOT / "docs" / "getting-started.md"
OUTPUT = re.compile(r"(?s)(?<=```text\n).*?(?=```\n)")


def block(language):
    return re.search(rf"(?s)```{language}\n(.*?)```\n", PAGE.read_text())[1]


def first_run(repo):
    """What the page's last command prints, with the commit and the times,
    which differ on every run, written as fixed ones."""
    repo.install_tool()
    repo.commit("before git-cicd")
    repo.git("switch", "-qc", "chore/install-git-cicd")
    repo.write(".vendored/configs/git-cicd.json", block("json"))
    repo.script("ci/test.sh", "echo '12 tests passed'\n")
    *before, last = block("bash").splitlines()
    for command in before:
        subprocess.run(command, shell=True, cwd=repo.path, check=True,
                       capture_output=True)
    run = subprocess.run(last, shell=True, cwd=repo.path, text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    assert run.returncode == 0, run.stdout
    text = run.stdout
    for revision, shown in (("main", "4c1d0e7"), ("HEAD", "9f2b6a3")):
        sha = repo.git("rev-parse", revision)
        text = text.replace(sha, shown)
        text = text.replace(repo.git("rev-parse", "--short", sha), shown)
    return re.sub(r"\b\d+\.\d+s", "0.1s", text)


def test_the_page_shows_what_a_first_run_prints(repo):
    text = first_run(repo)
    if os.environ.get("FIRST_RUN_WRITE"):
        PAGE.write_text(OUTPUT.sub(lambda _: text, PAGE.read_text()))
    assert OUTPUT.search(PAGE.read_text())[0] == text
