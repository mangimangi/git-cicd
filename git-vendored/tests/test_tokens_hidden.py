"""No token in what git-vendored's programs print, raise or write into a pull
request: a made-up one goes through each place that shows what git, the host's
command line, a vendor or git-cicd said, or an address, in each form it could
have there."""

import base64
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import types
import urllib.parse
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent

# Made up; its / + and = are what an address percent-encodes.
TOKEN = "made/up+token=0123456789"
BASIC = base64.b64encode(f"x-access-token:{TOKEN}".encode()).decode()
FORMS = {
    "value": TOKEN,
    "bearer": f"Authorization: Bearer {TOKEN}",
    "basic": f"Authorization: Basic {BASIC}",
    "percent": urllib.parse.quote(TOKEN, safe=""),
    "percent, lower case": urllib.parse.quote(TOKEN, safe="").lower(),
    "address": f"https://x-access-token:{TOKEN}@host.example/r",
    "address, percent": "https://me:" + urllib.parse.quote(TOKEN, safe="")
                        + "@host.example/r",
}
SAID = "\n".join(FORMS.values())
REPO = f"https://me:{urllib.parse.quote(TOKEN, safe='')}@host.example/o/r"


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / path))
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


rem = load("hidden_remove", "templates/remove")
inst = rem.install      # the installer, as remove loaded it
check = load("hidden_check", "templates/check")
contract = load("hidden_contract", "check-vendor-contract")
roll_out = load("hidden_workspace", "templates/update-vendored-workspace")


def clean(*texts):
    """None of the forms is in the texts, and something was hidden."""
    text = "\n".join(map(str, texts))
    for left in (TOKEN, BASIC, FORMS["percent"], "0123456789"):
        assert left.lower() not in text.lower(), text
    assert "***" in text or "https://host.example" in text
    return text


@pytest.fixture(autouse=True)
def tokens(monkeypatch):
    monkeypatch.setenv("CICD_WRITE_TOKEN", TOKEN)


@pytest.fixture
def commands(monkeypatch):
    """Every command `fails` names a word of fails, saying the tokens; any
    other does nothing and succeeds."""
    fails = []

    def run(cmd, **kwargs):
        failed = any(word in cmd for word in fails)
        said = SAID if kwargs.get("text") else SAID.encode()
        return subprocess.CompletedProcess(
            cmd, int(failed), said if failed else said[:0],
            said if failed else said[:0])
    monkeypatch.setattr(subprocess, "run", run)
    return fails


@pytest.mark.parametrize("variable", ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN",
                                      "GITHUB_TOKEN", "GH_TOKEN"])
def test_every_token_a_run_holds_is_hidden(variable, monkeypatch):
    monkeypatch.delenv("CICD_WRITE_TOKEN")
    monkeypatch.setenv(variable, TOKEN)
    clean(inst.hide(SAID))
    monkeypatch.delenv(variable)
    clean(inst.hide(SAID, TOKEN))


# ── install: reading a source ──────────────────────────────────────────────

@pytest.mark.parametrize("in_run", ["", "true"])
def test_a_problem_is_said_without_it(monkeypatch, capsys, in_run):
    monkeypatch.setenv("GITHUB_ACTIONS", in_run)
    inst.say("error", SAID)
    clean(*capsys.readouterr())


def test_a_source_that_cannot_be_read(commands, monkeypatch):
    commands += ["ls-remote", "fetch", "clone"]
    clean(inst.ls_remote(REPO, TOKEN)[1])
    clean(inst.read_labels(REPO, TOKEN)[1])
    for ref in ("a" * 40, "branch"):
        clean(inst.resolve_override_ref(REPO, ref, TOKEN)[1])
    monkeypatch.setenv("VENDORED_OVERRIDES", "tool=branch")
    clean(inst.look_up_version("tool", REPO, "latest", TOKEN).why)
    monkeypatch.delenv("VENDORED_OVERRIDES")
    monkeypatch.setattr(inst, "ls_remote", lambda *args: ({}, None))
    clean(inst.look_up_version("tool", REPO, "latest", TOKEN).why)


@pytest.mark.parametrize("problem", ["bad-override", "unlisted", "unlabelled",
                                     "no-tag", "no-versions"])
def test_a_version_that_cannot_be_resolved(monkeypatch, capsys, problem):
    """Its reason goes into the pull request of an `all` run."""
    monkeypatch.setattr(inst, "look_up_version", lambda *args: inst.Choice(
        problem=problem, why=inst.hide(SAID)))
    monkeypatch.setattr(inst, "ls_remote", lambda *args: ({}, None))
    with pytest.raises(SystemExit) as e:
        inst.resolve_version("tool", REPO, "1.0.0", TOKEN)
    clean(*capsys.readouterr(), getattr(e.value, "reason", ""))


def test_a_label_and_a_vendor_that_is_refused(capsys):
    clean(*inst.label_lines([{"name": SAID, "reason": SAID}], TOKEN))
    with pytest.raises(inst.VendorRefused) as e:
        inst.refuse(SAID, SAID)
    clean(e.value.reason)
    clean(*capsys.readouterr())


def test_an_install_json_that_is_wrong(capsys, tmp_path):
    """What a field holds is cut at 60 characters: no part of a token that
    crosses the cut is left. The unknown field's name is not cut."""
    for held, unknown in ((v, k) for v in FORMS.values() for k in (0, 1)):
        for before in range(0, 60, 7):
            wrong = {SAID: 1} if unknown else {}
            (tmp_path / "install.json").write_text(json.dumps(
                {"files": "x" * before + held, **wrong}))
            with pytest.raises(inst.VendorRefused) as e:
                inst.read_vendor(str(tmp_path), REPO, None, "tool", TOKEN)
            said = "".join(capsys.readouterr()) + e.value.reason
            for left in (TOKEN[:7], BASIC[:26], FORMS["percent"][:9]):
                assert left.lower() not in said.lower(), said


def test_a_fetch_that_fails(commands, capsys):
    commands.append("clone")
    with pytest.raises(inst.VendorUnreadable) as e:
        with inst.fetch_vendor(REPO, "v1.0.0", TOKEN):
            pass
    clean(e.value.reason)
    clean(*capsys.readouterr())


def test_a_handover_that_fails(capsys):
    with pytest.raises(SystemExit):
        inst._handover_failed(REPO, "fetch", SAID)
    clean(*capsys.readouterr())


def test_a_repository_of_packages(monkeypatch, capsys):
    monkeypatch.setattr(inst, "ls_remote",
                        lambda *args: ({"tool/v1.0.0": "a" * 40}, None))
    with pytest.raises(inst.VendorUnreadable) as e:
        inst.refuse_packages_only(REPO, TOKEN)
    clean(e.value.reason)
    assert ".vendored/install https://host.example/o/r:tool" in \
        clean(*capsys.readouterr())


def test_a_command_line_that_holds_one(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["install", "tool", f"--x={TOKEN}"])
    with pytest.raises(SystemExit):
        inst.main()
    clean(*capsys.readouterr())


def installed(monkeypatch, name="r"):
    """The vendor whose address holds the token is read and installed, as far
    as messages say."""
    resolved = inst.Resolved("1.0.0", "v1.0.0", "a" * 40)
    monkeypatch.setattr(inst, "resolve_version", lambda *a, **k: resolved)

    class Fetched:
        def __enter__(self):
            return "checkout"

        def __exit__(self, *args):
            pass
    monkeypatch.setattr(inst, "fetch_vendor", lambda *a, **k: Fetched())
    monkeypatch.setattr(inst, "install_from", lambda *args: {
        "repo": REPO, "protected": [], "allowed": []})
    monkeypatch.setattr(inst, "read_manifest", lambda name: [])


def test_an_address_that_holds_one(monkeypatch, capsys):
    installed(monkeypatch)
    inst.install_new_vendor(REPO, "latest", TOKEN)
    assert "Adding https://host.example/o/r v1.0.0" in \
        clean(*capsys.readouterr())
    inst.write_registry("r", {"repo": REPO})
    os.makedirs(inst.CONFIGS_DIR, exist_ok=True)
    Path(inst.CONFIGS_DIR, "r.json").write_text("{}")
    monkeypatch.setattr(sys, "argv", ["install", REPO])
    inst.main()
    assert "is registered as vendor 'r'" in clean(*capsys.readouterr())


def test_an_override_nothing_uses(monkeypatch, capsys):
    monkeypatch.setenv("VENDORED_OVERRIDES", f"{REPO}=main")
    inst.prepare_overrides([])
    assert "names no vendor of this run" in clean(*capsys.readouterr())


# ── install: what a vendor's command prints ────────────────────────────────

def test_a_command_that_generates(monkeypatch, capsys, tmp_path):
    """It is handed no token; one could be in a file it reads."""
    Path("said").write_text(SAID)
    for body in ("cat said", "cat said; exit 3", "cat said; echo > x"):
        Path("gen").write_text(f"#!/bin/sh\n{body}\n")
        Path("gen").chmod(0o755)
        generates = {"command": ["./gen"], "paths": ["none"]}
        subprocess.run(["git", "init", "-q"], check=True)
        if body == "cat said":
            assert inst.generated("tool", generates, ["none"], {}) == {}
            clean(*capsys.readouterr())
            continue
        with pytest.raises(inst.GenerateFailed) as e:
            inst.generated("tool", generates, ["none"], {})
        clean(e.value.output)
        assert TOKEN not in str(e.value)


def test_files_that_cannot_be_listed(commands, tmp_path):
    commands.append("ls-files")
    with pytest.raises(inst.GenerateFailed) as e:
        inst.copy_repository(str(tmp_path / "copy"), {}, {})
    clean(e.value)


# ── install and remove: the pull request ───────────────────────────────────

@pytest.fixture
def proposing(monkeypatch, commands):
    """create_pull_request up to its push, with the host's answers."""
    answers = {"open_request": ("https://github.com/o/r/pull/1", None),
               "update_request": None, "merge_request": None}
    asked = answers["asked"] = []

    def answer(name):
        return lambda *args: (asked.append(args), answers[name])[1]
    host = {**inst.HOSTS["github.com"], **{
        name: answer(name) for name in answers if name != "asked"}}
    monkeypatch.setitem(inst.HOSTS, "github.com", host)
    monkeypatch.setattr(inst, "get_pr_metadata", lambda *args: {
        "branch": "b", "title": "t", "body": "", "automerge": True})
    monkeypatch.setattr(inst, "staged_workflow_files", lambda: [])
    commands.append("--quiet")      # there is something to commit
    return answers


@pytest.mark.parametrize("answers", [
    {"open_request": (None, SAID)},
    {"open_request": (None, None), "update_request": SAID},
    {"merge_request": SAID},
    {"open_request": (FORMS["address"], None)},
    {"open_request": (FORMS["address"], None), "merge_request": SAID}])
def test_what_the_host_says_of_a_pull_request(proposing, answers, capsys):
    proposing.update(answers)
    try:
        inst.create_pull_request([], "main")
    except SystemExit as e:
        assert e.code == 1
    clean(*capsys.readouterr())


def test_the_text_of_a_pull_request(proposing, monkeypatch):
    """Why a vendor was skipped and why generate failed are in it."""
    monkeypatch.setattr(rem, "_git", lambda *args, **k: subprocess.run(
        ["git", *args], text=True))
    inst.create_pull_request([], "main", regen_failure=SAID)
    clean(proposing["asked"][0][1])
    rem.propose_removal("tool", "main", "b", TOKEN, "1", "c", 1, [], SAID)
    clean(proposing["asked"][-1][1])


def test_an_install_that_cannot_be_pushed(proposing, commands, capsys):
    commands.append("push")
    with pytest.raises(SystemExit):
        inst.create_pull_request([], "main")
    assert "stderr: ***" in clean(*capsys.readouterr())


@pytest.mark.parametrize("failing", ["status", "commit", "push"])
def test_a_removal_that_fails(commands, monkeypatch, capsys, failing):
    commands.append(failing)
    monkeypatch.setattr(rem, "_git", lambda *args, **k: subprocess.run(
        ["git", *args], text=True))
    with pytest.raises(SystemExit):
        if failing == "status":
            rem.prepare_pr("tool")
        rem.propose_removal("tool", "main", "b", TOKEN, "1", "c", 1, [])
    clean(*capsys.readouterr())


def test_a_removal_the_working_tree_is_not_clean_for(monkeypatch, capsys):
    monkeypatch.setattr(rem, "_git", lambda *args, **k:
                        subprocess.CompletedProcess(args, 0, SAID, ""))
    with pytest.raises(SystemExit):
        rem.prepare_pr("tool")
    clean(*capsys.readouterr())


def test_a_removal_whose_pull_request_is_not_opened(proposing, capsys,
                                                    monkeypatch):
    monkeypatch.setattr(rem, "_git", lambda *args, **k: subprocess.run(
        ["git", *args], text=True))
    proposing["open_request"] = (None, SAID)
    with pytest.raises(SystemExit):
        rem.propose_removal("tool", "main", "b", TOKEN, "1", "c", 1, [])
    clean(*capsys.readouterr())


def test_a_removals_pull_request(monkeypatch, capsys):
    for name, value in {
            "get_files_to_remove": [], "prepare_pr": ("main", "b", TOKEN),
            "recorded": ("1", "c"), "propose_removal": FORMS["address"],
            "get_shared_files": set()}.items():
        monkeypatch.setattr(rem, name, lambda *args, value=value: value)
    monkeypatch.setattr(inst, "load_config",
                        lambda: {"vendors": {"tool": {}}})
    monkeypatch.setattr(inst, "read_manifest", lambda name: [])
    monkeypatch.setattr(sys, "argv", ["remove", "tool", "--pr"])
    rem.main()
    assert "Created PR: https://host.example/r" in \
        clean(*capsys.readouterr())


# ── check, check-vendor-contract, update-vendored-workspace ────────────────

def test_a_diff_the_check_cannot_make(commands, capsys):
    commands.append("diff")
    for ask in (lambda: check.get_changed_files("main"),
                check.get_staged_files):
        with pytest.raises(SystemExit):
            ask()
        clean(*capsys.readouterr())


def test_what_the_contract_check_says(commands, capsys):
    commands.append("ls-remote")
    assert contract.validate(REPO) == 1
    clean(*capsys.readouterr())
    assert contract.validate(f"{REPO}:{TOKEN}") == 1
    clean(*capsys.readouterr())
    result = contract.ValidationResult()
    result.passed("a", SAID)
    result.failed("b", SAID)
    clean(*capsys.readouterr())


def test_what_the_workspaces_update_says(monkeypatch, capsys):
    clean(roll_out.reason(FORMS["basic"]))
    look = types.SimpleNamespace(
        count=0, scratch="s", vendor="all", fetch_head=lambda tree, url:
        types.SimpleNamespace(returncode=1, stderr=FORMS["percent"]))
    monkeypatch.setattr(roll_out, "git", lambda *args, **k: None)
    assert roll_out.Look.should_start(look, FORMS["value"], REPO)
    clean(*capsys.readouterr())


@pytest.mark.parametrize("listed", [0, 1])
def test_what_git_cicd_says_to_the_workspaces_update(monkeypatch, capsys,
                                                     listed, tmp_path):
    """The output of `workspace list` that fails, and of `start`."""
    def run(cmd, **kwargs):
        if "list" in cmd:
            return subprocess.CompletedProcess(
                cmd, listed, json.dumps({"r": {"url": REPO}}), SAID)
        return subprocess.CompletedProcess(cmd, 1, SAID, "")
    monkeypatch.setattr(roll_out.subprocess, "run", run)
    monkeypatch.setattr(roll_out, "repositories_with_self",
                        lambda found: [(*r, False) for r in found])
    monkeypatch.setattr(sys.stdout, "reconfigure", lambda **k: None,
                        raising=False)
    monkeypatch.setenv("CICD_INPUT_MODE", "everywhere")
    assert roll_out.main([]) == (2 if listed else 1)
    clean(*capsys.readouterr())


def run_program(program, *args, cwd):
    result = subprocess.run([sys.executable, str(ROOT / program), *args],
                            cwd=cwd, capture_output=True, text=True)
    said = result.stdout + result.stderr
    for left in (TOKEN, BASIC, FORMS["percent"], "0123456789"):
        assert left.lower() not in said.lower(), said
    return result


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("program,known", [
    ("templates/install", ["v"]), ("templates/remove", ["v"]),
    ("templates/check", []), ("check-vendor-contract", ["o/r"])])
def test_an_argument_of_a_program_that_is_not_known(tmp_path, program, known,
                                                    form):
    """argparse's own line, which three of them do not word."""
    result = run_program(program, *known, FORMS[form], cwd=tmp_path)
    assert result.returncode == 2
    assert "unrecognized arguments: " in result.stderr


@pytest.mark.parametrize("form", FORMS)
def test_what_audit_is_given_and_reads(tmp_path, form):
    result = run_program("templates/audit", "install-doc", FORMS[form], "out",
                         cwd=tmp_path)
    assert result.returncode == 2 and "cannot read" in result.stderr
    # the name of a field no schema has
    manifests, configs = (tmp_path / ".vendored" / d
                          for d in ("manifests", "configs"))
    manifests.mkdir(parents=True)
    configs.mkdir()
    (manifests / "v.schema").write_text(json.dumps({
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object", "properties": {}}))
    (configs / "v.json").write_text(json.dumps({FORMS[form]: 1}))
    result = run_program("templates/audit", cwd=tmp_path)
    assert result.returncode == 0 and "Summary: 1 warning" in result.stdout


def test_audit_without_the_installer(tmp_path, monkeypatch, capsys):
    """Run in this process: the coverage of a copy is not the script's."""
    audit = load("hidden_audit", "templates/audit")
    monkeypatch.setattr(audit, "__file__", str(tmp_path / "audit"))
    monkeypatch.setattr(sys, "dont_write_bytecode", sys.dont_write_bytecode)
    with pytest.raises(SystemExit) as stopped:
        audit.hide_output()
    assert stopped.value.code == 2
    assert capsys.readouterr().err.startswith(
        f"audit: cannot read the installer {tmp_path / 'install'}: ")
