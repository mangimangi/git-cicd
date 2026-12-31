"""A pull request requests auto-merge when every vendor it changes allows it.

gv-f46b. One rule for one vendor and for several: auto-merge is requested
when every vendor the pull request changes has `"automerge": true`, and not
when any one of them has it false or unset. A vendor an `all` run skipped
does not count. An update that moves a vendor is never merged by itself
(gcd-1a84). The body says which, in one line; a refused request (the host
does not allow auto-merge) leaves the pull request open and the run
successful, with a line saying so.

Vendors are local repositories (file:// URLs) and git is real; the
host's API is the stand-in of conftest.py.
"""

import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import install_json


ROOT = Path(__file__).resolve().parent.parent
INSTALL = ROOT / "templates" / "install"


def _load():
    loader = importlib.machinery.SourceFileLoader("vendored_install_automerge",
                                                  str(INSTALL))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(INSTALL)
    loader.exec_module(module)
    return module


inst = _load()

PR_URL = "https://github.com/o/r/pull/1"
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@t",
       "-c", "commit.gpgsign=false"]


@pytest.fixture(autouse=True)
def _fresh_run(monkeypatch):
    inst._LABELS_READ.clear()
    for name in (inst.HANDOVER_ENV, "CICD_WRITE_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GITHUB_TOKEN", "workflow-token")


@pytest.fixture
def adopter(tmp_path, monkeypatch):
    path = tmp_path / "adopter"
    (path / ".vendored").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    monkeypatch.chdir(path)
    return path


def _main(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["install", *args])
    inst.main()


def set_registry(adopter, name, **fields):
    path = adopter / ".vendored" / "manifests" / f"{name}.registry"
    reg = json.loads(path.read_text())
    for key, value in fields.items():
        if value is None:
            reg.pop(key, None)
        else:
            reg[key] = value
    path.write_text(json.dumps(reg))


def vendors(vendor_repo, adopter, monkeypatch, tmp_path, automerge,
            skipped=()):
    """Each vendor of `automerge` (name -> true/false/None for unset) at
    1.0.0 with 1.1.0 released, committed and pushed to a scratch origin;
    the ones in `skipped` cannot be read."""
    for name, value in automerge.items():
        repo = vendor_repo(name)
        repo.write("install.json", install_json())
        for v in ("1.0.0", "1.1.0"):
            repo.write("tool.sh", f"echo {name} {v}\n")
            repo.commit(v)
            repo.tag(f"v{v}")
        _main(monkeypatch, repo.url, "--version", "1.0.0")
        set_registry(adopter, name, automerge=value)
    for name in skipped:
        set_registry(adopter, name,
                     repo=(tmp_path / f"no-such-{name}").as_uri())
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    subprocess.run([*GIT, "remote", "add", "origin", str(origin)], check=True)
    subprocess.run([*GIT, "add", "-A"], check=True)
    subprocess.run([*GIT, "commit", "-q", "-m", "base"], check=True)


def requested(api):
    """Whether the merge of the pull request was asked for, once."""
    merges = [body["variables"] for body, _ in api.merged()]
    assert merges in ([], [{"id": "PR_1"}])
    return bool(merges)


def opened(api):
    (create, _), = api.opened()
    return create


class TestSeveralVendors:
    def test_two_changed_both_true_request_it(
            self, vendor_repo, adopter, monkeypatch, tmp_path, api, capsys):
        vendors(vendor_repo, adopter, monkeypatch, tmp_path,
                {"alpha": True, "beta": True})
        capsys.readouterr()
        _main(monkeypatch, "all", "--pr")
        assert requested(api)
        create = opened(api)
        assert create["head"] == \
            inst.MULTI_VENDOR_INSTALL_BRANCH
        assert create["title"] == \
            "chore: install alpha v1.1.0, beta v1.1.0"
        assert ("**Auto-merge:** requested: every updated vendor (alpha, "
                "beta) allows it (`automerge` is `true`)." in opened(api)["body"])
        out = capsys.readouterr().out
        assert f"Auto-merge requested for {PR_URL}" in out

    def test_one_true_one_false_do_not_and_name_it(
            self, vendor_repo, adopter, monkeypatch, tmp_path, api):
        vendors(vendor_repo, adopter, monkeypatch, tmp_path,
                {"alpha": True, "beta": False})
        _main(monkeypatch, "all", "--pr")
        assert not requested(api)
        assert ("**Auto-merge:** not requested: beta does not allow it "
                "(`automerge` is not `true`)." in opened(api)["body"])

    def test_two_not_allowing_are_both_named(
            self, vendor_repo, adopter, monkeypatch, tmp_path, api):
        vendors(vendor_repo, adopter, monkeypatch, tmp_path,
                {"alpha": None, "beta": True, "gamma": False})
        _main(monkeypatch, "all", "--pr")
        assert not requested(api)
        assert ("**Auto-merge:** not requested: alpha, gamma do not allow "
                "it (`automerge` is not `true`)." in opened(api)["body"])

    @pytest.mark.parametrize("third", [False, None])
    def test_two_true_and_a_skipped_third_request_it(
            self, vendor_repo, adopter, monkeypatch, tmp_path, api, third):
        vendors(vendor_repo, adopter, monkeypatch, tmp_path,
                {"alpha": True, "beta": third, "gamma": True},
                skipped=("beta",))
        with pytest.raises(SystemExit) as exc:
            _main(monkeypatch, "all", "--pr")
        assert exc.value.code == 1
        assert requested(api)
        body = opened(api)["body"]
        assert ("**Auto-merge:** requested: every updated vendor (alpha, "
                "gamma) allows it" in body)
        assert "- beta: could not be read" in body

    def test_a_current_vendor_does_not_count(
            self, vendor_repo, adopter, monkeypatch, tmp_path, api):
        """Only the vendors the pull request changes decide."""
        vendors(vendor_repo, adopter, monkeypatch, tmp_path,
                {"alpha": True, "beta": False})
        _main(monkeypatch, "beta")  # beta now current
        subprocess.run([*GIT, "commit", "-qam", "beta"], check=True)
        _main(monkeypatch, "all", "--pr")
        assert requested(api)
        assert opened(api)["title"] == \
            "chore: install alpha v1.1.0"


class TestOneVendor:
    @pytest.mark.parametrize("value, expected", [
        (True, True), (None, False), (False, False)],
        ids=["true", "unset", "false"])
    def test_one_vendor(self, vendor_repo, adopter, monkeypatch, tmp_path,
                        api, value, expected):
        vendors(vendor_repo, adopter, monkeypatch, tmp_path,
                {"alpha": value})
        _main(monkeypatch, "alpha", "--pr")
        assert requested(api) is expected
        create = opened(api)
        assert create["head"] == \
            "chore/install-alpha-v1.1.0"
        if expected:
            assert ("**Auto-merge:** requested: every updated vendor "
                    "(alpha) allows it" in opened(api)["body"])
        else:
            assert ("**Auto-merge:** not requested: alpha does not allow it"
                    in opened(api)["body"])


class TestAVendorThatMoved:
    @pytest.mark.parametrize("target", ["alpha", "all"])
    def test_it_is_left_to_a_person(self, vendor_repo, adopter, monkeypatch,
                                    tmp_path, api, target):
        """Although every vendor allows auto-merge."""
        vendors(vendor_repo, adopter, monkeypatch, tmp_path,
                {"alpha": True, "beta": True})
        old = json.loads((adopter / ".vendored/manifests/alpha.registry")
                         .read_text())["repo"]
        source, new = Path(old.removeprefix("file://")), vendor_repo("new")
        (source / "install.json").write_text(install_json(moved_to=new.url))
        for args in (["commit", "-qam", "1.2.0"], ["tag", "v1.2.0"],
                     ["push", "-q", new.url, "v1.2.0"]):
            subprocess.run([*GIT, "-C", str(source), *args], check=True)
        _main(monkeypatch, target, "--pr")
        assert not requested(api)
        assert (f"**Auto-merge:** not requested: alpha has moved from `{old}` "
                f"to `{new.url}`." in opened(api)["body"])


class TestHostRefuses:
    @pytest.mark.parametrize("target", ["alpha", "all"])
    def test_refused_request_leaves_the_pr_open_and_the_run_successful(
            self, vendor_repo, adopter, monkeypatch, tmp_path, api, capsys,
            target):
        vendors(vendor_repo, adopter, monkeypatch, tmp_path,
                {"alpha": True, "beta": True})
        monkeypatch.setenv("GITHUB_TOKEN", "workflow-token-123")
        api.refuse("POST", "graphql", 200, "Auto merge is not allowed for "
                   "this repository (workflow-token-123)")
        capsys.readouterr()
        _main(monkeypatch, target, "--pr")  # no SystemExit: the run succeeds
        assert requested(api)
        out = capsys.readouterr().out
        assert f"Created PR: {PR_URL}" in out
        assert (f"Auto-merge could not be requested for {PR_URL} (the host "
                "may not allow auto-merge here): github.com answered HTTP 200 "
                "(github.com said: Auto merge is not allowed for this "
                "repository" in out)
        assert "the pull request stays open for a person to merge" in out
        assert "workflow-token-123" not in out

