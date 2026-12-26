"""What a generated workflow asks of the host: post-status, wait-turn and
read-role, through the two adapters.

No test reaches the network: the requests are answered at their one boundary
(github_host.http_send), and tests/conftest.py refuses every connection.
"""

import json
import os
import re
import shlex
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml

from tests.conftest import (GH_OR_JQ, ROOT, WORKFLOW_TEMPLATES, git_cicd,
                            github_host)

TOKEN = "ghs_secret-token-value"
API = "https://api.github.com/repos/acme/web/"
SHA, OTHER = "a" * 40, "b" * 40
CONTEXT = "Verdict / git-cicd:verdict"
LINK = "https://github.com/acme/web/actions/runs/50"
CHECKS, REPORT = "Checks / git-cicd:run", "Report / git-cicd:report"
NOT_RUN = "FAILED - the report did not run to the end (see the {} job)"
MERGE = ".github/workflows/git-cicd-merge.yml"
MANUAL = ".github/workflows/git-cicd-manual-release.yml"


class Host:
    """github.com, as far as a run asks it: `pulls` (commit -> its pull
    requests), `runs` (one listing per time asked, the last one kept), `role`
    and `fail` (a part of the URL -> the answer, or the error, instead)."""

    def __init__(self):
        self.pulls, self.runs, self.role = {}, [[]], "admin"
        self.fail, self.asked, self.posted = {}, [], []

    def send(self, method, url, headers, body, timeout=60):
        assert headers["Authorization"] == f"Bearer {TOKEN}"
        assert url.startswith(API), url
        self.asked.append((method, url[len(API):]))
        for part, answer in self.fail.items():
            if part in url:
                if isinstance(answer, Exception):
                    raise answer
                return answer
        what = urlsplit(url[len(API):])
        if m := re.fullmatch(r"statuses/(\w+)", what.path):
            assert method == "POST"
            self.posted.append((m.group(1), json.loads(body)))
            return 201, "{}"
        assert (method, body) == ("GET", None)
        if m := re.fullmatch(r"commits/(\w+)/pulls", what.path):
            return 200, json.dumps(self.pulls.get(m.group(1), []))
        if what.path == "actions/runs":
            self.query = parse_qs(what.query)
            runs = self.runs.pop(0) if len(self.runs) > 1 else self.runs[0]
            return 200, json.dumps({"workflow_runs": runs})
        assert re.fullmatch(r"collaborators/[^/]+/permission", what.path)
        return 200, json.dumps({"permission": self.role})

    def statuses(self):
        return [(sha, s["state"], s["description"]) for sha, s in self.posted]


@pytest.fixture
def host(monkeypatch, tmp_path):
    """A step of a run of acme/web, in a directory that is no repository."""
    host = Host()
    monkeypatch.setattr(github_host, "http_send", host.send)
    monkeypatch.setattr(git_cicd.time, "sleep", lambda s: host.asked.append(s))
    monkeypatch.chdir(tmp_path)
    for name, value in {
            "GITHUB_SERVER_URL": "https://github.com",
            "GITHUB_REPOSITORY": "acme/web", "GITHUB_RUN_ID": "50",
            "GITHUB_JOB": "decide", "GITHUB_TOKEN": TOKEN,
            "GITHUB_OUTPUT": str(tmp_path / "output")}.items():
        monkeypatch.setenv(name, value)
    return host


@pytest.fixture
def cicd(capfd):
    def run(*args):
        code = git_cicd.main(list(args))
        out, err = capfd.readouterr()
        assert TOKEN not in out + err
        return code, out, err
    return run


def fails(result, *words):
    """The command failed, saying why in one line."""
    code, _, err = result
    assert code == 1 and err.count("\n") == 1, err
    for word in words:
        assert word in err
    return True


def pull(state="open", head=SHA):
    return {"state": state, "head": {"sha": head}}


FAILURES = [
    ((403, '{"message": "Forbidden"}'),
     "github.com answered HTTP 403 (github.com said: Forbidden)"),
    ((500, "<html>\n<b>no</b>"), "github.com answered HTTP 500"),
    (github_host.PlatformError("api.github.com", None, "timed out"),
     "could not reach api.github.com: timed out")]


# ── post-status ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("trigger", ["open", "merge", "manual"])
def test_pending(host, cicd, trigger):
    code, out, err = cicd("post-status", f"--trigger={trigger}",
                          f"--head={SHA}", "--pending")
    assert (code, err) == (0, "")
    assert out == f"{CONTEXT} on {SHA}: pending (waiting for the verdict)\n"
    assert host.posted == [(SHA, {
        "state": "pending", "context": CONTEXT, "target_url": LINK,
        "description": "waiting for the verdict"})]


@pytest.mark.parametrize("job", ["decide", "verdict"])
@pytest.mark.parametrize("trigger", ["open", "merge", "manual"])
def test_each_final_state(host, cicd, tmp_path, monkeypatch, trigger, job):
    """What report wrote; a failure naming the reporting runner job when it
    wrote nothing, or did not start."""
    monkeypatch.setenv("GITHUB_JOB", job)
    file = tmp_path / "verdict.txt"
    post = ("post-status", f"--trigger={trigger}", f"--head={SHA}",
            f"--verdict={file}")
    missing = (SHA, "failure",
               NOT_RUN.format({"decide": CHECKS, "verdict": REPORT}[job]))
    assert cicd(*post)[0] == 0
    file.write_text("")
    assert cicd(*post)[0] == 0
    file.write_text("success\nPASSED - 1 of 2 jobs needed, 1 passed\n")
    assert cicd(*post)[0] == 0
    file.write_text("failure\nFAILED - failed: web:test\n")
    assert cicd(*post)[0] == 0
    assert host.statuses() == [
        missing, missing,
        (SHA, "success", "PASSED - 1 of 2 jobs needed, 1 passed"),
        (SHA, "failure", "FAILED - failed: web:test")]
    assert {s["target_url"] for _, s in host.posted} == {LINK}


def test_what_report_writes_is_what_is_posted(repo, host, cicd, tmp_path):
    file = tmp_path / "verdict.txt"
    repo.git("remote", "add", "origin", "https://github.com/acme/web")
    git_cicd.write_verdict(str(repo.path), str(file), False,
                           "FAILED - 1 of 1 job needed", ["web:test"])
    assert cicd("post-status", "--trigger=merge", f"--head={SHA}",
                f"--verdict={file}")[0] == 0
    git_cicd.write_cron_verdicts(str(repo.path), str(file), [
        (SHA, True, "PASSED - one"), (OTHER, False, "FAILED - two")])
    assert cicd("post-status", "--trigger=cron", "--decisions=unread",
                f"--verdict={file}")[0] == 0
    assert host.statuses() == [
        (SHA, "failure", "FAILED - failed: web:test; 1 of 1 job needed"),
        (SHA, "success", "PASSED - one"), (OTHER, "failure", "FAILED - two")]


@pytest.mark.parametrize("trigger", ["merge", "manual"])
def test_an_open_pull_request_owns_the_status(host, cicd, tmp_path, trigger):
    host.pulls[SHA] = [pull("closed"), pull(head=OTHER), pull()]
    post = ("post-status", f"--trigger={trigger}", f"--head={SHA}")
    owned = (f"an open pull request has {SHA} as its head: its Open run sets "
             f"the {CONTEXT} status")
    assert cicd(*post, "--pending") == (0, owned + "\n", "")
    assert cicd(*post, f"--verdict={tmp_path}/none") == (
        0, f"{owned}; this run's verdict is the {CHECKS} check\n", "")
    assert host.posted == []
    # its own run sets it, and asks nobody
    assert cicd("post-status", "--trigger=open", f"--head={SHA}",
                "--pending")[0] == 0
    assert host.asked[-1] == ("POST", f"statuses/{SHA}")
    assert len(host.posted) == 1 and len(host.asked) == 3


@pytest.mark.parametrize("pulls", [
    [], [pull("closed")], [pull(head=OTHER)]])
def test_another_pull_request_does_not(host, cicd, pulls):
    host.pulls[SHA] = pulls
    assert cicd("post-status", "--trigger=merge", f"--head={SHA}",
                "--pending")[0] == 0
    assert len(host.posted) == 1


def decisions(tmp_path, heads):
    path = tmp_path / "decisions.json"
    path.write_text(json.dumps({"jobs": [], "heads": heads}))
    return f"--decisions={path}"


def test_cron_posts_on_each_head_once(host, cicd, tmp_path):
    given = decisions(tmp_path, {"main": SHA, "dev": OTHER, "same": SHA,
                                 "gone": None})
    assert cicd("post-status", "--trigger=cron", given, "--pending")[0] == 0
    assert cicd("post-status", "--trigger=cron", given,
                f"--verdict={tmp_path}/none")[0] == 0
    waiting, not_run = "waiting for the verdict", NOT_RUN.format(CHECKS)
    assert host.statuses() == [
        (SHA, "pending", waiting), (OTHER, "pending", waiting),
        (SHA, "failure", not_run), (OTHER, "failure", not_run)]


def test_cron_asks_who_owns_each_head(host, cicd, tmp_path):
    host.pulls[SHA] = [pull()]
    file = tmp_path / "verdict.txt"
    file.write_text(f"{SHA}\tsuccess\tPASSED - one\n"
                    f"{OTHER}\tfailure\tFAILED - two\n")
    code, out, _ = cicd("post-status", "--trigger=cron",
                        decisions(tmp_path, {}), f"--verdict={file}")
    assert code == 0 and f"has {SHA} as its head" in out
    assert host.statuses() == [(OTHER, "failure", "FAILED - two")]


def test_cron_without_decisions_or_a_verdict_fails(host, cicd, tmp_path):
    for what in ("--pending", f"--verdict={tmp_path}/none"):
        assert fails(cicd("post-status", "--trigger=cron",
                          f"--decisions={tmp_path}/gone", what),
                     "cannot read the decisions in")
    # a report without a branch writes an empty file: nothing to set
    (tmp_path / "empty").write_text("")
    assert cicd("post-status", "--trigger=cron",
                f"--decisions={tmp_path}/gone",
                f"--verdict={tmp_path}/empty") == (0, "", "")
    assert host.asked == []


@pytest.mark.parametrize("answer,said", FAILURES)
@pytest.mark.parametrize("part", ["/pulls", "/statuses/"])
def test_a_request_that_fails_fails_the_step(host, cicd, tmp_path, part,
                                             answer, said):
    host.fail[part] = answer
    (tmp_path / "v").write_text("success\nPASSED\n")
    for what in ("--pending", f"--verdict={tmp_path}/v"):
        result = cicd("post-status", "--trigger=merge", f"--head={SHA}", what)
        assert fails(result, f"git-cicd post-status: {CONTEXT} was not set "
                             f"on {SHA}: {said}")
        assert result[1] == ""
    assert host.posted == []


def test_one_head_that_fails_leaves_the_others_set(host, cicd, tmp_path):
    host.fail[f"statuses/{SHA}"] = (422, '{"message": "No commit found"}')
    assert fails(cicd("post-status", "--trigger=cron", "--pending", decisions(
        tmp_path, {"main": SHA, "dev": OTHER})), SHA, "No commit found")
    assert host.statuses() == [(OTHER, "pending", "waiting for the verdict")]


@pytest.mark.parametrize("answer", [(200, "{}"), (200, "not json")])
def test_an_answer_that_is_no_listing_fails(host, cicd, answer):
    host.fail["/pulls"] = answer
    assert fails(cicd("post-status", "--trigger=merge", f"--head={SHA}",
                      "--pending"), "github.com's answer is not")
    assert host.posted == []


@pytest.mark.parametrize("args", [
    ["--pending"], ["--head=", "--pending"],
    ["--head=a", "--decisions=b", "--pending"]])
def test_the_commit_is_given_one_way(host, cicd, args):
    code, _, err = cicd("post-status", "--trigger=merge", *args)
    assert code == 2 and "--head SHA or --decisions FILE" in err


def test_a_token_in_an_answer_is_not_printed(host, cicd):
    host.fail["statuses"] = (401, json.dumps({"message": f"bad {TOKEN}"}))
    assert fails(cicd("post-status", "--trigger=open", f"--head={SHA}",
                      "--pending"), "bad ***")


# ── wait-turn ───────────────────────────────────────────────────────────────

QUEUE = {
    MERGE: True,
    ".github/workflows/git-cicd-manual.yml": True,
    MANUAL: True,
    ".github/workflows/git-cicd-manual-a_b.yml": True,
    ".github/workflows/git-cicd-manual-x/other.yml": False,
    ".github/workflows/git-cicd-manual-a.yaml": False,
    ".github/workflows/ci.yml": False,
    ".github/workflows/git-cicd-open.yml": False,
    ".github/workflows/git-cicd-cron.yml": False,
    ".github/workflows/git-cicd.yml": False,
    ".github/workflows/my-git-cicd-manual-a.yml": False,
    "other/.github/workflows/git-cicd-manual-a.yml": False,
}


def a_run(id, path=MERGE, status="queued"):
    return {"id": id, "path": path, "status": status}


def test_the_queue_is_merge_and_every_manual_workflow(host, cicd):
    host.runs = [[a_run(i, p) for i, p in enumerate(QUEUE, 1)], []]
    code, out, err = cicd("wait-turn", "--branch=main")
    assert (code, err) == (0, "")
    ids = [str(i) for i, waits in enumerate(QUEUE.values(), 1) if waits]
    assert out == ("waiting for earlier runs on this branch to finish: "
                   f"{' '.join(ids)}\n")
    assert 20 in host.asked


def test_it_waits_until_each_earlier_run_is_done(host, cicd):
    """Not for a later run, its own or a finished one."""
    rest = [a_run(50), a_run(51, MANUAL), a_run(9, status="completed")]
    host.runs = [[a_run(48, MANUAL), a_run(49, status="in_progress"), *rest],
                 [a_run(49, status="in_progress"), *rest], rest]
    code, out, _ = cicd("wait-turn", "--branch=release/1 & 2")
    waiting = "waiting for earlier runs on this branch to finish: "
    assert (code, out) == (0, f"{waiting}48 49\n{waiting}49\n")
    assert [a for a in host.asked if a == 20] == [20, 20]
    assert host.query == {"branch": ["release/1 & 2"], "per_page": ["100"]}


@pytest.mark.parametrize("answer,said", FAILURES + [
    ((200, "[]"), "the answer has no list of runs")])
def test_runs_that_cannot_be_read_fail_the_wait(host, cicd, answer, said):
    host.fail["actions/runs"] = answer
    assert fails(cicd("wait-turn", "--branch=main"), "git-cicd wait-turn: "
                 f"could not read the earlier runs on main: {said}")


# ── read-role ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("answer,role", [
    ("admin", "admin"), ("write", "write"), ("read", "read"),
    ("maintain", ""), ("none", ""), ("", ""), ("admin\nx=y", "")])
def test_each_role(host, cicd, tmp_path, monkeypatch, answer, role):
    monkeypatch.setenv("CICD_ACTOR", "bot[bot]")
    host.role = answer
    code, out, err = cicd("read-role")
    assert (code, err) == (0, "")
    assert out == f"role of bot[bot]: {role or 'none that git-cicd knows'}\n"
    assert (tmp_path / "output").read_text() == f"role={role}\n"
    assert host.asked == [("GET", "collaborators/bot%5Bbot%5D/permission")]


@pytest.mark.parametrize("answer,said", FAILURES + [
    ((200, "[]"), "github.com's answer names no permission")])
def test_a_role_that_cannot_be_read_is_not_handed_on(
        host, cicd, tmp_path, monkeypatch, answer, said):
    monkeypatch.setenv("CICD_ACTOR", "sam")
    host.fail["collaborators"] = answer
    assert fails(cicd("read-role"),
                 f"git-cicd read-role: could not read the role of sam: {said}")
    assert not (tmp_path / "output").exists()


def test_a_role_is_read_of_someone_and_handed_on_when_asked(
        host, cicd, tmp_path, monkeypatch):
    assert fails(cicd("read-role"), "CICD_ACTOR is not set")
    monkeypatch.setenv("CICD_ACTOR", "sam")
    monkeypatch.delenv("GITHUB_OUTPUT")
    assert cicd("read-role") == (0, "role of sam: admin\n", "")
    assert not (tmp_path / "output").exists()


# ── the run ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("name,value,said", [
    ("GITHUB_TOKEN", "", "GITHUB_TOKEN is not set"),
    ("GITHUB_REPOSITORY", "", "this is not a run (GITHUB_SERVER_URL, "),
    ("GITHUB_RUN_ID", "x", "this is not a run"),
    ("GITHUB_SERVER_URL", "https://forge.example",
     "no host adapter for forge.example: "),
    ("GITHUB_SERVER_URL", "nowhere",
     "the run's repository nowhere/acme/web names no host (")])
def test_outside_a_run_it_knows_nothing_is_asked(host, cicd, monkeypatch,
                                                 name, value, said):
    monkeypatch.setenv(name, value)
    monkeypatch.setenv("CICD_ACTOR", "sam")
    for args in (["post-status", "--trigger=merge", "--head=a", "--pending"],
                 ["wait-turn", "--branch=main"], ["read-role"]):
        assert fails(cicd(*args), f"git-cicd {args[0]}: {said}")
    assert host.asked == []


# ── the generated steps, as they are written ────────────────────────────────

ASKS = ("post-status", "wait-turn", "read-role")
CONFIG = {"jobs": {
    "test": {"on": ["open", "merge"], "branches": ["main"],
             "steps": ["ci/a.sh"]},
    "ship": {"on": ["open", "merge", "cron"], "cron": "0 3 * * *",
             "branches": ["main"], "steps": ["ci/a.sh"],
             "secrets": ["CICD_WRITE_TOKEN"]}}}
CONTEXTS = {"github.token": TOKEN, "github.sha": SHA,
            "github.event.pull_request.head.sha": SHA,
            "github.ref_name": "main", "github.triggering_actor": "sam"}


def test_no_template_runs_gh_or_jq():
    """Both texts of each template, comments included; tests/conftest.py says
    the same of every workflow the suite generates."""
    templates = sorted(WORKFLOW_TEMPLATES.glob("*"))
    assert len(templates) == 4
    for path in templates:
        assert not GH_OR_JQ.search(path.read_text()), path


@pytest.mark.parametrize("line", ["  gh api x", "x | jq -r .", "$(gh api)",
                                  "if ! gh api x; then", "`jq`"])
def test_the_scan_finds_a_command(line):
    assert GH_OR_JQ.search(line)
    assert not GH_OR_JQ.search("gh-pages high docs/gh.md")


@pytest.mark.parametrize("mode", ["single", "per-job"])
def test_each_generated_step_does_what_it_says(repo, host, cicd, tmp_path,
                                               monkeypatch, mode):
    """Every step that asks something of the host is one line; run as it is
    written, with its own env, it is taken by the tool and answered."""
    repo.install_tool()
    repo.script("ci/a.sh")
    repo.config(dict(CONFIG, runner_jobs=mode))
    assert repo.run("generate").returncode == 0
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path / "temp"))
    for folder in ("", "artifacts/git-cicd-shared"):
        path = tmp_path / "temp" / "git-cicd" / folder
        path.mkdir(parents=True, exist_ok=True)
        decisions(path, {"main": SHA})
    seen = {}
    for path in sorted((repo.path / ".github" / "workflows").iterdir()):
        for job, body in yaml.safe_load(path.read_text())["jobs"].items():
            for step in body["steps"]:
                if not any(f" {a}" in step.get("run", "") for a in ASKS):
                    continue
                assert "\n" not in step["run"]
                with monkeypatch.context() as m:
                    m.setenv("GITHUB_JOB", job)
                    m.delenv("GITHUB_TOKEN")   # only what the step is given
                    for name, value in step["env"].items():
                        m.setenv(name, CONTEXTS[value[4:-3]])
                    argv = [os.path.expandvars(a)
                            for a in shlex.split(step["run"])]
                    assert argv[:2] == ["python3",
                                        ".vendored/pkg/git-cicd/git-cicd"]
                    host.posted.clear()
                    assert cicd(*argv[2:])[0] == 0, step
                seen.setdefault(path.name, []).append(
                    (job, step["name"], [s for _, s, _ in host.statuses()]))
    pending = ("decide", "Mark the verdict pending", ["pending"])
    wait = ("decide", "Wait for earlier runs on this branch to finish", [])
    role = ("decide", "Read the starter's role", [])
    final = [("decide", "Post the verdict", ["failure"]),
             ("verdict", "Post the verdict", ["failure"])]
    manual = [pending, wait, role, *final]
    assert seen == {
        "git-cicd-open.yml": [pending, *final],
        "git-cicd-merge.yml": [pending, wait, *final],
        "git-cicd-cron.yml": [pending, *final],
        "git-cicd-manual-ship.yml": manual,
        # one runner job, unless each job has its own
        "git-cicd-manual-test.yml": manual if mode == "per-job"
        else manual[:-1]}
