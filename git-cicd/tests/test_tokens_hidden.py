"""No token in what git-cicd prints, raises or writes: a made-up one goes
through each place that shows what git, a job, a host or an adapter said, or an
address, in each form it could have there."""

import base64
import json
import subprocess
import sys
import types
import urllib.parse
import urllib.request

import pytest

from tests.conftest import git_cicd, github_facts, github_host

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

# What git-cicd's own askpass script and another secret add.
READ = "another/made+up=token-98765"
SAID = "\n".join([*FORMS.values(), READ,
                  base64.b64encode(f"git-cicd:{READ}".encode()).decode()])
LEFT = [left.lower() for token in (TOKEN, READ) for left in (
    token, urllib.parse.quote(token, safe=""),
    *(base64.b64encode(f"{user}:{token}".encode()).decode()
      for user in ("x-access-token", "git-cicd")))] + ["0123456789", "98765"]


def clean(*texts):
    """None of the forms is in the texts, and something was hidden."""
    text = "\n".join(map(str, texts))
    assert not [left for left in LEFT if left in text.lower()], text
    assert "***" in text
    return text


@pytest.fixture(autouse=True)
def tokens(repo, monkeypatch):    # after repo, which removes them
    monkeypatch.setenv("CICD_WRITE_TOKEN", TOKEN)
    monkeypatch.setenv("CICD_READ_TOKEN", READ)


@pytest.fixture
def git_fails(monkeypatch):
    """Every git command that `failing` names fails, saying the tokens."""
    real, failing = subprocess.run, []

    def run(cmd, *args, **kwargs):
        if cmd[0] == "git" and any(word in cmd for word in failing):
            said = SAID if kwargs.get("text") else SAID.encode()
            return subprocess.CompletedProcess(cmd, 1, said[:0], said)
        return real(cmd, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", run)
    return failing


@pytest.mark.parametrize("variable", ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN",
                                      "GITHUB_TOKEN"])
def test_every_secret_a_run_holds_is_hidden(variable, monkeypatch):
    for name in ("CICD_WRITE_TOKEN", "CICD_READ_TOKEN"):
        monkeypatch.delenv(name)
    monkeypatch.setenv(variable, TOKEN)
    clean(git_cicd.hide("\n".join(FORMS.values())))


def test_the_token_of_the_hosts_command_line_is_hidden(monkeypatch):
    """git-cicd did not know its name until 0.30.1; the other tools did."""
    monkeypatch.setenv("GH_TOKEN", "a-made-up-shell-token")
    assert git_cicd.hide("said a-made-up-shell-token") == "said ***"


OWN_NAME = "PACKAGES_WRITE_TOKEN"


@pytest.mark.parametrize("config", [
    {"jobs": {"t": {"secrets": [OWN_NAME]}}},
    {"jobs": {}, "include": [{"path": "x", "jobs": {
        "t": {"secrets": [OWN_NAME]}}}]}], ids=["job", "limit"])
@pytest.mark.parametrize("command", ["read-role", "validate"])
def test_a_secret_of_the_repositorys_own_name_is_hidden(repo, config, command):
    """Whatever the command: one that reads no config, and one that refuses
    the config that declares it."""
    repo.config(config)
    repo.script("ci/x.sh")
    said = repo.run(command, "--config", f"no-such/{TOKEN}") \
        if command == "validate" else repo.run(command)
    assert said.returncode    # neither gets far
    env = {OWN_NAME: TOKEN, "GITHUB_SERVER_URL": f"nowhere/{TOKEN}",
           "GITHUB_REPOSITORY": "o/r", "GITHUB_RUN_ID": "7",
           "GITHUB_JOB": "j", "GITHUB_TOKEN": "another-token",
           "CICD_ACTOR": "sam", "CICD_WRITE_TOKEN": READ}
    args = ["--config", f"no-such/{TOKEN}"] if command == "validate" else []
    result = repo.run(command, *args, env=env)
    clean(result.stdout, result.stderr)


def test_a_declared_secret_in_a_jobs_output_is_hidden(repo, tmp_path):
    repo.write("said.txt", "\n".join(FORMS.values()) + "\n")
    repo.script("ci/a.sh", "cat said.txt >&2\nexit 3\n")
    repo.config({"jobs": {"t": {
        "on": ["open"], "branches": ["**"], "secrets": [OWN_NAME],
        "steps": ["ci/a.sh"]}}})
    head = repo.commit("base")
    out = tmp_path / "result.json"
    result = repo.run(
        "run-job", "t", "--trigger=open", "--target=main", "--source=main",
        f"--base={head}", f"--head={head}", f"--result={out}",
        env={OWN_NAME: TOKEN})
    assert result.returncode == 1
    clean(result.stdout, result.stderr)
    clean(out.read_text())


def test_an_adapter_that_cannot_be_loaded_leaves_the_others(monkeypatch):
    for kind in ("runner", "host"):
        adapters = git_cicd.ADAPTERS[kind]
        names = [*adapters.names(), "broken"]
        monkeypatch.setattr(adapters, "names", lambda names=names: names)
    clean(git_cicd.hide(SAID))


# ── A job's output ─────────────────────────────────────────────────────────

def test_a_jobs_output_in_the_log_and_the_result(repo, tmp_path):
    repo.write("said.txt", SAID + "\n")
    repo.script("ci/setup.sh", "cat said.txt\n")
    repo.script("ci/a.sh", "cat said.txt >&2\nexit 3\n")
    repo.config({"jobs": {"t": {
        "on": ["open"], "branches": ["**"], "setup": "ci/setup.sh",
        "secrets": ["CICD_WRITE_TOKEN"], "steps": ["ci/a.sh"]}}})
    head = repo.commit("base")
    out = tmp_path / "result.json"
    result = repo.run(
        "run-job", "t", "--trigger=open", "--target=main", "--source=main",
        f"--base={head}", f"--head={head}", "--setup", f"--result={out}",
        env={"CICD_WRITE_TOKEN": TOKEN, "CICD_READ_TOKEN": READ})
    assert result.returncode == 1
    clean(result.stdout, result.stderr)
    clean(out.read_text())
    assert result.stdout.count("Authorization: Basic ***") == 2


def test_bytes_that_are_no_text_are_written_as_they_are(repo, capfdbinary):
    repo.write("x", "")
    (repo.path / "x").write_bytes(b"\xff\xfe raw\r\n" + TOKEN.encode())
    code, _, _, lines = git_cicd._run_script(["cat", "x"], str(repo.path),
                                             None, "x")
    assert code == 0 and lines == ["\ufffd\ufffd raw", "***"]
    assert b"\xff\xfe raw\r\n***" in capfdbinary.readouterr().out


def test_a_worktree_that_cannot_be_made(repo, git_fails):
    git_fails.append("worktree")
    result = git_cicd._run_in_worktree(
        str(repo.path), "t", {"trigger": "cron", "target": "main",
                              "head": "a" * 40}, False, "unused")
    clean(result["error"])


def test_a_job_that_cannot_be_started(repo, monkeypatch, capsys, tmp_path):
    def run_job(*args, **kwargs):
        raise git_cicd.UsageError(SAID)
    monkeypatch.setattr(git_cicd, "run_job", run_job)
    monkeypatch.setattr(git_cicd, "shared_runs", lambda config, decision: [
        ("t", "t", {"trigger": "open", "target": "main", "head": head})])
    head = repo.commit("init")
    git_cicd.run_jobs({"jobs": {}}, str(repo.path), {}, str(tmp_path / "out"))
    clean(capsys.readouterr().out)
    clean((tmp_path / "out/git-cicd-result-t/result.json").read_text())


# ── git's messages ─────────────────────────────────────────────────────────

def test_a_diff_and_a_listing_that_fail(repo, git_fails):
    sha = repo.commit("init")
    git_fails += ["diff", "ls-files"]
    files, why = git_cicd.changed_files(str(repo.path), sha, sha)
    assert files is None and "git diff failed: ***" in clean(why)
    with pytest.raises(git_cicd.ConfigError) as e:
        git_cicd.tracked_files(str(repo.path))
    clean(e.value)


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("this_repo", [True, False])
def test_the_default_branch_cannot_be_read(repo, monkeypatch, form, this_repo):
    monkeypatch.setattr(subprocess, "run", lambda cmd, **_:
                        subprocess.CompletedProcess(
                            cmd, 128, "", f"fatal: {FORMS[form]}\n"))
    with pytest.raises(git_cicd.StartError) as e:
        git_cicd.default_branch(
            str(repo.path), f"https://me:{TOKEN}@github.com/o/r", this_repo,
            TOKEN, github_host.ADAPTER["credentials"])
    assert not [left for left in LEFT if left in str(e.value).lower()]
    assert "fatal: " in str(e.value)


@pytest.mark.parametrize("error", ["ConfigError", "UsageError", "RunError"])
def test_an_error_that_ends_a_command(monkeypatch, capsys, error):
    def fails():
        given = [SAID] if error == "ConfigError" else SAID
        raise getattr(git_cicd, error)(given)
    monkeypatch.setattr(git_cicd, "repo_root", fails)
    assert git_cicd.main(["validate"]) in (1, 2)
    clean(capsys.readouterr().err)


@pytest.mark.parametrize("trigger", ["open", "cron"])
@pytest.mark.parametrize("form", FORMS)
def test_the_verdict_on_a_config_that_is_wrong(repo, monkeypatch, capsys,
                                               trigger, form):
    """The commit status holds the config's errors, cut at 140 characters; it
    is written to a file by one command, and posted and printed by another."""
    repo.git("remote", "add", "origin", "https://github.com/o/r")
    head = repo.commit("init")
    decisions, verdict = repo.path / "decisions", repo.path / "verdict"
    decisions.write_text(json.dumps(
        {"heads": {"main": head}, "jobs": []}))
    given = ["--decisions", str(decisions)] if trigger == "cron" else \
        ["--head", head]
    posted = []
    monkeypatch.setattr(git_cicd, "current_run", lambda root: (
        {"job": "report", "link": "l"},
        {**github_host.ADAPTER,
         "has_request": lambda *args: (False, None),
         "set_status": lambda *args: posted.append(args[4])},
        "o/r", ("GITHUB_TOKEN", "t")))
    for before in range(0, 130, 13):
        # an unknown field: its name is in the error
        repo.config({"jobs": {}, "x" * before + FORMS[form]: 1})
        assert git_cicd.main([
            "report", f"--trigger={trigger}", f"--decisions={decisions}",
            f"--results={repo.path}", f"--verdict-out={verdict}"]) == 2
        said = verdict.read_text()
        assert git_cicd.main(["post-status", f"--trigger={trigger}", *given,
                              f"--verdict={verdict}"]) == 0
        said += "".join(capsys.readouterr()) + posted[-1]
        assert "the config is invalid" in posted[-1]
        for left in (TOKEN[:7], BASIC[:26], FORMS["percent"][:9]):
            assert left.lower() not in said.lower(), said


def test_a_status_is_posted_without_it(monkeypatch, capsys):
    posted = []
    monkeypatch.setattr(git_cicd, "current_run", lambda root: (
        {"job": "report", "link": "l"},
        {"status": None, "set_status": lambda *args: posted.append(args[4])},
        "o/r", ("GITHUB_TOKEN", TOKEN)))
    monkeypatch.setattr(git_cicd, "statuses_to_post",
                        lambda *args: [("a" * 40, "failure", SAID)])
    assert git_cicd.main(["post-status", "--trigger=open", "--head=a",
                          "--verdict=v"]) == 0
    clean(*posted)
    clean(capsys.readouterr().out)


# ── What a host says ───────────────────────────────────────────────────────

def start(capsys, *args):
    code = git_cicd.main(["start", "job", "--repo",
                          "https://github.com/o/r", "--branch", "main", *args])
    return code, "".join(capsys.readouterr())


@pytest.mark.parametrize("repo_url", [
    f"https://me:{TOKEN}@github.com/o/r",       # its / hides the host
    f"https://{TOKEN}@forge.example/o/r", f"{TOKEN}/r",
    f"https://me:{FORMS['percent']}@forge.example/o/r",
    f"https://{FORMS['percent']}@forge.example/o/r",
    f"https://me:{BASIC}@forge.example/o/r", f"me/{BASIC}@forge.example",
    f"{FORMS['percent']}@forge.example:o/r",
    f"https://forge.example/{TOKEN}/r", f"{BASIC}@forge.example:o/r"])
def test_an_address_start_refuses(repo, capsys, repo_url):
    """One that names no host, or a host without an adapter."""
    for given in (["--repo", repo_url], []):
        if not given:
            repo.git("remote", "add", "origin", repo_url)
        assert git_cicd.main(["start", "job", *given]) == 1
        said = "".join(capsys.readouterr())
        assert "names no host" in said or "cannot start a run in" in said
        assert not [left for left in LEFT if left in said.lower()], said
    assert not [left for left in LEFT if left in git_cicd.facts_file(
        f"{TOKEN}/r").reason.lower()]


def test_an_error_is_made_without_it():
    for error in (git_cicd.StartError, git_cicd.RunError):
        clean(error(SAID))


@pytest.mark.parametrize("status", [401, 403, 404, 422, 500])
def test_a_refused_start(monkeypatch, capsys, status):
    monkeypatch.setattr(github_host, "http_send", lambda *a, **k: (
        status, json.dumps({"message": SAID})))
    code, said = start(capsys)
    assert code == 1
    clean(said)


def test_a_start_whose_link_holds_a_token(monkeypatch, capsys):
    monkeypatch.setattr(github_host, "http_send", lambda *a, **k: (
        200, json.dumps({"html_url": f"https://h/{FORMS['percent']}"})))
    code, said = start(capsys)
    assert code == 0 and "https://h/***" in clean(said)


def test_no_part_of_a_token_is_left_by_a_cut(monkeypatch, capsys):
    """An answer that is not JSON is cut at 200 characters: in the token."""
    monkeypatch.setattr(github_host, "http_send", lambda *a, **k: (
        500, "x" * 190 + TOKEN))
    code, said = start(capsys)
    assert code == 1 and TOKEN[:5] not in clean(said)
    client = github_facts.GitHub("https://github.com/o/r", ("NAME", TOKEN),
                                None)
    assert TOKEN[:5] not in client.said("x" * 195 + TOKEN)
    clean(client.said(FORMS["basic"]))


def test_a_token_that_is_no_header(monkeypatch, capsys):
    """With a newline at its end, as a secret is easily stored, Python's
    client refuses the header with a message that quotes it."""
    monkeypatch.setenv("CICD_WRITE_TOKEN", TOKEN + "\n")

    def urlopen(req, timeout):
        raise ValueError(f"Invalid header value "
                         f"{req.get_header('Authorization').encode()!r}")
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    code, said = start(capsys)
    assert code == 1
    assert "could not reach api.github.com: Invalid header value" in clean(said)


def test_an_error_of_a_run(monkeypatch, capsys):
    host = {"role": lambda *args: (None, SAID)}
    monkeypatch.setenv("CICD_ACTOR", "sam")
    monkeypatch.setattr(git_cicd, "current_run", lambda root: (
        {}, host, "o/r", ("GITHUB_TOKEN", TOKEN)))
    assert git_cicd.main(["read-role"]) == 1
    clean(capsys.readouterr().err)


# ── The workspace's report ─────────────────────────────────────────────────

URL = f"https://me:{READ}@forge.example/o/r"


@pytest.fixture
def workspace(tmp_path):
    path = tmp_path / "workspace.json"
    path.write_text(json.dumps({
        "format": 1, "repositories": {"r": {"url": URL}},
        "requirements": ["*.json"], "policy": [
            {"fact": "site.served", "is": True, "why": f"w {SAID}"}]}))
    return ["--file", str(path)]


@pytest.mark.parametrize("as_json", [[], ["--json"]])
def test_a_repository_that_cannot_be_fetched(workspace, monkeypatch, capsys,
                                             as_json):
    real = subprocess.run

    def run(cmd, **kwargs):
        if "fetch" in cmd:
            return subprocess.CompletedProcess(cmd, 128, b"", SAID.encode())
        return real(cmd, **kwargs)
    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(git_cicd.FetchError) as e:
        git_cicd.Fetched(URL)
    clean(e.value)
    git_cicd.main(["workspace", "check", *workspace, *as_json])
    clean(*capsys.readouterr())


def test_a_fact_that_cannot_be_read(monkeypatch):
    repository = types.SimpleNamespace(url=URL)

    def fails(*args):
        raise RuntimeError(SAID)
    for read in (fails, lambda *args: (None, SAID)):
        clean(git_cicd.read_fact({"read_fact": read}, repository,
                                 "site.served", None).reason)
    assert READ not in git_cicd.facts_file(URL).reason


def test_a_note_and_a_workspace_file_that_is_wrong(workspace, monkeypatch,
                                                   capsys, tmp_path):
    monkeypatch.setattr(git_cicd, "policy_notes", lambda policy: [SAID])
    monkeypatch.setattr(git_cicd, "check_repository", lambda policy, repo, root:
                        git_cicd.RepositoryReport(repo, [], [SAID], [SAID]))
    git_cicd.main(["workspace", "check", *workspace])
    clean(capsys.readouterr().out)
    (tmp_path / "workspace.json").write_text(json.dumps({SAID: 1}))
    for as_json in ([], ["--json"]):
        assert git_cicd.main(["workspace", "check", *workspace,
                              *as_json]) == 2
        clean(*capsys.readouterr())


def test_the_workspaces_list(workspace, capsys):
    git_cicd.main(["workspace", "list", *workspace])
    assert capsys.readouterr().out == "r https://forge.example/o/r\n"
    git_cicd.main(["workspace", "list", *workspace, "--json"])
    # another program fetches it: of the address only the token goes
    assert json.loads(clean(capsys.readouterr().out)) == {
        "r": {"url": "https://me:***@forge.example/o/r"}}


@pytest.mark.parametrize("form", FORMS)
def test_an_argument_that_is_not_known(repo, form):
    """argparse's own line, which git-cicd does not word."""
    result = subprocess.run(
        [sys.executable, git_cicd.__file__, "start", "job", FORMS[form]],
        cwd=repo.path, capture_output=True, text=True)
    assert result.returncode == 2
    assert "unrecognized arguments: " in result.stderr
    said = (result.stdout + result.stderr).lower()
    assert not [left for left in LEFT if left in said], said


def test_the_list_other_programs_read(workspace):
    """Run as a program: an address keeps its credentials with --json, and a
    token of this process is hidden there too."""
    listed = {}
    for flags in ((), ("--json",)):
        listed[flags] = subprocess.run(
            [sys.executable, git_cicd.__file__, "workspace", "list",
             *workspace, *flags], capture_output=True, text=True, check=True)
    assert listed[()].stdout == "r https://forge.example/o/r\n"
    assert json.loads(listed[("--json",)].stdout) == {
        "r": {"url": "https://me:***@forge.example/o/r"}}


def test_the_runs_page():
    row = {"name": "j", "display": "j", "state": git_cicd.FAILED,
           "blocking": True, "seconds": 1, "detail": SAID, "children": [],
           "setup_skipped": False, "output": SAID.split("\n")}
    clean(git_cicd.format_markdown([row], f"FAILED - {SAID}", SAID,
                                   header=SAID, notes=[SAID]))
