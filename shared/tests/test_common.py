"""What each shared helper does."""

import argparse
import json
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


def test_matches():
    assert common.matches("d/*.md", "d/a.md")
    assert not common.matches("*.md", "d/a.md")
    assert not common.matches("*.md", "a.md\n")
    assert common.matches_any(["x", "*.md"], "a.md")
    assert not common.matches_any(["x"], "a.md")
    assert not common.matches_any([], "a.md")


def test_read_config(tmp_path):
    path = tmp_path / "c.json"
    with pytest.raises(common.ConfigError) as error:
        common.read_config(path)
    assert error.value.errors == [
        f"config: cannot read {path}: No such file or directory"]
    path.write_text("{")
    with pytest.raises(common.ConfigError) as error:
        common.read_config(path)
    assert str(error.value).startswith(
        f"config: {path} is not valid JSON: Expecting property name")
    path.write_text('["\u00e9"]', encoding="utf-8")
    assert common.read_config(path) == ["\u00e9"]
    path.write_bytes('["\u00e9"]'.encode("latin-1"))
    with pytest.raises(common.ConfigError) as error:
        common.read_config(path)
    assert error.value.errors == [f"config: {path} is not UTF-8 text"]


def test_git_names_are_the_files_names(tmp_path):
    """Also of a name git quotes, and of one that is not UTF-8."""
    assert common.git("init", "-q", cwd=tmp_path).returncode == 0
    names = ["caf\u00e9.md", 'a "b" c', "two\nlines", " space ", "tab\t",
             os.fsdecode(b"\xff")]
    for name in names:
        (tmp_path / name).write_text("")
    assert common.git("add", "-A", cwd=tmp_path).returncode == 0
    for args in (("ls-files",), ("diff", "--cached", "--name-only")):
        found, why = common.git_names(*args, cwd=tmp_path)
        assert (sorted(found), why) == (sorted(names), "")
    assert common.git_names("diff", "--name-only", cwd=tmp_path) == ([], "")
    found, why = common.git_names("ls-tree", "none", cwd=tmp_path)
    assert found is None and why.startswith("fatal: Not a valid object name")


def test_git_shows_a_file_that_is_not_utf_8(tmp_path):
    common.git("init", "-q", cwd=tmp_path)
    (tmp_path / "a").write_bytes(b"1.\xff\n")
    common.git("add", "a", cwd=tmp_path)
    assert common.git("show", ":a", cwd=tmp_path).stdout == "1.\ufffd\n"


@pytest.mark.parametrize("text,said", [
    ("1.2.3", ("1.2.3", True)), ("1.2.3\n\n", ("1.2.3", True)),
    ("\r\n 1.2.3\t\n", ("1.2.3", True)), ("", ("", False)),
    (" \n", ("", False)), ("1\n2\n", ("1\n2", False))])
def test_version_text(text, said):
    assert common.version_text(text) == said


def test_write_document(tmp_path):
    for body in ("## A\n\ntext", "\n## A\n\ntext\n\n"):
        common.write_document(tmp_path / "a/b", "s", "N", "D.", body)
        assert (tmp_path / "a/b/s.md").read_bytes() == (
            b"---\nname: N\ndescription: D.\n---\n# N\n\n## A\n\ntext\n")
    with pytest.raises(OSError):
        common.write_document(tmp_path / "a/b/s.md", "s", "N", "D.", "")


def test_write_state(tmp_path):
    templates, out = tmp_path / "templates", tmp_path / "a/b"
    templates.mkdir()
    shipped = ["config.schema", "jobs.schema", "jobs.view.json"]
    for name in [*shipped, "other.schema"]:
        (templates / name).write_text(f"the text of {name}\n")
    common.write_state(out, {"a": [1]}, templates)
    assert sorted(p.name for p in out.iterdir()) == [
        "config.json", "config.schema"]
    assert json.loads((out / "config.json").read_text()) == {"a": [1]}
    for records in ([{"id": "x\ny"}, {"id": "\u00e9"}], []):
        common.write_state(out, {}, templates, jobs=records)
        assert sorted(p.name for p in out.iterdir()) == [
            "config.json", "config.schema", "jobs.records", "jobs.schema",
            "jobs.view.json"]
        data, = (out / "jobs.records").iterdir()
        assert data.name == "jobs.jsonl"
        assert [*map(json.loads, data.read_text().splitlines())] == records
    for name in shipped:
        assert (out / name).read_text() == f"the text of {name}\n"
    with pytest.raises(OSError):
        common.write_state(templates / "config.schema", {}, templates)
    with pytest.raises(OSError):    # a file the package did not install
        common.write_state(out, {}, templates, gone=[])


@pytest.mark.parametrize("text,code", [
    ("a", "`a`"), ("a|b\nc", "`a\\|b c`"), ("a`b", "``a`b``"),
    ("one``two", "```one``two```"), ("`", "`` ` ``"), (5, "`5`")])
def test_md_code_shows_what_it_is_given(text, code):
    assert common.md_code(text) == code
    assert common.md_table(["H"], [[code]]) == \
        f"| H |\n| --- |\n| {code} |\n"


def test_md_table_keeps_a_cell_in_its_place():
    assert common.md_table(("A", "B"), [("x|y", "one\ntwo\r\n three")]) == (
        "| A | B |\n| --- | --- |\n| x\\|y | one two three |\n")


@pytest.mark.parametrize("value, fits", [
    ("tool", True), ("a.b_c-1", True), ("9", True), ("", False),
    ("a/b", False), ("..", False), (".github", False), ("-x", False),
    ("a b", False), ("a\n", False), ("caf\u00e9", False), (None, False),
    (5, False)])
def test_is_name(value, fits):
    assert common.is_name(value) is fits


@pytest.mark.parametrize("text,version", [
    ("1.2.3", (1, 2, 3)), ("0.0.0", (0, 0, 0)), ("100.20.3", (100, 20, 3)),
    ("01.2.3", None), ("1.02.3", None), ("1.2.00", None),
    ("1.2", None), ("1.2.3.4", None), ("1", None), ("1.2.x", None),
    ("v1.2.3", None), ("1.2.3-rc1", None), ("1.2.3\n", None),
    (" 1.2.3", None), ("1.\u00b2.0", None), ("1.\u0662.0", None),
    ("", None), (None, None)])
def test_parse_version(text, version):
    assert common.parse_version(text) == version
    if version:
        assert common.format_version(version) == text
