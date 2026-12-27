"""How a tool comes by its adapters (common.Adapters): by the host of an
address or what a config states for it, with the functions the tool needs, and
never a default."""

import inspect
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


# Every file of the repository outside the adapters that names a host or a
# runner, and why. The programs' lines are listed one by one in each package's
# test_adapters.py. Left out: tests, documents (what is said of GitHub is said
# there), and what an install or a generator writes.
WORDS = "a description or an example of what the runner decides, or of `host`"
OURS = "this repository's own: where its releases, its runner's cache or " \
    "its runs' variables are"
STAYS = {
    "git-cicd/install.json": "where the generated workflows are",
    "git-vendored/templates/install.schema": "what {workflows} stands for, by an example",
    "git-cicd/templates/config.schema": WORDS,
    "git-docs/templates/config.schema": f"{WORDS}; the default of `branch`",
    "git-semver/templates/config.schema": WORDS,
    "git-vendored/templates/config.schema": WORDS,
    "git-docs/git-docs": "see git-docs/tests/test_adapters.py",
    "git-docs/templates/setup-docs.sh": "see git-docs/tests/test_adapters.py",
    "git-vendored/templates/install":
        "see git-vendored/tests/test_adapters.py",
    "git-cicd/pyproject.toml": "the names of the measured adapter files",
    "ci/pytest-plugins/adapter_cases.py": "the words that the scan looks for",
    **dict.fromkeys((
        "ci/check-installed-tools.sh", "ci/check-upgrade",
        "ci/clean-environment.sh",
        "ci/check-upgrade.baselines.json", "ci/check-vendored.sh",
        "ci/test.sh", "git-semver/ci/setup.sh", "git-vendored/ci/setup.sh",
        "git-vendored/ci/check-install.sh"), OURS),
}


def test_every_file_that_names_a_host_is_known():
    listed = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard"], cwd=REPO_ROOT,
        capture_output=True, text=True, check=True).stdout.splitlines()
    found = set()
    for path in listed:
        file = REPO_ROOT / path
        if path.startswith((".", "shared/hosts/", "shared/runners/",
                            "git-cicd/facts/", "git-cicd/runners/")) \
                or "tests" in file.parts or not file.is_file() \
                or file.suffix in (".md", ".woff2") or "fonts" in file.parts:
            continue
        if adapter_cases.NAMES.search(file.read_text()):
            found.add(path)
    assert found == set(STAYS)
    assert all(STAYS.values())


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


A = "https://forge.example/team/r"


@pytest.mark.parametrize("name, given, where", [
    ("open_request", (A, "title", "text", "b", "main", "tok"), (0, 5)),
    ("update_request", (A, "b", "title", "text", "tok"), (0, 4)),
    ("merge_request", (f"{A}/7", "tok"), (0, 1)),
    ("has_page", (A, "v1", "tok"), (0, 2)),
    ("make_page", (A, "v1", "tok"), (0, 2)),
    ("header_key", (A,), (0,)), ("credentials", ("tok",), (0,)),
    ("start", (A, "job", "file", "main", {}, "tok"), (0, 5)),
    ("read", (A, "what", "tok"), (0, 2)),
    ("set_status", (A, "c", "n", "s", "d", "l", "tok"), (0, 6)),
    ("has_request", (A, "c", "tok"), (0, 2)),
    ("role", (A, "me", "tok"), (0, 2))])
def test_the_stand_in_refuses_a_call_without_what_is_promised(
        hosts, name, given, where, monkeypatch, tmp_path):
    """Each token and each address, so that a tool's test proves it gives
    them. And it is given as many arguments as the real one takes."""
    monkeypatch.setenv("STAND_IN_LOG", str(tmp_path / "log"))
    ask = hosts.load("forge.example")[name]
    ask(*given)
    for place in where:
        for wrong in ("", None):
            with pytest.raises((AssertionError, TypeError)):
                ask(*given[:place], wrong, *given[place + 1:])
    real = common.Adapters("host", (), str).load("github.com")[name]
    assert len(inspect.signature(real).parameters) == len(given)


def test_an_address_comes_first_and_a_token_last():
    """One rule for every function of the real file; `request` alone acts on
    a path of the API, and says so."""
    real = common.Adapters("host", (), str).load("github.com")
    for name, function in real.items():
        names = list(inspect.signature(function).parameters)
        assert not {"path", "repository"} & set(names) or name == "request"
        assert "address" not in names[1:], name
        if name != "request" and "token" in names:
            assert names[-1] == "token", name
            assert names[0] == "address" or name == "credentials", name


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
