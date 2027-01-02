"""The check's helpers, called directly."""

import base64
import json
import subprocess
import sys
import urllib.parse

import pytest

from tests.conftest import GIT_ENV, check_upgrade as uc, git


def test_install_target_is_the_shorthand_for_github_https_only():
    assert uc.install_target("https://github.com/o/r") == "o/r"
    assert uc.install_target("https://github.com/o/r.git") == "o/r"
    assert uc.install_target("https://github.com/o/r/x") == "https://github.com/o/r/x"
    assert uc.install_target("https://u@github.com/o/r") == "https://u@github.com/o/r"
    assert uc.install_target("ssh://git@github.com/o/r") == "ssh://git@github.com/o/r"
    assert uc.install_target("/srv/git/r") == "/srv/git/r"


def test_registry_url_expands_the_shorthand(tmp_path):
    assert uc.registry_url("o/r") == "https://github.com/o/r.git"
    assert uc.registry_url("https://x/o/r") == "https://x/o/r"
    (tmp_path / "o").mkdir()
    assert uc.registry_url(str(tmp_path / "o")) == str(tmp_path / "o")


def test_read_v():
    assert uc.read_v(" v1.2.3\n") == (1, 2, 3)
    assert uc.read_v("v1.2.3") == (1, 2, 3)
    assert uc.read_v("0.0.31") == (0, 0, 31)
    for text in ("latest", "1.2", "v1.2.3-rc1", None, 3):
        assert uc.read_v(text) is None


def write(tmp_path, data):
    path = tmp_path / "b.json"
    path.write_text(data if isinstance(data, str) else json.dumps(data))
    return path


PACKAGES = {t: {"package": t} for t in uc.TOOLS}
GOOD = {"git-vendored": "latest", "git-semver": "previous",
        "git-cicd": "latest", "git-docs": "none"}


def test_the_shipped_baselines_file_loads():
    baselines, packages = uc.load_baselines(
        uc.default_baselines_path())
    assert uc.default_baselines_path().name == "check-upgrade.baselines.json"
    assert uc.TOOLS == ("git-vendored", "git-semver", "git-cicd",
                        "git-docs")
    # The four packages of this repository, nothing else.
    assert packages == {tool: tool for tool in uc.TOOLS}
    assert baselines == {
        "released": dict.fromkeys(uc.TOOLS, "latest"),
        "previous": dict.fromkeys(uc.TOOLS, "previous"),
    }


def test_a_tag_belongs_to_one_series():
    assert uc.tag_version("v1.2.3") == (1, 2, 3)
    assert uc.tag_version("1.2.3") == (1, 2, 3)
    assert uc.tag_version("git-cicd/v1.2.3") is None
    assert uc.tag_version("git-cicd/v1.2.3", "git-cicd") == (1, 2, 3)
    assert uc.tag_version("v1.2.3", "git-cicd") is None
    assert uc.tag_version("git-cicd-x/v1.2.3", "git-cicd") is None


def test_a_good_file_loads(tmp_path):
    baselines, packages = uc.load_baselines(write(tmp_path, {
        "tools": PACKAGES, "baselines": {"b": GOOD}}))
    assert packages["git-cicd"] == "git-cicd"
    assert baselines == {"b": GOOD}


@pytest.mark.parametrize("data, message", [
    ("{", "is not valid JSON"),
    ([], "expected an object with 'tools' and 'baselines' objects"),
    ({"tools": {}, "baselines": []}, "expected an object with"),
    ({"tools": {"git-x": {}}, "baselines": {"b": GOOD}},
     "tools: unknown tool 'git-x'"),
    ({"tools": dict(PACKAGES, **{"git-cicd": "u"}), "baselines": {"b": GOOD}},
     "tools: git-cicd: expected {\"package\": <name>}"),
    ({"tools": PACKAGES, "baselines": {}}, "baselines: no baseline"),
    ({"tools": PACKAGES, "baselines": {"b": []}}, "baselines: b: expected an object of versions"),
    ({"tools": PACKAGES, "baselines": {"b": {"git-vendored": "latest", "git-cicd": "latest"}}},
     "baselines: b: no version for git-semver"),
    ({"tools": PACKAGES, "baselines": {"b": dict(GOOD, **{"git-x": "1.0.0"})}},
     "baselines: b: unknown tool 'git-x'"),
    ({"tools": {k: v for k, v in PACKAGES.items() if k != "git-cicd"},
      "baselines": {"b": GOOD}},
     "baselines: b: git-cicd has no package under tools"),
    ({"tools": dict(PACKAGES, **{"git-host": {}}), "baselines": {"b": GOOD}},
     "tools: unknown tool 'git-host'"),
    ({"tools": PACKAGES, "baselines": {"b": dict(GOOD, **{"git-host": "0.2.0"})}},
     "baselines: b: unknown tool 'git-host'"),
    ({"tools": PACKAGES, "baselines": {"b": dict(GOOD, **{"git-semver": "newest"})}},
     "baselines: b: git-semver: version 'newest' is neither latest, "
     "previous nor none"),
    ({"tools": PACKAGES, "baselines": {"b": dict(GOOD, **{"git-vendored": "none"})}},
     "baselines: b: git-vendored installs the other packages: it cannot be "
     "none"),
    ({"tools": PACKAGES, "baselines": {"b": dict(GOOD, **{"git-cicd": "0.1.0"})}},
     "baselines: b: git-cicd: version '0.1.0' is neither latest, previous nor none"),
    ({"tools": dict(PACKAGES, **{"git-cicd": {}}),
      "baselines": {"b": GOOD}},
     "tools: git-cicd: package: expected a package name"),
    ({"tools": dict(PACKAGES, **{"git-cicd": {"package": "a/b"}}),
      "baselines": {"b": GOOD}},
     "tools: git-cicd: package: expected a package name"),
    ({"tools": dict(PACKAGES, **{"git-cicd": {"package": 1}}),
      "baselines": {"b": GOOD}},
     "tools: git-cicd: package: expected a package name"),
])
def test_a_wrong_file_is_a_usage_error(tmp_path, data, message):
    with pytest.raises(uc.UsageError) as error:
        uc.load_baselines(write(tmp_path, data))
    assert message in str(error.value)


def test_a_missing_file_is_a_usage_error(tmp_path):
    with pytest.raises(uc.UsageError, match="cannot read baselines file"):
        uc.load_baselines(tmp_path / "none.json")


def test_main_reports_a_usage_error_and_exits_2(tmp_path, capsys):
    assert uc.main(["--baselines", str(tmp_path / "none.json")], environ={}) == 2
    assert "check-upgrade: cannot read baselines file" in capsys.readouterr().out


def test_the_printer_redacts_every_token_value():
    out = []

    class Stream:
        def write(self, text):
            out.append(text)

        def flush(self):
            pass

    env = {"GH_TOKEN": "abc", "CICD_WRITE_TOKEN": "abcdef", "OTHER": "zzz"}
    printer = uc.Printer(uc.secrets_of(env), Stream())
    printer.line("abcdef abc zzz")
    assert "".join(out) == "*** *** zzz\n"

    # a report shows the whole output of what failed: every form git and a
    # tool could print it in
    token = "made/up+token=0123456789"
    basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    percent = urllib.parse.quote(token, safe="")
    for name in uc.TOKEN_NAMES:
        out.clear()
        uc.report_failure(
            uc.Printer(uc.secrets_of({name: token}), Stream()), "b",
            uc.StepFailed("step", "git", token, ["git", basic, percent],
                          f"Bearer {token}\nBasic {basic}\n"
                          f"https://u:{token}@h/r https://u:{percent}@h/r\n"
                          f"https://other@h/r {percent.lower()}"))
        text = "".join(out)
        assert "Basic ***" in text and "https://h/r" in text
        for left in (token, basic, percent, "0123456789", "other@"):
            assert left.lower() not in text.lower()


def test_the_scratch_environment(tmp_path):
    env = uc.scratch_env({
        "PATH": "/bin", "HOME": "/h", "CICD_HEAD": "x", "GITHUB_ACTIONS": "true",
        "GITHUB_TOKEN": "t1", "GH_TOKEN": "t2", "CICD_WRITE_TOKEN": "w",
        "CICD_READ_TOKEN": "r", "VENDORED_OVERRIDES": "a=b",
        "GIT_DIR": "/x", "COVERAGE_PROCESS_START": "x"}, tmp_path)
    assert env["PATH"] == "/bin" and env["HOME"] == "/h"
    # No token reaches a scratch repository, the workflow's own included.
    for name in uc.TOKEN_NAMES:
        assert name not in env
    for name in ("CICD_HEAD", "GITHUB_ACTIONS", "CICD_WRITE_TOKEN", "CICD_READ_TOKEN",
                 "VENDORED_OVERRIDES",
                 "GIT_DIR", "COVERAGE_PROCESS_START"):
        assert name not in env
    assert env["GIT_TERMINAL_PROMPT"] == "0"
    assert env["CHECK_UPGRADE_SCRATCH"] == str(tmp_path)


def test_commit_under_test(tmp_path):
    git(tmp_path, "init", "--quiet")
    git(tmp_path, "commit", "--quiet", "--allow-empty", "-m", "one")
    head = git(tmp_path, "rev-parse", "HEAD")
    env = uc.scratch_env({"PATH": "/usr/bin:/bin"}, tmp_path)
    assert uc.commit_under_test(tmp_path, {}, env) == head
    assert uc.commit_under_test(tmp_path, {"CICD_HEAD": "HEAD"}, env) == head
    absent = "1" * 40
    assert uc.commit_under_test(tmp_path, {"CICD_HEAD": absent}, env) == absent
    with pytest.raises(uc.UsageError, match="cannot resolve the commit under test 'nope'"):
        uc.commit_under_test(tmp_path, {"CICD_HEAD": "nope"}, env)


def test_a_git_that_times_out_fails(monkeypatch, tmp_path):
    def slow(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], 5)
    monkeypatch.setattr(uc.subprocess, "run", slow)
    assert uc.run_git(["status"], tmp_path) == (124, "timed out after 5 seconds")


def test_a_command_that_times_out_or_cannot_start_fails_the_step(monkeypatch, tmp_path):
    ctx = uc.Context("", {}, {"PATH": "/bin"}, uc.Printer([]), tmp_path,
                     tmp_path, "1" * 40)
    baseline = uc.Baseline("b", {}, ctx)
    baseline.repo = tmp_path

    def slow(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], 7, output="partial")
    monkeypatch.setattr(uc.subprocess, "run", slow)
    with pytest.raises(uc.StepFailed) as failure:
        baseline.run("git-cicd", ["x"], what="x failed")
    assert failure.value.output == "partial\n(timed out after 7 seconds)"
    assert failure.value.tool == "git-cicd" and failure.value.step == "start"
    monkeypatch.undo()
    code, output = baseline.run("git", ["/no/such/command"], check=False)
    assert code == 127 and "No such file" in output


def test_json_object():
    assert uc.json_object('{"a": 1}') == {"a": 1}
    for text in (None, "", "[1]", "{", "3"):
        assert uc.json_object(text) == {}


# ── The labels reader ───────────────────────────────────────────────────────

def labelled_source(tmp_path, text=None, tags=("git-semver/v0.1.0",
                                               "git-semver/v0.2.0")):
    """A source with the tags given and, when text is given, a
    release-labels.json of that text on its default branch."""
    path = tmp_path / "source"
    path.mkdir()
    git(path, "init", "--quiet", "--initial-branch=main")
    for tag in tags:
        git(path, "commit", "--quiet", "--allow-empty", "-m", tag)
        git(path, "tag", tag)
    if text is not None:
        (path / uc.LABELS_FILE).write_text(text)
        git(path, "add", "-A")
        git(path, "commit", "--quiet", "-m", "labels")
    return str(path)


def tags_of(tmp_path, source):
    env = uc.scratch_env({"PATH": "/usr/bin:/bin"}, tmp_path)
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return uc.Tags(source, {"git-semver": "git-semver"},
                   env, work)


def labels_text(versions):
    return json.dumps({"format": 1, "versions": {
        tag: [{"name": name, "reason": "r"} for name in names]
        for tag, names in versions.items()}})


def test_a_source_without_a_labels_file_has_no_labels(tmp_path):
    tags = tags_of(tmp_path, labelled_source(tmp_path))
    assert tags.labels("git-semver", "s") == {}
    assert tags.released("git-semver", "s") == (0, 2, 0)
    assert list((tmp_path / "work").iterdir()) == []


@pytest.mark.parametrize("names, released", [
    (["defect"], (0, 1, 0)),
    (["eol"], (0, 1, 0)),
    (["note"], (0, 2, 0)),           # an unknown label name rules nothing out
    (["note", "defect"], (0, 1, 0)),
])
def test_a_label_on_the_newest_tag(tmp_path, names, released):
    tags = tags_of(tmp_path, labelled_source(
        tmp_path, labels_text({"git-semver/v0.2.0": names})))
    assert tags.released("git-semver", "s") == released


def test_every_release_ruled_out_fails(tmp_path):
    tags = tags_of(tmp_path, labelled_source(
        tmp_path, labels_text({"git-semver/v0.1.0": ["eol"],
                               "git-semver/v0.2.0": ["defect"]})))
    with pytest.raises(uc.StepFailed, match=r"every release of git-semver "
                       r"\(git-semver/…\) is ruled out by a label in "
                       "release-labels.json"):
        tags.released("git-semver", "s")


@pytest.mark.parametrize("text, why", [
    ('{"format": 2, "versions": {}}', "it has format 2; the check reads format 1"),
    ('{"format": true}', "it has format True"),
    ("{", "it is not valid JSON"),
    ("[1]", "it is not a JSON object"),
    ('{"format": 1, "versions": []}', '"versions" is not an object of lists'),
    ('{"format": 1, "versions": {"v0.2.0": ["defect"]}}',
     '"versions" is not an object of lists of objects'),
])
def test_a_labels_file_that_cannot_be_read_could_not_be_checked(tmp_path, text, why):
    source = labelled_source(tmp_path, text)
    with pytest.raises(uc.StepFailed) as failure:
        tags_of(tmp_path, source).labels("git-semver", "s")
    assert failure.value.unchecked and failure.value.tool == "git-semver"
    assert failure.value.message.startswith(
        f"release-labels.json of {source} cannot be read: {why}")


def test_a_source_that_cannot_be_fetched_could_not_be_checked(tmp_path):
    source = str(tmp_path / "no-such-source")
    with pytest.raises(uc.StepFailed) as failure:
        tags_of(tmp_path, source).labels("git-semver", "s")
    assert failure.value.unchecked
    assert failure.value.message == (f"the labels of {source} could not be "
                                     "read: its default branch could not be "
                                     "fetched")


def test_a_source_with_no_default_branch_has_no_labels(tmp_path):
    path = tmp_path / "empty"
    path.mkdir()
    git(path, "init", "--quiet")
    assert tags_of(tmp_path, str(path)).labels("git-semver", "s") == {}


def test_a_labels_file_git_cannot_show_could_not_be_checked(tmp_path, monkeypatch):
    source = labelled_source(tmp_path, labels_text({}))
    tags = tags_of(tmp_path, source)
    real = uc.run_git

    def no_show(args, cwd, env=None):
        return (128, "fatal: bad object") if args[0] == "show" else real(args, cwd, env)
    monkeypatch.setattr(uc, "run_git", no_show)
    with pytest.raises(uc.StepFailed, match="cannot be read: git show failed"):
        tags.labels("git-semver", "s")


def test_labels_are_read_once_per_source(tmp_path, monkeypatch):
    tags = tags_of(tmp_path, labelled_source(tmp_path, labels_text({})))
    assert tags.labels("git-semver", "s") == {}
    monkeypatch.setattr(uc, "run_git", None)  # a second read would crash
    assert tags.labels("git-semver", "s") == {}


# ── The moment before the newest release ────────────────────────────────────

def paced_source(tmp_path, moments, labels):
    """A source with a commit for each list of tags in moments, oldest first,
    and the labels; its Tags, for git-cicd and git-docs."""
    source = labelled_source(tmp_path, labels_text(labels), tags=())
    for tags in moments:
        git(source, "commit", "--quiet", "--allow-empty", "-m", "release")
        for tag in tags:
            git(source, "tag", "-a", "-m", tag, tag)
    return uc.Tags(source, {"git-cicd": "git-cicd", "git-docs": "git-docs"},
                   uc.scratch_env(GIT_ENV, tmp_path), tmp_path)


@pytest.mark.parametrize("moments, labels, cicd, docs", [
    # Two released together, then one of them alone.
    ([["git-cicd/v0.1.0", "git-docs/v0.1.0"],
      ["git-cicd/v0.2.0", "git-docs/v0.2.0"], ["git-docs/v0.3.0"]], {},
     ((0, 2, 0), False), ((0, 2, 0), False)),
    # A tag of another series is not a release of the tools.
    ([["git-cicd/v0.1.0", "git-docs/v0.1.0"], ["git-docs/v0.2.0"],
      ["v9.0.0"]], {}, ((0, 1, 0), False), ((0, 1, 0), False)),
    # A labelled release is skipped.
    ([["git-cicd/v0.1.0", "git-docs/v0.1.0"], ["git-cicd/v0.2.0"],
      ["git-docs/v0.2.0"]], {"git-cicd/v0.2.0": ["defect"]},
     ((0, 1, 0), False), ((0, 1, 0), False)),
    # A labelled release is still the newest moment.
    ([["git-cicd/v0.1.0", "git-docs/v0.1.0"], ["git-cicd/v0.2.0"],
      ["git-docs/v0.2.0"]], {"git-docs/v0.2.0": ["defect"]},
     ((0, 2, 0), False), ((0, 1, 0), False)),
    # First released at the newest moment.
    ([["git-cicd/v0.1.0"], ["git-cicd/v0.2.0", "git-docs/v0.1.0"]], {},
     ((0, 1, 0), False), ((0, 1, 0), True)),
    # Every release before the newest moment is labelled: the oldest of the
    # others, not the labelled one.
    ([["git-cicd/v0.1.0", "git-docs/v0.1.0"],
      ["git-docs/v0.2.0", "git-docs/v0.3.0"]],
     {"git-docs/v0.1.0": ["eol"]}, ((0, 1, 0), False), ((0, 2, 0), True)),
])
def test_previous_is_the_moment_before_the_newest_release(
        tmp_path, moments, labels, cicd, docs):
    tags = paced_source(tmp_path, moments, labels)
    assert tags.previous("git-cicd", "s") == cicd
    assert tags.previous("git-docs", "s") == docs


def test_the_order_of_releases_is_the_history_not_the_dates(tmp_path):
    tags = paced_source(tmp_path, [["git-cicd/v0.1.0"]], {})
    subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@invalid",
                    "commit", "--quiet", "--allow-empty", "-m", "later"],
                   cwd=tags.source, check=True, env=dict(
                       GIT_ENV, GIT_COMMITTER_DATE="2001-01-01T00:00:00Z"))
    git(tags.source, "tag", "git-docs/v0.1.0")
    assert tags.before_newest("git-cicd", "s") == {"git-cicd/v0.1.0"}


def test_a_history_that_cannot_be_read_could_not_be_checked(tmp_path):
    tags = tags_of(tmp_path, str(tmp_path / "no-such-source"))
    with pytest.raises(uc.StepFailed, match="the history of .* could not be "
                                            "read") as failure:
        tags.before_newest("git-semver", "s")
    assert failure.value.unchecked


def test_the_history_is_read_once(tmp_path, monkeypatch):
    tags = paced_source(tmp_path, [["git-cicd/v0.1.0"], ["git-docs/v0.1.0"]],
                        {})
    assert tags.before_newest("git-cicd", "s") == {"git-cicd/v0.1.0"}
    monkeypatch.setattr(uc, "run_git", None)  # a second read would crash
    assert tags.before_newest("git-docs", "s") == {"git-cicd/v0.1.0"}


# ── The stand-in release source ─────────────────────────────────────────────

@pytest.mark.parametrize("count, first", [(None, 0), ("2", 2), ("x", 0)])
def test_the_redirect_adds_to_the_git_configuration_given(tmp_path, count, first):
    environ = {"PATH": "/bin"}
    if count is not None:
        environ["GIT_CONFIG_COUNT"] = count
    ctx = uc.Context("https://github.com/o/git-tools",
                     {}, environ, uc.Printer([]), tmp_path, tmp_path, "1" * 40)
    baseline = uc.Baseline("b", {}, ctx)
    env = baseline.redirect("file:///copy.git")
    keys = ["https://github.com/o/git-tools", "https://github.com/o/git-tools.git"]
    assert env["GIT_CONFIG_COUNT"] == str(first + len(keys))
    assert [env[f"GIT_CONFIG_VALUE_{first + i}"] for i in range(len(keys))] == keys
    assert {env[f"GIT_CONFIG_KEY_{first + i}"] for i in range(len(keys))} == {
        "url.file:///copy.git.insteadOf"}


def test_semver_components_and_tags_as_git_semver_names_them():
    assert uc.semver_components({}) == [(None, "VERSION")]
    assert uc.semver_components({
        "version_file": "V", "files": ["x"], "changelog": {"enabled": True},
        "_comment": {}, "pkg": {"version_file": "pkg/VERSION"}, "other": {},
        "note": "text"}) == [(None, "V"), ("pkg", "pkg/VERSION"),
                             ("other", "VERSION")]
    assert uc.format_tag("1.2.3") == "v1.2.3"
    assert uc.format_tag("1.2.3", "pkg") == "pkg/v1.2.3"


def test_an_argument_that_is_not_known(monkeypatch):
    """argparse's own line, which goes through no Printer."""
    token = "made/up+token=0123456789"
    monkeypatch.setenv("CICD_READ_TOKEN", token)
    result = subprocess.run(
        [sys.executable, uc.__file__, token,
         urllib.parse.quote(token, safe=""),
         f"Authorization: Bearer {token}",
         base64.b64encode(f"x-access-token:{token}".encode()).decode(),
         f"https://me:{token}@host.example/r", "https://alone@host.example/r"],
        capture_output=True, text=True)
    assert result.returncode == 2
    assert result.stderr.endswith(
        "unrecognized arguments: *** *** Authorization: Bearer *** *** "
        "https://host.example/r https://host.example/r\n")
