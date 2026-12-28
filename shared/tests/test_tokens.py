"""The one place that takes a token out of a text, and the one way a token is
handed to git (shared/common.py)."""

import ast
import base64
import io
import os
import subprocess
import sys
import urllib.parse

import pytest

from tests.conftest import common
from tests.test_loading import COMMON, PROGRAMS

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



def github_form(token):
    return f"x-access-token:{token}"


HIDE = common.token_forms([TOKEN], [github_form])


@pytest.mark.parametrize("form", FORMS)
def test_a_token_is_hidden_in_each_form(form):
    shown = common.redact(f"before {FORMS[form]} after", HIDE)
    for left in (TOKEN, BASIC, urllib.parse.quote(TOKEN, safe="")):
        assert left.lower() not in shown.lower()
    assert "made" not in shown and "0123456789" not in shown
    assert shown.startswith("before ") and shown.endswith(" after")


def test_what_is_shown():
    def shown(text):
        return common.redact(text, HIDE)
    assert shown(f"a {TOKEN} b") == "a *** b"
    assert shown(f"Authorization: Basic {BASIC}\n") == \
        "Authorization: Basic ***\n"
    assert shown(urllib.parse.quote(BASIC, safe="")) == "***"
    assert shown(TOKEN * 2) == "******"
    assert shown(None) == shown("") == ""
    assert shown("100% of nothing") == "100% of nothing"


def test_forms_of_no_token_and_of_one_with_white_space():
    assert common.token_forms([None, ""], [github_form]) == set()
    # as a secret is often stored: git and a host say it without the newline
    forms = common.token_forms(["first-line\nsecond-line\n"], [github_form])
    assert common.redact("first-line, second-line", forms) == "***, ***"
    sent = common.basic("x-access-token:first-line\nsecond-line\n")
    assert common.redact(sent, forms) == "***"


@pytest.mark.parametrize("token,text,shown", [
    ("", "a text", "a text"), ("t", "a text", "a text"),
    ("te", "a text", "a text"), ("tex", "a text", "a ***t")])
def test_the_shortest_value_that_is_hidden(token, text, shown):
    """A value of one or two characters is in every other word."""
    assert common.SHORTEST_HIDDEN == 3
    forms = common.token_forms([token], [github_form])
    assert common.redact(text, forms) == shown
    if token:   # its header form is no such accident
        assert common.redact(common.basic(github_form(token)), forms) == "***"


def test_no_part_is_left_where_forms_overlap():
    assert common.redact("abcdefgh", ["abcd", "cdefgh"]) == "***"
    assert common.redact("abcdefgh", ["cdefgh", "abcd"]) == "***"
    assert common.redact("abcdef abc", ["abc", "abcdef"]) == "*** ***"
    assert common.redact("ababab", ["abab"]) == "***"


def test_a_token_that_is_no_text_is_no_error():
    token = "made-\udcff-up"     # a byte that is no UTF-8, as os.environ has it
    forms = common.token_forms([token], [github_form])
    assert common.redact(f"a {token} b", forms) == "a *** b"
    assert common.redact("a made-%FF-up b", forms) == "a *** b"


@pytest.mark.parametrize("text,shown", [
    ("https://u:p@h/r", "https://h/r"), ("HTTP://token@h/r", "HTTP://h/r"),
    ("at 'https://u:p@h/r' and https://t@i/", "at 'https://h/r' and "
     "https://i/"),
    ("ssh://u:p@h/r", "ssh://h/r"), ("ssh://git@h/r", "ssh://git@h/r"),
    ("git@h:r", "git@h:r"), ("https://h/a@b", "https://h/a@b"),
    ('{"a":"https://h","b":"c@d"}', '{"a":"https://h","b":"c@d"}'),
    ("https://h?q=a@b", "https://h?q=a@b")])
def test_the_credentials_of_an_address(text, shown):
    assert common.redact(text, []) == shown
    assert common.redact(text, [], addresses=False) == text


def test_no_program_takes_a_token_out_of_a_text_itself():
    for path, (_, tree) in PROGRAMS.items():
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                assert node.name.strip("_") not in (
                    "redact", "scrub", "basic_auth", "token_git_env"), path
            if isinstance(node, ast.Call):
                assert not any(isinstance(arg, ast.Constant)
                               and arg.value == common.HIDDEN
                               for arg in node.args), (path, node.lineno)
            if isinstance(node, ast.Attribute):
                assert node.attr != "b64encode", (path, node.lineno)


# ── Handing a token to git ─────────────────────────────────────────────────

KEY = "http.https://host.example/.extraHeader"


def test_basic():
    assert common.basic("user:pässword") == \
        base64.b64encode("user:pässword".encode()).decode()


def header(env, address="https://host.example/r.git"):
    """The headers git sends the address with this environment."""
    return common.git("config", "--get-urlmatch", "http.extraheader", address,
                      env=env).stdout.strip()


def test_git_is_offered_the_token_and_nothing_else(monkeypatch):
    env = common.token_git_env(KEY, github_form(TOKEN))
    assert header(env) == f"Authorization: Basic {BASIC}"
    assert header(env, "https://other.example/r.git") == ""
    assert (env["GIT_TERMINAL_PROMPT"], env["GIT_ASKPASS"], env["LC_ALL"]) == (
        "0", "", "C")
    assert common.git("config", "--get-all", "credential.helper",
                      env=env).stdout == "\n"
    assert not any(name.startswith("GIT_CONFIG") for name in os.environ
                   if name not in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"))


def test_the_callers_git_config_stays(monkeypatch):
    """What one of the earlier copies dropped: entries in the caller's
    GIT_CONFIG_COUNT. Its header for the same address is reset, and so is
    GIT_CONFIG_PARAMETERS, which git reads after them."""
    for name, value in {
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "url.file:///srv/mirror/.insteadOf",
            "GIT_CONFIG_VALUE_0": "https://mirrored.example/",
            "GIT_CONFIG_KEY_1": KEY,
            "GIT_CONFIG_VALUE_1": "Authorization: Basic the-callers",
            "GIT_CONFIG_PARAMETERS":
                f"'{KEY}'='Authorization: Basic a-parents'"}.items():
        monkeypatch.setenv(name, value)
    env = common.token_git_env(KEY, github_form(TOKEN))
    assert common.git("ls-remote", "--get-url", "https://mirrored.example/r",
                      env=env).stdout == "file:///srv/mirror/r\n"
    # an empty value drops the ones before it
    values = common.git("config", "--get-all", KEY,
                        env=env).stdout.splitlines()
    assert values == ["Authorization: Basic the-callers", "",
                      f"Authorization: Basic {BASIC}"]


# ── What a program prints ──────────────────────────────────────────────────

def test_every_program_hides_what_it_prints_first():
    """Before it reads an argument: no line of it, and none Python prints for
    it, is left out."""
    run = {path: node.body for path, (_, tree) in PROGRAMS.items()
           for node in tree.body if isinstance(node, ast.If)
           and ast.unparse(node.test) == "__name__ == '__main__'"}
    assert {"git-cicd/git-cicd", "git-docs/git-docs", "git-semver/git-semver",
            "git-vendored/templates/install", "ci/check-upgrade"} <= set(run)
    assert set(run) == {path for path in PROGRAMS if not path.endswith(".py")}
    for path, (first, *_) in run.items():
        call = first.value.func
        assert getattr(call, "attr", None) == "hide_output" or \
            call.id == "hide_output", path


@pytest.mark.parametrize("form", FORMS)
def test_nothing_a_process_prints_holds_a_token(form):
    """Through print, a write, argparse and a traceback."""
    script = (
        "import argparse, runpy, sys\n"
        "common = runpy.run_path(sys.argv[1])\n"
        "forms = common['token_forms']([sys.argv[2]],"
        " [lambda token: 'x-access-token:' + token])\n"
        "common['hide_output'](lambda text: common['redact'](text, forms))\n"
        "said = sys.argv[3]\n"
        "print('printed', said)\n"
        "sys.stdout.writelines(['written ', said, '\\n'])\n"
        "sys.stdout.flush()\n"
        "try: argparse.ArgumentParser().parse_args([said])\n"
        "except SystemExit: pass\n"
        "raise ValueError(said)\n")
    result = subprocess.run(
        [sys.executable, "-c", script, str(COMMON), TOKEN,
         FORMS[form]], capture_output=True, text=True)
    assert "printed " in result.stdout and "written " in result.stdout
    assert "unrecognized arguments: " in result.stderr
    assert "ValueError: " in result.stderr
    for left in (TOKEN, BASIC, FORMS["percent"], "0123456789"):
        assert left.lower() not in (result.stdout + result.stderr).lower()


def test_a_name_the_output_cannot_hold_is_printed_escaped():
    """The name of a file that is not UTF-8 ends no program in a traceback."""
    result = subprocess.run(
        [sys.executable, "-c", "import runpy, sys\n"
         "common = runpy.run_path(sys.argv[1])\n"
         "common['hide_output'](lambda text: text)\n"
         "print('caf\\u00e9', 'x\\udcff')\n", str(COMMON)],
        capture_output=True, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert (result.stdout, result.returncode) == (
        "caf\u00e9 x\\udcff\n".encode(), 0)


def test_a_hidden_stream_is_the_stream_otherwise():
    stream = io.StringIO()
    hidden = common.HiddenOutput(stream, lambda text: text.replace("t", "*"))
    assert hidden.write("text") == 4
    hidden.writelines(["a t", "b t"])
    assert hidden.getvalue() == "*ex*a *b *"
    assert hidden.unhidden is stream and not hidden.isatty()


def test_from_then_on_both_streams_hide(monkeypatch):
    out, err = io.StringIO(), io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    common.hide_output(lambda text: common.redact(text, HIDE))
    print(TOKEN)
    print(TOKEN, file=sys.stderr)
    assert out.getvalue() == err.getvalue() == "***\n"
