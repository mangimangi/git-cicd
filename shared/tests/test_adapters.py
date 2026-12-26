"""How a tool comes by its adapters (common.Adapters): by the host of an
address or what a config states for it, with the functions the tool needs, and
never a default."""

import json
import subprocess

import adapter_cases
import pytest

from tests.conftest import REPO_ROOT, common

SHARED = REPO_ROOT / "shared"
NEEDS = ("credentials", "identity")


@pytest.fixture
def hosts(tmp_path):
    """Adapters in a directory of the test's, with the stand-in."""
    directory = tmp_path / "hosts"
    directory.mkdir()
    adapters = common.Adapters("host", NEEDS, lambda text: text.upper(),
                               str(directory))
    adapters.file = directory / "forge.example.py"
    adapters.file.write_text(
        (adapter_cases.STAND_INS / "hosts/forge.example.py").read_text())
    return adapters


def test_the_files_are_beside_common_py():
    for kind in ("host", "runner"):
        adapters = common.Adapters(kind, (), str)
        assert adapters.directory == str(SHARED / f"{kind}s")
        assert adapters.names() and adapters.every() == adapters.usable()


def test_no_shared_program_names_a_host_or_a_runner():
    assert adapter_cases.named(
        {"common.py": (SHARED / "common.py").read_text()}, {}) == []


def test_a_file_is_run_once_for_each_host(hosts):
    forge = hosts.load("forge.example")
    assert hosts.load("forge.example") is forge
    assert forge["repository_url"]("a/b") == "https://forge.example/a/b"
    instance = hosts.load("forge.example", "git.corp.example")
    assert instance["repository_url"]("a/b") == "https://git.corp.example/a/b"
    module = hosts.modules["forge.example", "forge.example"]
    assert module.hide("x") == "X" and module.__file__ == str(hosts.file)
    given = common.Adapters("facts", (), str, hosts.directory)
    given.load("forge.example", access=1)
    assert given.modules["forge.example", "forge.example"].access == 1
    assert not list(hosts.file.parent.rglob("__pycache__"))


@pytest.mark.parametrize("line, why", [
    ('del ADAPTER["identity"]', "lacks identity"),
    ('ADAPTER["identity"] = "x"', "has identity, which is not a function"),
    ("ADAPTER.clear()", "lacks credentials; lacks identity"),
    ("ADAPTER = [1]", "has no mapping ADAPTER"),
    ("del ADAPTER", "has no mapping ADAPTER"),
    ("nowhere()", "cannot be loaded: NameError: name 'nowhere' is not "
     "defined"),
    ("def (", "cannot be loaded: SyntaxError: ")])
def test_a_file_that_is_not_fit_is_refused(hosts, line, why):
    hosts.file.write_text(hosts.file.read_text() + line + "\n")
    for ask in (lambda: hosts.load("forge.example"), hosts.every,
                lambda: hosts.serving("https://forge.example/o/r")):
        with pytest.raises(common.UsageError) as e:
            ask()
        assert str(e.value).startswith(f"the host adapter {hosts.file} {why}")
    assert hosts.usable() == []


def test_what_a_tool_does_not_need_is_another_tools(hosts):
    hosts.load("forge.example")
    exact = common.Adapters("host", NEEDS, str, hosts.directory, exact=True)
    with pytest.raises(common.UsageError,
                       match="has repository_url, which the interface does"):
        exact.load("forge.example")


def test_no_file_and_no_directory(hosts, tmp_path):
    with pytest.raises(common.UsageError) as e:
        hosts.load("x")
    assert str(e.value) == ("no host adapter 'x' is installed in "
                            f"{hosts.directory} (installed: forge.example)")
    none = common.Adapters("runner", (), str, str(tmp_path / "none"))
    assert none.names() == none.usable() == []
    with pytest.raises(common.UsageError) as e:
        none.every()
    assert str(e.value) == \
        f"no runner adapter is installed in {none.directory}"
    assert none.missing("x") == (
        f"no runner adapter for x: {tmp_path / 'none/x.py'} does not exist "
        "(no runner adapter is installed)")
    assert none.no_such("x") == (
        'host must be the name of a host adapter that is installed (none is), '
        'not "x"')


def test_the_adapter_that_serves_an_address(hosts):
    forge = hosts.load("forge.example")
    for address in ("https://forge.example/o/r.git",
                    "https://u:p@forge.example:8443/o/r",
                    "ssh://git@forge.example/o/r", "git@forge.example:o/r",
                    "HTTPS://Forge.Example/o/r"):
        assert hosts.serving(address) is forge, address
    for address in ("", "/srv/r", "file:///srv/r"):
        assert hosts.serving(address) is None, address
        assert hosts.serving(address, "forge.example") is forge
    path = hosts.file.parent / "nowhere.example.py"
    with pytest.raises(common.UsageError) as e:
        hosts.serving("https://nowhere.example/o/r")
    assert str(e.value) == (f"no host adapter for nowhere.example: {path} "
                            "does not exist (installed: forge.example)")
    with pytest.raises(common.UsageError, match="for forge.example: .*/x.py"):
        hosts.serving("https://forge.example/o/r", "x")
    stated = hosts.serving("https://nowhere.example/o/r", "forge.example")
    assert stated["repository_url"]("a") == "https://nowhere.example/a"


def test_what_a_config_states_for_its_own_host(tmp_path):
    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)

    def stated(address):
        return common.stated_host(str(tmp_path), "c.json", address)
    git("init", "-q")
    config = tmp_path / "c.json"
    assert stated("") is None       # no config
    config.write_text(json.dumps({"host": "forge.example", "wrong": 1}))
    assert stated("/srv/r") == "forge.example"      # no origin: no host too
    assert stated("https://a.example/o/r") is None
    git("remote", "add", "origin", "git@a.example:o/r")
    assert stated("https://a.example/x/y") == "forge.example"
    assert stated("https://b.example/x/y") is None and stated("") is None
    for text in ("{", "[]", "{}", '{"host": 5}', '{"host": ""}'):
        config.write_text(text)
        assert stated("https://a.example/x/y") is None, text


# ── The default branch: git's answers, read once ───────────────────────────

def test_origin_head(tmp_path):
    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t",
                        *args], cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q", "-b", "main")
    assert common.origin_head(str(tmp_path)) == ""
    git("commit", "-q", "--allow-empty", "-m", "x")
    git("update-ref", "refs/remotes/origin/a/b", "HEAD")
    git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/a/b")
    assert common.origin_head(str(tmp_path)) == "a/b"
    # a branch named like the short form does not hide it
    git("branch", "origin/a/b")
    assert common.origin_head(str(tmp_path)) == "a/b"


def test_listed_head():
    assert common.listed_head(
        "ref: refs/heads/a/b\tHEAD\n" + "0" * 40 + "\tHEAD\n") == "a/b"
    for listing in ("", "0" * 40 + "\tHEAD\n", "ref: refs/heads/x\tOTHER\n"):
        assert common.listed_head(listing) == ""
