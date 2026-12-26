"""What the packages' test_adapters.py have in common: the scan that no program
names a host or a runner, and the stand-ins of shared/tests/stand_ins/ put in a
tool's place of its adapters."""

import re
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SHARED = REPO_ROOT / "shared"
STAND_INS = SHARED / "tests" / "stand_ins"
FORGE = "forge.example"

# A host's or a runner's name, its command line, tokens, addresses and forms.
NAMES = re.compile(
    r"github|gh-pages|gitlab|bitbucket|gitea|forgejo|jekyll|circleci|jenkins|"
    r"\bGH_[A-Z]+|\bgh (?:pr|api|auth|run|release|repo)\b|[\"']gh[\"' ]|"
    r"\bwith gh\b|x-access-token|::(?:error|warning|notice|group|endgroup)::|"
    r"\bactions/|runs-on|\$\{\{", re.I)

# A line for each kind of word, which a scan has to find.
LINES = [
    "# on GitHub", 'os.environ.get("GITHUB_SHA")', 'env["GH_TOKEN"] = t',
    '["gh", "release", "create"]', 'print("  gh release create v1")',
    "'gh api x'", '"""Made with gh."""', 'f"x-access-token:{t}"',
    'print("::error::x")', 'print(f"::warning::{x}")', '"::notice::x"',
    'print("::group::x")', 'open(".nojekyll")', '"runs-on: x"', 'M = "${{"',
    "# actions/checkout leaves one", 'DIR = ".github/workflows/"',
    'HOST = "gitlab.com"', 'BRANCH = "gh-pages"', '"a@users.noreply.github.com"']


def named(sources, allowed):
    """[(file, line)] of every line of `sources` ({file: text}) that names a
    host or a runner and is not one of `allowed`, {(file, line): why it
    stays}."""
    return [(name, line.strip()) for name, text in sources.items()
            for line in text.splitlines()
            if NAMES.search(line) and (name, line.strip()) not in allowed]


def unneeded(sources, allowed):
    """The entries of `allowed` without a reason, or that excuse nothing."""
    needed = named(sources, {})
    return [entry for entry, why in allowed.items()
            if entry not in needed or not why.strip()]


def stand_in(monkeypatch, tmp_path, *adapters, kinds=("host", "runner"),
             after="", keep=False):
    """Give each of `adapters`, a tool's HOSTS or RUNNERS, a directory with the
    stand-in of its kind alone (`keep`: beside the real ones); `after` is added
    to the stand-in's text. Returns {kind: its file}."""
    names = {"host": f"{FORGE}.py", "runner": "forge-ci.py"}
    files = {}
    for kind in kinds:
        directory = tmp_path / "adapters" / f"{kind}s"
        if keep:
            shutil.copytree(SHARED / f"{kind}s", directory)
        directory.mkdir(parents=True, exist_ok=True)
        files[kind] = directory / names[kind]
        files[kind].write_text((STAND_INS / f"{kind}s" / names[kind])
                               .read_text() + after)
    for each in adapters:
        if each.kind in kinds:
            monkeypatch.setattr(each, "directory",
                                str(tmp_path / "adapters" / f"{each.kind}s"))
            monkeypatch.setattr(each, "modules", {})
    return files


def copy_shared(dest, *kinds):
    """What an install copies of shared/ into a package's directory, `dest`:
    common.py, and hosts/ and runners/ or the ones of `kinds`; the same for the
    shared/ of a source that a test makes."""
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy(SHARED / "common.py", dest)
    for kind in kinds or ("hosts", "runners"):
        shutil.copytree(SHARED / kind, dest / kind, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__"))
