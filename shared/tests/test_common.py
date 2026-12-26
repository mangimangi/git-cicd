"""What each shared helper does."""

import argparse
import os
import subprocess

import pytest

from tests.conftest import common


def test_errors_carry_what_was_found():
    error = common.ConfigError(line for line in ("one", "two"))
    assert (error.errors, str(error)) == (["one", "two"], "one\ntwo")
    assert not issubclass(common.UsageError, common.ConfigError)


@pytest.mark.parametrize("value,strings,count", [
    ([], True, False), (["a", ""], True, False), (["a", 1], False, False),
    ("a", False, False), (0, False, True), (3, False, True),
    (-1, False, False), (True, False, False), (1.0, False, False)])
def test_values(value, strings, count):
    assert common.is_str_list(value) is strings
    assert common.is_count(value) is count


def test_norm():
    assert common.norm("./a//b/../c/") == "a/c"


@pytest.mark.parametrize("path,said", [
    ("a/b", None), ("a..b/c", None), ("", "x: empty path"),
    ("/a", "x: /a is an absolute path; use a path relative to the "
     "repository root"),
    ("a/../b", "x: a/../b contains a '..' segment"),
    ("a\\..\\b", "x: a\\..\\b contains a '..' segment")])
def test_check_relpath(path, said):
    assert common.check_relpath(path, "x") == ([said] if said else [])


@pytest.mark.parametrize("pattern,matches,others", [
    ("*.md", ["a.md", ".md"], ["d/a.md", "a.mdx", "a.md\n"]),
    ("dir/**", ["dir/a", "dir/b/c", "dir/"], ["dir", "a/dir/b"]),
    ("**/a", ["a", "b/a", "b/c/a"], ["ba", "a/b"]),
    ("d/**/*.md", ["d/a.md", "d/e/f/a.md"], ["da.md"]),
    ("a**b", ["ab", "a/x/b"], ["a/x/c"]),
    ("a**/b", ["a/b", "ax/y/b"], ["ab"]),
    ("***", ["", "a/b"], []),
    ("a?c", ["abc", "a\nc"], ["a/c", "ac"]),
    ("[a].+", ["[a].+"], ["a.+", "[a]xx"]),
    ("", [""], ["a"])])
def test_compile_pattern(pattern, matches, others):
    regex = common.compile_pattern(pattern)
    assert [p for p in matches + others if regex.match(p)] == matches
    assert common.compile_pattern(pattern) is regex


def test_git_and_the_repository(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    with pytest.raises(common.UsageError, match="^not inside a git reposit"):
        common.repo_root()
    assert common.git_out(tmp_path, "rev-parse", "--git-dir") == ""
    common.git("init", "-q", "sub", check=True)
    sub = tmp_path / "sub"
    assert common.git_out(sub, "rev-parse", "--git-dir") == ".git"
    monkeypatch.chdir(sub)
    assert os.path.samefile(common.repo_root(), sub)
    assert common.git("no-such-command").returncode != 0
    with pytest.raises(subprocess.CalledProcessError):
        common.git("no-such-command", check=True)
    env = common.git_config_env(os.environ, [("x.y", "1")])
    assert common.git("config", "x.y", env=env).stdout == "1\n"
    assert common.git("config", "x.y").returncode == 1


@pytest.mark.parametrize("held,first", [
    ({}, 0), ({"GIT_CONFIG_COUNT": "2"}, 2), ({"GIT_CONFIG_COUNT": "x"}, 0)])
def test_git_config_env_adds_to_what_is_there(held, first):
    given = dict(held)
    env = common.git_config_env(held, [("a.b", "1"), ("c.d", "")])
    assert held == given
    assert env == {**given, "GIT_CONFIG_COUNT": str(first + 2),
                   f"GIT_CONFIG_KEY_{first}": "a.b",
                   f"GIT_CONFIG_VALUE_{first}": "1",
                   f"GIT_CONFIG_KEY_{first + 1}": "c.d",
                   f"GIT_CONFIG_VALUE_{first + 1}": ""}


@pytest.mark.parametrize("url,location,shown", [
    ("https://u:p@Forge.Example:8443/o/r.git/", ("forge.example", "o/r"),
     "https://Forge.Example:8443/o/r.git/"),
    ("ssh://git@forge.example/o/r", ("forge.example", "o/r"),
     "ssh://forge.example/o/r"),
    ("git@forge.example:o/r.git", ("forge.example", "o/r"),
     "git@forge.example:o/r.git"),
    ("file:///srv/r.git", None, "file:///srv/r.git"),
    ("../r", None, "../r")])
def test_addresses(url, location, shown):
    assert common.remote_location(url) == location
    assert common.shown_url(url) == shown


def test_format_tag():
    assert common.format_tag("1.2.3") == common.format_tag("1.2.3", "") \
        == "v1.2.3"
    assert common.format_tag("1.2.3", "p") == "p/v1.2.3"


def test_help_is_the_same_on_every_terminal(monkeypatch):
    files = {"tool": [("a.json", "word " * 30)], "go": [("b", "it")]}
    exits = {"tool": [(0, "fine"), (1, "not " * 30)], "go": [(0, "gone")]}
    parser = argparse.ArgumentParser(
        prog="tool", description="d " * 60,
        epilog=common.help_epilog("tool", files, exits),
        formatter_class=common.HelpFormatter)
    parser.add_subparsers().add_parser(
        "go", epilog=common.help_epilog("go", files, exits),
        formatter_class=common.HelpFormatter)
    helps = {}
    for columns in ("40", "200"):
        monkeypatch.setenv("COLUMNS", columns)
        helps[columns] = common.command_helps(parser)
    assert helps["40"] == helps["200"]
    (name, text), (sub, sub_text) = helps["40"]
    assert (name, sub) == ("tool", "tool go")
    assert max(map(len, text.splitlines())) <= 78
    assert text.endswith(common.help_epilog("tool", files, exits))
    assert sub_text.endswith(
        "FILES\n  b\n      it\n\nEXIT STATUS\n  0  gone\n")
