"""A local git repository standing in for the packages' source.

`World(root)` makes one repository (as mangimangi/git-cicd is) holding the
three packages, each in its own directory from the files in
tests/standins/<package>/, with a tagged commit per version
(`<package>/vX.Y.Z`) and the git-semver config naming each package's
VERSION file, as the real source has. Each version's knobs are written into
its standin.json (see tests/standins/README.md), so one version can break an
upgrade the way a real release once did.
"""

import json
import shutil
from pathlib import Path

from tests.conftest import git

STANDINS = Path(__file__).parent / "standins"
TOOLS = ("git-vendored", "git-semver", "git-cicd")
DEFAULT_KNOBS = {
    "git-vendored": {"handover": True, "regenerates": True},
    "git-semver": {"ships_jobs": True},
    "git-cicd": {"format": "1", "triggers": ["open", "merge", "cron"]},
}
# Versions each package is released at by default.
DEFAULT_VERSIONS = {tool: ["0.1.0", "0.2.0"] for tool in TOOLS}
LATEST = dict.fromkeys(TOOLS, "latest")
PREVIOUS = dict.fromkeys(TOOLS, "previous")
START = dict.fromkeys(TOOLS, "0.1.0")
# The shipped file's two baselines.
BASELINES = {
    "released": dict(LATEST, registered=True),
    "previous": dict(PREVIOUS, registered=True),
}
SEMVER_CONFIG = ".vendored/configs/git-semver.json"


def vtuple(version):
    return tuple(int(part) for part in version.split("."))


class Tool:
    """One package of the stand-in source: the files of
    tests/standins/<name>/ in the directory <package>/ (its name by
    default), released as the tags <package>/vX.Y.Z."""

    def __init__(self, path, name, package=None):
        self.name = name
        self.package = package or name
        self.path = path
        self.url = str(path)

    def commit(self, version, knobs=None, message=None, files=None):
        """Commit this package's files with knobs for version and its
        VERSION file, and the other files given ({path from the root:
        text}); its sha."""
        home = self.path / self.package
        home.mkdir(exist_ok=True)
        for item in (STANDINS / self.name).iterdir():
            shutil.copy2(item, home / item.name) if item.is_file() else \
                shutil.copytree(item, home / item.name, dirs_exist_ok=True)
        settings = dict(DEFAULT_KNOBS[self.name], version=version,
                        source=self.url, package=self.package)
        settings.update(knobs or {})
        (home / "standin.json").write_text(json.dumps(settings, indent=2)
                                           + "\n")
        (home / "VERSION").write_text(version + "\n")
        for path, text in (files or {}).items():
            (self.path / path).parent.mkdir(parents=True, exist_ok=True)
            (self.path / path).write_text(text)
        git(self.path, "add", "-A")
        git(self.path, "commit", "--quiet", "--allow-empty", "-m",
            message or f"{self.package} {version}")
        return git(self.path, "rev-parse", "HEAD")

    def release(self, version, knobs=None):
        """Release version: commit it and tag <package>/vX.Y.Z."""
        sha = self.commit(version, knobs)
        # git-semver's releases are annotated tags (ls-remote lists them
        # twice, the tag and its commit), the others lightweight.
        annotated = ["-a", "-m", version] if self.name == "git-semver" else []
        git(self.path, "tag", *annotated, f"{self.package}/v{version}")
        return sha

    def newest(self):
        tags = git(self.path, "tag", "--list", f"{self.package}/v*").split()
        return max((t.split("/v")[-1] for t in tags), key=vtuple)

    def unreleased(self, knobs=None, branch="next", version=None,
                   files=None):
        """A commit on a branch of its own, after the newest release: the
        commit a pull request in the source would test. With version, the
        package's VERSION holds it, as a pull request that raises the
        version does; without, it holds the newest release, and so would
        release nothing."""
        git(self.path, "checkout", "--quiet", "-B", branch)
        sha = self.commit(version or self.newest(), knobs, files=files,
                          message=f"{self.package}: unreleased")
        git(self.path, "checkout", "--quiet", "main")
        return sha


class World:
    """The stand-in source with the three packages released at their
    default versions (or the versions and knobs given), and a baselines
    file naming them."""

    def __init__(self, root, knobs=None, versions=None, baselines=None):
        self.root = root
        self.path = root / "sources" / "git-cicd"
        self.url = str(self.path)
        self.path.mkdir(parents=True)
        git(self.path, "init", "--quiet", "--initial-branch=main")
        config = self.path / SEMVER_CONFIG
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps(dict(
            {"bump_on": "pull_request"},
            **{tool: {"version_file": f"{tool}/VERSION"} for tool in TOOLS}),
            indent=2) + "\n")
        git(self.path, "add", "-A")
        git(self.path, "commit", "--quiet", "-m", "the git-semver config")
        knobs = knobs or {}
        versions = dict(DEFAULT_VERSIONS, **(versions or {}))
        self.tools = {}
        for name in TOOLS:
            tool = Tool(self.path, name)
            for version in versions[name]:
                tool.release(version, knobs.get((name, version)))
            self.tools[name] = tool
        self.baselines = root / "baselines.json"
        self.write_baselines(baselines or BASELINES)

    def write_baselines(self, baselines, sources=None, packages=None):
        """The baselines file: every package of the stand-in source (or the
        sources and packages given; a package None is a root series)."""
        sources = dict(dict.fromkeys(TOOLS, self.url), **(sources or {}))
        packages = dict({tool: tool for tool in TOOLS}, **(packages or {}))
        self.baselines.write_text(json.dumps({
            "tools": {n: dict({"source": s}, **({"package": packages[n]}
                                                if packages[n] else {}))
                      for n, s in sources.items()},
            "baselines": baselines,
        }, indent=2) + "\n")
        return self.baselines

    def label(self, labels, text=None):
        """Commit a release-labels.json on main: {tag: [label name, ...]}
        written as format 1, or the text given as it is."""
        if text is None:
            text = json.dumps({"format": 1, "versions": {
                tag: [{"name": name, "reason": f"stand-in {name}",
                       "date": "2026-11-29", "commit": "0" * 40}
                      for name in names]
                for tag, names in labels.items()}}, indent=2) + "\n"
        (self.path / "release-labels.json").write_text(text)
        git(self.path, "add", "-A")
        git(self.path, "commit", "--quiet", "-m", "labels")

    def __getitem__(self, name):
        return self.tools[name]
