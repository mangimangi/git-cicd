"""`git-cicd docs`, `jobs-doc` and `requires-doc`: the reference, written from
the tool's own source, and that the source they are written from is what runs:
the rules in the order `decide` asks them, the notes a report carries, the
fields of a result, the help of every command."""

import json
import re
from pathlib import Path

import adapter_cases
import pytest

from tests.conftest import REPO_ROOT, ROOT, SCRIPT, git_cicd

STAND_INS = Path(__file__).parent / "stand_ins"
PACKAGES = ("git-cicd", "git-vendored", "git-semver", "git-docs")
# What git-docs takes of a command: <slug>.md, and this start.
PAGE = re.compile(r"---\nname: (\S.*)\ndescription: (\S.*)\n---\n# \1\n\n")


def written(directory):
    pages = {p.name: p.read_text() for p in sorted(directory.iterdir())}
    for name, text in pages.items():
        assert re.fullmatch(r"[a-z0-9][a-z0-9-]*\.md", name)
        assert PAGE.match(text), name
        assert "](" not in text, name   # a page has no link to go stale
    return pages


def pages(repo, tmp_path, name="out", env=None):
    out = tmp_path / name
    result = repo.run("docs", str(out), env=env, cwd=tmp_path)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    return written(out)


def test_the_pages_are_the_same_every_time_and_on_every_terminal(
        repo, tmp_path):
    first = pages(repo, tmp_path)
    assert list(first) == [
        "git-cicd-commands.md", "git-cicd-facts-github-com.md",
        "git-cicd-report.md", "git-cicd-rules.md",
        "git-cicd-runner-limits.md"]
    assert pages(repo, tmp_path) == first   # written over
    assert pages(repo, tmp_path, "narrow", {
        "COLUMNS": "40", "FORCE_COLOR": "1"}) == first


# ── Commands ────────────────────────────────────────────────────────────────

COMMANDS = git_cicd.command_helps(git_cicd.build_parser())


def test_every_command_is_on_the_page_with_its_help(repo, tmp_path):
    page = pages(repo, tmp_path)["git-cicd-commands.md"]
    shown = re.findall(r"(?ms)^## ([^\n]+)\n\n```text\n(.*?)\n```$", page)
    assert [name for name, _ in shown] == [name for name, _ in COMMANDS]
    assert len(shown) == 19
    for name, text in shown:
        printed = repo.run(*name.split()[1:], "--help", env={"COLUMNS": "80"})
        assert printed.stdout.rstrip() == text, name


@pytest.mark.parametrize("name,text", COMMANDS, ids=[c[0] for c in COMMANDS])
def test_help_ends_in_files_and_exit_status(name, text):
    files, exits = text.find("\nFILES\n"), text.find("\nEXIT STATUS\n")
    assert 0 < files < exits
    tail = text[exits + 1:].splitlines()[1:]
    assert tail and all(line.startswith("  ") for line in tail if line)


# ── The rules ───────────────────────────────────────────────────────────────

CONFIG = ".vendored/configs/git-cicd.json"
ALL = [CONFIG, "ci/a.sh", "shared.json", "stray", "src/a"]

# For each rule, in the order of RULES, a run in which it decides `job`, though
# later rules would decide it too: (rule, trigger, job, what decide is given,
# the decision).
CASES = [
    ("other_trigger", "merge", "a", {"target": "y", "files": ALL},
     (False, "not a merge job")),
    ("not_the_runners_branch", "open", "a", {"target": "y", "files": ALL},
     (False, "target y does not match runner_branches (main, x)")),
    ("other_branch", "open", "a", {"target": "x", "files": ALL},
     (False, "target x does not match branches (main)")),
    ("config_changed", "open", "a", {"files": ALL},
     (True, "the config changed")),
    ("script_changed", "open", "a", {"files": ALL[1:]},
     (True, "its script changed: ci/a.sh")),
    ("included_file_changed", "open", "a", {"files": ALL[2:]},
     (True, "taken from shared.json, which changed")),
    ("change_not_known", "open", "a", {"diff_error": "no base"},
     (True, "cannot compute the diff: no base")),
    ("file_in_no_paths", "open", "a", {"files": ALL[3:]},
     (True, "stray is in no job's paths and not in needs_nothing")),
    ("paths_match", "open", "a", {"files": ["src/a.md"]},
     (True, "1 changed file matches paths and also needs_nothing: the job's "
            "paths win")),
    ("only_needs_nothing", "open", "no-paths", {"files": ["src/a.md"]},
     (False, "only needs_nothing files changed")),
    ("no_paths", "open", "no-paths", {"files": ["src/a"]},
     (True, "1 changed file outside needs_nothing (the job has no paths)")),
    ("paths_do_not_match", "open", "nightly", {"files": ["src/a"]},
     (False, "no changed file matches paths")),
    ("not_scheduled", "cron", "a", {"cron": "0 3 * * *"},
     (False, "not a cron job")),
    ("other_schedule", "cron", "nightly", {"cron": "0 4 * * *"},
     (False, "scheduled at 0 3 * * *")),
    ("scheduled", "cron", "nightly", {"cron": "0 3 * * *"},
     (True, "scheduled 0 3 * * *")),
    ("other_job", "manual", "a", {"job": "nightly", "target": "x"},
     (False, "not the job asked for")),
    ("refused", "manual", "a", {"job": "a", "target": "x"},
     (False, "branch x does not match the branches of job a (main)")),
    ("started", "manual", "a", {"job": "a"}, (True, "manual run")),
]
# The one place where no run satisfies two neighbours: a change that is not
# known has no file for the rule before it or after it.
APART = {("included_file_changed", "change_not_known"),
         ("change_not_known", "file_in_no_paths")}


@pytest.fixture
def decided(repo, monkeypatch):
    """What decide says of one case's job."""
    for name in ("a", "b", "c"):
        repo.script(f"ci/{name}.sh")
    repo.write("shared.json", json.dumps({"jobs": {"a": {
        "on": ["open"], "branches": ["main"], "paths": ["src/**"],
        "steps": ["ci/a.sh"]}}}))
    repo.config({
        "runner_branches": ["main", "x"],
        "include": [{"path": "shared.json", "jobs": {"a": {}}}],
        "needs_nothing": ["**/*.md"],
        "jobs": {
            "no-paths": {"on": ["open"], "branches": ["main"],
                         "steps": ["ci/b.sh"]},
            "nightly": {"on": ["open", "cron"], "cron": "0 3 * * *",
                        "branches": ["main"], "paths": ["lib/**"],
                        "steps": ["ci/c.sh"]}}})
    repo.commit()
    root = str(repo.path)
    config = git_cicd.load_config(root)
    monkeypatch.setenv("CICD_ACTOR_ROLE", "admin")

    def decide(trigger, job, given):
        given = {"target": "main", **given}
        record = git_cicd.decide(config, root, trigger, given.pop("target"),
                                 "topic", None, None, **given)
        found, = [d for d in record["jobs"] if d["name"] == job]
        return found["needed"], found["reason"]
    return decide


def test_there_is_a_case_for_each_rule_in_the_order_they_are_asked():
    """Reordering RULES fails here, and in the page's order below."""
    assert [(f"rule_{case[0]}") for case in CASES] == [
        rule.__name__ for _, rule in git_cicd.RULES]


@pytest.mark.parametrize("case", CASES, ids=[c[0] for c in CASES])
def test_each_rule_decides_before_the_later_ones(decided, case):
    _, trigger, job, given, expected = case
    assert decided(trigger, job, given) == expected


@pytest.mark.parametrize("at", [
    i for i, (one, two) in enumerate(zip(CASES, CASES[1:]))
    if git_cicd.RULES[i][0] == git_cicd.RULES[i + 1][0]
    and (one[0], two[0]) not in APART], ids=lambda i: CASES[i][0])
def test_two_rules_swapped_decide_otherwise(decided, monkeypatch, at):
    """decide walks the list: with a rule after its neighbour, the neighbour
    decides the rule's case."""
    rules = list(git_cicd.RULES)
    rules[at:at + 2] = rules[at + 1], rules[at]
    monkeypatch.setattr(git_cicd, "RULES", tuple(rules))
    _, trigger, job, given, expected = CASES[at]
    assert decided(trigger, job, given) != expected


def test_the_page_lists_the_rules_in_the_order_they_are_asked(repo, tmp_path):
    page = pages(repo, tmp_path)["git-cicd-rules.md"]
    assert re.findall(r"(?m)^## (.*)$", page) == [
        "On `open` and `merge`", "On `cron`", "On `manual`"]
    listed = re.findall(r"(?m)^\d+\. (.*)$", page)
    assert listed == [" ".join(rule.__doc__.split())
                      for _, rule in git_cicd.RULES]
    # each says what it decides, as its case does
    for text, case in zip(listed, CASES):
        needed = "**Needed**" if case[4][0] else "**Not needed**"
        assert text.startswith(needed), text


# ── Outcomes, notes, the result ─────────────────────────────────────────────

def test_the_report_page_has_every_outcome_note_and_field(repo, tmp_path):
    page = pages(repo, tmp_path)["git-cicd-report.md"]
    first = re.findall(r"(?m)^\| `([^`]*)` \| \S", page)
    assert first == [
        *git_cicd.OUTCOMES,
        *(re.sub(r"\{(\w+)\}", r"<\1>", n.text)
          for n in git_cicd.NOTES.values()),
        *git_cicd.RESULT_FIELDS, *git_cicd.RESULT_JOB_FIELDS]


def test_every_note_is_one_the_tool_makes():
    source = SCRIPT.read_text()
    for key in git_cicd.NOTES:
        assert len(re.findall(rf'"{key}"', source)) > 1, key


def test_the_fields_of_a_result_are_those_described():
    config = {"blocking": True, "seconds": None, "detail": "why"}
    result = git_cicd.check_result(
        True, "PASSED", "main", None, None,
        {"ignored": [], "jobs": [{"name": "a", "needed": True,
                                  "reason": "r"}]},
        [dict(config, state=git_cicd.NOT_RUN_LOCALLY)])
    assert list(result) == list(git_cicd.RESULT_FIELDS)
    assert list(result["jobs"][0]) == list(git_cicd.RESULT_JOB_FIELDS)


# ── Host facts ──────────────────────────────────────────────────────────────

def test_the_facts_page_has_every_fact_and_its_permission(repo, tmp_path):
    page = pages(repo, tmp_path)["git-cicd-facts-github-com.md"]
    rows = [line.strip("| ").split(" | ") for line in page.splitlines()
            if line.startswith("| `")]
    assert [row[0].strip("`") for row in rows] == list(git_cicd.FACTS)
    _, read = git_cicd.ADAPTERS["facts"].load("github.com")["facts"]()
    assert set(read) == set(git_cicd.FACTS)
    for name, meaning, what, permission in rows:
        assert (what, permission) == read[name.strip("`")]
        assert permission.endswith(": read")


def test_each_installed_host_has_a_page_from_its_adapter(repo, tmp_path):
    repo.install_tool()
    for stand_in in (adapter_cases.STAND_INS / "hosts", STAND_INS / "facts"):
        repo.write(
            f".vendored/pkg/git-cicd/{stand_in.name}/forge.example.py",
            (stand_in / "forge.example.py").read_text())
    page = pages(repo, tmp_path)["git-cicd-facts-forge-example.md"]
    assert "# The facts read from forge.example\n\nEverything holds here." \
        in page
    assert page.count("| not read: always unknown |") == len(git_cicd.FACTS)


# ── A jobs file ─────────────────────────────────────────────────────────────

def jobs_doc(repo, tmp_path, file):
    out = tmp_path / "jobs"
    # outside any repository: it reads the file and nothing else
    result = repo.run("jobs-doc", str(file), str(out), cwd=tmp_path)
    assert (result.returncode, result.stderr) == (0, "")
    (name, text), = written(out).items()
    return name, text


@pytest.mark.parametrize("package", PACKAGES)
def test_the_jobs_of_each_package(repo, tmp_path, package):
    file = REPO_ROOT / package / "templates" / "jobs.json"
    name, page = jobs_doc(repo, tmp_path, file)
    assert name == f"{package}-jobs.md"
    jobs = json.loads(file.read_text())["jobs"]
    sections = re.split(r"(?m)^## ", page)[1:]
    assert [s.split("\n")[0] for s in sections] == list(jobs)
    for section, job in zip(sections, jobs.values()):
        assert f"\n{job['name']}\n" in section
        for value in (*job["branches"], *job.get("secrets", []),
                      *job.get("inputs", {}), *job.get("on", [])):
            assert f"`{value}`" in section or value == "cron"
        assert f"schedule `{job.get('cron')}`" in section or "cron" not in job
        assert f"| By hand | {'yes' if job.get('manual', True) else 'no'} |" \
            in section
        for step in job["steps"]:
            words = step if isinstance(step, str) else " ".join(step)
            assert f"| Step | `{words}` |" in section


def test_a_job_with_every_field(repo, tmp_path):
    file = tmp_path / "My jobs.json"
    file.write_text(json.dumps({"jobs": {
        "all": {"on": ["open"], "branches": ["main"], "paths": ["a|b/**"],
                "setup": "ci/setup.sh", "steps": [["ci/a.sh", "x y"]],
                "secrets": ["CICD_READ_TOKEN"], "local": False,
                "secrets_optional_locally": ["CICD_READ_TOKEN"],
                "secrets_optional": ["CICD_READ_TOKEN"],
                "blocking": False,
                "inputs": {"to": {"required": True, "description": "a <b> | *c*"},
                           "bare": {}}},
        "check-it": {"on": ["open"], "branches": ["main"],
                     "steps": ["ci/a.sh"]}}}))
    name, page = jobs_doc(repo, tmp_path, file)
    assert name.endswith("-my-jobs-json-jobs.md")
    one, two = re.split(r"(?m)^## ", page)[1:]
    for row in ("| In a local check | no: the job is the runner's |",
                "| Paths | `a\\|b/**` |",
                "| Secrets it can do without locally | `CICD_READ_TOKEN` |",
                "| Secrets an include line may leave out | `CICD_READ_TOKEN` |",
                "| Setup | `ci/setup.sh` |", "| Step | `ci/a.sh 'x y'` |",
                "| Input | `to`: a &lt;b> \\| \\*c\\*; required |", "| Input | `bare` |",
                "| Blocking | no: its failure does not fail the verdict |"):
        assert row in one
    assert "\nCheck It\n" in two and "| In a local check | yes |" in two
    assert "Blocking" not in two and "Setup" not in two


@pytest.mark.parametrize("text,said", [
    ("{", "is not valid JSON"),
    ('{"jobs": {"a": 1}}', "job a is not a job"),
    ('{"jobs": {"a": {"on": ["open"]}}}', "job a is not a job"),
])
def test_a_file_that_is_no_jobs_file_is_refused(repo, tmp_path, text, said):
    file = tmp_path / "jobs.json"
    file.write_text(text)
    result = repo.run("jobs-doc", str(file), str(tmp_path / "out"))
    assert result.returncode == 2 and said in result.stderr
    assert not (tmp_path / "out").exists()


# ── A requirements file ─────────────────────────────────────────────────────

def requires_doc(repo, tmp_path, file):
    out = tmp_path / "requires"
    result = repo.run("requires-doc", str(file), str(out), cwd=tmp_path)
    assert (result.returncode, result.stderr) == (0, "")
    (name, text), = written(out).items()
    return name, text


@pytest.mark.parametrize("package", ["git-cicd", "git-vendored",
                                     "git-semver"])
def test_what_each_package_requires(repo, tmp_path, package):
    file = REPO_ROOT / package / "git-host.requires.json"
    name, page = requires_doc(repo, tmp_path, file)
    assert name == f"{package}-requires.md"
    sections = re.split(r"(?m)^## ", page)[1:]
    stated = json.loads(file.read_text())["requires"]
    assert len(sections) == len(stated)
    for section, statement in zip(sections, stated):
        scope = statement.get("pattern") or statement.get("name")
        assert section.startswith(
            statement["fact"] + (f" `{scope}`" if scope else "") + "\n\n")
        assert git_cicd.md_text(statement["why"]) in section
        assert git_cicd.FACTS[statement["fact"]].meaning in section


def test_every_form_of_a_requirement(repo, tmp_path):
    file = tmp_path / "r.json"
    status = {"fact": "branch.required_statuses", "pattern": "main",
              "why": "w"}
    file.write_text(json.dumps({"format": 1, "tool": "My tool", "requires": [
        {**status, "is": ["A | b", "c"], "exactly": True},
        {**status, "is": ["c"]},
        {"fact": "branch.bypass", "pattern": "main", "is": [], "why": "w"},
        {"fact": "repository.visibility", "is": "public", "why": "w"},
        {"fact": "branch.required_approvals", "pattern": "main", "is": 2,
         "why": "w"},
        {"fact": "tag.protected", "pattern": "v*", "move": False,
         "create": True, "why": "a <b>"}]}))
    name, page = requires_doc(repo, tmp_path, file)
    assert name == "my-tool-requires.md"
    assert re.findall(r"(?m)^\| Required \| (.*) \|$", page) == [
        "`A \\| b`, `c` and no other", "`c`", "none", "`public`", "`2`",
        "create: `true`, move: `false`"]
    assert "\na &lt;b>\n" in page


def test_a_tool_that_requires_nothing(repo, tmp_path):
    file = tmp_path / "r.json"
    file.write_text('{"format": 1, "tool": "t", "requires": []}')
    assert requires_doc(repo, tmp_path, file)[1].endswith("\n\nNothing.\n")


@pytest.mark.parametrize("data,said", [
    (b"{", "not valid JSON"), (b"\xff", "is not UTF-8 text"),
    (b'{"jobs": {}}', 'unknown key "jobs" at the top level'),
    (b'{"format": 1, "tool": "t", "requires": [{"fact": "x"}]}',
     'requires[0]: unknown fact "x"'), (None, "cannot be read")])
def test_a_file_that_is_no_requirements_file_is_refused(repo, tmp_path, data,
                                                        said):
    file = tmp_path / "r.json"
    if data is not None:
        file.write_bytes(data)
    result = repo.run("requires-doc", str(file), str(tmp_path / "out"))
    assert result.returncode == 2 and said in result.stderr
    assert result.stderr.count("\n") == 1
    assert not (tmp_path / "out").exists()


def test_a_directory_that_cannot_be_written_is_refused(repo, tmp_path):
    (tmp_path / "file").write_text("")
    result = repo.run("docs", str(tmp_path / "file"))
    assert result.returncode == 2
    assert "cannot write to" in result.stderr


def test_no_page_of_the_tool_is_committed():
    names = {p.name for p in (ROOT / "docs").iterdir()}
    assert not [n for n in names if n.startswith("git-cicd-") or n == "cli.md"]
