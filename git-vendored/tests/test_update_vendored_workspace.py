"""templates/update-vendored-workspace: the step of the shipped job
update-vendored-workspace (from git-dev's ci/roll-out.sh, job roll-out).

Each test builds its world with git (rule 13): the vendors' sources and the
workspace's repositories are local repositories read through file:// URLs,
the workspace is the test's own directory (its origin one more local
repository), .vendored/install is this checkout's templates/install, and
git-cicd is a stand-in on GIT_CICD that answers `workspace list --json` from
a file and records each `start` as one bracketed argument after another,
failing for the repositories named in FAIL_FOR. No network is reached.

The cases of git-dev's tests/bats/roll-out.bats are all here but its
git-host.json list ones (the list now comes from `git-cicd workspace list`).
"""

import base64
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import on_a_host, install_common

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "templates" / "update-vendored-workspace"
PROG = "update-vendored-workspace"

STUB = """#!/bin/bash
if [ "$1" = workspace ]; then
    printf '%s\\n' "$*" >> "$LIST_LOG"
    case "${LIST_FAIL:-}" in
        "") cat "$WS_LIST" ;;
        silent) exit 2 ;;
        *) echo "git-cicd: $LIST_FAIL" >&2; exit 2 ;;
    esac
    exit 0
fi
line=""; for a in "$@"; do line+="[$a]"; done
printf "%s\\n" "$line" >> "$ARGS_LOG"
if [ -n "${ECHO_TOKEN:-}" ]; then
    echo "git-cicd start: echoing $CICD_WRITE_TOKEN and $CICD_READ_TOKEN" >&2
    exit 1
fi
for f in ${FAIL_FOR:-}; do
    case "$*" in *"/$f --input"*) echo "git-cicd start: refused for $f" >&2; exit 1 ;; esac
done
echo "started update-vendored in ${4:-this} on main: https://runs.invalid/1"
"""


def _executable(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


class World:
    """Sources, repositories and the workspace (the current directory)."""

    def __init__(self, vendor_repo, tmp_path):
        self.vendor_repo = vendor_repo
        self.tmp = tmp_path
        self.ws = Path.cwd()
        self.sources = {}
        self.repos = {}
        self.args_log = tmp_path / "args.log"
        self.list_log = tmp_path / "list.log"
        self.ws_list = tmp_path / "workspace-list.json"
        self.args_log.write_text("")
        self.list_log.write_text("")
        self.git_cicd = _executable(tmp_path / "bin" / "git-cicd", STUB)
        (self.ws / ".vendored").mkdir()
        shutil.copy(ROOT / "templates" / "install",
                    self.ws / ".vendored" / "install")
        install_common(self.ws)
        self.wsgit("init", "-q")
        self.source("tool-a", "0.1.0", "0.2.0", "0.10.0")
        self.source("tool-b", "1.0.0")

    def wsgit(self, *args):
        subprocess.run(["git", *args], cwd=self.ws, check=True)

    def source(self, name, *versions, labels=None):
        """A vendor's source with a vX.Y.Z tag for each version (a tag
        already with a / is taken as it is), and `labels` its
        release-labels.json text."""
        repo = self.vendor_repo(name)
        repo.commit("start")
        for v in versions:
            repo.commit(v)
            repo.tag(v if "/" in v else f"v{v}")
        repo.tag("not-a-version")
        if labels is not None:
            repo.write("release-labels.json", labels)
            repo.commit("labels")
        self.sources[name] = repo
        return repo

    def repo(self, name, vendors=None, registries=None):
        """A repository whose default branch has `vendors` ({vendor:
        version}) installed, each registered with its source, or with the
        registry text `registries` gives for it."""
        repo = self.vendor_repo(name)
        registries = registries or {}
        for vendor, version in (vendors or {}).items():
            repo.write(f".vendored/manifests/{vendor}.version", f"{version}\n")
            registry = registries.get(vendor)
            if registry is None:
                registry = json.dumps({"repo": self.url(vendor)})
            repo.write(f".vendored/manifests/{vendor}.registry", registry)
        repo.write("README", name)
        repo.commit("install")
        self.repos[name] = repo
        return repo

    def url(self, name):
        """The file:// URL of a source or repository, existing or not."""
        if name in self.sources:
            return self.sources[name].url
        if name in self.repos:
            return self.repos[name].url
        return (self.tmp / "missing" / name).as_uri()

    def workspace(self, vendors=None, name="ws", origin=True):
        """The workspace's own repository, the test's directory's origin."""
        repo = self.repo(name, vendors)
        if origin:
            self.wsgit("remote", "add", "origin", repo.url)
        on_a_host(self.ws)
        return repo

    def listed(self, *names, urls=None):
        urls = urls or {}
        self.ws_list.write_text(json.dumps(
            {n: {"url": urls.get(n, self.url(n))} for n in names}))

    def run(self, *args, **env):
        full = dict(os.environ, GIT_CICD=str(self.git_cicd),
                    ARGS_LOG=str(self.args_log), LIST_LOG=str(self.list_log),
                    WS_LIST=str(self.ws_list))
        for key in ("CICD_INPUT_VENDOR", "CICD_INPUT_MODE"):
            full.pop(key, None)
        for key, value in env.items():
            if value is None:
                full.pop(key, None)
            else:
                full[key] = value
        result = subprocess.run([sys.executable, str(SCRIPT), *args],
                                cwd=self.ws, capture_output=True, text=True,
                                env=full)
        result.output = result.stdout + result.stderr
        return result

    def starts(self):
        return self.args_log.read_text().splitlines()

    def start_line(self, name=None, vendor="all"):
        repo = f"[--repo][{self.url(name)}]" if name else ""
        return f"[start][update-vendored]{repo}[--input][vendor={vendor}]"


@pytest.fixture
def world(vendor_repo, tmp_path):
    return World(vendor_repo, tmp_path)


def all_up_to_date(world):
    world.repo("one", {"tool-a": "0.10.0", "tool-b": "1.0.0"})
    world.repo("two", {"tool-a": "0.10.0"})
    world.workspace({"tool-b": "1.0.0"})
    world.listed("one", "two")


# ── Inputs ────────────────────────────────────────────────────────────────

def test_everything_up_to_date_starts_nothing_and_exits_0(world):
    all_up_to_date(world)
    result = world.run()
    assert result.returncode == 0, result.output
    assert world.starts() == []
    assert "one: up to date" in result.stdout
    assert "two: up to date" in result.stdout
    assert "ws: up to date" in result.stdout
    assert result.stdout.splitlines()[-1] == (
        f"{PROG}: every repository is up to date; nothing started")
    assert world.list_log.read_text() == "workspace list --json\n"


def test_one_repository_behind_starts_exactly_that_one(world):
    world.repo("one", {"tool-a": "0.10.0", "tool-b": "1.0.0"})
    world.repo("two", {"tool-a": "0.2.0"})
    world.workspace({"tool-b": "1.0.0"})
    world.listed("one", "two")
    result = world.run()
    assert result.returncode == 0, result.output
    assert world.starts() == [world.start_line("two")]
    assert ("two: behind: tool-a 0.2.0 < 0.10.0; starting the update"
            in result.stdout)
    assert "started update-vendored in" in result.stdout


def test_vendor_input_only_looks_at_that_vendor_and_passes_it(world):
    world.repo("one", {"tool-a": "0.1.0", "tool-b": "1.0.0"})
    world.repo("two", {"tool-a": "0.10.0"})
    world.workspace({"tool-a": "0.1.0"})
    world.listed("one", "two")
    result = world.run(CICD_INPUT_VENDOR="tool-b")
    assert result.returncode == 0, result.output
    assert world.starts() == []
    assert "one: up to date" in result.stdout
    assert "two: does not vendor tool-b; nothing to start" in result.stdout
    world.repo("three", {"tool-b": "0.9.0"})
    world.listed("one", "two", "three")
    result = world.run(CICD_INPUT_VENDOR="tool-b")
    assert result.returncode == 0, result.output
    assert world.starts() == [world.start_line("three", "tool-b")]


def test_mode_everywhere_starts_every_repository_without_looking(world):
    all_up_to_date(world)
    os.remove(world.ws / ".vendored" / "install")  # not needed to start
    result = world.run(CICD_INPUT_MODE="everywhere")
    assert result.returncode == 0, result.output
    assert "up to date" not in result.output
    assert world.starts() == [world.start_line("one"),
                              world.start_line("two"), world.start_line()]


def test_empty_inputs_get_the_defaults(world):
    world.repo("one", {"tool-a": "0.1.0"})
    world.workspace({"tool-a": "0.10.0"})
    world.listed("one")
    result = world.run(CICD_INPUT_VENDOR="", CICD_INPUT_MODE="", GIT_CICD=None)
    # GIT_CICD unset: the installed git-cicd, which is not there
    assert result.returncode == 2
    assert ".vendored/pkg/git-cicd/git-cicd" in result.stderr
    installed = world.ws / ".vendored" / "pkg" / "git-cicd" / "git-cicd"
    _executable(installed, world.git_cicd.read_text())
    result = world.run(CICD_INPUT_VENDOR="", CICD_INPUT_MODE="", GIT_CICD="")
    assert result.returncode == 0, result.output
    assert world.starts() == [world.start_line("one")]


@pytest.mark.parametrize("mode", ["sometimes", "Outdated", "all"])
def test_an_unknown_mode_is_a_usage_error_and_starts_nothing(world, mode):
    all_up_to_date(world)
    result = world.run(CICD_INPUT_MODE=mode)
    assert result.returncode == 2
    assert world.starts() == []
    assert (f"{PROG}: mode must be outdated or everywhere, not '{mode}'"
            in result.stderr)
    assert world.list_log.read_text() == ""


def test_an_argument_is_a_usage_error(world):
    all_up_to_date(world)
    result = world.run("everywhere")
    assert result.returncode == 2
    assert "takes no arguments" in result.stderr
    assert world.starts() == []


@pytest.mark.parametrize("flag", ["-h", "--help"])
def test_help_says_what_it_does(world, flag):
    result = world.run(flag)
    assert result.returncode == 0
    assert "git-cicd start update-vendored" in result.stdout
    assert "CICD_INPUT_MODE" in result.stdout
    assert world.starts() == []


def test_a_value_with_shell_characters_is_passed_verbatim(world):
    all_up_to_date(world)
    evil = ("a b; touch pwned $(touch pwned2) `touch pwned3` \"q\" 's' *")
    result = world.run(CICD_INPUT_VENDOR=evil, CICD_INPUT_MODE="everywhere")
    assert result.returncode == 0, result.output
    assert world.start_line(vendor=evil) in world.starts()
    result = world.run(CICD_INPUT_VENDOR=evil)
    assert result.returncode == 0, result.output
    assert f"does not vendor {evil}" in result.stdout
    for name in ("pwned", "pwned2", "pwned3"):
        assert not (world.ws / name).exists()


# ── The list ──────────────────────────────────────────────────────────────

def test_the_workspace_itself_is_included_and_started_without_repo(world):
    world.repo("one", {"tool-a": "0.10.0"})
    world.workspace({"tool-a": "0.1.0"})
    world.listed("one")
    result = world.run()
    assert result.returncode == 0, result.output
    assert world.starts() == [world.start_line()]
    assert "ws: behind: tool-a 0.1.0 < 0.10.0" in result.stdout


@pytest.mark.parametrize("suffix", ["", "/", ".git", ".git/"])
def test_the_workspace_listed_is_itself_once_without_repo(world, suffix):
    world.repo("one", {"tool-a": "0.10.0"})
    ws = world.workspace({"tool-a": "0.1.0"}, name="workspace")
    world.listed("one", "the-workspace",
                 urls={"the-workspace": ws.url + suffix})
    result = world.run(CICD_INPUT_MODE="everywhere")
    assert result.returncode == 0, result.output
    assert world.starts() == [world.start_line("one"), world.start_line()]
    result = world.run()
    said = [l.split(":")[0] for l in result.stdout.splitlines()
            if not l.startswith(("started", PROG))]
    assert said == ["one", "the-workspace"]
    if suffix in ("", "/"):
        assert ("the-workspace: behind: tool-a 0.1.0 < 0.10.0"
                in result.stdout)


def test_a_workspace_without_origin_is_named_and_started(world):
    world.repo("one", {"tool-a": "0.10.0"})
    world.listed("one")
    result = world.run()
    assert result.returncode == 0, result.output
    assert (f"{world.ws.name}: cannot be read (no url); starting the update"
            in result.stdout)
    assert world.starts() == [world.start_line()]


def test_a_failed_workspace_list_is_a_usage_error_with_its_message(world):
    all_up_to_date(world)
    result = world.run(LIST_FAIL="git-cicd.workspace.json: not found")
    assert result.returncode == 2
    assert (f"{PROG}: git-cicd workspace list failed: "
            "git-cicd: git-cicd.workspace.json: not found") in result.stderr
    assert world.starts() == []
    result = world.run(LIST_FAIL="silent")
    assert result.returncode == 2
    assert "workspace list failed: no reason given" in result.stderr


@pytest.mark.parametrize("printed", [
    "not json", "[]", '{"one": "file:///x"}', '{"one": {"url": 3}}',
    '{"one": {}}'])
def test_a_workspace_list_that_is_not_name_to_url_is_a_usage_error(
        world, printed):
    all_up_to_date(world)
    world.ws_list.write_text(printed)
    result = world.run()
    assert result.returncode == 2
    assert "did not print {name: {url}}" in result.stderr
    assert world.starts() == []


def test_a_git_cicd_that_cannot_run_is_a_usage_error(world):
    all_up_to_date(world)
    result = world.run(GIT_CICD=str(world.tmp / "no-such-git-cicd"))
    assert result.returncode == 2
    assert f"{PROG}: cannot run {world.tmp / 'no-such-git-cicd'}" \
        in result.stderr


def test_no_installer_is_a_usage_error_in_mode_outdated(world):
    all_up_to_date(world)
    os.remove(world.ws / ".vendored" / "install")
    result = world.run()
    assert result.returncode == 2
    assert result.stderr.startswith(
        f"error: {PROG} cannot read the installer .vendored/install: ")
    assert world.starts() == []


# ── Unreadable things are named and started ───────────────────────────────

def test_an_unreadable_repository_is_named_with_gits_reason_and_started(world):
    all_up_to_date(world)
    world.listed("one", "two", "missing")
    result = world.run()
    assert result.returncode == 0, result.output
    assert world.starts() == [world.start_line("missing")]
    line = next(l for l in result.stdout.splitlines()
                if l.startswith("missing: "))
    assert line.startswith("missing: cannot be read (")
    assert line.endswith("); starting the update")
    assert "no reason given" not in line


def test_an_unreadable_source_is_named_and_that_repository_started(world):
    all_up_to_date(world)
    world.repo("three", {"tool-gone": "1.0.0"})
    world.listed("one", "two", "three")
    result = world.run()
    assert result.returncode == 0, result.output
    assert world.starts() == [world.start_line("three")]
    assert (f"three: tool-gone's source {world.url('tool-gone')} cannot be "
            "read (") in result.stdout


@pytest.mark.parametrize("registry", [
    "{}", '{"repo": ""}', '{"repo": 3}', "[]", "not json", None])
def test_a_registry_without_a_repo_is_named_and_started(world, registry):
    all_up_to_date(world)
    three = world.repo("three", {"tool-a": "0.10.0"},
                       registries={"tool-a": registry or "{}"})
    if registry is None:
        three.remove(".vendored/manifests/tool-a.registry")
        three.commit("no registry")
    world.listed("one", "two", "three")
    result = world.run()
    assert result.returncode == 0, result.output
    assert world.starts() == [world.start_line("three")]
    assert ("three: tool-a has no registry repo; starting the update"
            in result.stdout)


def test_unreadable_labels_count_as_an_unreadable_source(world):
    world.source("tool-c", "1.0.0", "2.0.0", labels="{not json")
    world.repo("one", {"tool-c": "2.0.0"})
    world.workspace()
    world.listed("one")
    result = world.run()
    assert result.returncode == 0, result.output
    assert world.starts() == [world.start_line("one")]
    assert (f"one: tool-c's source {world.url('tool-c')} cannot be read: its "
            "labels cannot be read (release-labels.json is not valid JSON"
            in result.stdout)


def test_problems_and_behind_are_said_together(world):
    world.repo("one", {"tool-a": "0.1.0", "tool-gone": "1.0.0"})
    world.workspace()
    world.listed("one")
    result = world.run()
    assert result.returncode == 0, result.output
    line = next(l for l in result.stdout.splitlines() if l.startswith("one:"))
    assert line.startswith("one: behind: tool-a 0.1.0 < 0.10.0; tool-gone's "
                           "source ")
    assert line.endswith("; starting the update")


# ── Newest: packages and labels, the installer's answer ──────────────────

def test_a_package_is_compared_within_its_own_series(world):
    world.source("suite", "a/v1.0.0", "a/v1.1.0", "b/v9.0.0", "5.0.0")
    registry = json.dumps({"repo": world.url("suite"), "package": "a"})
    world.repo("one", {"a": "1.1.0"}, registries={"a": registry})
    world.repo("two", {"a": "1.0.0"}, registries={"a": registry})
    world.workspace()
    world.listed("one", "two")
    result = world.run()
    assert result.returncode == 0, result.output
    assert "one: up to date" in result.stdout
    assert ("two: behind: a 1.0.0 < 1.1.0; starting the update"
            in result.stdout)
    assert world.starts() == [world.start_line("two")]


def test_a_package_source_that_cannot_be_read_names_the_address(world):
    registry = json.dumps({"repo": world.url("suite"), "package": "a"})
    world.repo("one", {"a": "1.0.0"}, registries={"a": registry})
    world.workspace()
    world.listed("one")
    result = world.run()
    assert f"one: a's source {world.url('suite')}:a cannot be read (" \
        in result.stdout
    assert world.starts() == [world.start_line("one")]


def _labels(**tags):
    return json.dumps({"format": 1, "versions": {
        tag: [{"name": name, "reason": "broken", "fixed_in": None}]
        for tag, name in tags.items()}})


@pytest.mark.parametrize("label", ["defect", "eol"])
def test_a_labelled_newest_release_is_never_the_target(world, label):
    world.source("tool-c", "1.0.0", "1.1.0", "2.0.0",
                 labels=_labels(**{"v2.0.0": label}))
    world.repo("one", {"tool-c": "1.1.0"})
    world.repo("two", {"tool-c": "1.0.0"})
    world.workspace()
    world.listed("one", "two")
    result = world.run()
    assert result.returncode == 0, result.output
    assert "one: up to date" in result.stdout
    assert ("two: behind: tool-c 1.0.0 < 1.1.0; starting the update"
            in result.stdout)
    assert "2.0.0" not in result.stdout
    assert world.starts() == [world.start_line("two")]


def test_a_label_of_no_rule_does_not_rule_a_release_out(world):
    world.source("tool-c", "1.0.0", "2.0.0",
                 labels=_labels(**{"v2.0.0": "note"}))
    world.repo("one", {"tool-c": "1.0.0"})
    world.workspace()
    world.listed("one")
    result = world.run()
    assert "one: behind: tool-c 1.0.0 < 2.0.0" in result.stdout


def test_a_package_label_is_keyed_by_its_full_tag(world):
    world.source("suite", "a/v1.0.0", "a/v1.1.0", "2.0.0",
                 labels=_labels(**{"a/v1.1.0": "defect", "v2.0.0": "defect"}))
    registry = json.dumps({"repo": world.url("suite"), "package": "a"})
    world.repo("one", {"a": "1.0.0"}, registries={"a": registry})
    world.workspace()
    world.listed("one")
    result = world.run()
    assert "one: up to date" in result.stdout
    assert world.starts() == []


def test_every_release_labelled_or_none_is_nothing_to_update_to(world):
    world.source("tool-c", "1.0.0", labels=_labels(**{"v1.0.0": "eol"}))
    world.source("tool-d")
    world.repo("one", {"tool-c": "0.9.0", "tool-d": "1.0.0"})
    world.workspace()
    world.listed("one")
    result = world.run()
    assert "one: up to date" in result.stdout
    assert world.starts() == []


def test_an_installed_version_newer_than_the_newest_is_not_behind(world):
    world.repo("one", {"tool-a": "0.11.0"})
    world.workspace()
    world.listed("one")
    assert "one: up to date" in world.run().stdout


def test_an_installed_ref_that_is_no_release_is_behind(world):
    world.repo("one", {"tool-a": "main"})
    world.workspace()
    world.listed("one")
    result = world.run()
    assert "one: behind: tool-a main < 0.10.0" in result.stdout
    assert world.starts() == [world.start_line("one")]


def test_a_repository_with_no_vendors_is_up_to_date(world):
    world.repo("one")
    world.workspace()
    world.listed("one")
    result = world.run()
    assert "one: up to date" in result.stdout
    assert world.starts() == []


# ── Starts ────────────────────────────────────────────────────────────────

def test_a_failed_start_does_not_stop_the_others_and_the_exit_names_it(world):
    world.repo("one", {"tool-a": "0.1.0"})
    world.repo("two", {"tool-a": "0.1.0"})
    world.workspace({"tool-a": "0.1.0"})
    world.listed("one", "two")
    result = world.run(FAIL_FOR="one")
    assert result.returncode == 1
    assert len(world.starts()) == 3
    assert "git-cicd start: refused for one" in result.stdout
    assert (f"{PROG}: the update could not be started in: one"
            in result.stderr)


# ── Tokens ────────────────────────────────────────────────────────────────

READ, WRITE = "secret_read_value", "secret_write_value"


def _b64(token):
    return base64.b64encode(f"x-access-token:{token}".encode()).decode()


def test_no_token_in_the_output_even_when_git_or_git_cicd_would_print_it(
        world):
    world.repo("one", {"tool-a": "0.1.0"})
    world.workspace({"tool-a": "0.10.0"})
    world.listed("one", "missing")
    result = world.run(CICD_READ_TOKEN=READ, CICD_WRITE_TOKEN=WRITE,
                       ECHO_TOKEN="1")
    assert result.returncode == 1
    assert "echoing *** and ***" in result.output
    for secret in (READ, WRITE, _b64(READ), _b64(WRITE)):
        assert secret not in result.output


def test_a_token_in_a_reason_is_scrubbed(world):
    world.repo("one", {"tool-a": "0.1.0"})
    world.workspace()
    world.listed("one")
    result = world.run(CICD_READ_TOKEN="one", CICD_WRITE_TOKEN=WRITE)
    assert "***: behind" in result.stdout
    assert world.starts() == [world.start_line("one")]


def test_the_read_token_reaches_git_as_a_header_in_the_environment(world):
    world.repo("one", {"tool-a": "0.1.0"})
    world.workspace({"tool-a": "0.10.0"})
    world.listed("one")
    log = world.tmp / "git.log"
    real = shutil.which("git")
    _executable(world.tmp / "gitbin" / "git", f"""#!/bin/bash
case "$*" in *{READ}*|*{WRITE}*) echo LEAK >> "{log}" ;; esac
for v in $(env | sed -n 's/^\\(GIT_CONFIG_VALUE_[0-9]*\\)=Authorization: .*/\\1/p'); do
    key="GIT_CONFIG_KEY_${{v#GIT_CONFIG_VALUE_}}"
    echo "HEADER ${{!key}} ${{!v}}" >> "{log}"
done
exec {real} "$@"
""")
    result = world.run(CICD_READ_TOKEN=READ, CICD_WRITE_TOKEN=WRITE,
                       PATH=f"{world.tmp / 'gitbin'}:{os.environ['PATH']}")
    assert result.returncode == 0, result.output
    lines = log.read_text().splitlines()
    assert "LEAK" not in lines
    headers = {line.split()[1] for line in lines}
    # each read sent the read token to the URL read and nowhere else
    assert headers == {f"http.{world.url(n)}.extraHeader"
                       for n in ("one", "ws", "tool-a")}
    assert {" ".join(line.split()[2:]) for line in lines} == {
        f"Authorization: Basic {_b64(READ)}"}


def test_without_a_read_token_git_reads_with_no_header(world):
    world.repo("one", {"tool-a": "0.1.0"})
    world.workspace()
    world.listed("one")
    log = world.tmp / "git.log"
    log.write_text("")
    real = shutil.which("git")
    _executable(world.tmp / "gitbin" / "git", f"""#!/bin/bash
env | grep -q '=Authorization: ' && echo HEADER >> "{log}"
exec {real} "$@"
""")
    result = world.run(CICD_WRITE_TOKEN=WRITE,
                       PATH=f"{world.tmp / 'gitbin'}:{os.environ['PATH']}")
    assert result.returncode == 0, result.output
    assert log.read_text() == ""


# ── The file ──────────────────────────────────────────────────────────────

def test_the_script_is_executable_python_with_no_old_names():
    assert os.access(SCRIPT, os.X_OK)
    text = SCRIPT.read_text()
    assert text.startswith("#!/usr/bin/env python3\n")
    for old in ("git-host.json", "roll-out"):
        assert old not in text
    assert "jobs.json" in text


def test_a_vendor_whose_name_git_quotes_is_looked_at(world):
    world.source("caf\u00e9", "1.0.0", "1.1.0")
    world.repo("one", {"caf\u00e9": "1.0.0"})
    world.listed("one")
    world.workspace()
    result = world.run()
    assert "one: behind: caf\u00e9 1.0.0 < 1.1.0; starting" in result.stdout
    assert world.starts() == [world.start_line("one")]
