"""What the packages' test_adapters.py have in common: the scan that no program
names a host or a runner, and the stand-ins of shared/tests/stand_ins/ put in a
tool's place of its adapters, and what github.com answers in the place of its
file's http_send."""

import json
import re
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SHARED = REPO_ROOT / "shared"
STAND_INS = SHARED / "tests" / "stand_ins"
FORGE = "forge.example"

# A host's or a runner's name, its command line, tokens, addresses and forms.
# gh-pages is GitHub's own name for the branch it serves a site from.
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


class GitHubApi:
    """The pull requests and release pages of one repository on github.com: it
    takes the place of http_send in the host's file, as each of `adapters`, a
    tool's HOSTS, has it loaded. No request leaves the process.

    `asked` is every request: (method, what of the repository, the JSON sent,
    the token). `pages` are the tags with a page; `open` says whether the
    branch has a pull request already, which is number `number`."""

    def __init__(self, monkeypatch, *adapters):
        self.asked, self.pages, self.refused = [], [], {}
        self.open, self.number = False, 1
        for hosts in adapters:
            hosts.load("github.com")
            monkeypatch.setattr(hosts.modules["github.com", "github.com"],
                                "http_send", self.send)

    def refuse(self, method, what, status, message):
        """Answer so to each `method` of pulls, releases or graphql, which
        answers 200 and has the message among its errors."""
        self.refused[method, what] = status, message

    def sent(self, method, what):
        """[(the JSON sent, the token)] of the requests of one kind."""
        return [(body, token) for verb, path, body, token in self.asked
                if (verb, re.split("[/?]", path)[0]) == (method, what)]

    def opened(self):
        return self.sent("POST", "pulls")

    def edited(self):
        return self.sent("PATCH", "pulls")

    def merged(self):
        return self.sent("POST", "graphql")

    def send(self, method, url, headers, body, timeout):
        path = url.removeprefix("https://api.github.com/")
        assert path != url, f"another host is asked: {url}"
        path = re.sub("^repos/[^/]+/[^/]+/", "", path)
        body = json.loads(body) if body else None
        self.asked.append((method, path, body,
                           headers["Authorization"].removeprefix("Bearer ")))
        kind = method, re.split("[/?]", path)[0]
        if kind in self.refused:
            status, message = self.refused[kind]
        elif kind == ("POST", "pulls") and self.open:
            status, message = 422, "Validation Failed"
        else:
            return (201 if method == "POST" else 200,
                    json.dumps(self.answer(kind, path, body)))
        said = {"message": message}
        return status, json.dumps(
            {"errors": [said]} if status == 200 else said)

    def answer(self, kind, path, body):
        if kind == ("GET", "releases"):
            return [{"tag_name": tag} for tag in self.pages] \
                if path.endswith("&page=1") else []
        if kind == ("POST", "releases"):
            self.pages.append(body["tag_name"])
        if kind == ("POST", "pulls"):
            return {"html_url": "https://github.com/o/r/pull/"
                    f"{self.number}"}
        if path.startswith("pulls?"):
            return [{"number": self.number, "base": {
                "ref": self.opened()[-1][0]["base"]}}] if self.open else []
        return {"node_id": f"PR_{self.number}"}


def copy_shared(dest, *kinds):
    """What an install copies of shared/ into a package's directory, `dest`:
    common.py, and hosts/ and runners/ or the ones of `kinds`; the same for the
    shared/ of a source that a test makes."""
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy(SHARED / "common.py", dest)
    for kind in kinds or ("hosts", "runners"):
        shutil.copytree(SHARED / kind, dest / kind, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__"))


def forget_the_move(package):
    """Take `moved_to` out of the install.json of a package copied to
    `package`: the source a test makes is at a scratch address, and an install
    would look for its version at the real one."""
    path = package / "install.json"
    shipped = json.loads(path.read_text())
    shipped.pop("moved_to", None)
    path.write_text(json.dumps(shipped, indent=2) + "\n")
