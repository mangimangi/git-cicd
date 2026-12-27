"""Tests for a secret of the repository's own name, and for what a job had
before it, `permissions`: which names are refused, what the run's own token may
do, the runner job of its own in the generated workflows, decide's outputs,
verify. What a script is given is in test_run.py and test_check.py, what is
hidden in test_tokens_hidden.py."""

import json
import re

import pytest

from tests.conftest import git_cicd, github_actions
from tests.test_workflow import TOOL, bare

MERGE = ".github/workflows/git-cicd-merge.yml"
CRON = ".github/workflows/git-cicd-cron.yml"
MANUAL = ".github/workflows/git-cicd-manual-publish.yml"
OPEN = ".github/workflows/git-cicd-open.yml"


@pytest.fixture
def tool_repo(repo):
    repo.script("ci/a.sh")
    repo.install_tool()
    return repo


def job(**fields):
    base = {"on": ["merge"], "branches": ["main"], "steps": ["ci/a.sh"]}
    base.update(fields)
    return base


def refused(repo, jobs, *expected):
    repo.config({"jobs": jobs})
    result = repo.run("validate")
    assert result.returncode == 2, result.stdout + result.stderr
    for text in expected:
        assert text in result.stderr, result.stderr


def load(repo, jobs):
    repo.config({"jobs": jobs})
    return git_cicd.load_config(str(repo.path))


def job_block(text, job_id):
    """The lines of one job of a workflow (from `  <id>:` to the next)."""
    m = re.search(rf"(?ms)^  {re.escape(job_id)}:\n(.*?)(?=^  \S|\Z)", text)
    assert m, job_id
    return m.group(1)


def permissions_of(block):
    m = re.search(r"(?m)^    permissions:\n((?:      .*\n)+)", block)
    if not m:
        return None
    return dict(line.strip().split(": ", 1)
                for line in m.group(1).splitlines())


# ── validate ────────────────────────────────────────────────────────────────

OWN = "PACKAGES_WRITE_TOKEN"


@pytest.mark.parametrize("name", [OWN, "X", "NPM_TOKEN_2", "GIT_TOKEN",
                                  "PYTHON_INDEX_TOKEN", "GITHUBTOKEN"])
def test_a_job_and_a_limit_take_a_name_of_the_repositorys_own(tool_repo, name):
    tool_repo.write("shared/jobs.json", json.dumps({"jobs": {
        "inc": job(secrets=[name])}}))
    tool_repo.config({"jobs": {"r": job(secrets=[name])}, "include": [
        {"path": "shared/jobs.json", "jobs": {"inc": {"secrets": [name]}}}]})
    config = git_cicd.load_config(str(tool_repo.path))
    assert [j["secrets"] for j in config["jobs"].values()] == [[name]] * 2
    assert config["secrets"] == sorted({*git_cicd.TOOL_SECRETS, name})


TOOLS = "names that start with CICD_ are the tools' own"
HOSTS = "the host's command line reads this variable for itself"
MACHINES = "the machine's programs read this variable"


@pytest.mark.parametrize("name,why", [
    # what a step is given, a manual run's values, and any other of the tools'
    *((name, TOOLS) for name in (
        "CICD_JOB", "CICD_HEAD", "CICD_INPUT_CHANNEL", "CICD_MANUAL_FORM",
        "CICD_ACTOR_ROLE", "CICD_NEW")),
    *((name, HOSTS) for name in ("GH_TOKEN", "GH_HOST")),
    *((name, MACHINES) for name in ("PATH", "HOME", "LD_PRELOAD",
                                    "PYTHONPATH", "BASH_ENV", "GIT_DIR")),
])
def test_a_name_with_a_meaning_already_is_refused(tool_repo, name, why):
    """In a job and in an include line's limit."""
    refused(tool_repo, {"r": job(secrets=[name])},
            f"job r: secrets: {name!r} cannot name a secret: {why}")
    tool_repo.write("shared/jobs.json", json.dumps({"jobs": {"r": job()}}))
    tool_repo.config({"jobs": {}, "include": [
        {"path": "shared/jobs.json", "jobs": {"r": {"secrets": [name]}}}]})
    result = tool_repo.run("validate")
    assert result.returncode == 2
    assert f"job r: the limit's secrets: {name!r} cannot name a secret: " \
        f"{why}" in result.stderr


@pytest.mark.parametrize("name", ["npm_token", "_X", "2X", "A-B", "", "X\n",
                                  "${{ x }}"])
def test_a_name_no_variable_has_is_refused(tool_repo, name):
    refused(tool_repo, {"r": job(secrets=[name])}, "config: jobs.r.secrets[0]"
            ": expected text that matches ^[A-Z][A-Z0-9_]*$ (A secret), got "
            + json.dumps(name))


RUNNERS = ["CI", "GITHUB_TOKEN", "GITHUB_SHA", "RUNNER_TEMP",
           "ACTIONS_STEP_DEBUG", "BASE", "BRANCH", "HEAD_SHA", "SOURCE",
           "TARGET"]


@pytest.mark.parametrize("name", RUNNERS)
def test_a_name_of_the_runners_is_refused_by_its_adapter(tool_repo, name):
    said = f"job r: secret {name}: GitHub Actions or a step of the " \
        "generated workflows sets this name itself"
    refused(tool_repo, {"r": job(secrets=[name])}, said)
    # a taken job's too, whatever its line allows
    tool_repo.write("shared/jobs.json", json.dumps({"jobs": {
        "r": job(secrets=[name])}}))
    tool_repo.config({"jobs": {}, "include": [
        {"path": "shared/jobs.json", "jobs": {"r": {"secrets": [name]}}}]})
    result = tool_repo.run("validate")
    # the line's own refusal comes first for a name that the host reads too
    assert (said if name != "GITHUB_TOKEN" else HOSTS) in result.stderr


def test_the_limit_names_what_the_steps_set():
    """Its text, which is a reader's, has every variable of the step that runs
    a job but the tools' and the runner's."""
    said = set(re.findall(r"`([A-Z_]+)`", github_actions.secret_limit.__doc__))
    taken = {name for trigger in github_actions.GENERATED_TRIGGERS
             for name in github_actions.STEP_NAME_RE.findall(
                 github_actions.RUN_JOB_RE.search(
                     github_actions.template_text(trigger))[0])}
    assert {n for n in taken if not n.startswith(("CICD_", "GITHUB_"))} \
        == said - {"CI"} == set(RUNNERS[5:])


def test_what_every_script_is_given_can_be_no_secret(tool_repo):
    """What script_env sets, whatever it comes to set."""
    facts = dict.fromkeys(("trigger", "target", "source", "base", "head"), "x")
    given = {name for name, value in git_cicd.script_env(
        "j", facts, "x", {"a": "x"}).items()
        if value in ("x", "j") and name.startswith("CICD_")}
    assert len(given) == 8
    for name in given:
        assert git_cicd._check_secrets([name], "here"), name


def test_a_limit_bounds_a_secret_of_its_own_name(tool_repo):
    tool_repo.write("shared/jobs.json", json.dumps({"jobs": {
        "inc": job(secrets=[OWN])}}))
    for limit, allowed in (({}, "none"), ({"secrets": ["CICD_READ_TOKEN"]},
                                          "CICD_READ_TOKEN")):
        tool_repo.config({"jobs": {}, "include": [
            {"path": "shared/jobs.json", "jobs": {"inc": limit}}]})
        result = tool_repo.run("validate")
        assert result.returncode == 2
        assert (f"job inc: secret {OWN} is not in the include line's limit "
                f"(allowed: {allowed})") in result.stderr


def test_a_local_check_gives_it_to_the_job_that_declares_it(tool_repo,
                                                            tmp_path):
    """Set, unset, and unset where the job can do without it."""
    log = tmp_path / "log"
    tool_repo.script("ci/a.sh", f'echo "$CICD_JOB ${{{OWN}-unset}}" >> '
                     f'{log}\n')
    declares = job(on=["open"], secrets=[OWN])
    tool_repo.config({"jobs": {
        "with": declares, "without": job(on=["open"]),
        "optional": dict(declares, secrets_optional_locally=[OWN])}})
    base = tool_repo.commit("base")
    assert tool_repo.run("generate").returncode == 0
    said = {}
    for value in ("a-made-up-value", ""):
        log.write_text("")
        result = tool_repo.run("check", "--target=main", f"--base={base}",
                               "--force", env={OWN: value})
        assert result.returncode == 0, result.stdout + result.stderr
        assert "a-made-up-value" not in result.stdout + result.stderr
        said[value] = log.read_text().splitlines()
    assert said == {
        "a-made-up-value": ["with a-made-up-value", "without unset",
                            "optional a-made-up-value"],
        "": ["without unset", "optional unset"]}
    assert f"not run locally (declared secret {OWN} is not set)" in \
        result.stdout


@pytest.mark.parametrize("data", [
    None, [], {"jobs": []}, {"jobs": {"a": 1, "b": {"secrets": "X"}}},
    {"include": {}}, {"include": [1, {"jobs": []}, {"jobs": {"a": None}}]},
    {"jobs": {"a": {"secrets": [1, "no name"]}}}])
def test_a_config_that_is_none_declares_the_tools_secrets(data):
    assert git_cicd.declared_secrets(data) == sorted(git_cicd.TOOL_SECRETS)


def test_permissions_is_an_unknown_field(tool_repo):
    refused(tool_repo, {"r": job(permissions={"packages": "write"})},
            "config: jobs.r: unknown field permissions ")


# ── the run's own token ─────────────────────────────────────────────────────

def test_each_right_of_the_runs_token_is_needed_and_has_a_reason():
    """A right is in the table once, with a reason, and some runner job needs
    it; no template writes one itself."""
    rights = [right for right, *_ in github_actions.TOKEN_RIGHTS]
    assert len(set(rights)) == len(rights)
    for right, level, step, why in github_actions.TOKEN_RIGHTS:
        assert level in ("read", "write") and why.strip()
        assert any(re.search(step, github_actions.template_text(trigger))
                   for trigger in github_actions.GENERATED_TRIGGERS), right
    for trigger in github_actions.GENERATED_TRIGGERS:
        assert not re.search(r"(?m)^ *[a-z-]+: (read|write)$",
                             github_actions.template_text(trigger))


@pytest.mark.parametrize("trigger,first,last", [
    ("open", "contents statuses", "contents statuses"),
    ("merge", "contents pull-requests statuses actions",
     "contents pull-requests statuses"),
    ("cron", "contents pull-requests statuses",
     "contents pull-requests statuses"),
    ("manual", "contents pull-requests statuses actions",
     "contents pull-requests statuses")])
def test_a_runner_job_has_the_rights_of_its_steps(tool_repo, trigger, first,
                                                  last):
    """Only a status is written, and where a job with secrets runs the token
    reads the repository and nothing else."""
    config = load(tool_repo, {"r": job(
        on=["open", "merge", "cron"], cron="0 3 * * *", secrets=[OWN])})
    text, = [t for p, t in git_cicd.render_workflows(config, TOOL).items()
             if trigger in p]
    levels = {"statuses": "write"}
    for name, rights in (("decide", first), ("run-r", "contents"),
                         ("verdict", last)):
        assert permissions_of(job_block(text, name)) == {
            right: levels.get(right, "read") for right in rights.split()}


# ── the jobs of their own ───────────────────────────────────────────────────

def test_each_group_of_secrets_has_its_own_runner_job(tool_repo):
    config = load(tool_repo, {
        "a": job(secrets=[OWN]),
        "plain": job(),
        "c": job(secrets=["ISSUES_TOKEN"]),
        "s": job(secrets=["CICD_WRITE_TOKEN"]),
    })
    assert github_actions.own_runner_jobs(config, "merge") == ["a", "c", "s"]


def test_own_runner_jobs_only_hold_jobs_of_the_trigger(tool_repo):
    config = load(tool_repo, {
        "m": job(secrets=[OWN], manual=False),
        "o": job(on=["open"], secrets=[OWN]),
    })
    assert github_actions.own_runner_jobs(config, "merge") == ["m"]
    assert github_actions.own_runner_jobs(config, "manual") == ["o"]
    assert github_actions.own_runner_jobs(config, "open") == ["o"]
    assert github_actions.own_runner_jobs(config, "cron") == []


# ── generate ────────────────────────────────────────────────────────────────

SIBLINGS = {
    "publish": job(on=["merge", "cron"], cron="0 3 * * *",
                   secrets=[OWN]),
    "release": job(on=["merge", "cron"], cron="0 3 * * *"),
}


def generated(repo, jobs):
    repo.config({"jobs": jobs})
    result = repo.run("generate")
    assert result.returncode == 0, result.stderr
    return {p: (repo.path / p).read_text() for p in (OPEN, MERGE, CRON,
                                                     MANUAL)
            if (repo.path / p).exists()}


@pytest.mark.parametrize("path", [MERGE, CRON, MANUAL])
def test_a_declared_secret_and_a_sibling_without(tool_repo, path):
    """On every trigger, by hand and on a schedule too."""
    text = generated(tool_repo, SIBLINGS)[path]
    own = job_block(text, "run-publish")
    assert f"          {OWN}: ${{{{ secrets.{OWN} }}}}\n" in own
    assert text.count("secrets.") == 1
    assert "    name: \"Publish / repo:publish\"\n" in own
    assert "    if: contains(needs.decide.outputs.own, '\"publish\"')\n" \
        in own
    assert "run-job publish " in own
    # the sibling holds nothing: no runner job of its own, it runs in decide
    assert "run-release" not in text
    assert "    needs: [decide, run-publish]\n" in text
    assert "run-jobs" in job_block(text, "decide")


def test_an_open_job_of_its_own(tool_repo):
    text = generated(tool_repo, {
        "contract": job(on=["open"], branches=["**"], secrets=[OWN]),
        "unit": job(on=["open"], branches=["**"])})[OPEN]
    own = job_block(text, "run-contract")
    assert f"secrets.{OWN}" in own
    assert "run-unit" not in text
    # the job keeps the concurrency group of its pull request and job
    assert "group: git-cicd-open-${{ github.event.pull_request.number }}-" \
        "contract\n" in own


def test_no_declarations_generate_the_template_without_its_own_jobs(
        tool_repo):
    files = generated(tool_repo, {"release": job(manual=True),
                                  "plain": job(on=["open"])})
    from tests.test_workflow import TEMPLATES
    for path, text in files.items():
        trigger = re.search(r"git-cicd-(\w+)\.yml", path).group(1)
        template = (TEMPLATES / f"{trigger}.yml").read_text()
        if trigger == "manual":
            continue  # the form varies
        # plain, the one open job, names main: the Open filter
        assert text == bare(template, open_branches=(
            "    branches: ['main']\n")), path
        assert not re.search(r"(?m)^  (run|verdict)", text), path


def test_jobs_of_their_own_render_in_config_order(tool_repo):
    text = generated(tool_repo, {
        "i": job(secrets=["ISSUES_TOKEN"]),
        "p": job(secrets=[OWN]),
        "q": job(secrets=[OWN, "CICD_READ_TOKEN"])})[MERGE]
    assert text.index("\n  run-i:\n") < text.index("\n  run-p:\n") < \
        text.index("\n  run-q:\n") < text.index("\n  verdict:\n")
    assert "    needs: [decide, run-i, run-p, run-q]\n" in text


def test_a_template_without_a_run_job_gets_no_job_of_its_own(tool_repo):
    config = load(tool_repo, SIBLINGS)
    assert github_actions.render_workflow(config, TOOL, "x\n", "merge",
                                          "+".join) == "x\n"
    assert github_actions.own_jobs_block(config, "x\n", "merge",
                                         "+".join) == ""


# ── decide ──────────────────────────────────────────────────────────────────

def outputs(path):
    return dict(line.split("=", 1) for line in
                path.read_text().splitlines())


def test_decide_names_the_needed_jobs_of_their_own(tool_repo, tmp_path):
    tool_repo.config({"jobs": {
        "publish": job(secrets=[OWN]),
        "release": job(),
        "idle": job(secrets=["ISSUES_TOKEN"], branches=["dev"]),
    }})
    base = tool_repo.commit("base")
    tool_repo.write("src/x", "x\n")
    head = tool_repo.commit("change")
    out = tmp_path / "out"
    result = tool_repo.run("decide", "--trigger=merge", "--target=main",
                           "--source=main", f"--base={base}",
                           f"--head={head}",
                           env={"GITHUB_OUTPUT": str(out)})
    assert result.returncode == 0, result.stderr
    assert outputs(out) == {"own": '["publish"]', "own_any": "true"}


def test_cron_decide_gives_a_job_of_its_own_its_branches(tool_repo,
                                                         tmp_path):
    tool_repo.config({"jobs": SIBLINGS})
    sha = tool_repo.commit("base")
    tool_repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
    out = tmp_path / "out"
    result = tool_repo.run("decide", "--trigger=cron", "--cron=0 3 * * *",
                           env={"GITHUB_OUTPUT": str(out)})
    assert result.returncode == 0, result.stderr
    values = outputs(out)
    assert json.loads(values["own"]) == ["publish"]
    assert json.loads(values["own_branches"]) == {"publish": ["main"]}
    assert json.loads(values["heads"]) == {"main": sha}
    # a schedule where the job of its own has nothing: decide reports
    tool_repo.config({"jobs": dict(SIBLINGS, publish=job(
        on=["merge", "cron"], cron="0 4 * * *",
        secrets=[OWN]))})
    out.unlink()
    result = tool_repo.run("decide", "--trigger=cron", "--cron=0 3 * * *",
                           env={"GITHUB_OUTPUT": str(out)})
    assert result.returncode == 0, result.stderr
    assert outputs(out)["own_any"] == "false"


def test_manual_decide_names_the_chosen_job_of_its_own(tool_repo, tmp_path):
    tool_repo.config({"jobs": SIBLINGS})
    sha = tool_repo.commit("base")
    out = tmp_path / "out"
    for chosen, own in (("publish", '["publish"]'), ("release", "[]")):
        result = tool_repo.run("decide", "--trigger=manual",
                               f"--job={chosen}", "--target=main",
                               "--source=main", f"--base={sha}",
                               f"--head={sha}",
                               env={"GITHUB_OUTPUT": str(out),
                                    "CICD_ACTOR_ROLE": "admin"})
        assert result.returncode == 0, result.stderr
        assert outputs(out)["own"] == own
        out.unlink()


# ── verify ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("change", ["add", "change", "remove"])
def test_verify_fails_until_a_declaration_is_regenerated(tool_repo, change):
    before = {"publish": job(secrets=[OWN]),
              "release": job()}
    if change == "add":
        before = {"publish": job(), "release": job()}
    generated(tool_repo, before)
    assert tool_repo.run("verify").returncode == 0
    after = json.loads(json.dumps(before))
    if change == "add":
        after["publish"]["secrets"] = [OWN]
    elif change == "change":
        after["publish"]["secrets"] = ["ISSUES_TOKEN"]
    else:
        del after["publish"]["secrets"]
    tool_repo.config({"jobs": after})
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert f"run: {TOOL} generate" in result.stdout
    assert tool_repo.run("generate").returncode == 0
    assert tool_repo.run("verify").returncode == 0


def test_an_included_jobs_secret_gives_it_its_own_runner(tool_repo):
    tool_repo.write("shared/jobs.json", json.dumps({"jobs": {
        "inc": job(secrets=[OWN])}}))
    own = job(secrets=[OWN])
    tool_repo.config({"jobs": {"own": own}, "include": [
        {"path": "shared/jobs.json",
         "jobs": {"inc": {"secrets": [OWN]}}}]})
    config = git_cicd.load_config(str(tool_repo.path))
    assert github_actions.own_runner_jobs(config, "merge") == ["own", "inc"]
