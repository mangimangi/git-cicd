"""Tests for generating and verifying the GitHub Actions workflows."""

import io
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.conftest import REPO_ROOT, ROOT, git_cicd, own_tool, own_tool_path

WORKFLOW = ".github/workflows/git-cicd-open.yml"
MERGE = ".github/workflows/git-cicd-merge.yml"
# the manual workflow of base_config()'s release job (each job that allows
# manual runs has its own)
MANUAL = ".github/workflows/git-cicd-manual-release.yml"
MANUAL_TEST = ".github/workflows/git-cicd-manual-test.yml"
MANUAL_DEPLOY = ".github/workflows/git-cicd-manual-deploy.yml"
# the single Manual workflow of git-cicd 0.4 and earlier
OLD_MANUAL = ".github/workflows/git-cicd-manual.yml"
CRON = ".github/workflows/git-cicd-cron.yml"
TEMPLATES = ROOT / "templates" / "workflows"
LEGACY = ".github/workflows/git-cicd.yml"
TEMPLATE = ROOT / "templates" / "workflows" / "open.yml"
TOOL = ".vendored/pkg/git-cicd/git-cicd"
# the tool path the package's script gives in this repository
SOURCE_TOOL = "git-cicd/git-cicd"


def manual_path(job):
    return f".github/workflows/git-cicd-manual-{job}.yml"


def base_config(**top):
    config = {"jobs": {
        "test": {"on": ["open"], "branches": ["**"], "paths": ["src/**"],
                 "setup": "ci/setup.sh", "steps": ["ci/test.sh"]},
        "release": {"on": ["merge"], "branches": ["main"],
                    "steps": ["ci/bump.sh"]},
    }, "needs_nothing": ["docs/**"]}
    config.update(top)
    return config


@pytest.fixture
def tool_repo(repo):
    for name in ("ci/setup.sh", "ci/test.sh", "ci/bump.sh", "ci/other.sh"):
        repo.script(name)
    repo.install_tool()
    return repo


def generate(repo, config):
    repo.config(config)
    result = repo.run("generate")
    assert result.returncode == 0, result.stderr
    return (repo.path / WORKFLOW).read_text()


def bare(template, tool=TOOL, branches="['main']", open_branches="",
         config={}):
    """A template as a config without a job that declares a secret or a
    permission renders it: the `run` prototype and the report job left out,
    the Merge trigger's branches, the Open trigger's branches line (none
    when its open jobs name `**`) and the tool path filled in; config's
    runner_jobs says which mode's text."""
    template = git_cicd.mode_text(config, template)
    template = template.replace("__BRANCHES__", branches)
    template = template.replace("__OPEN_BRANCHES__\n", open_branches)
    template = template.replace("__RUNNER__", "ubuntu-latest")
    template = re.sub(r"\n  run:\n.*\Z", "", template, flags=re.S)
    return template.replace("__TOOL__", tool)


def run_blocks(text):
    """The lines of every `run:` block (inline or literal block)."""
    blocks = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        m = re.match(r"^(\s*)(?:- )?run:\s*(.*)$", lines[i])
        if m:
            indent = len(m.group(1))
            rest = m.group(2)
            if rest in ("|", ">", "|-", ">-"):
                body = []
                i += 1
                while i < len(lines) and (not lines[i].strip() or
                                          len(lines[i]) - len(lines[i].lstrip())
                                          > indent):
                    body.append(lines[i])
                    i += 1
                blocks.append("\n".join(body))
                continue
            blocks.append(rest)
        i += 1
    return blocks


def test_generate_writes_file(tool_repo):
    text = generate(tool_repo, base_config())
    assert text.startswith(f"# {WORKFLOW} - GENERATED")
    assert "\nname: Open\n" in text
    assert f"python3 {TOOL} decide" in text
    assert "__TOOL__" not in text and "__SCHEDULE__" not in text
    assert "schedule:" not in text


@pytest.mark.parametrize("path,count", [(WORKFLOW, 7), (MERGE, 7),
                                        (MANUAL, 8)])
def test_no_expressions_inside_run_blocks(tool_repo, path, count):
    generate(tool_repo, base_config())
    blocks = run_blocks((tool_repo.path / path).read_text())
    assert len(blocks) == count
    for block in blocks:
        assert "${{" not in block, block
    generate(tool_repo, own_config())
    if path == MANUAL:
        path = MANUAL_DEPLOY  # the manual workflow of the job of its own
    blocks = run_blocks((tool_repo.path / path).read_text())
    assert len(blocks) == count + 4  # the job of its own, then the report
    for block in blocks:
        assert "${{" not in block, block


def secret_lines(names):
    """The env lines of a job of its own: one per secret it declares."""
    return [f"          {n}: ${{{{ secrets.{n} }}}}" for n in names]


@pytest.mark.parametrize("trigger", git_cicd.GENERATED_TRIGGERS)
def test_run_step_selects_only_declared_secrets(trigger):
    """No template reads `secrets.`: the env lines of a job's own runner job
    are written by generate, one per secret the job declares, right after
    GITHUB_TOKEN."""
    text = (TEMPLATES / f"{trigger}.yml").read_text()
    lines = text.splitlines()
    assert not [line for line in lines if "secrets." in line]
    i = lines.index("          GITHUB_TOKEN: ${{ github.token }}",
                    text[:text.index("\n  run:\n")].count("\n") + 1)
    assert lines[i + 1] == "__SECRETS__"


def test_template_run_blocks_have_no_expressions():
    templates = sorted(TEMPLATES.glob("*.yml"))
    assert len(templates) == len(git_cicd.GENERATED_TRIGGERS)
    for template in templates:
        blocks = run_blocks(template.read_text())
        assert blocks, template
        for block in blocks:
            assert "${{" not in block, (template, block)


def test_workflow_contract(tool_repo):
    text = generate(tool_repo, base_config())
    assert "  pull_request:\n    types: [opened, synchronize, reopened]\n" in text
    assert "permissions:\n  contents: read\n" in text
    # one runner job: decide runs the jobs and reports
    assert set(job_blocks(text)) == {"decide"}
    assert "Report / git-cicd:report" not in text.split("\njobs:\n", 1)[1]
    assert "if: always() && steps.decide.outputs.own_any != 'true'" in text
    assert "schedule" not in text.split("\nname: Open\n", 1)[1]
    assert "github.event_name" not in text
    assert "matrix" not in text.split("\njobs:\n", 1)[1]
    assert "GITHUB_TOKEN: ${{ github.token }}" in text
    assert "secrets." not in text
    assert f"python3 {TOOL} run-jobs" in text
    assert '--results="$RUNNER_TEMP/git-cicd/results" --setup' in text
    uses = re.findall(r"(?m)^\s*(?:- )?uses:\s*(\S+)", text)
    assert uses and all(re.fullmatch(
        r"actions/(checkout|upload-artifact|download-artifact)@v\d+", u)
        for u in uses), uses
    assert "python-version" not in text and "setup-python" not in text
    # facts reach run: only as quoted shell variables
    assert 'TARGET: ${{ github.base_ref }}' in text
    assert 'SOURCE: ${{ github.head_ref }}' in text
    assert 'BASE: ${{ github.event.pull_request.base.sha }}' in text
    assert 'HEAD_SHA: ${{ github.event.pull_request.head.sha }}' in text
    assert '--target="$TARGET"' in text and '--source="$SOURCE"' in text
    # with a job of its own: its runner job and the report job
    text = generate(tool_repo, own_config())
    jobs = job_blocks(text)
    assert set(jobs) == {"decide", "run-deploy", "verdict"}
    assert "--setup --log-groups --result=" in jobs["run-deploy"]
    assert "name: git-cicd-result-deploy\n" in jobs["run-deploy"]
    assert "    needs: [decide, run-deploy]\n" in jobs["verdict"]
    assert ("    if: always() && needs.decide.outputs.own_any == 'true'\n"
            in jobs["verdict"])
    assert "name: git-cicd-shared\n" in jobs["decide"]
    assert '--decisions="$DIR/git-cicd-shared/decisions.json"' in \
        jobs["verdict"]


def job_blocks(text):
    """Each job's lines under `jobs:`, by job id."""
    body = text.split("\njobs:\n", 1)[1]
    jobs = {}
    for chunk in re.split(r"(?m)^(?=  [A-Za-z0-9_-]+:$)", body):
        m = re.match(r"  ([A-Za-z0-9_-]+):\n", chunk)
        if m:
            jobs[m.group(1)] = chunk
    return jobs


STATUS_PERMISSIONS = ("    permissions:\n      contents: read\n"
                      "      statuses: write\n")


def test_permissions_status_write_only(tool_repo):
    """In the `open` workflow the token may write commit statuses, and
    nothing else: contents stay read-only, the jobs that post the status get
    `statuses: write`, and a job of its own gets the read-only default plus
    its read declaration."""
    text = generate(tool_repo, base_config())
    top = text.split("\njobs:\n", 1)[0]
    assert top.endswith("\npermissions:\n  contents: read\n")
    jobs = job_blocks(text)
    assert STATUS_PERMISSIONS in jobs["decide"]
    writes = re.findall(r"^\s*([a-z-]+):\s*write\s*$", text, re.M)
    assert writes == ["statuses"]
    assert "write-all" not in text
    assert text.count("permissions:") == 2
    jobs = job_blocks(generate(tool_repo, own_config()))
    assert STATUS_PERMISSIONS in jobs["verdict"]
    assert "    permissions:\n      contents: read\n    concurrency:" in \
        jobs["run-deploy"]
    writes = re.findall(r"^\s*([a-z-]+):\s*write\s*$",
                        "".join(jobs.values()), re.M)
    assert writes == ["statuses", "statuses"]


def test_superseded_run_stops_after_deciding(tool_repo):
    """A run whose head is no longer the pull request's head fails in decide,
    after the pending status and the decisions, so it queues no job that
    could cancel the newer run's and its report is not green for jobs that
    never ran."""
    text = generate(tool_repo, base_config())
    steps = job_blocks(text)["decide"].split("      - name: ")[1:]
    names = [s.split("\n", 1)[0] for s in steps]
    assert names.index("Stop if a newer push replaced this run") == \
        names.index("Decide which jobs this change needs") + 1
    guard = steps[names.index("Stop if a newer push replaced this run")]
    assert "PR_NUMBER: ${{ github.event.pull_request.number }}" in guard
    assert 'git ls-remote origin "refs/pull/$PR_NUMBER/head"' in guard
    assert '"$LATEST" != "$HEAD_SHA"' in guard and "exit 1" in guard


def test_verdict_status_pending_first_and_final_last(tool_repo):
    """The `Verdict / git-cicd:verdict` status is set to pending by the first
    step of the first job and to the verdict by the last step of the run:
    decide's, or the report job's when the run has a job of its own (each
    guarded by decide's `own_any`). No job's check run carries the name."""
    text = generate(tool_repo, own_config())
    jobs = job_blocks(text)
    assert "needs:" not in jobs["decide"]
    decide_steps = steps_of(jobs["decide"])
    assert decide_steps[0].startswith(
        "Mark the verdict pending\n")
    assert "if:" not in decide_steps[0]
    assert "-f state=pending" in decide_steps[0]
    assert '-f context="Verdict / git-cicd:verdict"' in decide_steps[0]
    for steps, guard in ((decide_steps, "steps.decide.outputs.own_any != "
                                        "'true'"),
                         (steps_of(jobs["verdict"]), None)):
        last = steps[-1]
        assert last.startswith("Post the verdict\n")
        assert (f"        if: always() && {guard}\n" if guard else
                "        if: always()\n") in last
        assert "STATE=failure" in last
        assert '-f context="Verdict / git-cicd:verdict"' in last
        assert "--verdict-out=" in steps[-2]
    assert "if: always()" in jobs["verdict"].split("    steps:")[0]
    assert not re.search(r"(?m)^    name: .*[Vv]erdict", text)
    assert text.count('context="Verdict / git-cicd:verdict"') == 3
    assert git_cicd.VERDICT_STATUS == "Verdict / git-cicd:verdict"
    # the old names are gone from the file
    for old in ("name: git-cicd\n", "name: git-cicd decide",
                "name: git-cicd report", "context=\"git-cicd", "git-cicd verdict",
                "`git-cicd decide`", "`git-cicd report`"):
        assert old not in text, old


def generated_files(repo):
    return {p.name: p.read_text()
            for p in (repo.path / ".github" / "workflows").glob("*.yml")}


def test_non_cron_differences_generate_identical_files(tool_repo):
    generate(tool_repo, base_config())
    files_a = generated_files(tool_repo)
    b_config = {"jobs": {
        "other": {"on": ["open", "merge"], "branches": ["main"],
                  "paths": ["lib/**"], "steps": [["ci/other.sh", "-x"]],
                  "blocking": False, "name": "Something Else"},
        "release": {"on": [], "branches": ["main"], "steps": ["ci/bump.sh"]},
    }, "needs_nothing": [".pearls/**", "*.md"], "max_parallel": 7}
    generate(tool_repo, b_config)
    files_b = generated_files(tool_repo)
    assert sorted(files_a) == ["git-cicd-manual-release.yml",
                               "git-cicd-manual-test.yml",
                               "git-cicd-merge.yml", "git-cicd-open.yml"]
    assert sorted(files_b) == ["git-cicd-manual-other.yml",
                               "git-cicd-manual-release.yml",
                               "git-cicd-merge.yml", "git-cicd-open.yml"]
    # the Open file differs only in its branches filter: b's open job names
    # main, a's names `**` (no filter)
    assert files_b["git-cicd-open.yml"] == files_a["git-cicd-open.yml"] \
        .replace(OPEN_EVENT, OPEN_EVENT + "    branches: ['main']\n")
    assert files_b["git-cicd-merge.yml"] == files_a["git-cicd-merge.yml"]
    # a manual workflow differs only in its job's name, key and file
    assert files_b["git-cicd-manual-release.yml"] == \
        files_a["git-cicd-manual-release.yml"]
    assert files_b["git-cicd-manual-other.yml"] == (
        files_a["git-cicd-manual-test.yml"]
        .replace('"Test / repo:test"', '"Something Else / repo:other"')
        .replace("git-cicd-manual-test.yml", "git-cicd-manual-other.yml")
        .replace("`test`", "`other`").replace("--job=test", "--job=other"))


def test_cron_jobs_do_not_change_the_open_file(tool_repo):
    """Every generated file is fixed text except the cron workflow's
    schedule block: cron jobs leave the `open` file as it is."""
    a = generate(tool_repo, base_config())
    config = base_config()
    config["jobs"]["nightly"] = {"on": ["cron"], "branches": ["main"],
                                 "cron": "0 3 * * *", "steps": ["ci/test.sh"]}
    b = generate(tool_repo, config)
    assert a == b
    assert "schedule" not in b.split("\nname: Open\n", 1)[1]


def test_schedule_block_fills_only_a_cron_template(tool_repo):
    """The schedule block, one entry per distinct cron expression, is what
    the cron workflow's template will hold (`__SCHEDULE__`); a template
    without the marker, like `open`'s, is unchanged by the config."""
    tool_repo.config(base_config())
    config = base_config()
    config["jobs"]["nightly"] = {"on": ["cron"], "branches": ["main"],
                                 "cron": "0 3 * * *", "steps": ["ci/test.sh"]}
    config["jobs"]["weekly"] = {"on": ["cron", "open"], "branches": ["main"],
                                "cron": "0 9 * * 1", "steps": ["ci/test.sh"]}
    config["jobs"]["again"] = {"on": ["cron"], "branches": ["dev"],
                               "cron": "0 3 * * *", "steps": ["ci/test.sh"]}
    tool_repo.config(config)
    loaded = git_cicd.load_config(str(tool_repo.path))
    cron = "name: Cron\non:\n__SCHEDULE__\njobs: {}\n"
    assert git_cicd.render_workflow(loaded, TOOL, cron) == (
        'name: Cron\non:\n  schedule:\n    - cron: "0 3 * * *"\n'
        '    - cron: "0 9 * * 1"\njobs: {}\n')
    open_text = TEMPLATE.read_text()
    assert git_cicd.render_workflow(loaded, TOOL, open_text) == \
        bare(open_text)


def test_generate_is_deterministic(tool_repo):
    a = generate(tool_repo, base_config())
    b = generate(tool_repo, base_config())
    assert a == b


def test_verify_passes_after_generate(tool_repo):
    generate(tool_repo, base_config())
    result = tool_repo.run("verify")
    assert result.returncode == 0, result.stdout
    assert "workflows match config" in result.stdout


def test_verify_fails_after_hand_edit(tool_repo):
    generate(tool_repo, base_config())
    path = tool_repo.path / WORKFLOW
    path.write_text(path.read_text().replace("cancel-in-progress: true",
                                             "cancel-in-progress: false"))
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert "-      cancel-in-progress: false" in result.stdout
    assert "+      cancel-in-progress: true" in result.stdout
    assert (f"the workflows do not match the config; run: {TOOL} generate "
            f"and commit {WORKFLOW}") in result.stdout
    assert LEGACY not in result.stdout


def test_generate_removes_the_old_single_file(tool_repo):
    """A repository from before the per-trigger files: generate writes the
    new file and removes the old one."""
    tool_repo.config(base_config())
    (tool_repo.path / LEGACY).parent.mkdir(parents=True)
    (tool_repo.path / LEGACY).write_text("name: git-cicd\n")
    result = tool_repo.run("generate")
    assert result.returncode == 0, result.stderr
    assert f"wrote {WORKFLOW}" in result.stdout
    assert f"removed {LEGACY}" in result.stdout
    assert not (tool_repo.path / LEGACY).exists()
    assert (tool_repo.path / WORKFLOW).is_file()
    assert tool_repo.run("verify").returncode == 0
    # with nothing to remove, generate says nothing about it
    result = tool_repo.run("generate")
    assert "removed" not in result.stdout


def test_verify_fails_while_the_old_file_is_there(tool_repo):
    generate(tool_repo, base_config())
    (tool_repo.path / LEGACY).write_text("name: git-cicd\n")
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert f"{LEGACY} is still there" in result.stdout
    assert (f"run: {TOOL} generate and commit {WORKFLOW}, {MERGE}, "
            f"{MANUAL_TEST}, {MANUAL} and the removal of {LEGACY}") in \
        result.stdout


def test_generated_files_are_named_for_their_triggers():
    """One workflow per trigger, its name the trigger's word and its file
    fixed for good; every trigger is generated (cron when a job has cron in
    on)."""
    assert git_cicd.WORKFLOWS == {
        "open": ("Open", ".github/workflows/git-cicd-open.yml"),
        "merge": ("Merge", ".github/workflows/git-cicd-merge.yml"),
        "cron": ("Cron", ".github/workflows/git-cicd-cron.yml"),
    }
    assert git_cicd.GENERATED_TRIGGERS == ("open", "merge", "cron", "manual")
    templates = sorted(p.stem for p in (ROOT / "templates" / "workflows")
                       .glob("*.yml"))
    assert templates == sorted(git_cicd.GENERATED_TRIGGERS)
    for trigger in git_cicd.WORKFLOWS:
        name, path = git_cicd.WORKFLOWS[trigger]
        text = (ROOT / "templates" / "workflows" / f"{trigger}.yml").read_text()
        assert text.startswith(f"# {path} - GENERATED")
        assert f"\nname: {name}\n" in text
    # manual: one file per job, named by the job's row name
    text = (TEMPLATES / "manual.yml").read_text()
    assert text.startswith("# __FILE__ - GENERATED")
    assert "\nname: __NAME__\n" in text
    assert git_cicd.manual_workflow_path("release") == manual_path("release")


@pytest.mark.installed_tools
def test_this_repository_is_migrated():
    assert not (REPO_ROOT / LEGACY).exists()
    config = git_cicd.load_config(str(REPO_ROOT))
    rendered = own_tool().render_workflows(config, own_tool_path())
    assert config["repository"] == "git-cicd"
    # no job here is scheduled (the workspace's roll-out starts
    # update-vendored), so there is no cron workflow
    assert list(rendered) == [WORKFLOW, MERGE,
                              manual_path("check-vendor-contract"),
                              manual_path("check-upgrade"),
                              manual_path("update-vendored"),
                              manual_path("remove-vendored"),
                              manual_path("release"),
                              manual_path("publish-docs")]
    assert not (REPO_ROOT / CRON).exists()
    assert not (REPO_ROOT / OLD_MANUAL).exists()
    for path, text in rendered.items():
        assert (REPO_ROOT / path).read_text() == text, path


@pytest.mark.installed_tools
def test_open_file_is_unchanged_from_the_committed_copy(tool_repo):
    """The open workflow stays byte-identical as the other triggers are
    built: the committed copy in this repository is what the installed
    release's template renders (rule 7; the package's own template is the
    same once released), the template's fixed text followed by the runner
    job of each open job (runner_jobs is per-job here) and the report job."""
    committed = (REPO_ROOT / WORKFLOW).read_text()
    own = own_tool_path()
    first_run = re.compile(r"\n  run-[a-z-]+:\n")
    fixed = first_run.split(committed, maxsplit=1)[0]
    assert fixed != committed
    per_job = {"runner_jobs": "per-job"}
    installed = Path(own_tool().__file__).parent / "templates" / "workflows"
    tool_repo.install_tool()
    shutil.copy2(installed / "open.yml", tool_repo.path / ".vendored" / "pkg"
                 / "git-cicd" / "templates" / "workflows" / "open.yml")
    text = generate(tool_repo, {**base_config(), **per_job})
    text = first_run.split(text, maxsplit=1)[0]
    assert text == fixed.replace(f"python3 {own} ", f"python3 {TOOL} ") \
        .replace(f"#   {own} generate", f"#   {TOOL} generate")
    assert bare((installed / "open.yml").read_text(), own,
                config=per_job) == fixed


def test_verify_missing_file(tool_repo):
    tool_repo.config(base_config())
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert f"{WORKFLOW} is missing" in result.stdout
    assert f"run: {TOOL} generate" in result.stdout


def test_verify_function(tool_repo):
    generate(tool_repo, base_config())
    config = git_cicd.load_config(str(tool_repo.path))
    ok, message = git_cicd.verify_workflow(config, str(tool_repo.path),
                                           tool=TOOL)
    assert ok and message == "workflows match config"
    ok, message = git_cicd.verify_workflow(config, str(tool_repo.path),
                                           tool="elsewhere/git-cicd")
    assert not ok and "run: elsewhere/git-cicd generate" in message


def test_tool_path_follows_install_location(repo):
    repo.script("ci/test.sh")
    tool = repo.install_tool("tools/cicd")
    assert tool == "tools/cicd/git-cicd"
    text = generate(repo, open_config(["**"]))
    assert "python3 tools/cicd/git-cicd decide" in text


def test_root_script_tool_path():
    assert git_cicd.tool_path(str(REPO_ROOT)) == SOURCE_TOOL
    assert git_cicd.tool_path(str(ROOT)) == "git-cicd"


def test_generate_refuses_tool_outside_repo(repo):
    repo.config({"jobs": {}})
    result = repo.run("generate")  # the root script, outside this temp repo
    assert result.returncode == 2
    assert "outside the repository" in result.stderr


def test_generate_refuses_invalid_config(tool_repo):
    tool_repo.config({"jobs": {"x": {"steps": ["ci/test.sh"]}}})
    result = tool_repo.run("generate")
    assert result.returncode == 2
    assert not (tool_repo.path / WORKFLOW).exists()


def test_template_documents_the_triggers():
    head = TEMPLATE.read_text().split("\nname: Open\n")[0]
    for trigger, (name, path) in git_cicd.WORKFLOWS.items():
        assert re.search(rf"(?m)^#   {trigger} +{name} +{re.escape(path)} ",
                         head), trigger
    prose = " ".join(line.lstrip("# ") for line in head.splitlines())
    assert ("Every generated file is fixed text except the cron workflow's "
            "schedule block") in " ".join(prose.split())
    assert "Overlap rule for `open`: a newer push supersedes" in head


def test_run_row_is_display_name_repo_and_job(tool_repo):
    """A job of its own has the row `<name> / <repo>:<job>`, written as a
    JSON string, and no version; git-cicd's own rows are fixed."""
    jobs = job_blocks(generate(tool_repo, own_config()))
    assert '    name: "Deploy / repo:deploy"\n' in jobs["run-deploy"]
    assert "    name: Checks / git-cicd:run\n" in jobs["decide"]
    assert "    name: Report / git-cicd:report\n" in jobs["verdict"]
    assert "version" not in jobs["run-deploy"].split("\n")[1]


# DELETE ROW_NAME
def test_display_names_do_not_change_the_file(tool_repo):
    a = generate(tool_repo, base_config())
    config = base_config()
    config["jobs"]["test"]["name"] = "Unit Tests"
    config["jobs"]["release"]["name"] = "Release `$(x)` \"q\""
    b = generate(tool_repo, config)
    assert a == b
    assert "Unit Tests" not in b


# ── merge: the Merge workflow ───────────────────────────────────────────────

def generate_merge(repo):
    generate(repo, base_config())
    return (repo.path / MERGE).read_text()


def steps_of(job_text):
    return job_text.split("      - name: ")[1:]


def test_merge_file_is_written_with_the_push_event(tool_repo):
    text = generate_merge(tool_repo)
    assert text.startswith(f"# {MERGE} - GENERATED")
    assert "\nname: Merge\n" in text
    assert "\non:\n  push:\n    branches: ['main']\n\npermissions:" in text
    assert "tags" not in text.split("\non:\n", 1)[1].split("permissions:")[0]
    assert f"python3 {TOOL} decide --trigger=merge" in text
    assert f"python3 {TOOL} run-jobs" in text
    assert f"python3 {TOOL} report --trigger=merge" in text
    assert "__TOOL__" not in text and "__SCHEDULE__" not in text
    # the facts of a push, through env: only
    assert "BASE: ${{ github.event.before }}" in text
    assert "HEAD_SHA: ${{ github.sha }}" in text
    assert "BRANCH: ${{ github.ref_name }}" in text
    assert '--target="$BRANCH"' in text and '--source="$BRANCH"' in text
    generate(tool_repo, own_config())
    text = (tool_repo.path / MERGE).read_text()
    assert f"python3 {TOOL} run-job deploy --trigger=merge" in text


def merge_trigger(text):
    return text.split("\non:\n  push:\n    branches: ", 1)[1].split("\n")[0]


def merge_config(*branch_lists, extra=None):
    jobs = {f"m{n}": {"on": ["merge"], "branches": list(b),
                      "steps": ["ci/bump.sh"]}
            for n, b in enumerate(branch_lists)}
    jobs.update(extra or {})
    return {"jobs": jobs}


def test_merge_trigger_is_the_branches_of_one_merge_job(tool_repo):
    tool_repo.config(base_config())
    result = tool_repo.run("generate")
    assert result.returncode == 0, result.stderr
    assert "note:" not in result.stdout
    assert merge_trigger((tool_repo.path / MERGE).read_text()) == "['main']"
    assert tool_repo.run("verify").returncode == 0


def test_merge_trigger_is_the_union_of_merge_jobs_in_config_order(tool_repo):
    """Two merge jobs on different branches: their branches in config order,
    each once; a job not on merge adds nothing."""
    config = merge_config(
        ["main", "release/*"], ["release/*", "dev", "main"],
        extra={"t": {"on": ["open"], "branches": ["feature/**"],
                     "steps": ["ci/test.sh"]}})
    tool_repo.config(config)
    result = tool_repo.run("generate")
    assert result.returncode == 0, result.stderr
    assert "note:" not in result.stdout
    assert merge_trigger((tool_repo.path / MERGE).read_text()) == \
        "['main', 'release/*', 'dev']"


def test_merge_trigger_change_fails_verify(tool_repo):
    generate(tool_repo, base_config())
    tool_repo.config(merge_config(["main", "dev"]))
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert "+    branches: ['main', 'dev']" in result.stdout


# Patterns a GitHub branch filter reads the same way as the config.
PASSED_THROUGH = ["main", "release/v1.2", "release/*", "*", "**", "plan/**",
                  "a**b", "x-*/y", "feature_*.final"]
# Patterns it reads differently, one per kind: the trigger falls back.
FALLS_BACK = ["release/v?", "c++", "rel[ab]", "x]", "!main", "a\\b",
              "**/main", "plan/**/x", "a***"]


@pytest.mark.parametrize("pattern", PASSED_THROUGH)
def test_a_pattern_a_branch_filter_reads_alike_is_passed_through(tool_repo,
                                                                  pattern):
    tool_repo.config(merge_config([pattern]))
    result = tool_repo.run("generate")
    assert result.returncode == 0, result.stderr
    assert "note:" not in result.stdout
    assert merge_trigger((tool_repo.path / MERGE).read_text()) == \
        f"['{pattern}']"


@pytest.mark.parametrize("pattern", FALLS_BACK)
def test_a_pattern_a_branch_filter_reads_otherwise_falls_back(tool_repo,
                                                               pattern):
    """The whole trigger becomes any branch, and generate says so in one
    line naming the pattern and its job."""
    tool_repo.config(merge_config(["main"], [pattern, "dev"]))
    result = tool_repo.run("generate")
    assert result.returncode == 0, result.stderr
    assert merge_trigger((tool_repo.path / MERGE).read_text()) == "['**']"
    notes = [ln for ln in result.stdout.splitlines() if "note:" in ln]
    assert notes == [
        "note: the Merge workflow starts on a push to any branch ('**'): "
        f"pattern {pattern!r} of job m1 means something else in a GitHub "
        "branch filter; the tool still decides each job against the branch"]
    assert tool_repo.run("verify").returncode == 0


def test_filter_pattern_ok_agrees_with_the_config_matcher():
    """Every passed-through pattern matches what the config's matcher says,
    read as GitHub reads it: `*` any characters but `/`, `**` any."""
    def github(pattern):
        out = re.escape(pattern).replace(r"\*\*", ".*").replace(r"\*",
                                                               "[^/]*")
        return re.compile(out + r"\Z")
    names = ["main", "release/v1.2", "release/x", "release/x/y", "plan/a/b",
             "ab", "a/b", "x-1/y", "feature_1.final", "", "dev"]
    for pattern in PASSED_THROUGH:
        assert git_cicd.filter_pattern_ok(pattern), pattern
        for name in names:
            assert git_cicd.match(pattern, name) == bool(
                github(pattern).match(name)), (pattern, name)
    for pattern in FALLS_BACK:
        assert not git_cicd.filter_pattern_ok(pattern), pattern


def test_merge_trigger_quotes_a_single_quote(tool_repo):
    tool_repo.config(merge_config(["it's"]))
    assert tool_repo.run("generate").returncode == 0
    assert merge_trigger((tool_repo.path / MERGE).read_text()) == \
        "['it''s']"


@pytest.mark.parametrize("pattern", ["rel-${{ github.actor }}", "a\tb"])
def test_a_merge_branch_that_cannot_be_written_is_refused(tool_repo,
                                                          pattern):
    tool_repo.config(merge_config([pattern]))
    result = tool_repo.run("validate")
    assert result.returncode != 0
    assert (f"job m0: branches pattern {pattern!r} contains ${{{{ or a "
            "control character") in result.stdout + result.stderr


@pytest.mark.parametrize("pattern", ["rel-${{ github.actor }}", "a\tb"])
def test_an_open_branch_that_cannot_be_written_is_refused(tool_repo,
                                                          pattern):
    """An open job's patterns are written into the Open workflow's trigger,
    so they are refused like a merge job's, naming the Open workflow."""
    tool_repo.config({"jobs": {"t": {"on": ["open"], "branches": [pattern],
                                     "steps": ["ci/test.sh"]}}})
    result = tool_repo.run("validate")
    assert result.returncode != 0
    out = result.stdout + result.stderr
    assert (f"job t: branches pattern {pattern!r} contains ${{{{ or a "
            "control character, which cannot be written into the Open "
            "workflow's trigger") in out
    assert "Merge workflow" not in out


def test_a_branch_of_an_open_and_merge_job_is_refused_for_both(tool_repo):
    tool_repo.config({"jobs": {"t": {"on": ["open", "merge"],
                                     "branches": ["a${{b"],
                                     "steps": ["ci/test.sh"]}}})
    result = tool_repo.run("validate")
    assert result.returncode != 0
    out = result.stdout + result.stderr
    assert "written into the Open workflow's trigger" in out
    assert "written into the Merge workflow's trigger" in out


def test_a_cron_or_manual_job_branch_is_not_written_so_not_refused(
        tool_repo):
    tool_repo.config({"jobs": {"t": {"on": [], "manual": True,
                                     "branches": ["a${{b"],
                                     "steps": ["ci/test.sh"]}}})
    assert tool_repo.run("validate").returncode == 0


def test_no_merge_job_no_merge_file(tool_repo):
    """Without a job on merge no push could need anything, so the Merge
    workflow is not generated; a file left from before is removed and fails
    verify until then."""
    generate(tool_repo, base_config())
    assert (tool_repo.path / MERGE).is_file()
    config = base_config()
    config["jobs"]["release"]["on"] = ["open"]
    tool_repo.config(config)
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert (f"{MERGE} is still there, but it is not generated (no job has "
            "merge in on; generate removes it)") in result.stdout
    result = tool_repo.run("generate")
    assert result.returncode == 0
    assert f"removed {MERGE} (no job has merge in on" in result.stdout
    assert not (tool_repo.path / MERGE).exists()
    assert tool_repo.run("verify").returncode == 0


# ── the Open workflow's branches filter ─────────────────────────────────────

# The Open workflow's event as git-cicd 0.10 and earlier wrote it, and as it
# is still written when the open jobs' union is any branch.
OPEN_EVENT = "  pull_request:\n    types: [opened, synchronize, reopened]\n"


def open_on(text):
    """The `on:` block of an Open workflow, up to `permissions:`."""
    return text.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]


def open_config(*branch_lists, extra=None):
    jobs = {f"o{n}": {"on": ["open"], "branches": list(b),
                      "steps": ["ci/test.sh"]}
            for n, b in enumerate(branch_lists)}
    jobs.update(extra or {})
    return {"jobs": jobs}


def test_open_trigger_is_the_branches_of_one_open_job(tool_repo):
    tool_repo.config(open_config(["main"]))
    result = tool_repo.run("generate")
    assert result.returncode == 0, result.stderr
    assert "note:" not in result.stdout
    text = (tool_repo.path / WORKFLOW).read_text()
    assert open_on(text) == OPEN_EVENT + "    branches: ['main']\n"
    assert tool_repo.run("verify").returncode == 0


def test_open_trigger_is_the_union_of_open_jobs_in_config_order(tool_repo):
    """Two open jobs: their branches in config order, each once; a job not
    on open adds nothing."""
    config = open_config(["main", "plan/**"], ["plan/**", "main", "dev"],
                         extra={"m": {"on": ["merge"],
                                      "branches": ["release/*"],
                                      "steps": ["ci/bump.sh"]}})
    text = generated(tool_repo, config)[WORKFLOW]
    assert open_on(text) == \
        OPEN_EVENT + "    branches: ['main', 'plan/**', 'dev']\n"


def test_an_open_job_on_any_branch_leaves_the_open_file_unfiltered(
        tool_repo):
    """`**` alone means no filter: the union holding it writes no branches
    key, the Open file of before byte for byte."""
    text = generated(tool_repo, open_config(["main"], ["**"]))[WORKFLOW]
    assert open_on(text) == OPEN_EVENT
    assert text == bare(TEMPLATE.read_text())
    assert generated(tool_repo, base_config())[WORKFLOW] == text


@pytest.mark.parametrize("pattern", FALLS_BACK)
def test_an_open_pattern_a_branch_filter_reads_otherwise_drops_the_filter(
        tool_repo, pattern):
    """The filter is wider, never narrower: no branches key at all, and
    generate says so in one line naming the pattern and its job."""
    tool_repo.config(open_config(["main"], [pattern, "dev"]))
    result = tool_repo.run("generate")
    assert result.returncode == 0, result.stderr
    assert open_on((tool_repo.path / WORKFLOW).read_text()) == OPEN_EVENT
    notes = [ln for ln in result.stdout.splitlines() if "note:" in ln]
    assert notes == [
        "note: the Open workflow starts on a pull request into any branch "
        f"(no branches filter): pattern {pattern!r} of job o1 means "
        "something else in a GitHub branch filter; the tool still decides "
        "each job against the branch"]
    assert tool_repo.run("verify").returncode == 0


@pytest.mark.parametrize("pattern", PASSED_THROUGH)
def test_the_open_filter_matches_every_branch_a_job_names(tool_repo,
                                                          pattern):
    """Never narrower than the config: every passed-through pattern is the
    filter as it is, or the filter is absent (`**`)."""
    tool_repo.config(open_config([pattern]))
    result = tool_repo.run("generate")
    assert result.returncode == 0, result.stderr
    on = open_on((tool_repo.path / WORKFLOW).read_text())
    if "**" == pattern:
        assert on == OPEN_EVENT
    else:
        assert on == OPEN_EVENT + f"    branches: ['{pattern}']\n"


def test_open_and_merge_each_have_their_own_triggers_union(tool_repo):
    config = {"jobs": {
        "o": {"on": ["open"], "branches": ["release/*"],
              "steps": ["ci/test.sh"]},
        "m": {"on": ["merge"], "branches": ["main"],
              "steps": ["ci/bump.sh"]}}}
    tool_repo.config(config)
    result = tool_repo.run("generate")
    assert result.returncode == 0, result.stderr
    assert "note:" not in result.stdout
    assert open_on((tool_repo.path / WORKFLOW).read_text()) == \
        OPEN_EVENT + "    branches: ['release/*']\n"
    assert merge_trigger((tool_repo.path / MERGE).read_text()) == "['main']"


def test_only_the_falling_back_trigger_gets_a_note(tool_repo):
    config = {"jobs": {
        "o": {"on": ["open"], "branches": ["main"], "steps": ["ci/test.sh"]},
        "m": {"on": ["merge"], "branches": ["v?"], "steps": ["ci/bump.sh"]}}}
    tool_repo.config(config)
    result = tool_repo.run("generate")
    assert result.returncode == 0, result.stderr
    notes = [ln for ln in result.stdout.splitlines() if "note:" in ln]
    assert len(notes) == 1 and notes[0].startswith(
        "note: the Merge workflow starts on a push to any branch")
    assert open_on((tool_repo.path / WORKFLOW).read_text()) == \
        OPEN_EVENT + "    branches: ['main']\n"


def test_an_include_lines_limit_branches_are_the_open_filter(tool_repo):
    """The union is over the jobs after the include lines: a limit's
    branches replace the file's."""
    write_shared(tool_repo, {"strict": {"on": ["open"], "branches": ["**"],
                                        "steps": ["ci/test.sh"]}})
    config = open_config(["main"])
    config["include"] = [{"path": SHARED, "jobs": {
        "strict": {"branches": ["plan/*", "main"]}}}]
    text = generated(tool_repo, config)[WORKFLOW]
    assert open_on(text) == \
        OPEN_EVENT + "    branches: ['main', 'plan/*']\n"
    config["include"][0]["jobs"]["strict"] = {}
    text = generated(tool_repo, config)[WORKFLOW]
    assert open_on(text) == OPEN_EVENT
    config["include"][0]["jobs"]["strict"] = {"on": ["merge"]}
    files = generated(tool_repo, config)
    assert open_on(files[WORKFLOW]) == OPEN_EVENT + "    branches: ['main']\n"
    assert merge_trigger(files[MERGE]) == "['**']"


def test_open_filter_change_fails_verify(tool_repo):
    """A hand-edited filter, or an Open file generated from another config,
    fails verify like any other difference."""
    generate(tool_repo, open_config(["main"]))
    tool_repo.config(open_config(["main", "dev"]))
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert "+    branches: ['main', 'dev']" in result.stdout
    tool_repo.config(open_config(["main"]))
    assert tool_repo.run("verify").returncode == 0
    path = tool_repo.path / WORKFLOW
    path.write_text(path.read_text().replace("['main']", "['main', 'x']"))
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert "-    branches: ['main', 'x']" in result.stdout
    # a filter written into an unfiltered file
    generate(tool_repo, base_config())
    path.write_text(path.read_text().replace(
        OPEN_EVENT, OPEN_EVENT + "    branches: ['main']\n"))
    assert tool_repo.run("verify").returncode == 1


def test_no_open_job_no_open_file(tool_repo):
    """Without a job on open no branch is named, so the Open workflow is
    not generated; a file left from before is removed and fails verify
    until then."""
    generate(tool_repo, base_config())
    assert (tool_repo.path / WORKFLOW).is_file()
    config = base_config()
    config["jobs"]["test"]["on"] = ["merge"]
    tool_repo.config(config)
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert (f"{WORKFLOW} is still there, but it is not generated (no job "
            "has open in on; generate removes it)") in result.stdout
    result = tool_repo.run("generate")
    assert result.returncode == 0
    assert f"removed {WORKFLOW} (no job has open in on" in result.stdout
    assert not (tool_repo.path / WORKFLOW).exists()
    assert tool_repo.run("verify").returncode == 0


def test_merge_skips_a_branch_deletion(tool_repo):
    generate(tool_repo, own_config())
    jobs = job_blocks((tool_repo.path / MERGE).read_text())
    assert "    if: ${{ !github.event.deleted }}\n" in jobs["decide"]
    assert ("    if: always() && !github.event.deleted && "
            "needs.decide.outputs.own_any == 'true'\n") in jobs["verdict"]
    assert "    needs: decide\n" in jobs["run-deploy"]


def test_merge_has_no_concurrency(tool_repo):
    text = generate_merge(tool_repo)
    assert "concurrency" not in text.split("\nname: Merge\n", 1)[1]
    assert "cancel-in-progress" not in text.split("\nname: Merge\n", 1)[1]


def test_merge_queue_waits_for_earlier_runs_on_the_branch(tool_repo):
    jobs = job_blocks(generate_merge(tool_repo))
    steps = steps_of(jobs["decide"])
    names = [s.split("\n", 1)[0] for s in steps]
    assert names[:4] == [
        "Mark the verdict pending",
        "Wait for earlier runs on this branch to finish",
        "Check out the commit", "Decide which jobs this change needs"]
    queue = steps[1]
    assert '"repos/$GITHUB_REPOSITORY/actions/runs"' in queue
    assert '-f branch="$BRANCH"' in queue
    assert 'select(.status != "completed")' in queue
    assert '.github/workflows/git-cicd-merge.yml' in queue
    assert '.github/workflows/git-cicd-manual.yml' in queue
    assert 'startswith(".github/workflows/git-cicd-manual-")' in queue
    assert "select(.id < (env.GITHUB_RUN_ID | tonumber))" in queue
    assert "actions: read" in jobs["decide"]


def test_merge_verdict_status_pending_first_and_final_last(tool_repo):
    generate(tool_repo, own_config())
    text = (tool_repo.path / MERGE).read_text()
    jobs = job_blocks(text)
    first = steps_of(jobs["decide"])[0]
    assert first.startswith(
        "Mark the verdict pending\n")
    assert "-f state=pending" in first
    assert 'statuses/$HEAD_SHA"' in first
    for job in ("decide", "verdict"):
        last = steps_of(jobs[job])[-1]
        assert last.startswith("Post the verdict\n")
        assert "        if: always()" in last
        assert "STATE=failure" in last
        assert "--verdict-out=" in steps_of(jobs[job])[-2]
    assert text.count('context="Verdict / git-cicd:verdict"') == 3
    assert text.count("HEAD_SHA: ${{ github.sha }}") >= 4


def test_merge_status_only_without_an_open_pull_request(tool_repo):
    """A pull request's Open run owns the status on its head commit: the
    Merge run posts neither pending nor final when an open pull request has
    the landed commit as its head."""
    generate(tool_repo, own_config())
    jobs = job_blocks((tool_repo.path / MERGE).read_text())
    for step in (steps_of(jobs["decide"])[0], steps_of(jobs["decide"])[-1],
                 steps_of(jobs["verdict"])[-1]):
        guard, post = step.split("--method POST", 1)
        assert '"repos/$GITHUB_REPOSITORY/commits/$HEAD_SHA/pulls"' in guard
        assert 'select(.state == "open" and .head.sha == env.HEAD_SHA)' \
            in guard
        assert 'if [ "$OPEN_PRS" != "0" ]; then' in guard
        assert "exit 0" in guard


def test_merge_rows_and_actions(tool_repo):
    generate(tool_repo, own_config())
    text = (tool_repo.path / MERGE).read_text()
    jobs = job_blocks(text)
    assert '    name: "Deploy / repo:deploy"\n' in jobs["run-deploy"]
    assert "    name: Checks / git-cicd:run\n" in jobs["decide"]
    assert "    name: Report / git-cicd:report\n" in jobs["verdict"]
    uses = re.findall(r"(?m)^\s*(?:- )?uses:\s*(\S+)", text)
    assert uses and all(re.fullmatch(
        r"actions/(checkout|upload-artifact|download-artifact)@v4", u)
        for u in uses), uses


# DELETE test_merge_write_permissions_only_on_the_run_job
# DELETE test_merge_run_job_has_full_history_and_tags


def test_verify_fails_on_a_hand_edit_of_the_merge_file(tool_repo):
    text = generate_merge(tool_repo)
    (tool_repo.path / MERGE).write_text(text.replace("fetch-tags: true",
                                                     "fetch-tags: false"))
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert "+          fetch-tags: true" in result.stdout
    assert f"{MERGE} (committed)" in result.stdout


def test_verify_fails_when_the_merge_file_is_missing(tool_repo):
    generate_merge(tool_repo)
    (tool_repo.path / MERGE).unlink()
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert f"{MERGE} is missing" in result.stdout


# ── manual: the Manual workflow ─────────────────────────────────────────────

def generate_manual(repo):
    generate(repo, base_config())
    return (repo.path / MANUAL).read_text()


def test_manual_file_is_written_with_the_dispatch_and_its_job(tool_repo):
    text = generate_manual(tool_repo)
    assert text.startswith(f"# {MANUAL} - GENERATED")
    assert '\nname: "Release / repo:release"\n' in text
    on = text.split("\non:\n", 1)[1].split("\npermissions:")[0]
    # a job without inputs: the dispatch has no form at all
    assert on == "  workflow_dispatch:\n"
    assert "push" not in on and "schedule" not in on
    assert "inputs.job" not in text and "JOB:" not in text
    assert (f'python3 {TOOL} decide --trigger=manual --job=release ') in text
    assert f"python3 {TOOL} run-jobs" in text
    assert f"python3 {TOOL} report --trigger=manual" in text
    for mark in ("__TOOL__", "__KEY__", "__NAME__", "__FILE__", "__FORM__"):
        assert mark not in text
    # the input appears only in env: entries
    for block in run_blocks(text):
        assert "inputs." not in block
    generate(tool_repo, own_config())
    text = (tool_repo.path / MANUAL_DEPLOY).read_text()
    assert f"python3 {TOOL} run-job deploy --trigger=manual" in text
    assert "run-job release" not in text


def test_manual_permissions_queue_and_checkout(tool_repo):
    generate(tool_repo, own_config())
    text = (tool_repo.path / MANUAL_DEPLOY).read_text()
    jobs = job_blocks(text)
    assert set(jobs) == {"decide", "run-deploy", "verdict"}
    assert text.split("\njobs:\n", 1)[0].endswith(
        "\npermissions:\n  contents: read\n")
    assert ("    permissions:\n      contents: write\n"
            "      pull-requests: write\n    steps:") in jobs["run-deploy"]
    assert ("    permissions:\n      contents: write\n"
            "      pull-requests: write\n      statuses: write\n"
            "      actions: read\n") in jobs["decide"]
    writes = re.findall(r"^\s*([a-z-]+):\s*write\s*$", text, re.M)
    assert sorted(writes) == ["contents", "contents", "pull-requests",
                              "pull-requests", "statuses", "statuses"]
    assert "concurrency" not in text.split(
        '\nname: "Deploy / repo:deploy"\n', 1)[1]
    merge = job_blocks((tool_repo.path / MERGE).read_text())
    queue = steps_of(jobs["decide"])[1]
    assert queue.startswith("Wait for earlier runs on this branch")
    assert queue == steps_of(merge["decide"])[1]
    for job in ("decide", "run-deploy"):
        checkout = [s for s in steps_of(jobs[job])
                    if s.startswith("Check out the commit")][0]
        assert "fetch-depth: 0" in checkout and "fetch-tags: true" in checkout


def test_manual_verdict_pending_first_and_final_last(tool_repo):
    generate(tool_repo, own_config())
    jobs = job_blocks((tool_repo.path / MANUAL_DEPLOY).read_text())
    merge = job_blocks((tool_repo.path / MERGE).read_text())
    first = steps_of(jobs["decide"])[0]
    assert first.startswith(
        "Mark the verdict pending\n")
    # the same no-open-pull-request rule as Merge
    assert first == steps_of(merge["decide"])[0]
    for job in ("decide", "verdict"):
        last = steps_of(jobs[job])[-1]
        assert last.startswith("Post the verdict\n")
        assert "        if: always()" in last
        assert last == steps_of(merge[job])[-1]
    assert "    if: always() && needs.decide.outputs.own_any == 'true'\n" \
        in jobs["verdict"]


def test_verify_fails_on_a_hand_edit_of_the_manual_file(tool_repo):
    text = generate_manual(tool_repo)
    (tool_repo.path / MANUAL).write_text(text.replace("--job=release",
                                                      "--job=test"))
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert f"{MANUAL} (committed)" in result.stdout


def test_manual_file_carries_the_form_as_json_through_env(tool_repo):
    generate(tool_repo, own_config())
    text = (tool_repo.path / MANUAL_DEPLOY).read_text()
    template = (TEMPLATES / "manual.yml").read_text()
    for t in (text, template):
        assert "CICD_MANUAL_INPUTS" not in t and "inputs.inputs" not in t
        assert "\n      inputs:\n" not in t  # no free-text inputs field
    jobs = job_blocks(text)
    entry = "          CICD_MANUAL_FORM: ${{ toJSON(inputs) }}\n"
    names = [s.split("\n", 1)[0] for s in steps_of(jobs["decide"])]
    for name in ("Decide whether the job may run",
                 "Run the config's jobs (each in its own log group)"):
        assert entry in steps_of(jobs["decide"])[names.index(name)]
    assert entry in steps_of(jobs["run-deploy"])[1]
    header = text.split('\nname: "Deploy / repo:deploy"\n')[0]
    assert text.count("CICD_MANUAL_FORM") == 3 + header.count(
        "CICD_MANUAL_FORM")
    for block in run_blocks(text):
        assert "${{" not in block and "CICD_MANUAL_FORM" not in block


HOSTILE = [
    "it's \"quoted\": # not a comment",
    "  $HOME `id` $(id) {{ braces }} ${ x }  ",
    "- a: [b, {c: d}] & *anchor !tag | > %",
]
HOSTILE_LINES = ["two\nlines: x", "\n# leading newline", "back\\slash\t\r"]


def hostile_config():
    return {"jobs": {
        "zz-hostile_job": {
            "on": ["open"], "branches": ["main"], "steps": ["ci/test.sh"],
            "inputs": {
                "first": {"description": HOSTILE[0], "default": HOSTILE[1]},
                "second": {"description": HOSTILE[1],
                           "choices": HOSTILE + HOSTILE_LINES,
                           "default": HOSTILE_LINES[0]},
                "third": {"description": HOSTILE[2],
                          "default": HOSTILE_LINES[1]}}},
        "true": {"on": ["merge"], "branches": ["main"],
                 "steps": ["ci/bump.sh"],
                 "inputs": {"fourth": {"description": HOSTILE[2],
                                       "default": HOSTILE_LINES[2]}}},
        "nightly-hostile": {"on": ["cron"], "branches": ["main"],
                            "cron": "0 3 * * *", "steps": ["ci/test.sh"]},
    }}


def form_fields(text):
    """{field: {key: value}} of the Manual workflow's workflow_dispatch
    inputs, each scalar read with json.loads; asserts every line of the
    block has the shape the generator writes."""
    on = text.split("\non:\n  workflow_dispatch:\n", 1)[1]
    if not on.startswith("    inputs:\n"):
        return {}
    on = on[len("    inputs:\n"):]
    block = on.split("\npermissions:")[0].rstrip("\n").split("\n")
    fields, field, key = {}, None, None
    for line in block:
        if not line:
            continue
        m = re.fullmatch(r"      ([a-z][a-z0-9_]*):", line)
        if m:
            field = fields.setdefault(m.group(1), {})
            continue
        m = re.fullmatch(r"        (description|default): (\".*\")", line)
        if m:
            field[m.group(1)] = json.loads(m.group(2))
            continue
        m = re.fullmatch(r"        (required): (true|false)", line)
        if m:
            field["required"] = m.group(2) == "true"
            continue
        m = re.fullmatch(r"        type: (choice|string)", line)
        if m:
            field["type"] = m.group(1)
            continue
        if line == "        options:":
            field["options"] = []
            continue
        m = re.fullmatch(r"          - (\".*\")", line)
        assert m, line
        field["options"].append(json.loads(m.group(1)))
    return fields


def test_hostile_declarations_cannot_change_the_files(tool_repo):
    config = hostile_config()
    generate(tool_repo, config)
    files = generated_files(tool_repo)
    hostile = files["git-cicd-manual-zz-hostile_job.yml"]
    fields = form_fields(hostile)
    assert list(fields) == ["first", "second", "third"]
    assert fields["first"]["description"] == HOSTILE[0]
    assert fields["first"]["default"] == HOSTILE[1]
    assert fields["second"]["options"] == HOSTILE + HOSTILE_LINES
    assert fields["second"]["default"] == HOSTILE_LINES[0]
    assert fields["third"]["default"] == HOSTILE_LINES[1]
    fields = form_fields(files["git-cicd-manual-true.yml"])
    assert list(fields) == ["fourth"]
    assert fields["fourth"]["default"] == HOSTILE_LINES[2]
    assert form_fields(files["git-cicd-manual-nightly-hostile.yml"]) == {}
    # every value stays on its one line
    for name in ("zz-hostile_job", "true", "nightly-hostile"):
        manual = files[f"git-cicd-manual-{name}.yml"]
        for value in HOSTILE_LINES:
            assert value not in manual
    # the rest of the file is the template's
    loaded = git_cicd.load_config(str(tool_repo.path))
    form = git_cicd.form_block(loaded, "zz-hostile_job")
    template = (TEMPLATES / "manual.yml").read_text().replace(
        "__FILE__", manual_path("zz-hostile_job")).replace(
        "__KEY__", "zz-hostile_job").replace(
        "__NAME__", '"Zz Hostile Job / repo:zz-hostile_job"')
    assert hostile.replace(form, "__FORM__\n", 1) == bare(template)
    # no run: block of any generated file holds a value from the config
    values = set(HOSTILE + HOSTILE_LINES)
    values |= {v.strip() for v in values}
    assert sorted(files) == ["git-cicd-cron.yml",
                             "git-cicd-manual-nightly-hostile.yml",
                             "git-cicd-manual-true.yml",
                             "git-cicd-manual-zz-hostile_job.yml",
                             "git-cicd-merge.yml", "git-cicd-open.yml"]
    for name, text in files.items():
        for block in run_blocks(text):
            for value in values:
                assert value not in block, (name, value)
                for line in value.split("\n"):
                    assert not line.strip() or line not in block, (name, line)
            # a job's key, a validated word, is written only as the job its
            # own manual workflow decides for
            for key in ("zz-hostile_job", "nightly-hostile"):
                rest = block.replace(f"--job={key} ", "")
                assert key not in rest, (name, key)
    assert tool_repo.run("verify").returncode == 0


def test_declared_inputs_change_only_the_manual_form(tool_repo):
    generate(tool_repo, base_config())
    files_a = generated_files(tool_repo)
    config = base_config()
    config["jobs"]["release"]["inputs"] = {
        "bump_type": {"choices": ["patch", "minor"], "default": "patch"}}
    generate(tool_repo, config)
    files_b = generated_files(tool_repo)
    assert sorted(files_b) == sorted(files_a)
    for name in files_a:
        if name != "git-cicd-manual-release.yml":
            assert files_b[name] == files_a[name], name
    field = ('    inputs:\n'
             '      bump_type:\n'
             '        description: ""\n'
             '        required: false\n        default: "patch"\n'
             '        type: choice\n        options:\n'
             '          - "patch"\n          - "minor"\n')
    a = files_a["git-cicd-manual-release.yml"]
    b = files_b["git-cicd-manual-release.yml"]
    assert b.count(field) == 1
    assert b.replace(field, "", 1) == a


FORM_CONFIG = {"jobs": {
    "release": {"on": ["merge"], "branches": ["main"], "steps": ["ci/bump.sh"],
                "inputs": {
                    "bump_type": {"description": "Version bump type",
                                  "choices": ["patch", "minor", "major"],
                                  "default": "patch"},
                    "dry_run": {"description": "Only say what would happen",
                                "choices": ["true", "false"],
                                "default": "false"},
                    "note": {"description": "A note"}}},
    "test": {"on": ["open"], "branches": ["**"], "steps": ["ci/test.sh"],
             "manual": False,
             "inputs": {"only": {"description": "Not in the form"},
                        "job": {}}},
    "update": {"on": [], "branches": ["main"], "steps": ["ci/other.sh"],
               "inputs": {
                   "dry_run": {"description": "Update's own dry run",
                               "choices": ["true", "false"],
                               "default": "false"},
                   "vendor": {"default": "all"},
                   "token": {"required": True}}},
}}

# the form of release's manual workflow
FORM = (
    '      bump_type:\n'
    '        description: "Version bump type"\n'
    '        required: false\n'
    '        default: "patch"\n'
    '        type: choice\n'
    '        options:\n'
    '          - "patch"\n'
    '          - "minor"\n'
    '          - "major"\n'
    '      dry_run:\n'
    '        description: "Only say what would happen"\n'
    '        required: false\n'
    '        default: "false"\n'
    '        type: choice\n'
    '        options:\n'
    '          - "true"\n'
    '          - "false"\n'
    '      note:\n'
    '        description: "A note"\n'
    '        required: false\n'
    '        type: string\n')
# the form of update's manual workflow
UPDATE_FORM = (
    '      dry_run:\n'
    '        description: "Update\'s own dry run"\n'
    '        required: false\n'
    '        default: "false"\n'
    '        type: choice\n'
    '        options:\n'
    '          - "true"\n'
    '          - "false"\n'
    '      vendor:\n'
    '        description: ""\n'
    '        required: false\n'
    '        default: "all"\n'
    '        type: string\n'
    '      token:\n'
    '        description: ""\n'
    '        required: true\n'
    '        type: string\n')


def test_manual_form_lists_manual_jobs_and_their_inputs(tool_repo):
    generate(tool_repo, FORM_CONFIG)
    text = (tool_repo.path / MANUAL).read_text()
    on = text.split("\non:\n", 1)[1].split("\npermissions:")[0]
    assert on == "  workflow_dispatch:\n    inputs:\n" + FORM
    text = (tool_repo.path / manual_path("update")).read_text()
    on = text.split("\non:\n", 1)[1].split("\npermissions:")[0]
    assert on == "  workflow_dispatch:\n    inputs:\n" + UPDATE_FORM
    # test says "manual": false: no workflow of its own
    assert not (tool_repo.path / manual_path("test")).exists()
    assert tool_repo.run("verify").returncode == 0


def test_each_job_gets_its_own_field_of_a_shared_input_name(tool_repo):
    """Two jobs declaring an input of one name with different descriptions,
    defaults and choices each get their own field in their own file, with
    no names of jobs appended; a job without inputs has no form fields."""
    def job(inputs):
        return {"on": [], "branches": ["main"], "steps": ["ci/test.sh"],
                "inputs": inputs}
    config = {"jobs": {
        "a": job({"shared": {"description": "For a", "default": "x"},
                  "a": {}}),
        "b": job({"shared": {"description": "For b",
                             "choices": ["p", "q"], "required": True}}),
        "c": job({})}}
    generated(tool_repo, config)
    fields = {n: form_fields((tool_repo.path / manual_path(n)).read_text())
              for n in "abc"}
    assert fields["a"] == {
        "shared": {"description": "For a", "required": False,
                   "default": "x", "type": "string"},
        "a": {"description": "", "required": False, "type": "string"}}
    assert fields["b"] == {
        "shared": {"description": "For b", "required": True,
                   "type": "choice", "options": ["p", "q"]}}
    assert fields["c"] == {}
    assert "    inputs:" not in (tool_repo.path / manual_path("c")).read_text()
    assert tool_repo.run("verify").returncode == 0


def test_form_is_the_declared_inputs_in_order(tool_repo):
    """Text, default, required and choice inputs, in the order declared."""
    tool_repo.config({"jobs": {"j": {
        "on": [], "branches": ["main"], "steps": ["ci/test.sh"],
        "inputs": {"zeta": {"choices": ["1", "2"], "default": "2",
                            "description": "Z"},
                   "alpha": {"required": True, "description": "A"},
                   "mid": {"default": "m"},
                   "text": {}}}}})
    form = git_cicd.form_block(git_cicd.load_config(str(tool_repo.path)), "j")
    assert form == (
        "    inputs:\n"
        "      zeta:\n        description: \"Z\"\n        required: false\n"
        "        default: \"2\"\n        type: choice\n        options:\n"
        "          - \"1\"\n          - \"2\"\n"
        "      alpha:\n        description: \"A\"\n        required: true\n"
        "        type: string\n"
        "      mid:\n        description: \"\"\n        required: false\n"
        "        default: \"m\"\n        type: string\n"
        "      text:\n        description: \"\"\n        required: false\n"
        "        type: string\n")


def test_no_manual_job_no_manual_file(tool_repo):
    generate(tool_repo, base_config())
    assert (tool_repo.path / MANUAL).exists()
    config = base_config()
    for job in config["jobs"].values():
        job["manual"] = False
    tool_repo.config(config)
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert (f"{MANUAL} is still there, but it is not generated (no job "
            "release allows manual runs; generate removes it)") in \
        result.stdout
    assert f"run: {TOOL} generate and commit" in result.stdout
    assert f"and the removal of {MANUAL}" in result.stdout
    result = tool_repo.run("generate")
    assert result.returncode == 0
    assert f"removed {MANUAL} (no job release allows manual runs" in \
        result.stdout
    assert f"removed {MANUAL_TEST} (no job test allows manual runs" in \
        result.stdout
    assert not (tool_repo.path / MANUAL).exists()
    assert tool_repo.run("verify").returncode == 0
    assert sorted(generated_files(tool_repo)) == ["git-cicd-merge.yml",
                                                  "git-cicd-open.yml"]


@pytest.mark.parametrize("change", ["add", "change", "new_job", "not_manual"])
def test_verify_fails_until_the_form_is_regenerated(tool_repo, change):
    generate(tool_repo, FORM_CONFIG)
    config = json.loads(json.dumps(FORM_CONFIG))
    if change == "add":
        config["jobs"]["release"]["inputs"]["extra"] = {}
    elif change == "change":
        config["jobs"]["release"]["inputs"]["bump_type"]["default"] = "minor"
    elif change == "new_job":
        config["jobs"]["another"] = {"on": [], "branches": ["main"],
                                     "steps": ["ci/test.sh"]}
    else:
        config["jobs"]["update"]["manual"] = False
    tool_repo.config(config)
    result = tool_repo.run("verify")
    assert result.returncode == 1
    if change == "new_job":
        assert f"{manual_path('another')} is missing" in result.stdout
    elif change == "not_manual":
        assert (f"{manual_path('update')} is still there, but it is not "
                "generated") in result.stdout
    else:
        assert f"{MANUAL} (committed)" in result.stdout
    assert f"run: {TOOL} generate and commit {WORKFLOW}" in result.stdout
    assert tool_repo.run("generate").returncode == 0
    assert tool_repo.run("verify").returncode == 0


@pytest.mark.installed_tools
def test_open_merge_cron_ignore_inputs_and_manual_flags(tool_repo):
    """Only the manual template holds the form: the open, merge and cron
    files are what their templates give, whatever the inputs and flags, and
    this repository's committed copies are what the templates give (it has
    no cron job, so no cron file)."""
    config = json.loads(json.dumps(FORM_CONFIG))
    config["jobs"]["nightly"] = {"on": ["cron"], "branches": ["main"],
                                 "cron": "0 3 * * *", "steps": ["ci/test.sh"]}
    tool_repo.config(config)
    loaded = git_cicd.load_config(str(tool_repo.path))
    bare = git_cicd.load_config(str(tool_repo.path))
    for job in bare["jobs"].values():
        job["inputs"] = {}
        job["manual"] = False
    own = git_cicd.load_config(str(REPO_ROOT))
    committed_with = Path(own_tool().__file__).parent / "templates" / "workflows"
    for trigger in ("open", "merge", "cron"):
        template = (TEMPLATES / f"{trigger}.yml").read_text()
        assert "__FORM__" not in template
        assert git_cicd.render_workflow(loaded, TOOL, template) == \
            git_cicd.render_workflow(bare, TOOL, template), trigger
        path = git_cicd.WORKFLOWS[trigger][1]
        if trigger == "cron":
            assert not (REPO_ROOT / path).exists()
            continue
        installed = (committed_with / f"{trigger}.yml").read_text()
        assert own_tool().render_workflow(own, own_tool_path(), installed) == \
            (REPO_ROOT / path).read_text(), path


# ── cron: the Cron workflow ─────────────────────────────────────────────────

def cron_config():
    # not run by hand, so the Manual form is base_config()'s
    config = base_config()
    config["jobs"]["nightly"] = {"on": ["cron"], "branches": ["main", "dev"],
                                 "cron": "0 3 * * *", "steps": ["ci/test.sh"],
                                 "manual": False}
    config["jobs"]["weekly"] = {"on": ["cron", "open"], "branches": ["main"],
                                "cron": "0 9 * * 1", "steps": ["ci/test.sh"],
                                "manual": False}
    config["jobs"]["again"] = {"on": ["cron"], "branches": ["dev"],
                               "cron": "0 3 * * *", "steps": ["ci/other.sh"],
                               "manual": False}
    return config


def generate_cron(repo, config=None):
    generate(repo, config or cron_config())
    return (repo.path / CRON).read_text()


def test_cron_file_has_one_schedule_entry_per_distinct_expression(tool_repo):
    text = generate_cron(tool_repo)
    assert text.startswith(f"# {CRON} - GENERATED")
    assert "\nname: Cron\n" in text
    assert ('\non:\n  schedule:\n    - cron: "0 3 * * *"\n'
            '    - cron: "0 9 * * 1"\n\npermissions:') in text
    assert "__SCHEDULE__" not in text and "__TOOL__" not in text
    assert "CRON: ${{ github.event.schedule }}" in text
    assert f'python3 {TOOL} decide --trigger=cron --cron="$CRON"' in text
    assert f"python3 {TOOL} report --trigger=cron" in text


def test_cron_file_no_expressions_in_run_blocks(tool_repo):
    blocks = run_blocks(generate_cron(tool_repo))
    assert len(blocks) == 6
    for block in blocks:
        assert "${{" not in block, block
    blocks = run_blocks(generate_cron(tool_repo, own_config()))
    assert len(blocks) == 10
    for block in blocks:
        assert "${{" not in block, block


def test_cron_permissions_and_no_queue(tool_repo):
    text = generate_cron(tool_repo, own_config())
    jobs = job_blocks(text)
    assert set(jobs) == {"decide", "run-deploy", "verdict"}
    assert text.split("\njobs:\n", 1)[0].endswith(
        "\npermissions:\n  contents: read\n")
    assert ("    permissions:\n      contents: write\n"
            "      pull-requests: write\n    strategy:") in jobs["run-deploy"]
    assert ("    permissions:\n      contents: write\n"
            "      pull-requests: write\n      statuses: write\n"
            "    outputs:") in jobs["decide"]
    assert ("    permissions:\n      contents: read\n      statuses: write\n"
            "      pull-requests: read\n") in jobs["verdict"]
    body = text.split("\nname: Cron\n", 1)[1]
    assert "concurrency" not in body and "actions/runs\"" not in body
    for job in ("decide", "run-deploy"):
        checkout = steps_of(jobs[job])[0]
        assert "fetch-depth: 0" in checkout and "fetch-tags: true" in checkout
    run = jobs["run-deploy"]
    assert ("ref: ${{ fromJSON(needs.decide.outputs.heads)[matrix.branch] }}"
            in steps_of(run)[0])
    assert ("branch: ${{ fromJSON(needs.decide.outputs.own_branches)"
            "['deploy'] }}") in run
    assert ("max-parallel: ${{ fromJSON(needs.decide.outputs.max_parallel) "
            "}}") in run
    assert "name: git-cicd-result-deploy-${{ strategy.job-index }}" in run


def test_cron_verdict_per_branch_pending_then_final_last(tool_repo):
    jobs = job_blocks(generate_cron(tool_repo, own_config()))
    names = [s.split("\n", 1)[0] for s in steps_of(jobs["decide"])]
    assert names[:3] == ["Check out the commit",
                         "Decide which jobs this schedule needs",
                         "Mark the verdict pending"]
    pending = steps_of(jobs["decide"])[2]
    assert "jq -r '.heads[] | select(. != null)'" in pending
    assert "-f state=pending" in pending
    for job in ("decide", "verdict"):
        last = steps_of(jobs[job])[-1]
        assert last.startswith("Post the verdict\n")
        assert "        if: always()" in last
        assert "read -r HEAD_SHA STATE DESCRIPTION" in last
        assert "tfailure\\tFAILED - the report did not run to the end" in last
        for step in (pending, last):
            assert 'select(.state == "open" and .head.sha == env.HEAD_SHA)' \
                in step
            assert "continue" in step


def test_no_cron_job_no_cron_file(tool_repo):
    generate(tool_repo, base_config())
    assert not (tool_repo.path / CRON).exists()
    assert tool_repo.run("verify").returncode == 0


def test_generate_removes_a_cron_file_without_cron_jobs(tool_repo):
    generate_cron(tool_repo)
    tool_repo.config(base_config())
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert (f"{CRON} is still there, but it is not generated (no job has "
            "cron in on; generate removes it)") in result.stdout
    assert f"and the removal of {CRON}" in result.stdout
    result = tool_repo.run("generate")
    assert result.returncode == 0
    assert f"removed {CRON} (no job has cron in on" in result.stdout
    assert not (tool_repo.path / CRON).exists()
    assert tool_repo.run("verify").returncode == 0


def test_stale_schedule_block_fails_verify(tool_repo):
    generate_cron(tool_repo)
    config = cron_config()
    config["jobs"]["weekly"]["cron"] = "0 10 * * 1"
    tool_repo.config(config)
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert '-    - cron: "0 9 * * 1"' in result.stdout
    assert '+    - cron: "0 10 * * 1"' in result.stdout


def test_verify_fails_on_a_hand_edit_of_the_cron_file(tool_repo):
    text = generate_cron(tool_repo)
    (tool_repo.path / CRON).write_text(text.replace("fetch-tags: true", ""))
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert f"{CRON} (committed)" in result.stdout


def test_cron_jobs_change_only_the_cron_file(tool_repo):
    generate(tool_repo, base_config())
    before = generated_files(tool_repo)
    generate_cron(tool_repo)
    after = generated_files(tool_repo)
    assert sorted(after) == sorted(list(before) + ["git-cicd-cron.yml"])
    for name, text in before.items():
        assert after[name] == text


def test_generate_refuses_a_tool_path_the_workflow_cannot_hold(repo):
    repo.config({"jobs": {}})
    repo.install_tool("tools/my cicd")
    result = repo.run("generate")
    assert result.returncode == 2
    assert result.stderr.strip() == (
        "git-cicd: the tool path 'tools/my cicd/git-cicd' contains characters "
        "the generated workflow does not accept")


def test_generate_without_templates_names_the_missing_template(repo):
    repo.script("ci/test.sh")
    repo.config(open_config(["**"]))
    repo.install_tool()
    template = repo.tool.parent / "templates" / "workflows" / "open.yml"
    template.unlink()
    result = repo.run("generate")
    assert result.returncode == 2
    assert result.stderr.strip().startswith(
        f"git-cicd: cannot read the workflow template {template}: ")
    assert "No such file or directory" in result.stderr


# ── a run that needs no job ─────────────────────────────────────────────────

def test_form_block_is_empty_without_manual_jobs():
    config = {"jobs": {"t": {"manual": False, "inputs": {}, "on": ["open"],
                             "cron": None}}}
    assert git_cicd.form_block(config, "t") == ""
    assert git_cicd.rendered_triggers(config) == ["open"]
    assert git_cicd.stale_triggers(config) == ["merge", "cron"]
    assert git_cicd.generated_paths(config) == [WORKFLOW]
    # a job without inputs has a form with no fields (and no `inputs:`)
    config["jobs"]["t"]["manual"] = True
    assert git_cicd.form_block(config, "t") == ""


# ── the repository's name in the Manual form ────────────────────────────────

def test_form_uses_the_configured_repository_over_origin(tool_repo):
    tool_repo.git("remote", "add", "origin",
                  "https://example.invalid/someone/from-origin.git")
    generate(tool_repo, base_config())
    text = (tool_repo.path / MANUAL_TEST).read_text()
    assert '\nname: "Test / from-origin:test"\n' in text
    generate(tool_repo, base_config(repository="chosen"))
    text = (tool_repo.path / MANUAL_TEST).read_text()
    assert '\nname: "Test / chosen:test"\n' in text
    assert "from-origin" not in text


def test_no_environment_variable_names_the_repository(tool_repo):
    """generate and verify resolve the name the same way with or without
    the platform's variables: a file generated outside CI verifies inside."""
    generate(tool_repo, base_config())
    before = (tool_repo.path / MANUAL_TEST).read_text()
    env = {"GITHUB_REPOSITORY": "someone/else", "GITHUB_ACTIONS": "true",
           "CI": "true"}
    result = tool_repo.run("verify", env=env)
    assert result.returncode == 0, result.stdout + result.stderr
    assert tool_repo.run("generate", env=env).returncode == 0
    assert (tool_repo.path / MANUAL_TEST).read_text() == before
    assert "/ else:" not in before and "/ repo:test" in before


def test_verify_says_when_only_the_repository_name_differs(tool_repo):
    generate(tool_repo, base_config())
    tool_repo.git("remote", "add", "origin", "git@example.invalid:o/moved.git")
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert (f"{MANUAL} differs only in the repository's name: it was "
            "generated for 'repo', and this checkout's name is 'moved' (the "
            "origin remote's URL). The name never comes from the "
            "environment; when the file is right, set \"repository\": "
            "\"repo\" in the config, otherwise run "
            f"{TOOL} generate and commit {MANUAL}") in result.stdout
    # following the advice makes verify pass
    tool_repo.config(base_config(repository="repo"))
    assert tool_repo.run("verify").returncode == 0


def test_verify_gives_a_diff_when_more_than_the_name_differs(tool_repo):
    generate(tool_repo, base_config())
    path = tool_repo.path / MANUAL
    path.write_text(path.read_text().replace("\nname: ", "\nname: Other",
                                             1))
    tool_repo.git("remote", "add", "origin", "git@example.invalid:o/moved.git")
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert f"{MANUAL} differs only in the repository's name" not in \
        result.stdout
    assert '-name: Other"Release / repo:release"' in result.stdout


def test_committed_repo_reads_the_workflow_name():
    config = {"jobs": {
        "a": {"title": "A", "manual": True},
        "b": {"title": "B", "manual": True}}}
    text = '# name: "A / no:a"\non:\nname: "A / old:a"\n'
    assert git_cicd._committed_repo(config, text, "new", "a") == "old"
    assert git_cicd._committed_repo(config, text, "old", "a") is None
    # another job's name, or not a row of the job
    assert git_cicd._committed_repo(config, text, "new", "b") is None
    assert git_cicd._committed_repo(config, 'name: "Other / x:a"\n', "new",
                                    "a") is None
    assert git_cicd._committed_repo(config, 'name: "A / :a"\n', "new",
                                    "a") is None
    assert git_cicd._committed_repo(config, 'name: "not \\q json"\n',
                                    "new", "a") is None
    assert git_cicd._committed_repo(config, "name: Open\n", "new",
                                    "a") is None
    assert git_cicd._committed_repo(config, "", "new", "a") is None
    # not a manual workflow, or a job the config does not have
    assert git_cicd._committed_repo(config, text, "new") is None
    assert git_cicd._committed_repo(config, text, "new", "gone") is None


@pytest.mark.parametrize("name", ["${{ github.token }}", "a\nb"])
def test_a_repository_name_that_cannot_be_written_is_refused(name):
    config = {"jobs": {"t": {"title": "T", "manual": True, "inputs": {},
                             "on": [], "cron": None, "permissions": {}}},
              "repository": None}
    with pytest.raises(git_cicd.UsageError,
                       match="cannot be written into a workflow"):
        git_cicd.render_workflows(config, "git-cicd", repo=name)


def test_render_without_a_repo_uses_the_config_or_a_placeholder():
    config = {"jobs": {"t": {"title": "T", "manual": True, "inputs": {},
                             "on": [], "cron": None, "permissions": {}}}}
    text = git_cicd.render_workflows(config, "git-cicd")[manual_path("t")]
    assert '\nname: "T / repository:t"\n' in text
    config["repository"] = "named"
    text = git_cicd.render_workflows(config, "git-cicd")[manual_path("t")]
    assert '\nname: "T / named:t"\n' in text


def test_manual_decide_reads_the_role_with_the_workflows_own_token(tool_repo):
    """The Manual workflow supplies the fact: the repository permission of
    whoever started the run, read with the workflow's own token, mapped to
    admin, write, read or empty, and passed to decide only through env."""
    text = generate_manual(tool_repo)
    jobs = job_blocks(text)
    steps = steps_of(jobs["decide"])
    role, decide = steps[3], steps[4]
    assert role.startswith("Read the starter's role")
    assert "          GH_TOKEN: ${{ github.token }}\n" in role
    assert "          ACTOR: ${{ github.triggering_actor }}\n" in role
    assert ('gh api "repos/$GITHUB_REPOSITORY/collaborators/$ACTOR/permission"'
            in role)
    assert "admin|write|read) ROLE=\"$PERMISSION\" ;;" in role
    assert '*) ROLE="" ;;' in role
    assert "secrets." not in role
    assert decide.startswith("Decide whether the job may run")
    assert ("          CICD_ACTOR_ROLE: ${{ steps.role.outputs.role }}\n"
            in decide)
    assert "          CICD_ACTOR: ${{ github.triggering_actor }}\n" in decide
    for block in run_blocks(text):
        assert "${{" not in block
        assert "triggering_actor" not in block


@pytest.mark.parametrize("answer,code,role", [
    ("admin", 0, "admin"), ("write", 0, "write"), ("read", 0, "read"),
    ("maintain", 0, ""), ("none", 0, ""), ("", 0, ""),
    ("admin\nwrite", 0, ""), ("$(id)", 0, ""), ("admin", 1, ""),
])
def test_manual_role_step_maps_the_permission(tmp_path, answer, code, role):
    """The role step's shell, run with a fake gh (no token, no network):
    only admin, write and read pass through; anything else, or a failed
    read, is empty."""
    import subprocess
    text = (TEMPLATES / "manual.yml").read_text()
    (block,) = [b for b in run_blocks(text) if "collaborators" in b]
    fake = tmp_path / "bin"
    fake.mkdir()
    calls = tmp_path / "calls"
    gh = fake / "gh"
    gh.write_text("#!/bin/sh\n"
                  f"printf '%s\\n' \"$@\" > '{calls}'\n"
                  f"printf '%s\\n' \"$GH_ANSWER\"\n"
                  f"exit {code}\n")
    gh.chmod(0o755)
    out = tmp_path / "output"
    env = {"PATH": f"{fake}:/usr/bin:/bin", "GITHUB_OUTPUT": str(out),
           "GITHUB_REPOSITORY": "owner/repo", "ACTOR": "octo",
           "GH_TOKEN": "", "GH_ANSWER": answer}
    result = subprocess.run(["bash", "-e", "-c", block], env=env,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert out.read_text() == f"role={role}\n"
    assert calls.read_text().splitlines() == [
        "api", "repos/owner/repo/collaborators/octo/permission",
        "--jq", ".permission"]


# ── included jobs ───────────────────────────────────────────────────────────

SHARED = "shared/jobs.json"
ALL_FILES = (WORKFLOW, MERGE, CRON)


def write_shared(repo, jobs):
    repo.write(SHARED, json.dumps({"jobs": jobs}, indent=2) + "\n")


def generated(repo, config):
    """Generate for the config; return {path: text} of the files written."""
    repo.config(config)
    result = repo.run("generate")
    assert result.returncode == 0, result.stderr
    return {f".github/workflows/{p.name}": p.read_text()
            for p in sorted((repo.path / ".github" / "workflows")
                            .glob("*.yml"))}


INCLUDED_JOBS = {
    "publish": {"name": "Publish", "on": ["merge"],
                "branches": ["main", "release/*"], "steps": ["ci/other.sh"],
                "secrets": ["CICD_WRITE_TOKEN"],
                "permissions": {"packages": "write"},
                "inputs": {"channel": {"description": "Channel",
                                       "choices": ["stable", "beta"],
                                       "default": "stable"}}},
    "nightly": {"on": ["cron"], "cron": "0 3 * * *", "branches": ["main"],
                "steps": ["ci/other.sh"]},
}
INCLUDE_LINE = {"path": SHARED, "jobs": {
    "publish": {"secrets": ["CICD_WRITE_TOKEN"],
                "permissions": {"packages": "write"}},
    "nightly": {}}}


def test_included_jobs_generate_as_declared_jobs(tool_repo):
    """The same jobs declared directly and taken from an include line
    generate byte-identical workflows."""
    direct = base_config()
    direct["jobs"].update(INCLUDED_JOBS)
    expected = generated(tool_repo, direct)
    assert set(expected) == set(ALL_FILES) | {
        manual_path(n) for n in ("test", "release", "publish", "nightly")}
    for path in expected:
        (tool_repo.path / path).unlink()
    write_shared(tool_repo, INCLUDED_JOBS)
    assert generated(tool_repo, base_config(include=[INCLUDE_LINE])) == \
        expected
    assert tool_repo.run("verify").returncode == 0


def test_included_merge_job_makes_the_merge_workflow(tool_repo):
    config = {"jobs": {"test": base_config()["jobs"]["test"]}}
    assert MERGE not in generated(tool_repo, config)
    write_shared(tool_repo, INCLUDED_JOBS)
    config["include"] = [{"path": SHARED, "jobs": {"publish": {
        "secrets": ["CICD_WRITE_TOKEN"],
        "permissions": {"packages": "write"}}}}]
    files = generated(tool_repo, config)
    assert merge_trigger(files[MERGE]) == "['main', 'release/*']"
    assert CRON not in files


def test_included_manual_job_has_its_manual_workflow(tool_repo):
    write_shared(tool_repo, INCLUDED_JOBS)
    files = generated(tool_repo, base_config(include=[INCLUDE_LINE],
                                             repository="repo"))
    text = files[manual_path("publish")]
    assert '\nname: "Publish / repo:publish"\n' in text
    on = text.split("\non:\n", 1)[1].split("\npermissions:")[0]
    assert "      channel:\n" in on
    assert '        description: "Channel"\n' in on
    assert '\nname: "Nightly / repo:nightly"\n' in \
        files[manual_path("nightly")]


def test_verify_follows_a_change_to_an_included_job(tool_repo):
    write_shared(tool_repo, INCLUDED_JOBS)
    config = base_config(include=[INCLUDE_LINE])
    generated(tool_repo, config)
    assert tool_repo.run("verify").returncode == 0
    # a job no include line names changes nothing
    jobs = json.loads(json.dumps(INCLUDED_JOBS))
    jobs["unnamed"] = {"on": ["merge"], "branches": ["dev"],
                       "steps": ["ci/other.sh"]}
    write_shared(tool_repo, jobs)
    assert tool_repo.run("verify").returncode == 0
    # a taken job's branches change: verify fails until generate runs
    jobs["publish"]["branches"] = ["main", "dev"]
    write_shared(tool_repo, jobs)
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert "+    branches: ['main', 'dev']" in result.stdout
    assert (f"the workflows do not match the config; run: {TOOL} generate "
            "and commit") in result.stdout
    assert tool_repo.run("generate").returncode == 0
    assert tool_repo.run("verify").returncode == 0
    # a taken job's on changes: the Cron workflow is no longer needed
    jobs["nightly"]["on"] = []
    del jobs["nightly"]["cron"]
    write_shared(tool_repo, jobs)
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert CRON in result.stdout
    assert tool_repo.run("generate").returncode == 0
    assert tool_repo.run("verify").returncode == 0


def own_config():
    """base_config() with a job of its own on every trigger: `deploy`
    declares a secret."""
    config = base_config()
    config["jobs"]["deploy"] = {
        "name": "Deploy", "on": ["open", "merge", "cron"],
        "branches": ["main"], "cron": "0 5 * * *", "steps": ["ci/other.sh"],
        "secrets": ["CICD_WRITE_TOKEN", "CICD_READ_TOKEN"]}
    return config


def test_secret_declarations_give_the_job_its_own_runner(tool_repo):
    """A secret declaration takes a job out of decide's runner job: it gets
    a runner job of its own whose step carries exactly the secrets it
    declares, and decide's job carries none."""
    plain = generate(tool_repo, base_config())
    texts = {p: (tool_repo.path / p).read_text()
             for p in (MERGE, MANUAL, MANUAL_TEST)}
    config = base_config()
    config["jobs"]["test"]["secrets"] = ["CICD_READ_TOKEN"]
    config["jobs"]["release"]["secrets"] = ["CICD_WRITE_TOKEN",
                                         "CICD_READ_TOKEN"]
    text = generate(tool_repo, config)
    assert text != plain
    jobs = job_blocks(text)
    assert set(jobs) == {"decide", "run-test", "verdict"}
    used = [line for line in text.splitlines() if "secrets." in line]
    assert used == secret_lines(["CICD_READ_TOKEN"])
    assert "secrets." not in jobs["decide"]
    merge = job_blocks((tool_repo.path / MERGE).read_text())
    assert set(merge) == {"decide", "run-release", "verdict"}
    assert [line for line in merge["run-release"].splitlines()
            if "secrets." in line] == secret_lines(["CICD_WRITE_TOKEN",
                                                    "CICD_READ_TOKEN"])
    # each manual workflow has the runner job of its own job only
    for path, name in ((MANUAL, "release"), (MANUAL_TEST, "test")):
        manual = (tool_repo.path / path).read_text()
        assert manual != texts[path]
        assert set(job_blocks(manual)) == {"decide", f"run-{name}",
                                           "verdict"}


DECIDE_CONCURRENCY = (
    "    concurrency:\n"
    "      group: git-cicd-open-${{ github.event.pull_request.number }}\n"
    "      cancel-in-progress: true\n")


def test_concurrency_on_the_jobs_of_a_pull_request(tool_repo):
    """No concurrency at the workflow level: a run waiting on one would have
    no job, so no check and no status. A newer push cancels the older run's
    decide (one group per pull request) and each of its jobs of their own
    (one group per pull request and job, so they do not cancel each
    other)."""
    text = generate(tool_repo, own_config())
    top = text.split("\njobs:\n", 1)[0]
    assert not re.search(r"(?m)^concurrency:", top)
    jobs = job_blocks(text)
    assert DECIDE_CONCURRENCY in jobs["decide"]
    assert "concurrency" not in jobs["verdict"]
    assert ("    concurrency:\n      group: git-cicd-open-${{ github.event."
            "pull_request.number }}-deploy\n      cancel-in-progress: true\n"
            ) in jobs["run-deploy"]
    assert text.count("concurrency:") == 2


def test_merge_write_permissions_on_the_jobs_that_run_scripts(tool_repo):
    """The trigger's default (`contents: write`, `pull-requests: write`) on
    every job that runs the config's scripts: decide, which runs the jobs
    that hold nothing, and each job of its own; the report job writes
    statuses only."""
    text = generate_merge(tool_repo)
    top = text.split("\njobs:\n", 1)[0]
    assert top.endswith("\npermissions:\n  contents: read\n")
    jobs = job_blocks(text)
    assert set(jobs) == {"decide"}
    assert ("    permissions:\n      contents: write\n"
            "      pull-requests: write\n      statuses: write\n"
            "      actions: read\n") in jobs["decide"]
    generate(tool_repo, own_config())
    jobs = job_blocks((tool_repo.path / MERGE).read_text())
    assert set(jobs) == {"decide", "run-deploy", "verdict"}
    assert ("    permissions:\n      contents: write\n"
            "      pull-requests: write\n    steps:") in jobs["run-deploy"]
    perms = re.findall(r"^      ([a-z-]+): (read|write)$",
                       jobs["verdict"].split("    steps:")[0], re.M)
    assert perms == [("contents", "read"), ("statuses", "write"),
                     ("pull-requests", "read")]
    assert "write-all" not in text


def test_merge_jobs_have_full_history_and_tags(tool_repo):
    generate(tool_repo, own_config())
    jobs = job_blocks((tool_repo.path / MERGE).read_text())
    for job in ("decide", "run-deploy"):
        checkout = [s for s in steps_of(jobs[job])
                    if s.startswith("Check out the commit")][0]
        assert "fetch-depth: 0" in checkout and "fetch-tags: true" in checkout
        # the landed commit (github.sha) on its branch, so a release can push
        assert "ref:" not in checkout
    assert "--setup --log-groups --result=" in jobs["run-deploy"]


@pytest.mark.parametrize("path", [WORKFLOW, MERGE, MANUAL_DEPLOY, CRON])
def test_a_job_of_its_own_is_skipped_under_its_row_name(tool_repo, path):
    """A job of its own runs only when decide's `own` names it: a job-level
    `if`, which is safe because its name is literal text (GitHub shows a
    skipped job under its unexpanded `name:`). There is no placeholder
    entry: a run that needs nothing is decide alone."""
    generate(tool_repo, dict(cron_config(), jobs=dict(
        cron_config()["jobs"], **own_config()["jobs"])))
    text = (tool_repo.path / path).read_text()
    run = job_blocks(text)["run-deploy"]
    header = run.split("\n    steps:\n", 1)[0]
    assert "    if: contains(needs.decide.outputs.own, '\"deploy\"')\n" \
        in header
    assert "    needs: decide\n" in header
    assert '    name: "Deploy / repo:deploy"\n' in header
    steps = steps_of(run)
    assert [s.split("\n", 1)[0] for s in steps] == [
        "Check out the commit", "Run deploy (its own log group)", "Upload its result"]
    assert "        if:" not in steps[0] + steps[1]
    assert steps[2].split("\n")[1] == "        if: always()"
    body = text.split("\njobs:\n", 1)[1]
    assert "(nothing" not in body and "Nothing needed" not in body
    # every other row keeps its name
    assert "    name: Checks / git-cicd:run\n" in text
    assert "    name: Report / git-cicd:report\n" in text


# DELETE test_run_job_is_never_skipped_and_skips_the_placeholder



# ── manual: one workflow per job that allows manual runs ────────────────────

def manual_job(**extra):
    return dict({"on": [], "branches": ["main"], "steps": ["ci/test.sh"]},
                **extra)


def manual_files(repo):
    return sorted(p.name for p in (repo.path / ".github" / "workflows")
                  .glob("git-cicd-manual*.yml"))


@pytest.mark.parametrize("names", [[], ["one"], ["one", "two", "three"]])
def test_one_manual_workflow_per_manual_job(tool_repo, names):
    """Zero, one and three jobs that allow manual runs: one file each, in
    config order; a job with "manual": false has none."""
    jobs = {"test": dict(base_config()["jobs"]["test"], manual=False),
            "off": manual_job(manual=False)}
    jobs.update({n: manual_job(inputs={f"{n}_in": {}}) for n in names})
    tool_repo.config({"jobs": jobs})
    result = tool_repo.run("generate")
    assert result.returncode == 0, result.stderr
    assert manual_files(tool_repo) == sorted(
        f"git-cicd-manual-{n}.yml" for n in names)
    loaded = git_cicd.load_config(str(tool_repo.path))
    assert git_cicd.generated_paths(loaded) == [WORKFLOW] + [
        manual_path(n) for n in names]
    wrote = [line for line in result.stdout.splitlines()
             if line.startswith("wrote ")]
    assert wrote == [f"wrote {p}" for p in git_cicd.generated_paths(loaded)]
    for n in names:
        text = (tool_repo.path / manual_path(n)).read_text()
        assert text.startswith(f"# {manual_path(n)} - GENERATED")
        assert f'\nname: "{n.title()} / repo:{n}"\n' in text
        # the form is the job's own inputs only
        assert list(form_fields(text)) == [f"{n}_in"]
    assert tool_repo.run("verify").returncode == 0


def test_a_job_gains_and_a_job_loses_manual_runs(tool_repo):
    """Between two generate runs one job starts and one stops allowing
    manual runs: their files appear and disappear, the old single file is
    removed, and generate prints each file it wrote and removed."""
    config = {"jobs": {"keep": manual_job(), "lose": manual_job(),
                       "gain": manual_job(manual=False),
                       "test": dict(base_config()["jobs"]["test"],
                                    manual=False)}}
    tool_repo.config(config)
    assert tool_repo.run("generate").returncode == 0
    assert manual_files(tool_repo) == ["git-cicd-manual-keep.yml",
                                       "git-cicd-manual-lose.yml"]
    (tool_repo.path / OLD_MANUAL).write_text("name: Manual\n")
    config["jobs"]["lose"]["manual"] = False
    config["jobs"]["gain"]["manual"] = True
    tool_repo.config(config)
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert f"{manual_path('gain')} is missing" in result.stdout
    assert f"{manual_path('lose')} is still there" in result.stdout
    assert f"{OLD_MANUAL} is still there" in result.stdout
    result = tool_repo.run("generate")
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines == [
        f"wrote {WORKFLOW}", f"wrote {manual_path('keep')}",
        f"wrote {manual_path('gain')}",
        f"removed {manual_path('lose')} (no job lose allows manual runs; "
        "commit the removal)",
        f"removed {OLD_MANUAL} (the single Manual workflow of earlier "
        "git-cicd versions, replaced by one workflow per job that allows "
        "manual runs; commit the removal)"]
    assert manual_files(tool_repo) == ["git-cicd-manual-gain.yml",
                                       "git-cicd-manual-keep.yml"]
    assert tool_repo.run("verify").returncode == 0


def test_a_manual_file_no_job_names_is_removed(tool_repo):
    """Every git-cicd-manual-*.yml no job accounts for goes, a name that is
    no job name too; other workflows stay."""
    generate(tool_repo, base_config())
    workflows = tool_repo.path / ".github" / "workflows"
    (workflows / "git-cicd-manual-x.y.yml").write_text("x\n")
    (workflows / "ci.yml").write_text("name: CI\n")
    result = tool_repo.run("verify")
    assert result.returncode == 1
    assert (".github/workflows/git-cicd-manual-x.y.yml is still there, but "
            "it is not generated (no job allows manual runs from it") in \
        result.stdout
    result = tool_repo.run("generate")
    assert "removed .github/workflows/git-cicd-manual-x.y.yml" in \
        result.stdout
    assert (workflows / "ci.yml").exists()
    assert tool_repo.run("verify").returncode == 0


def test_the_job_is_the_config_key_and_no_form_value_reaches_a_command(
        tool_repo):
    config = own_config()
    config["jobs"]["release"]["inputs"] = {
        "bump_type": {"choices": ["patch", "minor"], "default": "patch"}}
    config["jobs"]["deploy"]["inputs"] = {"target": {"default": "prod"}}
    generate(tool_repo, config)
    for name in ("test", "release", "deploy"):
        text = (tool_repo.path / manual_path(name)).read_text()
        assert "inputs.job" not in text
        assert re.findall(r"--job=(\S+)", text) == [name]
        runs = re.findall(r"run-job (\S+)", text)
        assert runs == ([name] if name == "deploy" else [])
        for block in run_blocks(text):
            assert "inputs" not in block and "${{" not in block
            for line in block.splitlines():
                if "--job" in line or "run-job " in line:
                    assert "$" not in line.split("--job=")[-1].split()[0]
        # the form reaches the tool only as CICD_MANUAL_FORM, in env lines
        for line in text.splitlines():
            if "inputs" in line and not line.lstrip().startswith("#"):
                assert line in ("    inputs:",
                                "          CICD_MANUAL_FORM: "
                                "${{ toJSON(inputs) }}"), line


def test_rendering_is_deterministic_byte_for_byte(tool_repo):
    tool_repo.config(dict(FORM_CONFIG, **{"jobs": dict(
        FORM_CONFIG["jobs"], **own_config()["jobs"])}))
    loaded = git_cicd.load_config(str(tool_repo.path))
    a = git_cicd.render_workflows(loaded, TOOL, repo="repo")
    b = git_cicd.render_workflows(git_cicd.load_config(str(tool_repo.path)),
                                  TOOL, repo="repo")
    assert list(a) == list(b)
    assert all(a[p].encode() == b[p].encode() for p in a)
    assert manual_path("release") in a and manual_path("update") in a


# ── verify names every manual workflow that is missing, stale or left over ──

def manual_config():
    """release and deploy allow manual runs; test does not."""
    config = base_config()
    config["jobs"]["test"]["manual"] = False
    config["jobs"]["deploy"] = {"on": [], "branches": ["main"],
                                "steps": ["ci/bump.sh"]}
    return config


def verify_says(repo):
    result = repo.run("verify")
    assert result.returncode == 1, result.stdout
    assert result.stdout.rstrip("\n").splitlines()[-1].startswith(
        f"the workflows do not match the config; run: {TOOL} generate and "
        "commit ")
    return result.stdout


def test_verify_names_a_missing_manual_workflow(tool_repo):
    generate(tool_repo, manual_config())
    (tool_repo.path / MANUAL_DEPLOY).unlink()
    out = verify_says(tool_repo)
    assert f"{MANUAL_DEPLOY} is missing\n" in out
    assert MANUAL_DEPLOY in out.splitlines()[-1]


def test_verify_names_a_stale_manual_workflow(tool_repo):
    generate(tool_repo, manual_config())
    path = tool_repo.path / MANUAL_DEPLOY
    path.write_text(path.read_text().replace("--job=deploy", "--job=other"))
    out = verify_says(tool_repo)
    assert f"--- {MANUAL_DEPLOY} (committed)\n" in out
    assert f"+++ {MANUAL_DEPLOY} (generated from the config)\n" in out
    assert "--job=other" in out
    # only the stale file is diffed
    assert f"--- {MANUAL} (committed)" not in out


def test_verify_names_a_left_over_manual_workflow(tool_repo):
    generate(tool_repo, manual_config())
    config = manual_config()
    config["jobs"]["deploy"]["manual"] = False
    tool_repo.config(config)
    out = verify_says(tool_repo)
    assert (f"{MANUAL_DEPLOY} is still there, but it is not generated (no "
            "job deploy allows manual runs; generate removes it)\n") in out
    assert out.splitlines()[-1].endswith(
        f"and the removal of {MANUAL_DEPLOY}")
    assert tool_repo.run("generate").returncode == 0
    assert tool_repo.run("verify").returncode == 0


def test_verify_names_the_left_over_single_manual_workflow(tool_repo):
    generate(tool_repo, manual_config())
    (tool_repo.path / OLD_MANUAL).write_text("name: Manual\n")
    out = verify_says(tool_repo)
    assert (f"{OLD_MANUAL} is still there, but it is not generated (the "
            "single Manual workflow of earlier git-cicd versions, replaced "
            "by one workflow per job that allows manual runs; generate "
            "removes it)\n") in out
    assert out.splitlines()[-1].endswith(f"and the removal of {OLD_MANUAL}")


def test_a_left_over_manual_workflow_fails_the_verdict(tool_repo):
    generate(tool_repo, manual_config())
    (tool_repo.path / OLD_MANUAL).write_text("name: Manual\n")
    root = str(tool_repo.path)
    config = git_cicd.load_config(root)
    workflow = git_cicd.verify_workflow(config, root, tool=TOOL)
    assert not workflow[0] and OLD_MANUAL in workflow[1]
    out = io.StringIO()
    passed, verdict = git_cicd.report(config, root,
                                      {"trigger": "open", "jobs": []}, {},
                                      workflow=workflow, out=out)
    assert not passed
    assert verdict.endswith("; the workflows do not match the config")
    assert "workflows do not match config: run " in out.getvalue()
    # the same through the command CI runs
    result = tool_repo.run("verify")
    assert result.returncode == 1 and OLD_MANUAL in result.stdout


# ── the one-at-a-time wait selects the merge and manual workflows only ──────

WAIT_PATHS = {
    ".github/workflows/git-cicd-merge.yml": True,
    ".github/workflows/git-cicd-manual.yml": True,
    ".github/workflows/git-cicd-manual-release.yml": True,
    ".github/workflows/git-cicd-manual-update-vendored.yml": True,
    ".github/workflows/git-cicd-manual-a_b.yml": True,
    ".github/workflows/git-cicd-manual-x/other.yml": False,
    ".github/workflows/git-cicd-manual-.yaml": False,
    ".github/workflows/git-cicd-manual-a.yaml": False,
    ".github/workflows/ci.yml": False,
    ".github/workflows/git-cicd-open.yml": False,
    ".github/workflows/git-cicd-cron.yml": False,
    ".github/workflows/git-cicd.yml": False,
    ".github/workflows/my-git-cicd-manual-a.yml": False,
    "other/.github/workflows/git-cicd-manual-a.yml": False,
}


def wait_filter(text):
    """The jq program of the wait step of a generated workflow."""
    m = re.search(r"--jq '(\.workflow_runs\[\][^']*)'", text)
    assert m, "no wait step"
    return m.group(1)


@pytest.mark.skipif(shutil.which("jq") is None, reason="jq is not installed")
@pytest.mark.parametrize("path", [MERGE, MANUAL])
def test_the_wait_selects_merge_and_every_manual_workflow_only(tool_repo,
                                                               path):
    generate(tool_repo, manual_config())
    program = wait_filter((tool_repo.path / path).read_text())
    runs = [{"id": i + 1, "status": "queued", "path": p}
            for i, p in enumerate(WAIT_PATHS)]
    result = subprocess.run(
        ["jq", program], input=json.dumps({"workflow_runs": runs}),
        capture_output=True, text=True,
        env={**os.environ, "GITHUB_RUN_ID": str(len(runs) + 1)})
    assert result.returncode == 0, result.stderr
    ids = {int(i) for i in result.stdout.split()}
    assert {r["path"] for r in runs if r["id"] in ids} == {
        p for p, waits in WAIT_PATHS.items() if waits}
    # a run that is done, or a later one, is never waited for
    runs = [{"id": 1, "status": "completed", "path": MERGE},
            {"id": 9, "status": "queued", "path": MANUAL}]
    result = subprocess.run(
        ["jq", program], input=json.dumps({"workflow_runs": runs}),
        capture_output=True, text=True,
        env={**os.environ, "GITHUB_RUN_ID": "5"})
    assert result.stdout == ""


def test_the_wait_is_the_same_in_merge_and_every_manual_workflow(tool_repo):
    generate(tool_repo, manual_config())
    programs = {wait_filter((tool_repo.path / p).read_text())
                for p in (MERGE, MANUAL, MANUAL_DEPLOY)}
    assert len(programs) == 1


# ── the names a run's page shows (the runner adapter's contract) ────────────

CHECKS_STEPS = {
    WORKFLOW: ["Mark the verdict pending", "Check out the commit",
               "Decide which jobs this change needs",
               "Stop if a newer push replaced this run",
               "Run the config's jobs (each in its own log group)",
               "Upload decisions and results",
               "Check the workflows match the config", "Write the report",
               "Post the verdict"],
    MERGE: ["Mark the verdict pending",
            "Wait for earlier runs on this branch to finish",
            "Check out the commit", "Decide which jobs this change needs",
            "Run the config's jobs (each in its own log group)",
            "Upload decisions and results",
            "Check the workflows match the config", "Write the report",
            "Post the verdict"],
    CRON: ["Check out the commit", "Decide which jobs this schedule needs",
           "Mark the verdict pending",
           "Run the config's jobs (each in its own log group)",
           "Upload decisions and results",
           "Check the workflows match the config", "Write the report",
           "Post the verdict"],
    MANUAL_DEPLOY: ["Mark the verdict pending",
                    "Wait for earlier runs on this branch to finish",
                    "Check out the commit", "Read the starter's role",
                    "Decide whether the job may run",
                    "Run the config's jobs (each in its own log group)",
                    "Upload decisions and results",
                    "Check the workflows match the config",
                    "Write the report", "Post the verdict"],
}
REPORT_STEPS = ["Check out the commit", "Download decisions and results",
                "Check the workflows match the config", "Write the report",
                "Post the verdict"]


def step_names(job_text):
    return [s.split("\n", 1)[0] for s in steps_of(job_text)]


@pytest.mark.parametrize("path", [WORKFLOW, MERGE, CRON, MANUAL_DEPLOY])
def test_each_trigger_names_its_runner_jobs_and_steps(tool_repo, path):
    """Every generated workflow's first runner job is `Checks /
    git-cicd:run` (id `decide`), its steps named for what each does in the
    order they run; a group's runner job is its row, with each job's run
    and upload steps; the report job is `Report / git-cicd:report`."""
    config = dict(cron_config(), jobs=dict(cron_config()["jobs"],
                                           **own_config()["jobs"]))
    config["jobs"]["ship"] = dict(config["jobs"]["deploy"], name="Ship")
    generate(tool_repo, config)
    text = (tool_repo.path / path).read_text()
    jobs = job_blocks(text)
    assert "    name: Checks / git-cicd:run\n" in jobs["decide"]
    assert step_names(jobs["decide"]) == CHECKS_STEPS[path]
    assert "    name: Report / git-cicd:report\n" in jobs["verdict"]
    assert step_names(jobs["verdict"]) == REPORT_STEPS
    if path == MANUAL_DEPLOY:
        # narrowed to the one job: a group of one
        assert set(jobs) == {"decide", "run-deploy", "verdict"}
        assert '    name: "Deploy / repo:deploy"\n' in jobs["run-deploy"]
        assert step_names(jobs["run-deploy"]) == [
            "Check out the commit", "Run deploy (its own log group)",
            "Upload its result"]
    else:
        assert set(jobs) == {"decide", "run-deploy-ship", "verdict"}
        group = jobs["run-deploy-ship"]
        assert '    name: "Deploy + Ship / repo:deploy+ship"\n' in group
        assert step_names(group) == [
            "Check out the commit", "Run deploy (its own log group)",
            "Upload the result of deploy", "Run ship (its own log group)",
            "Upload the result of ship"]
    assert "Decide /" not in text
