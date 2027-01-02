"""This repository's own jobs, as .vendored/configs/git-cicd.json has them.

No test here holds the config's list of jobs or of its include lines: taking a
job a package ships, or adding one, is an edit of the config alone. What is
held is what must be true of whatever jobs there are (none is scheduled, a taken
job gets no secret it does not declare, the committed workflows are the config's,
a change needs the suites that read it), and how the jobs that this repository
cannot do without call their tools. The tools are replaced by fakes that log
their argv and environment: no test runs .vendored/install or the git-semver
release. The version check also runs the real `git-semver check-bump`, which
is read-only and local."""

import json
import os
import re
import shutil

import pytest

from tests.conftest import (REPO_ROOT, Repo, copy_committed_vendored,
                            git_cicd, github_actions,
                            own_tool, own_tool_path, vendor_check)

# The include lines read the installed jobs files.
pytestmark = pytest.mark.installed_tools


GIT_VENDORED_JOBS = ".vendored/pkg/git-vendored/jobs.json"
GIT_SEMVER_JOBS = ".vendored/pkg/git-semver/jobs.json"
GIT_CICD_JOBS = ".vendored/pkg/git-cicd/jobs.json"
CONFIG = json.loads((REPO_ROOT / ".vendored/configs/git-cicd.json").read_text())

# A test job for each suite of ci/test.sh, which names them.
CICD, VENDORED, SEMVER, DOCS, CI = TEST_JOBS = [
    f"test-{suite}" for suite in re.search(
        r"(?m)^SUITES=\((.*)\)$", (REPO_ROOT / "ci/test.sh").read_text())[1]
    .split()]


# What an included job is (its name, triggers, steps, inputs and their
# descriptions, defaults and choices) is the shipping package's, and changes
# with its releases: the tests read it from the installed jobs file.

def shipped(path):
    """The job declarations of an installed jobs file."""
    return json.loads((REPO_ROOT / path).read_text())["jobs"]


def included():
    """{job: declaration} of each job this repository's include lines take,
    read from the installed jobs file the line names."""
    return {name: shipped(line["path"])[name]
            for line in CONFIG["include"] for name in line["jobs"]}


def declared():
    """{job: declaration} of every job, this repository's own first."""
    return {**CONFIG["jobs"], **included()}


def loaded():
    """{job: it} of the config as git-cicd resolves it."""
    return git_cicd.load_config(str(REPO_ROOT))["jobs"]


def on(trigger):
    """The names of the jobs that a trigger starts, by hand with "manual"."""
    return [name for name, job in loaded().items()
            if (job["manual"] if trigger == "manual"
                else trigger in job["on"])]


def shipped_steps(declared):
    """A declaration's steps as the config holds them: a string step is a
    file alone."""
    return [[step] if isinstance(step, str) else list(step)
            for step in declared["steps"]]


def own_job(step):
    """The name of the job this repository runs whose first step is `step` (a
    file, or [file, args...]), read from .vendored/configs/git-cicd.json and
    the jobs files its include lines take, so a test that runs or names a job
    follows its name there."""
    want = [step] if isinstance(step, str) else list(step)
    (name,) = [name for name, job in declared().items()
               if shipped_steps(job)[0] == want]
    return name


CHECK_VERSION = [".vendored/pkg/git-semver/git-semver", "check-bump"]
# The release job's steps in git-semver's jobs file: a command of the tool
# since 0.9.0, a script of its own before.
RELEASE_STEPS = ([[".vendored/pkg/git-semver/git-semver", "release"]],
                 [[".vendored/pkg/git-semver/release"]])
CHECK_VENDORED = "ci/check-vendored.sh"
CHECK_INSTALL = "git-vendored/ci/check-install.sh"
CHECK_UPGRADE = "ci/check-upgrade"


def expected_form(declared):
    """The manual form a declaration states: one field per input, in the
    order declared, with its description, required flag, default (when not
    empty) and, for choices, a dropdown of them."""
    form = {}
    for key, decl in (declared.get("inputs") or {}).items():
        field = {"description": decl.get("description", ""),
                 "required": decl.get("required", False)}
        if decl.get("default"):
            field["default"] = decl["default"]
        if "choices" in decl:
            field["type"] = "choice"
            field["options"] = list(decl["choices"])
        else:
            field["type"] = "string"
        form[key] = field
    return form


def filled(declared):
    """A value for each input a declaration takes: one of the choices, or a
    made-up string."""
    return {key: (decl["choices"][-1] if "choices" in decl
                  else f"made-up-{key}")
            for key, decl in (declared.get("inputs") or {}).items()}


def required_only(declared):
    """A value for each required input alone."""
    values = filled(declared)
    return {key: values[key]
            for key, decl in (declared.get("inputs") or {}).items()
            if decl.get("required")}


def input_env(key):
    return "CICD_INPUT_" + key.upper()


def test_no_job_is_scheduled():
    """No repository schedules its own updates, or anything else here: the
    workspace starts them (rule 8)."""
    assert on("cron") == []
    assert not (REPO_ROOT / github_actions.WORKFLOWS["cron"][1]).exists()


def test_a_taken_job_has_the_secrets_its_line_grants_and_declares_them():
    """A job gets nothing its include line does not grant, and no line grants
    what the job does not ask for."""
    jobs = loaded()
    for line in CONFIG["include"]:
        for name, limit in line["jobs"].items():
            granted = set(limit.get("secrets", []))
            assert set(jobs[name]["secrets"]) == granted, name


def test_an_update_of_a_package_finds_the_secrets_its_jobs_need_granted():
    """Each include line grants what the installed release's job must have and
    what the one in this tree, released next, must have: an update is not
    refused for a secret that no line grants."""
    for line in CONFIG["include"]:
        package = line["path"].split("/")[2]
        for path in (line["path"], f"{package}/templates/jobs.json"):
            jobs = shipped(path)
            for name, limit in line["jobs"].items():
                assert set(jobs[name].get("secrets", [])) <= {
                    *limit.get("secrets", []),
                    *jobs[name].get("secrets_optional", [])}, (path, name)


def test_what_a_package_installs_is_proved_by_an_upgrade():
    """A change to any file that a package's install.json names needs the
    upgrade check, and the real install too where the package is git-vendored:
    both hold `paths`, which a new file could be left out of. The upgrade check
    runs the commit under test, so it holds no secret."""
    assert loaded()[own_job(CHECK_UPGRADE)]["secrets"] == []
    for package in ("git-cicd", "git-vendored", "git-semver", "git-docs"):
        manifest = REPO_ROOT / package / "install.json"
        for entry in json.loads(manifest.read_text())["files"]:
            source = os.path.normpath(f"{package}/{entry['from']}")
            if (REPO_ROOT / source).is_dir():
                source += "/a-file"
            needed = needed_jobs(source)
            assert own_job(CHECK_UPGRADE) in needed, source
            if package == "git-vendored":
                assert own_job(CHECK_INSTALL) in needed, source


def test_the_committed_workflows_are_what_generate_writes():
    """Each file, and no other of git-cicd's: one for each trigger, and one for
    each job that can be started by hand."""
    config = git_cicd.load_config(str(REPO_ROOT))
    rendered = own_tool().render_workflows(config, own_tool_path())
    committed = {str(path.relative_to(REPO_ROOT)): path.read_text()
                 for path in (REPO_ROOT / ".github/workflows").glob(
                     "git-cicd-*.yml")}
    assert committed == rendered
    assert [path for path in rendered if "-manual" in path] == [
        github_actions.manual_workflow_path(name) for name in on("manual")]


@pytest.mark.parametrize("name", on("manual"))
def test_a_job_started_by_hand_has_a_form_of_its_inputs(name):
    """Input by input, with its description, default, required flag and choices
    as its declaration states them, for administrators only."""
    from tests.test_workflow import form_fields
    config = git_cicd.load_config(str(REPO_ROOT))
    assert config["manual_role"] == "admin"  # the default
    text = (REPO_ROOT / github_actions.manual_workflow_path(name)).read_text()
    assert "          CICD_ACTOR_ROLE: ${{ steps.role.outputs.role }}\n" in text
    row = git_cicd.job_row(config, config["repository"], name)
    assert f"\nname: {json.dumps(row)}\n" in text
    form, expected = form_fields(text), expected_form(declared()[name])
    assert list(form) == list(expected) and form == expected


def test_semver_files_list_every_template():
    """The package git-cicd is git-semver's component `git-cicd` (its own
    version file, changelog and tags git-cicd/vX.Y.Z); its files are what
    the package ships, every template among them. The root has no
    component: no version file, files or changelog of its own (gcd-478d.3:
    mangimangi/git-tools is installed only by package)."""
    config = json.loads((REPO_ROOT / ".vendored/configs/git-semver.json")
                        .read_text())
    component = config["git-cicd"]
    assert component["version_file"] == "git-cicd/VERSION"
    assert component["changelog"] == {"enabled": True,
                                      "file": "git-cicd/CHANGELOG.md"}
    files = component["files"]
    for adapters in ("git-cicd/runners", "git-cicd/facts", "shared/hosts"):
        assert f"{adapters}/**" in files
    shipped_files = [entry["from"] for entry in json.loads(
        (REPO_ROOT / "git-cicd/install.json").read_text())["files"]]
    for rel in ("install.json", "templates/config.json", *(
            rel for rel in shipped_files
            if (REPO_ROOT / "git-cicd" / rel).is_file()
            and not rel.startswith("../"))):
        assert f"git-cicd/{rel}" in files
    for key in ("version_file", "files", "changelog"):
        assert key not in config, key
    assert list(config) == ["git-cicd", "git-vendored", "git-semver",
                            "git-docs"]
    assert not (REPO_ROOT / "VERSION").exists()
    assert not (REPO_ROOT / "install.sh").exists()


def test_test_jobs_watch_no_root_installer():
    """The root install.sh is gone (gcd-478d.3) and no test job names it: one
    that came back is in no job's paths, so it runs every job, and
    test_package_versions.py refuses it."""
    for name in TEST_JOBS:
        assert "install.sh" not in CONFIG["jobs"][name]["paths"], name
    assert needed_tests("install.sh") == TEST_JOBS


def test_one_test_job_per_suite():
    """Each suite of ci/test.sh is the step of a job of its own, with the
    setup of that suite alone: open, every branch, never by hand, no
    secret."""
    jobs = loaded()
    assert [n for n in jobs if n.startswith("test")] == TEST_JOBS
    for name in TEST_JOBS:
        job, suite = jobs[name], name.removeprefix("test-")
        assert job["on"] == ["open"] and job["branches"] == ["**"]
        assert job["setup"] == f"ci/setup-{suite}.sh"
        assert job["steps"] == [["ci/test.sh", suite]]
        assert job["manual"] is False
        assert job["secrets"] == []


def needed_jobs(*files):
    """The jobs a pull request into main that changes files needs."""
    config = git_cicd.load_config(str(REPO_ROOT))
    decision = git_cicd.decide(config, str(REPO_ROOT), "open", "main", "topic",
                               None, None, files=list(files))
    return [j["name"] for j in decision["jobs"] if j["needed"]]


def needed_tests(*files):
    """The test jobs a pull request that changes files needs."""
    return [name for name in needed_jobs(*files) if name in TEST_JOBS]


INSTALLED_FILES = [
    ".vendored/install", ".vendored/check",
    *(f".vendored/manifests/{name}.{kind}"
      for name in ("git-cicd", "git-semver", "git-vendored")
      for kind in ("commit", "files", "schema", "version")),
    ".vendored/pkg/git-cicd/git-cicd", GIT_CICD_JOBS,
    ".vendored/pkg/git-cicd/runners/github-actions/open.yml",
    ".vendored/pkg/git-cicd/hosts/github.com.py",
    ".vendored/pkg/git-cicd/facts/github.com.py",
    ".vendored/pkg/git-semver/git-semver", GIT_SEMVER_JOBS,
    ".vendored/pkg/git-vendored/update-vendored.sh", GIT_VENDORED_JOBS,
    ".github/workflows/git-cicd-open.yml",
    ".github/workflows/git-cicd-manual-release.yml"]


@pytest.mark.parametrize("files", [INSTALLED_FILES,
                                   *([path] for path in INSTALLED_FILES)],
                         ids=lambda files: files[0] if len(files) == 1
                         else "all")
def test_an_install_pull_request_needs_only_cheap_jobs(files):
    """What update-vendored commits (.vendored/** and the regenerated
    workflows) needs the vendor check and no other job of this repository's own:
    no suite, no install and no upgrade."""
    assert [name for name in needed_jobs(*files)
            if name in CONFIG["jobs"]] == [own_job(CHECK_VENDORED)]


@pytest.mark.parametrize("path,expected", [
    # read by the package's own suite, and by test-ci, which reads all four
    ("git-cicd/git-host.requires.json", [CICD, DOCS, CI]),
    ("git-cicd/tests/test_run.py", [CICD, CI]),
    # and by git-docs's, which builds the site of all four
    ("git-cicd/README.md", [CICD, DOCS, CI]),
    ("git-cicd/docs/report.md", [CICD, DOCS, CI]),
    ("git-cicd/VERSION", [CICD, DOCS, CI]),
    ("git-docs/git-docs", [DOCS, CI]),
    ("git-docs/tests/test_build.py", [DOCS, CI]),
    # test_documents.py follows its links
    ("git-docs/docs/site.md", [CICD, DOCS, CI]),
    ("git-vendored/tests/test_check.py", [VENDORED, CI]),
    # the script of check-install: no other job is forced by it
    ("git-vendored/ci/check-install.sh", [VENDORED, CI]),
    ("git-vendored/pyproject.toml", [VENDORED, CI]),
    ("git-semver/tests/test_labels.py", [SEMVER, CI]),
    # what the tools of all four load, and its own tests
    ("shared/common.py", TEST_JOBS),
    # what each package installs with itself
    ("LICENSE", TEST_JOBS),
    ("shared/hosts/github.com.py", TEST_JOBS),
    ("shared/runners/github-actions.py", TEST_JOBS),
    ("shared/tests/stand_ins/hosts/forge.example.py", TEST_JOBS),
    ("shared/tests/test_common.py", [CI]),
    # the tool, its adapters and its workflow templates: the other packages' suites run
    # them on the jobs they ship (their test_shipped_jobs.py)
    ("git-cicd/git-cicd", TEST_JOBS),
    ("git-cicd/runners/github-actions.py", TEST_JOBS),
    ("git-cicd/runners/github-actions/open.yml", TEST_JOBS),
    ("git-cicd/facts/github.com.py", TEST_JOBS),
    ("git-cicd/templates/config.schema", TEST_JOBS),
    # what each package installs, shown on the site
    ("git-cicd/install.json", [CICD, DOCS, CI]),
    ("git-vendored/install.json", [VENDORED, DOCS, CI]),
    # the installer, which the other packages' suites install through
    ("git-vendored/templates/install", TEST_JOBS),
    # the contracts, --help texts and shipped jobs of all four are tested by
    # git-docs's test_contracts.py and test_build.py; git-cicd's
    # test_documents.py reads the contracts and test_include_on.py the jobs
    ("git-vendored/templates/jobs.json", TEST_JOBS),
    ("git-semver/git-semver", [SEMVER, DOCS, CI]),
    ("git-semver/docs/config.md", [CICD, SEMVER, DOCS, CI]),
    # ci/: only its own suite reads ci/tests/; the scripts are run by the
    # bats of git-cicd and git-vendored, and every suite loads this config
    ("ci/tests/test_cli.py", [CI]),
    ("ci/check-upgrade.baselines.json", [CI]),
    ("ci/setup.sh", TEST_JOBS),
    ("ci/test.sh", TEST_JOBS),
    # every suite's conftest.py loads the guard of the marker installed_tools
    ("ci/pytest-plugins/installed_tools.py", TEST_JOBS),
    # the registry's repository-owned fields are edited here, by hand
    (".vendored/manifests/git-semver.registry", [CICD]),
    (".vendored/configs/git-semver.json", TEST_JOBS),
    # installed by a release that its own package's suites passed: check-vendored
    # alone (test_an_install_pull_request_needs_only_cheap_jobs)
    (".vendored/install", []),
    (".vendored/pkg/git-cicd/git-cicd", []),
    (".github/workflows/git-cicd-open.yml", []),
    # test_documents.py follows the links of every document
    ("README.md", [CICD]),
    ("AGENTS.md", [CICD]),
    # ci's test_own_state.py builds the site of these
    (".pearls/issues.jsonl", [CI]),
    (".pearls/archive/gcd-0297.jsonl", [CI]),
    (".madreperla/sessions.jsonl", [CI]),
    # read by no suite
    (".pearls/docs/gt-9947-record.md", []),
])
def test_a_change_needs_the_suites_that_read_it(path, expected):
    assert needed_tests(path) == expected


FAKE = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["LOG"], "a") as f:
    f.write(json.dumps({"tool": sys.argv[0], "argv": sys.argv[1:],
                        "env": {k: v for k, v in os.environ.items()
                                if k.startswith(("GITHUB_", "INPUT_", "GH_",
                                                 "CICD_", "VENDOR_"))}})
            + "\\n")
"""


@pytest.fixture
def own(repo, tmp_path):
    """A repository with this repository's config, the jobs files it takes jobs
    from and the scripts of ci/ its own jobs name; the other scripts of a job
    and the vendored tools are fakes."""
    for path in (".vendored/configs/git-cicd.json",
                 *(line["path"] for line in CONFIG["include"])):
        repo.write(path, (REPO_ROOT / path).read_text())
    fakes = [".vendored/install", ".vendored/check", ".vendored/remove"]
    for name, job in declared().items():
        for script in (job.get("setup"), *(s[0] for s in shipped_steps(job))):
            if name in CONFIG["jobs"] and script and script.startswith("ci/"):
                dest = repo.path / script
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(REPO_ROOT / script, dest)
            elif script:
                fakes.append(script)
    for fake in fakes:
        repo.write(fake, FAKE, executable=True)
    repo.log = tmp_path / "calls.jsonl"
    return repo


def calls(repo):
    if not repo.log.exists():
        return []
    return [json.loads(line) for line in repo.log.read_text().splitlines()]


def run_job(repo, job, trigger, head, base=None, branch="main", inputs=None,
            **env):
    run_env = {"LOG": str(repo.log), "GITHUB_TOKEN": "ghs_token"}
    run_env.update(env)
    if inputs is not None:
        run_env["CICD_MANUAL_FORM"] = json.dumps(inputs)
    result = repo.run("run-job", job, f"--trigger={trigger}",
                      f"--target={branch}", f"--source={branch}",
                      f"--base={base or head}", f"--head={head}", env=run_env)
    return result


def assert_release(call):
    """The call is the release job's one step, as the installed git-semver
    ships it."""
    (step,) = shipped_steps(included()["release"])
    assert step in [steps[0] for steps in RELEASE_STEPS]
    assert call["tool"].endswith(step[0])
    assert call["argv"] == step[1:]


def test_release_tags_the_landed_commit_on_a_merge(own):
    before = own.commit("before")
    landed = own.commit("feat: something")
    result = run_job(own, "release", "merge", landed, base=before)
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    assert_release(call)
    env = call["env"]
    assert env["CICD_TRIGGER"] == "merge"
    assert env["CICD_BASE"] == before and env["CICD_HEAD"] == landed
    assert env["GITHUB_TOKEN"] == "ghs_token"
    assert not any(k.startswith(("CICD_INPUT_", "INPUT_")) for k in env)


def test_release_by_hand_takes_no_inputs(own):
    sha = own.commit("feat: something")
    result = run_job(own, "release", "manual", sha, inputs={})
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    assert_release(call)
    assert call["env"]["CICD_TRIGGER"] == "manual"


def test_check_version_runs_check_bump_on_a_pull_request(own):
    base = own.commit("base")
    own.git("checkout", "-q", "-b", "feature")
    head = own.commit("change")
    result = own.run("run-job", own_job(CHECK_VERSION), "--trigger=open",
                     "--target=main", "--source=feature", f"--base={base}",
                     f"--head={head}", env={"LOG": str(own.log)})
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    assert call["tool"].endswith(".vendored/pkg/git-semver/git-semver")
    assert call["argv"] == ["check-bump"]
    assert call["env"]["CICD_BASE"] == base
    assert call["env"]["CICD_HEAD"] == head


@pytest.fixture
def semver(own):
    """The `own` repository with this repository's git-semver config and the
    real vendored git-semver, at version 1.0.0."""
    repo = own
    repo.write(".vendored/configs/git-semver.json",
               (REPO_ROOT / ".vendored/configs/git-semver.json").read_text())
    tool = repo.path / ".vendored/pkg/git-semver/git-semver"
    shutil.copytree(REPO_ROOT / ".vendored/pkg/git-semver", tool.parent,
                    dirs_exist_ok=True)
    repo.write("VERSION", "1.0.0\n")
    repo.write("git-cicd/VERSION", "1.0.0\n")
    repo.write("git-cicd/git-cicd", "old\n")
    repo.base = repo.commit("base")
    repo.git("checkout", "-q", "-b", "feature")
    return repo


def check_version(repo):
    head = repo.commit("change")
    return repo.run("run-job", own_job(CHECK_VERSION), "--trigger=open",
                    "--target=main", "--source=feature",
                    f"--base={repo.base}", f"--head={head}")


def test_check_version_fails_a_change_that_keeps_the_version(semver):
    semver.write("git-cicd/git-cicd", "new\n")
    result = check_version(semver)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "the version was not raised: git-cicd/VERSION is still 1.0.0" \
        in result.stdout


def test_check_version_passes_a_change_that_raises_the_version(semver):
    semver.write("git-cicd/git-cicd", "new\n")
    semver.write("git-cicd/VERSION", "1.0.1\n")
    result = check_version(semver)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "FAIL" not in result.stdout


def test_check_vendored_uses_the_base_and_the_source_branch(own):
    base = own.commit("base")
    own.git("checkout", "-q", "-b", "chore/install-git-semver")
    head = own.commit("install")
    result = own.run("run-job", own_job(CHECK_VENDORED), "--trigger=open",
                     "--target=main", "--source=chore/install-git-semver",
                     f"--base={base}", f"--head={head}",
                     env={"LOG": str(own.log)})
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    assert call["tool"].endswith(".vendored/check")
    assert call["argv"] == ["--base", base]
    assert call["env"]["GITHUB_HEAD_REF"] == "chore/install-git-semver"


def test_check_vendored_keeps_the_platform_head_ref(own):
    base = own.commit("base")
    result = own.run("run-job", own_job(CHECK_VENDORED), "--trigger=open",
                     "--target=main", "--source=feature", f"--base={base}",
                     f"--head={base}",
                     env={"LOG": str(own.log), "GITHUB_HEAD_REF": "from-pr"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert calls(own)[0]["env"]["GITHUB_HEAD_REF"] == "from-pr"


def test_update_vendored_runs_the_shipped_script_with_its_inputs(own):
    """This repository's use of the included job: started by hand, it runs
    git-vendored's shipped script with the form's values (the script's own
    behaviour is git-vendored's to test)."""
    declared = included()["update-vendored"]
    values = filled(declared)
    assert values
    sha = own.commit("head")
    result = run_job(own, "update-vendored", "manual", sha, inputs=values,
                     CICD_WRITE_TOKEN="write_token")
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    assert call["tool"].endswith(shipped_steps(declared)[0][0])
    env = call["env"]
    for key, value in values.items():
        assert env[input_env(key)] == value, key
    assert env["CICD_WRITE_TOKEN"] == "write_token"
    assert "write_token" not in result.stdout + result.stderr


def test_update_vendored_started_with_the_defaults(own):
    """Started with an empty form, each input takes the default the
    installed jobs file declares ("" when it declares none)."""
    inputs = included()["update-vendored"]["inputs"]
    sha = own.commit("head")
    result = run_job(own, "update-vendored", "manual", sha, inputs={})
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    env = call["env"]
    for key, decl in inputs.items():
        assert env[input_env(key)] == (decl.get("default") or ""), key
    # at least one input has a default to take
    assert any(decl.get("default") for decl in inputs.values())


def test_remove_vendored_runs_the_shipped_script(own):
    declared = included()["remove-vendored"]
    values = filled(declared)
    sha = own.commit("head")
    result = run_job(own, "remove-vendored", "manual", sha, inputs=values,
                     CICD_WRITE_TOKEN="write_token")
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    assert call["tool"].endswith(shipped_steps(declared)[0][0])
    for key, value in values.items():
        assert call["env"][input_env(key)] == value, key
    assert call["env"]["CICD_WRITE_TOKEN"] == "write_token"


def test_remove_vendored_needs_its_required_inputs(own):
    """Each input the installed jobs file marks required is refused when
    left out, and the script is not run."""
    declared = included()["remove-vendored"]
    required = required_only(declared)
    assert required
    sha = own.commit("head")
    for key in required:
        missing = {k: v for k, v in required.items() if k != key}
        result = run_job(own, "remove-vendored", "manual", sha,
                         inputs=missing)
        assert result.returncode != 0
        assert (f"input {key} is required"
                in result.stdout + result.stderr), key
        assert calls(own) == []


ALL_TOKENS = {"CICD_WRITE_TOKEN": "write_token",
              "CICD_READ_TOKEN": "read_token"}


def shipped_secrets(job):
    """The secrets an included job declares in the installed jobs file."""
    return set(included()[job].get("secrets", []))


@pytest.mark.parametrize("job,trigger,expected", [
    ("update-vendored", "manual", shipped_secrets("update-vendored")),
    ("remove-vendored", "manual", shipped_secrets("remove-vendored")),
    (own_job(CHECK_VERSION), "open", {"CICD_WRITE_TOKEN"}),
    ("release", "merge", shipped_secrets("release")),
    ("release", "manual", shipped_secrets("release")),
])
def test_own_jobs_get_only_what_they_declare(own, job, trigger, expected):
    """With both secrets in the caller's environment, an included job
    sees what the installed jobs file declares for it, check-version
    CICD_WRITE_TOKEN only."""
    before = own.commit("before")
    sha = own.commit("head")
    result = run_job(own, job, trigger, sha, base=before,
                     inputs=(required_only(included()[job])
                             if job in included()
                             else {} if trigger == "manual" else None),
                     **ALL_TOKENS)
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    seen = {k for k in ALL_TOKENS if k in call["env"]}
    assert seen == expected
    assert call["env"]["GITHUB_TOKEN"] == "ghs_token"


@pytest.mark.parametrize("trigger,job", [
    ("merge", None), *(("manual", name) for name in on("manual"))])
def test_a_decision_names_the_jobs_its_workflow_runs(
        own, tmp_path, trigger, job):
    """decide's `own`, from this repository's config, is what the runner jobs
    of the committed workflow ask for: every merge job, or the one started."""
    sha = own.commit("head")
    own.git("update-ref", "refs/remotes/origin/main", sha)
    out = tmp_path / "out"
    result = own.run("decide", f"--trigger={trigger}", "--target=main",
                     "--source=main", f"--base={sha}", f"--head={sha}",
                     *([f"--job={job}"] if job else []),
                     env={"GITHUB_OUTPUT": str(out),
                          "CICD_ACTOR_ROLE": "admin",
                          "CICD_MANUAL_FORM": json.dumps(
                              required_only(declared()[job]) if job else {})})
    assert result.returncode == 0, result.stderr
    values = dict(l.split("=", 1) for l in out.read_text().splitlines())
    # base and head are one commit: no changed files, so every merge job runs
    assert json.loads(values["own"]) == ([job] if job else on("merge"))


@pytest.mark.parametrize("path,names", [
    *((github_actions.WORKFLOWS[trigger][1], on(trigger))
      for trigger in ("open", "merge")),
    *((github_actions.manual_workflow_path(name), [name])
      for name in on("manual"))])
def test_a_job_runs_by_itself_and_reads_its_own_secrets(path, names):
    """The config says `"runner_jobs": "per-job"`: a committed workflow decides,
    runs each job in a runner job of its own on the decision alone, and
    reports. The step of each reads the secrets the job has here, and nothing
    else of the workflow reads one."""
    from tests.test_workflow import job_blocks, secret_lines
    jobs, text = loaded(), (REPO_ROOT / path).read_text()
    blocks = job_blocks(text)
    assert set(blocks) == {"decide", "verdict", *(f"run-{n}" for n in names)}
    used = []
    for name in names:
        block = blocks[f"run-{name}"]
        assert "\n    needs: decide\n" in block, name
        lines = [line for line in block.splitlines() if "secrets." in line]
        assert lines == secret_lines(jobs[name]["secrets"]), name
        used += lines
    assert [line for line in text.splitlines() if "secrets." in line] == used


OWNERS_TOOLS = ("git-vendored", "git-semver", "git-cicd")


def test_updates_of_the_owners_tools_merge_on_green():
    """Each of the owner's tools installed here says `"automerge": true` in
    its registry (.vendored/manifests/<vendor>.registry, git-vendored's
    documented file), which is what asks the installer to merge an update
    of it on green. How the installer reads that field and decides is
    git-vendored's, proved by its own tests; that an owner may change the
    field is proved below through the vendor check's command."""
    for name in OWNERS_TOOLS:
        registry = json.loads(
            (REPO_ROOT / f".vendored/manifests/{name}.registry").read_text())
        assert registry.get("automerge") is True, name


# A branch an owner's ordinary pull request comes from: neither a vendor's
# install branch nor the installer's or remover's chore/ branches.
OWNER_BRANCH = "owner/edit-registry"


def _registry_change(tmp_path, change):
    """A scratch repository holding `.vendored/` as committed here: commit
    it, branch to OWNER_BRANCH, let change(path, registry) edit the tree,
    commit, and return the result of `.vendored/check --base <first commit>`
    run as that branch's change."""
    path = tmp_path / "scratch"
    path.mkdir()
    repo = Repo(path)
    copy_committed_vendored(path)
    base = repo.commit("vendored as committed")
    repo.git("checkout", "-q", "-b", OWNER_BRANCH)
    registry = path / ".vendored/manifests/git-semver.registry"
    change(path, registry)
    repo.commit("the owner's change")
    return vendor_check(path, base, OWNER_BRANCH)


def _edit_registry(registry, **fields):
    data = json.loads(registry.read_text())
    data.update(fields)
    registry.write_text(json.dumps(data, indent=2) + "\n")


def test_an_owner_may_change_a_registrys_repository_owned_field(tmp_path):
    """A registry's `automerge` (like `private` and `dependency_mode`) is the
    repository's: an owner's pull request that changes only that field in
    one vendor's .registry passes the installed vendor check's command."""
    def flip_automerge(path, registry):
        before = json.loads(registry.read_text())["automerge"]
        _edit_registry(registry, automerge=not before)

    result = _registry_change(tmp_path, flip_automerge)
    assert result.returncode == 0, result.stdout + result.stderr


def test_an_owner_may_not_change_a_vendor_owned_field_and_its_files(tmp_path):
    """A registry's `allowed` is the vendor's: a pull request that changes
    it and edits a file the vendor protects fails the vendor check. (The
    widened `allowed` here does not cover the edited file: the check
    installed when this was written, git-vendored 0.3.3, reads `allowed`
    from the head, so a branch that widens it over the file it edits still
    passes there.)"""
    protected = ".vendored/pkg/git-semver/git-semver"

    def widen_allowed_and_edit(path, registry):
        allowed = json.loads(registry.read_text()).get("allowed", [])
        _edit_registry(registry, allowed=allowed + ["docs/git-semver.md"])
        with open(path / protected, "a") as f:
            f.write("# edited\n")

    result = _registry_change(tmp_path, widen_allowed_and_edit)
    assert result.returncode != 0, result.stdout + result.stderr
    assert protected in result.stdout
