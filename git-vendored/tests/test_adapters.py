"""Where the repository lives and what runs the jobs are each behind one
adapter: a file of hosts/ or runners/ beside common.py, which the installer
loads and calls through the functions of HOST_NEEDS and RUNNER_NEEDS; remove
and check go through it, and update-vendored-workspace
loads the hosts itself.

No command names either (a scan with one allowlist), a file that lacks a
function is refused by its name, a host without a file is an error where one is
needed, and a stand-in (shared/tests/stand_ins/) carries an update and a removal
with their change requests.
"""

import importlib.machinery
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import adapter_cases
import pytest

from conftest import (GIT_ISOLATION_ENV, copy_git_vendored, install_json,
                      printed)

PACKAGE = Path(__file__).resolve().parent.parent
TEMPLATES = PACKAGE / "templates"
COMMANDS = ("install", "remove", "check", "update-vendored-workspace")
SCRIPTS = ("update-vendored.sh", "remove-vendored.sh")


def _load(name, path=None):
    loader = importlib.machinery.SourceFileLoader(
        f"vendored_{name}_adapters", str(path or TEMPLATES / name))
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


inst, rem, check = _load("install"), _load("remove"), _load("check")
workspace = _load("update-vendored-workspace")
SCANNED = {name: (TEMPLATES / name).read_text()
           for name in (*COMMANDS, *SCRIPTS)}


# ── The line: no command names either ─────────────────────────────────────

TO_GH = ("the job's script hands the write token to the host's command line, "
         "under the name that one reads: a job's environment, before any "
         "program of git-vendored runs")
# (file, line) -> why it stays.
ALLOWED = {
    ("install", 'SHORTHAND_HOST = "github.com"'):
        "what owner/repo means, for good: installed registries hold it, and "
        "it must not name another source in a repository that moves",
    **{(script, line): TO_GH for script, lines in {
        "update-vendored.sh": (
            "# .vendored/install reads a public vendor with GITHUB_TOKEN, "
            "then GH_TOKEN,",
            "# becomes GH_TOKEN (the pull request); otherwise GH_TOKEN and "
            "GITHUB_TOKEN",
            'export GH_TOKEN="$CICD_WRITE_TOKEN"'),
        "remove-vendored.sh": (
            "# also becomes GH_TOKEN; otherwise GH_TOKEN and GITHUB_TOKEN are "
            "left as they",
            'export GH_TOKEN="$CICD_WRITE_TOKEN"')}.items()
       for line in lines},
}


def test_no_command_names_a_host_or_a_runner():
    assert adapter_cases.named(SCANNED, ALLOWED) == []
    assert adapter_cases.unneeded(SCANNED, ALLOWED) == []


@pytest.mark.parametrize("name", SCANNED)
def test_the_scan_finds_each_word_in_each_file(name):
    for line in adapter_cases.LINES:
        sources = {**SCANNED, name: SCANNED[name] + "\n" + line}
        assert adapter_cases.named(sources, ALLOWED) == [(name, line)]


# ── The interface ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("adapters, needs", [
    (inst.HOSTS, inst.HOST_NEEDS), (inst.RUNNERS, inst.RUNNER_NEEDS)],
    ids=["host", "runner"])
def test_it_declares_what_it_calls_and_nothing_else(adapters, needs):
    assert adapters.needs == tuple(needs) and all(needs.values())
    called = set(re.findall(r'\[\s*"(\w+)"\]\(|\[\'(\w+)\'\]\(',
                            "".join(SCANNED.values())))
    called = {one or other for one, other in called}
    assert called == {*inst.HOST_NEEDS, *inst.RUNNER_NEEDS}
    assert adapters.every()


def test_the_workspace_step_needs_the_form_of_a_token_alone():
    assert workspace.HOSTS.needs == ("credentials",)
    assert set(re.findall(r'host\["(\w+)"\]',
                          SCANNED["update-vendored-workspace"])) == {
        "credentials"}


@pytest.mark.parametrize("kind, name", [
    *(("host", name) for name in inst.HOST_NEEDS),
    *(("runner", name) for name in inst.RUNNER_NEEDS)])
def test_a_file_that_lacks_a_function_is_refused_by_its_name(
        kind, name, monkeypatch, tmp_path, capsys):
    adapters = {"host": inst.HOSTS, "runner": inst.RUNNERS}[kind]
    file = adapter_cases.stand_in(monkeypatch, tmp_path, inst.HOSTS,
                                  inst.RUNNERS)[kind]
    inst.require_adapters()
    monkeypatch.setattr(adapters, "modules", {})
    file.write_text(file.read_text() + f'\ndel ADAPTER["{name}"]\n')
    with pytest.raises(SystemExit) as e:
        inst.require_adapters()
    assert e.value.code == 2
    assert capsys.readouterr() == (
        "", f"error: the {kind} adapter {file} lacks {name}\n")


def test_the_workspace_step_refuses_such_a_file(monkeypatch, tmp_path, capsys):
    file = adapter_cases.stand_in(monkeypatch, tmp_path, workspace.HOSTS,
                                  after='\ndel ADAPTER["credentials"]\n')
    assert workspace.main([]) == 2
    assert capsys.readouterr().err == (
        "update-vendored-workspace: the host adapter "
        f"{file['host']} lacks credentials\n")


# ── The one way to say a problem ──────────────────────────────────────────

@pytest.mark.parametrize("level", ["error", "warning", "notice"])
def test_say(level, capsys, monkeypatch):
    print("before")
    inst.say(level, "x: y")
    assert capsys.readouterr() == ("before\n", f"{level}: x: y\n")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    inst.say(level, "x: y")
    assert capsys.readouterr() == (f"::{level}::x: y\n", "")


def test_a_local_problem_comes_after_what_was_printed_before_it(tmp_path):
    """stdout and stderr to one pipe, where stdout is buffered."""
    script = (f"import importlib.machinery as m\n"
              f"i = m.SourceFileLoader('i', {str(TEMPLATES / 'install')!r})"
              f".load_module()\nprint('first')\ni.say('error', 'second')\n"
              "print('third')\n")
    result = subprocess.run([sys.executable, "-W", "ignore", "-c", script],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True)
    assert result.stdout == "first\nerror: second\nthird\n"


# ── Whose adapter ──────────────────────────────────────────────────────────

UNKNOWN = "https://nowhere.example/team/r.git"


def missing(directory):
    path = Path(directory) / "hosts/nowhere.example.py"
    return (f"no host adapter for nowhere.example: {path} does not exist "
            "(installed: github.com)")


def test_the_host_is_the_one_in_the_address(hosts_as_they_are):
    github = inst.HOSTS.load("github.com")
    for address in ("https://github.com/o/r", "git@github.com:o/r.git",
                    "HTTPS://GitHub.com/o/r", "ssh://git@github.com:22/o/r"):
        assert inst.host_adapter(address) is github, address
    for address in ("", None, "file:///srv/r", "/srv/r"):
        assert inst.host_adapter(address) is None, address
    assert inst.vendor_git_url("o/r") == "https://github.com/o/r.git"
    with pytest.raises(inst.UsageError) as e:
        inst.host_adapter(UNKNOWN)
    assert str(e.value) == missing(Path(inst.common.__file__).parent)


def test_a_token_goes_to_no_host_but_its_own(hosts_as_they_are, monkeypatch):
    """Until 0.17.1 the run's own token was sent to every vendor's host, in the
    form of the first host known."""
    monkeypatch.setenv("GITHUB_TOKEN", "the-runs")
    assert inst.get_auth_token({"repo": "o/r"}) == "the-runs"
    assert inst.get_auth_token({"repo": UNKNOWN}) == ""
    assert inst.get_auth_token({"repo": "file:///srv/r"}) == ""
    assert inst.get_auth_token() == ""


def test_a_private_vendor_on_a_host_without_an_adapter(
        hosts_as_they_are, monkeypatch, capsys):
    monkeypatch.setenv("CICD_READ_TOKEN", "made-up")
    with pytest.raises(inst.VendorUnreadable) as e:
        inst.get_auth_token({"repo": UNKNOWN, "private": True})
    why = missing(Path(inst.common.__file__).parent)
    assert (e.value.code, e.value.reason) == (1, why)
    assert capsys.readouterr().err == \
        f"error: a private vendor cannot be read: {why}\n"


def run(cwd, *command, **env):
    env = {**{k: v for k, v in os.environ.items()
              if not k.startswith(("GITHUB_", "GIT_CONFIG"))},
           **GIT_ISOLATION_ENV, **env}
    return subprocess.run([sys.executable, *map(str, command)], cwd=cwd,
                          capture_output=True, text=True, env=env)


@pytest.fixture
def installed(tmp_path):
    """git-vendored installed in a repository without an origin, by this
    checkout's installer from a source that holds it."""
    source, repo = tmp_path / "source", tmp_path / "repo"
    copy_git_vendored(source / "git-vendored")
    for path in (source, repo):
        path.mkdir(exist_ok=True)
        _git("init", "-q", "-b", "main", str(path))
    who = ("-c", "user.name=t", "-c", "user.email=t@t")
    _git("-C", str(source), "add", "-A")
    _git("-C", str(source), *who, "commit", "-qm", "one")
    _git("-C", str(source), "tag", "git-vendored/v1.0.0")
    result = run(repo, TEMPLATES / "install",
                 f"{source.as_uri()}:git-vendored")
    assert result.returncode == 0, result.stdout + result.stderr
    _git("-C", str(repo), "add", "-A")
    _git("-C", str(repo), *who, "commit", "-qm", "install")
    return repo


def test_a_repository_without_an_origin_installs_and_updates(installed):
    """No host is needed for it: the vendor is a path, and nothing is
    proposed."""
    result = run(installed, ".vendored/install", "all")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "already at git-vendored/v1.0.0" in result.stdout
    result = run(installed, ".vendored/install", "all", "--pr")
    assert (result.returncode, result.stdout) == (2, "")
    assert result.stderr == (
        "error: --pr: origin names no host, so there is nowhere to open a "
        'pull request; "host" in .vendored/configs/git-vendored.json names '
        "the adapter of the platform it is an instance of\n")


@pytest.mark.parametrize("command", [
    (".vendored/install", "all", "--pr"),
    (".vendored/remove", "git-vendored", "--pr")], ids=lambda c: c[0])
def test_a_change_is_not_proposed_on_a_host_without_an_adapter(
        installed, command):
    _git("-C", str(installed), "remote", "add", "origin", UNKNOWN)
    result = run(installed, *command, CICD_WRITE_TOKEN="made-up")
    assert (result.returncode, result.stdout) == (2, "")
    assert result.stderr == (
        f"error: --pr: {missing(installed / '.vendored/pkg/git-vendored')}; "
        '"host" in .vendored/configs/git-vendored.json names the adapter of '
        "the platform it is an instance of\n")
    assert _git("-C", str(installed), "status", "--porcelain") == ""


@pytest.mark.parametrize("file", ["hosts/github.com.py",
                                  "runners/github-actions.py"])
def test_a_missing_adapter_file_is_one_line_that_names_it(installed, file):
    """As a missing common.py is; the bootstrap, a checkout's installer,
    repairs it."""
    file = f".vendored/pkg/git-vendored/{file}"
    (installed / file).unlink()
    for command in (("install", "all"), ("remove", "git-vendored", "--force")):
        result = run(installed, f".vendored/{command[0]}", *command[1:])
        assert (result.returncode, result.stdout) == (2, "")
        assert result.stderr == (f"error: {command[0]} cannot read its "
                                 f"adapter {file}: no such file\n")
    result = run(installed, TEMPLATES / "install", "git-vendored", "--force")
    assert result.returncode == 0, result.stdout + result.stderr
    assert (installed / file).is_file()


@pytest.mark.parametrize("stated", ['"nowhere.example"', "5", "null"])
def test_a_config_that_names_no_adapter_is_refused(installed, stated):
    (installed / inst.OWN_CONFIG).write_text('{"host": %s}' % stated)
    result = run(installed, ".vendored/install", "all")
    assert (result.returncode, result.stdout) == (2, "")
    assert result.stderr == (
        f"error: {inst.OWN_CONFIG}: host must be the name of a host adapter "
        f"that is installed (github.com), not {stated}\n")


def test_a_public_vendor_of_a_host_without_an_adapter_is_read(
        hosts_as_they_are, vendor_repo, monkeypatch, tmp_path):
    """git alone reads it, without a token: no host is needed."""
    tool = vendor_repo("tool")
    tool.write("install.json", install_json())
    tool.write("tool.sh", "a tool\n")
    tool.commit()
    tool.tag("v1.0.0")
    config = tmp_path / "gitconfig"
    config.write_text(f'[url "{tool.url}"]\n\tinsteadOf = {UNKNOWN}\n')
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GH_TOKEN", "made-up")
    _main(monkeypatch, inst, UNKNOWN, "--name", "tool")
    assert Path(".vendored/pkg/tool/tool.sh").is_file()


def test_the_committer_is_the_one_configured(forge, monkeypatch):
    """Until 0.17.1 --pr wrote the host's identity into the repository's
    config whoever was there; remove and git-semver never did."""
    tool, _ = forge
    _git("config", "user.name", "Someone")
    _git("config", "user.email", "someone@example.com")
    _main(monkeypatch, inst, tool.url, "--pr")
    assert _git("log", "-1", "--format=%an <%ae>") == \
        "Someone <someone@example.com>"
    assert _git("config", "user.name") == "Someone"


# ── A stand-in host ───────────────────────────────────────────────────────

def _git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True,
                          check=True).stdout.strip()


FORGE = "https://forge.example/team/r.git"


@pytest.fixture
def forge(vendor_repo, tmp_path, monkeypatch, hosts_as_they_are):
    """A repository on forge.example, whose installer knows the stand-ins only;
    git's config sends its address to a bare repository. And a vendor to
    install."""
    modules = (inst, rem.install, check.install)
    adapter_cases.stand_in(monkeypatch, tmp_path, *(
        each for module in modules for each in (module.HOSTS, module.RUNNERS)))
    for module in modules:
        module._LABELS_READ.clear()
    for name in list(os.environ):
        if name.startswith(("GITHUB_", "GH_", "CICD_", "VENDORED_")):
            monkeypatch.delenv(name)
    monkeypatch.setenv("CICD_WRITE_TOKEN", "fake-forge-token")
    monkeypatch.setenv("STAND_IN_LOG", str(tmp_path / "log"))
    tool = vendor_repo("tool")
    tool.write("install.json", install_json(
        ("run", ".vendored/pkg/tool/run")))
    tool.write("run", "a tool\n")
    tool.commit()
    tool.tag("v1.0.0")
    work, origin = tmp_path / "work", tmp_path / "origin.git"
    _git("init", "-q", "--bare", str(origin))
    _git("init", "-q", "-b", "main", str(work))
    monkeypatch.chdir(work)
    _git("remote", "add", "origin", FORGE)
    _git("config", f"url.{origin}.insteadOf", FORGE)
    _git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
         "--allow-empty", "-m", "start")
    _git("push", "-q", "origin", "main")
    return tool, Log(tmp_path / "log")


class Log:
    """What the stand-ins were asked since the last look."""

    def __init__(self, path):
        self.path = path

    def take(self):
        lines = self.path.read_text().splitlines()
        self.path.write_text("")
        return [json.loads(line) for line in lines]


def _main(monkeypatch, module, *args):
    monkeypatch.setattr(sys, "argv", ["x", *args])
    module.main()


def test_a_stand_in_carries_an_update_the_check_and_a_removal(
        forge, monkeypatch, capsys):
    tool, log = forge
    _main(monkeypatch, inst, tool.url, "--pr")
    assert "Created PR: https://forge.example/team/r/7" in printed(capsys)
    branch = "chore/install-tool-v1.0.0"
    assert log.take() == [["output", "true"],
                          ["open", FORGE, "chore: install tool v1.0.0",
                           branch, "main", "fake-forge-token"]]
    assert _git("log", "-1", "--format=%an <%ae>", f"origin/{branch}") == \
        "robot <robot@forge.example>"
    assert Path(".vendored/pkg/tool/run").is_file()

    # the check: the change's branches as the host gives them
    monkeypatch.setenv("FORGE_FROM", branch)
    with pytest.raises(SystemExit) as exc:
        _main(monkeypatch, check)
    assert exc.value.code == 0
    monkeypatch.setenv("FORGE_FROM", "feature/x")
    Path(".vendored/pkg/tool/run").write_text("changed\n")
    _git("commit", "-qam", "edit")
    monkeypatch.setenv("FORGE_RUN", "1")
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        _main(monkeypatch, check, "--base", f"origin/{branch}")
    assert exc.value.code == 1
    assert "[error] Protected vendor files were modified!" in \
        capsys.readouterr().out

    _main(monkeypatch, rem, "tool", "--pr")
    assert log.take() == [["open", FORGE, "chore: remove tool",
                           "chore/remove-tool", branch, "fake-forge-token"]]
    assert "Created PR: https://forge.example/team/r/7" in printed(capsys)


def test_a_stand_in_updates_the_request_that_is_open(forge, monkeypatch,
                                                     capsys):
    tool, log = forge
    monkeypatch.setenv("STAND_IN_OPEN", "1")
    _main(monkeypatch, inst, tool.url, "--pr")
    title, branch = "chore: install tool v1.0.0", "chore/install-tool-v1.0.0"
    assert log.take()[1:] == [
        ["open", FORGE, title, branch, "main", "fake-forge-token"],
        ["update", FORGE, branch, title, "fake-forge-token"]]
    assert f"Updated PR for {branch}" in printed(capsys)


@pytest.mark.parametrize("own, shell, given", [
    ("runs", "shells", "runs"), ("", "shells", "shells")])
def test_without_a_write_token_the_hosts_own_is_given(
        forge, monkeypatch, own, shell, given):
    """The run's, then the shell's: the adapter looks for none itself."""
    tool, log = forge
    monkeypatch.delenv("CICD_WRITE_TOKEN")
    monkeypatch.setitem(inst.HOSTS.load("forge.example"), "tokens",
                        lambda: (own, shell))
    _main(monkeypatch, inst, tool.url, "--pr")
    assert log.take()[1][-1] == given


def test_a_stand_in_is_asked_to_merge(forge, monkeypatch, capsys):
    tool, log = forge
    registry = Path(".vendored/manifests/tool.registry")
    _main(monkeypatch, inst, tool.url)
    registry.write_text(json.dumps(
        {**json.loads(registry.read_text()), "automerge": True}))
    _git("add", "-A")
    _git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "add")
    tool.commit("next")
    tool.tag("v1.1.0")
    inst._LABELS_READ.clear()
    Path(".vendored/manifests/tool.version").write_text("0.9.0\n")
    _main(monkeypatch, inst, "tool", "--pr")
    out = printed(capsys)
    assert ("Auto-merge could not be requested for "
            "https://forge.example/team/r/7") in out
    assert "not here, ***" in out and "fake-forge-token" not in out


# ── The same refusals, asked of the commands themselves ───────────────────

@pytest.fixture
def unknown(monkeypatch, hosts_as_they_are):
    """The current directory is a repository on a host without an adapter."""
    _git("init", "-q", "-b", "main")
    _git("remote", "add", "origin", UNKNOWN)
    _git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
         "--allow-empty", "-m", "start")
    monkeypatch.setenv("CICD_WRITE_TOKEN", "made-up")
    monkeypatch.setenv("CICD_READ_TOKEN", "made-up-too")
    return missing(Path(inst.common.__file__).parent)


def test_install_and_remove_refuse_to_propose(unknown, monkeypatch, capsys):
    said = (f'error: --pr: {unknown}; "host" in {inst.OWN_CONFIG} names the '
            "adapter of the platform it is an instance of\n")
    with pytest.raises(SystemExit) as e:
        _main(monkeypatch, inst, "o/r", "--pr")
    assert (e.value.code, capsys.readouterr()) == (2, ("", said))
    with pytest.raises(SystemExit) as e:
        rem.prepare_pr("tool")
    assert (e.value.code, capsys.readouterr()) == (2, ("", said))
    _git("remote", "set-url", "origin", "/srv/r")
    with pytest.raises(inst.UsageError, match="origin names no host"):
        inst.request_host()


def test_the_contract_check_names_the_file(unknown, capsys):
    assert inst.check_vendor_contract(UNKNOWN) == 1
    assert f"[FAIL] Repo exists -- cannot access {UNKNOWN}: {unknown}" in \
        capsys.readouterr().out


def test_the_workspace_step_starts_what_it_cannot_look_at(
        unknown, vendor_repo, tmp_path, monkeypatch, capsys):
    """A repository on such a host, and one whose vendor is on it."""
    look = object.__new__(workspace.Look)
    look.vendor, look.scratch, look.count = "all", str(tmp_path), 0
    look.token, look.installer = "made-up-too", inst
    assert look.should_start("one", UNKNOWN) is True
    assert capsys.readouterr().out == (
        f"one: cannot be read ({unknown}); starting the update\n")
    repo = vendor_repo("two")
    repo.write(".vendored/manifests/tool.version", "1.0.0\n")
    repo.write(".vendored/manifests/tool.registry",
               json.dumps({"repo": UNKNOWN}))
    repo.commit()
    assert look.should_start("two", repo.url) is True
    assert capsys.readouterr().out == (
        f"two: tool's source {UNKNOWN} cannot be read ({unknown}); starting "
        "the update\n")


def test_a_commands_first_act_names_what_is_missing(tmp_path, monkeypatch,
                                                    capsys):
    """An installed command, asked in this process."""
    installed = Path(inst.INSTALLED)
    installed.parent.mkdir()
    installed.write_text("# installed\n")
    monkeypatch.setattr(inst, "__file__", str(installed))
    gone = ".vendored/pkg/git-vendored/hosts/github.com.py"
    inst.write_manifest("git-vendored", [gone, ".vendored/install"])
    monkeypatch.setattr(sys, "argv", [".vendored/install"])
    with pytest.raises(SystemExit) as e:
        inst.require_adapters()
    assert (e.value.code, capsys.readouterr().err) == (
        2, f"error: install cannot read its adapter {gone}: no such file\n")
    inst.write_manifest("git-vendored", [])
    own = Path(inst.OWN_CONFIG)
    own.parent.mkdir()
    own.write_text('{"host": "nowhere.example"}')
    with pytest.raises(SystemExit):
        inst.require_adapters()
    assert "host must be the name of a host adapter" in \
        capsys.readouterr().err
