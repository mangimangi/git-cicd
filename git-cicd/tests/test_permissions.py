"""Tests for a job's `permissions`: validation, the runner job of its own
in the generated workflows, decide's outputs, verify."""

import json
import re

import pytest

from tests.conftest import git_cicd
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

def test_permissions_accepted_and_normalized(tool_repo):
    config = load(tool_repo, {"r": job(permissions={
        "packages": "write", "issues": "read"})})
    # in the documented scope order
    assert list(config["jobs"]["r"]["permissions"].items()) == [
        ("issues", "read"), ("packages", "write")]


def test_permissions_default_empty(tool_repo):
    assert load(tool_repo, {"r": job()})["jobs"]["r"]["permissions"] == {}


def test_unknown_scope_refused(tool_repo):
    refused(tool_repo, {"r": job(permissions={"deployments": "write"})},
            "job r: unknown permission 'deployments' in permissions "
            "(allowed: contents, pull-requests, issues, packages)")


def test_unknown_level_refused(tool_repo):
    refused(tool_repo, {"r": job(permissions={"packages": "admin"})},
            "job r: permission packages: level 'admin' is not allowed "
            "(read or write)")


@pytest.mark.parametrize("value", [["packages"], "packages: write", None])
def test_non_object_refused(tool_repo, value):
    refused(tool_repo, {"r": job(permissions=value)},
            "job r: permissions must be an object (scope -> read or write; "
            "scopes: contents, pull-requests, issues, packages)")


def test_non_string_level_refused(tool_repo):
    refused(tool_repo, {"r": job(permissions={"packages": True})},
            "job r: permission packages: the level must be a string (read "
            "or write)")


def test_write_on_open_refused(tool_repo):
    refused(tool_repo, {"pr": job(on=["open", "merge"],
                                  permissions={"contents": "write"})},
            "job pr: permission contents: write is not allowed on a job "
            "with open in on (open runs a pull request's own code; a job "
            "that must write on open declares the CICD_WRITE_TOKEN secret)")


def test_read_on_open_accepted(tool_repo):
    config = load(tool_repo, {"pr": job(on=["open"],
                                        permissions={"packages": "read"})})
    assert config["jobs"]["pr"]["permissions"] == {"packages": "read"}


# ── effective permissions and groups ────────────────────────────────────────

def test_effective_permissions_higher_level_wins(tool_repo):
    config = load(tool_repo, {"r": job(permissions={
        "contents": "read", "packages": "write"})})
    r = config["jobs"]["r"]
    assert git_cicd.effective_permissions(r, "merge") == {
        "contents": "write", "pull-requests": "write", "packages": "write"}


def test_declaration_adding_nothing_holds_nothing(tool_repo):
    config = load(tool_repo, {"r": job(permissions={"contents": "read"})})
    assert git_cicd.own_runner_jobs(config, "merge") == []
    assert git_cicd.holds_nothing(config["jobs"]["r"], "merge")


def test_each_job_with_a_permission_or_a_secret_has_its_own(tool_repo):
    config = load(tool_repo, {
        "a": job(permissions={"packages": "write"}),
        "plain": job(),
        "b": job(permissions={"packages": "write", "contents": "read"}),
        "c": job(permissions={"issues": "write"}),
        "s": job(secrets=["CICD_WRITE_TOKEN"]),
    })
    assert git_cicd.own_runner_jobs(config, "merge") == ["a", "b", "c", "s"]


def test_own_runner_jobs_only_hold_jobs_of_the_trigger(tool_repo):
    config = load(tool_repo, {
        "m": job(permissions={"packages": "write"}, manual=False),
        "o": job(on=["open"], permissions={"packages": "read"}),
    })
    assert git_cicd.own_runner_jobs(config, "merge") == ["m"]
    assert git_cicd.own_runner_jobs(config, "manual") == ["o"]
    assert git_cicd.own_runner_jobs(config, "open") == ["o"]
    assert git_cicd.own_runner_jobs(config, "cron") == []


# ── generate ────────────────────────────────────────────────────────────────

SIBLINGS = {
    "publish": job(on=["merge", "cron"], cron="0 3 * * *",
                   permissions={"packages": "write"}),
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
def test_declared_packages_write_and_sibling_without(tool_repo, path):
    text = generated(tool_repo, SIBLINGS)[path]
    own = job_block(text, "run-publish")
    assert permissions_of(own) == {"contents": "write",
                                   "pull-requests": "write",
                                   "packages": "write"}
    assert "    name: \"Publish / repo:publish\"\n" in own
    assert "    if: contains(needs.decide.outputs.own, '\"publish\"')\n" \
        in own
    assert "run-job publish " in own
    # the sibling holds nothing: no runner job of its own, it runs in decide
    assert "run-release" not in text
    assert "    needs: [decide, run-publish]\n" in text
    decide = job_block(text, "decide")
    assert "run-jobs" in decide
    assert "packages" not in decide


def test_open_job_of_its_own_gets_the_read_level(tool_repo):
    text = generated(tool_repo, {
        "contract": job(on=["open"], branches=["**"],
                        permissions={"packages": "read"}),
        "unit": job(on=["open"], branches=["**"])})[OPEN]
    own = job_block(text, "run-contract")
    assert permissions_of(own) == {"contents": "read", "packages": "read"}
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
        "i": job(permissions={"issues": "write"}),
        "p": job(permissions={"packages": "write"}),
        "q": job(permissions={"packages": "write"},
                 secrets=["CICD_READ_TOKEN"])})[MERGE]
    assert text.index("\n  run-i:\n") < text.index("\n  run-p:\n") < \
        text.index("\n  run-q:\n") < text.index("\n  verdict:\n")
    assert "    needs: [decide, run-i, run-p, run-q]\n" in text


def test_render_workflow_infers_the_trigger(tool_repo):
    config = load(tool_repo, SIBLINGS)
    from tests.test_workflow import TEMPLATES
    template = (TEMPLATES / "merge.yml").read_text()
    assert git_cicd.render_workflow(config, TOOL, template) == \
        git_cicd.render_workflow(config, TOOL, template, "merge")
    # a template without a trigger or a run job gets no job of its own
    assert git_cicd.render_workflow(config, TOOL, "x\n") == "x\n"
    assert git_cicd.own_jobs_block(config, "x\n", "merge", "r") == ""


# ── decide ──────────────────────────────────────────────────────────────────

def outputs(path):
    return dict(line.split("=", 1) for line in
                path.read_text().splitlines())


def test_decide_names_the_needed_jobs_of_their_own(tool_repo, tmp_path):
    tool_repo.config({"jobs": {
        "publish": job(permissions={"packages": "write"}),
        "release": job(),
        "idle": job(permissions={"issues": "write"}, branches=["dev"]),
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
        permissions={"packages": "write"}))})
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
    before = {"publish": job(permissions={"packages": "write"}),
              "release": job()}
    if change == "add":
        before = {"publish": job(), "release": job()}
    generated(tool_repo, before)
    assert tool_repo.run("verify").returncode == 0
    after = json.loads(json.dumps(before))
    if change == "add":
        after["publish"]["permissions"] = {"packages": "write"}
    elif change == "change":
        after["publish"]["permissions"] = {"issues": "write"}
    else:
        del after["publish"]["permissions"]
    tool_repo.config({"jobs": after})
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert f"run: {TOOL} generate" in result.stdout
    assert tool_repo.run("generate").returncode == 0
    assert tool_repo.run("verify").returncode == 0


def test_an_included_jobs_permissions_give_it_its_own_runner(tool_repo):
    tool_repo.write("shared/jobs.json", json.dumps({"jobs": {
        "inc": job(permissions={"packages": "write"})}}))
    own = job(permissions={"packages": "write"})
    tool_repo.config({"jobs": {"own": own}, "include": [
        {"path": "shared/jobs.json",
         "jobs": {"inc": {"permissions": {"packages": "write"}}}}]})
    config = git_cicd.load_config(str(tool_repo.path))
    assert git_cicd.own_runner_jobs(config, "merge") == ["own", "inc"]
