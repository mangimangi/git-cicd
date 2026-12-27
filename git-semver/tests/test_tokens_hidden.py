"""No token in what git-semver prints or raises: a made-up one goes through
each place that shows what git or the host's command line said, or an address,
in each form it could have there."""

import argparse
import base64
import json
import subprocess
import sys
import urllib.parse

import pytest

import git_semver as gs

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


def clean(*texts):
    """None of the forms is in the texts, and something was hidden."""
    text = "\n".join(map(str, texts))
    for left in (TOKEN, BASIC, FORMS["percent"], "0123456789"):
        assert left.lower() not in text.lower(), text
    assert "***" in text
    return text


@pytest.fixture(autouse=True)
def tokens(monkeypatch):
    for name in ("CICD_READ_TOKEN", "GITHUB_TOKEN", "GH_TOKEN",
                 "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CICD_WRITE_TOKEN", TOKEN)


@pytest.fixture
def fails(monkeypatch):
    """Every command fails, saying the tokens."""
    monkeypatch.setattr(subprocess, "run", lambda cmd, **_:
                        subprocess.CompletedProcess(cmd, 1, "", SAID))


@pytest.mark.parametrize("variable", ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN",
                                      "GITHUB_TOKEN", "GH_TOKEN"])
def test_every_token_a_run_holds_is_hidden(variable, monkeypatch):
    monkeypatch.delenv("CICD_WRITE_TOKEN")
    monkeypatch.setenv(variable, TOKEN)
    clean(gs.hide(SAID))


def test_a_git_command_that_fails(fails):
    """A tag's push in `release` is one."""
    with pytest.raises(gs.SemverError) as e:
        gs.run_git("push", FORMS["address"], "v1.0.0")
    clean(e.value)


@pytest.mark.parametrize("in_run", ["", "true"])
def test_a_problem_is_said_without_it(monkeypatch, capsys, in_run):
    monkeypatch.setenv("GITHUB_ACTIONS", in_run)
    gs.say("error", SAID)
    clean(*capsys.readouterr())


def test_an_error_that_ends_a_command(monkeypatch, capsys):
    def error(args):
        raise gs.SemverError(SAID)
    monkeypatch.setattr(gs, "cmd_released", error)
    monkeypatch.setattr("sys.argv", ["git-semver", "released"])
    with pytest.raises(SystemExit):
        gs.main()
    clean(*capsys.readouterr())


def test_a_bump_that_cannot_be_pushed(fails, capsys):
    clean(gs.push_refusal(TOKEN, "feature", "main", "a" * 40, None,
                          {"default_branch": "main"}))
    args = argparse.Namespace(source_branch="feature", target_branch="main")
    assert gs.push_fix([("root", "1.0.0", "1.0.1")], "a" * 40, args,
                       None, {}) is False
    assert "git push failed: ***" in clean(capsys.readouterr().out)


@pytest.mark.parametrize("has_page", [(None, SAID), (False, None)])
def test_a_release_page_that_cannot_be_made(monkeypatch, has_page):
    monkeypatch.setattr(gs, "remote_address",
                        lambda: "https://github.com/o/r")
    host = gs.HOSTS.load("github.com")
    monkeypatch.setitem(host, "has_page", lambda *args: has_page)
    monkeypatch.setitem(host, "make_page", lambda *args: SAID)
    with pytest.raises(gs.SemverError) as e:
        gs.make_release_pages(["v1.0.0"], [], {})
    clean(e.value)


@pytest.mark.parametrize("jobs, own, shell, given", [
    ("jobs", "runs", "shells", "jobs"), ("", "runs", "", "runs"),
    ("", "runs", "shells", "shells"), ("", "", "", "")])
def test_a_release_page_is_made_with_the_jobs_token(monkeypatch, jobs, own,
                                                    shell, given):
    """The one the job declares, else the shell's, else the run's."""
    monkeypatch.setenv("CICD_WRITE_TOKEN", jobs)
    monkeypatch.setattr(gs, "remote_address",
                        lambda: "https://github.com/o/r")
    host, asked = gs.HOSTS.load("github.com"), []
    monkeypatch.setitem(host, "tokens", lambda: (own, shell))
    monkeypatch.setitem(host, "has_page", lambda *args: (
        asked.append(args), (False, None))[1])
    monkeypatch.setitem(host, "make_page", lambda *args: asked.append(args))
    assert gs.make_release_pages(["v1.0.0"], [], {}) == ["v1.0.0"]
    assert asked == [("https://github.com/o/r", "v1.0.0", given)] * 2


def test_the_callers_git_config_reaches_the_push(monkeypatch):
    """git-semver replaced it until 0.16.1: an address of the caller's
    GIT_CONFIG_COUNT was not followed by its push."""
    monkeypatch.setattr(gs, "remote_address", lambda: "https://github.com/o/r")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "url.file:///srv/.insteadOf")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "https://github.com/")
    env = gs.push_env(TOKEN, {})
    asked = subprocess.run(
        ["git", "ls-remote", "--get-url", "https://github.com/o/r"], env=env,
        capture_output=True, text=True)
    assert asked.stdout == "file:///srv/o/r\n"
    assert BASIC in env["GIT_CONFIG_VALUE_3"]


def run(cwd, *args):
    result = subprocess.run([sys.executable, gs.__file__, *args], cwd=cwd,
                            capture_output=True, text=True)
    said = result.stdout + result.stderr
    for left in (TOKEN, BASIC, FORMS["percent"], "0123456789"):
        assert left.lower() not in said.lower(), said
    return result


@pytest.mark.parametrize("form", FORMS)
def test_an_argument_that_is_not_known(tmp_path, form):
    """argparse's own line, which git-semver does not word."""
    result = run(tmp_path, "labels", "v1.0.0", FORMS[form])
    assert result.returncode == 2
    assert "unrecognized arguments: " in result.stderr


@pytest.mark.parametrize("form", FORMS)
def test_the_reason_of_a_label(tmp_path, form):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / gs.labels_path().name).write_text(json.dumps({
        "format": 1, "versions": {"v1.0.0": [{
            "name": "broken", "date": "2026-01-01", "commit": "a" * 40,
            "reason": f"see {FORMS[form]}"}]}}))
    for flags in ((), ("--json",)):
        result = run(tmp_path, "labels", *flags)
        assert result.returncode == 0, result.stderr
        assert "see " in result.stdout
