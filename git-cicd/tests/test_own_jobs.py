"""git-cicd's own jobs: the config declares a test job per suite,
check-vendored, check-upgrade (ci/check-upgrade, proved by ci/tests/), and
git-vendored's own check-install and check-vendor-contract (the package
git-vendored/ of this repository; their scripts are under git-vendored/ci/
and git-vendored's tests prove them), and takes
update-vendored and remove-vendored from git-vendored's jobs.json,
check-version and release from git-semver's jobs.json and publish-docs from
git-cicd's own with include lines, and their steps call the vendored tools the
way the workflows they replace did. The tools are replaced by fakes that log
their argv and environment: no test runs .vendored/install or the git-semver
release. The version check also runs the real `git-semver check-bump`, which
is read-only and local."""

import json
import os
import shutil

import pytest

from tests.conftest import (REPO_ROOT, Repo, copy_committed_vendored, git_cicd,
                            own_tool, own_tool_path, vendor_check)

# The include lines read the installed jobs files.
pytestmark = pytest.mark.installed_tools


GIT_VENDORED_JOBS = ".vendored/pkg/git-vendored/jobs.json"
GIT_SEMVER_JOBS = ".vendored/pkg/git-semver/jobs.json"
GIT_CICD_JOBS = ".vendored/pkg/git-cicd/jobs.json"

# The test jobs, one per suite of ci/test.sh, and their display names.
CICD, VENDORED, SEMVER, CI = TEST_JOBS = {
    "test-git-cicd": "Test git-cicd",
    "test-git-vendored": "Test git-vendored",
    "test-git-semver": "Test git-semver",
    "test-ci": "Test CI Scripts"}


# What an included job is (its name, triggers, steps, inputs and their
# descriptions, defaults and choices) is the shipping package's, and changes
# with its releases: the tests read it from the installed jobs file rather
# than copy it. What is this repository's own (the include lines and their
# limits, its own jobs) is asserted literally.

def shipped(path):
    """The job declarations of an installed jobs file."""
    return json.loads((REPO_ROOT / path).read_text())["jobs"]


def included():
    """{job: declaration} of each job this repository's include lines take,
    read from the installed jobs file the line names."""
    data = json.loads((REPO_ROOT / ".vendored/configs/git-cicd.json").read_text())
    return {name: shipped(line["path"])[name]
            for line in data["include"] for name in line["jobs"]}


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
    data = json.loads((REPO_ROOT / ".vendored/configs/git-cicd.json").read_text())
    want = [step] if isinstance(step, str) else list(step)
    (name,) = [name for name, job in {**data["jobs"], **included()}.items()
               if shipped_steps(job)[0] == want]
    return name


CHECK_VERSION = [".vendored/pkg/git-semver/git-semver", "check-bump"]
# The release job's steps in git-semver's jobs file: a command of the tool
# since 0.9.0, a script of its own before.
RELEASE_STEPS = ([[".vendored/pkg/git-semver/git-semver", "release"]],
                 [[".vendored/pkg/git-semver/release"]])
CHECK_VENDORED = "ci/check-vendored.sh"
CHECK_INSTALL = "git-vendored/ci/check-install.sh"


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


def test_this_repository_declares_its_own_jobs():
    config = git_cicd.load_config(str(REPO_ROOT))
    jobs = config["jobs"]
    # the config's own, then the included ones in include order
    assert list(jobs) == [*TEST_JOBS, "check-vendored",
                          "check-install", "check-vendor-contract",
                          "check-upgrade", "update-vendored",
                          "remove-vendored", "check-version", "release",
                          "publish-docs"]

    # the package git-vendored's own jobs, under their names of today: a
    # real install on every pull request that changes the package or ci/,
    # with the write token for its token run, and the vendor contract check
    # by hand only
    real = jobs["check-install"]
    assert real["title"] == "Check Install"
    assert real["on"] == ["open"] and real["branches"] == ["**"]
    assert real["paths"] == ["git-vendored/**", "ci/**"]
    assert real["manual"] is False
    assert real["secrets"] == ["CICD_WRITE_TOKEN"]
    assert real["steps"] == [["git-vendored/ci/check-install.sh"]]
    validate = jobs["check-vendor-contract"]
    assert validate["title"] == "Check Vendor Contract"
    assert validate["on"] == [] and validate["manual"] is True
    assert validate["secrets"] == []
    assert validate["steps"] == [["git-vendored/ci/check-vendor-contract.sh"]]
    assert list(validate["inputs"]) == ["repo", "version"]

    version = jobs["check-version"]
    assert version["title"] == "Check Version"
    assert version["on"] == ["open"] and version["branches"] == ["main"]
    assert version["paths"] is None and version["manual"] is False
    assert version["steps"] == [[".vendored/pkg/git-semver/git-semver",
                                 "check-bump"]]
    # so check-bump can push a missing bump
    assert version["secrets"] == ["CICD_WRITE_TOKEN"]

    # release tags the landed commit with the version it carries: no ci/
    # script and no inputs
    release = jobs["release"]
    assert release["title"] == "Release"
    assert release["on"] == ["merge"] and release["branches"] == ["main"]
    assert release["paths"] is None and release["manual"] is True
    assert release["steps"] in RELEASE_STEPS
    assert release["inputs"] == {}
    assert not (REPO_ROOT / "ci" / "release.sh").exists()

    check = jobs["check-vendored"]
    assert check["title"] == "Check Vendored"
    assert check["on"] == ["open"] and check["branches"] == ["**"]
    # what .vendored/check protects, so an install pull request's files are in
    # a cheap job's paths and force no other job
    assert check["paths"] == [".vendored/**",
                              ".github/workflows/git-cicd-*.yml"]
    assert check["steps"] == [["ci/check-vendored.sh"]]
    # the open jobs run on pull requests, never by hand
    assert check["manual"] is False
    assert version["manual"] is False

    # update-vendored and remove-vendored are git-vendored's, included:
    # started by hand only, on main, with the secrets the installed file
    # declares (the write token; update-vendored also the read token from
    # git-vendored 0.6.0), never more than the include line's limit
    shipped = json.loads((REPO_ROOT / GIT_VENDORED_JOBS).read_text())["jobs"]
    for name in ("update-vendored", "remove-vendored"):
        job = jobs[name]
        assert job["title"] == shipped[name]["name"]
        # started (by hand, or by the workspace's roll-out), never scheduled
        assert job["on"] == [] and job["cron"] is None
        assert job["manual"] is True and job["branches"] == ["main"]
        assert job["secrets"] == shipped[name]["secrets"]
        assert "CICD_WRITE_TOKEN" in job["secrets"]
        assert job["permissions"] == {}
        assert job["steps"] == shipped_steps(shipped[name])
        assert all(step[0].startswith(".vendored/pkg/git-vendored/")
                   for step in job["steps"])
        assert list(job["inputs"]) == list(shipped[name]["inputs"])
        for key, decl in shipped[name]["inputs"].items():
            assert job["inputs"][key] == {
                "description": decl.get("description", ""),
                "required": decl.get("required", False),
                "default": decl.get("default"),
                "choices": decl.get("choices")}, (name, key)
    # this repository has no update or removal script of its own
    assert not (REPO_ROOT / "ci" / "update-vendored.sh").exists()
    assert not (REPO_ROOT / "ci" / "remove-vendored.sh").exists()
    assert GIT_VENDORED_JOBS in config["includes"]
    # no job is scheduled: the workspace's roll-out starts the update
    assert not any("cron" in j["on"] for j in jobs.values())
    assert not (REPO_ROOT / ".github/workflows/git-cicd-cron.yml").exists()


def test_check_upgrade_is_an_own_job_with_no_secret():
    """The upgrade check is this repository's own job (ci/check-upgrade, it
    tests the three packages together): run on a pull request into any
    branch that changes a package or ci/, by hand too, with no secret and no
    permission, as upgrade-check had when it was included from git-dev.
    Nothing here reads git-dev's vendor."""
    data = json.loads((REPO_ROOT / ".vendored/configs/git-cicd.json").read_text())
    assert not any("git-dev" in line["path"] for line in data["include"])
    assert "upgrade-check" not in data["jobs"]
    config = git_cicd.load_config(str(REPO_ROOT))
    upgrade = config["jobs"]["check-upgrade"]
    assert upgrade["title"] == "Check Upgrade"
    assert upgrade["on"] == ["open"] and upgrade["branches"] == ["**"]
    assert upgrade["paths"] == ["git-cicd/**", "git-vendored/**",
                                "git-semver/**", "ci/**"]
    assert upgrade["setup"] == "ci/setup-check-upgrade.sh"
    # then the tests that use the installed tools, with the commit under
    # test installed in a scratch copy
    assert upgrade["steps"] == [["ci/check-upgrade"],
                                ["ci/check-installed-tools.sh"]]
    assert upgrade["secrets"] == [] and upgrade["permissions"] == {}
    assert upgrade["manual"] is True and upgrade["inputs"] == {}
    for script in ("check-upgrade", "check-installed-tools.sh"):
        assert os.access(REPO_ROOT / "ci" / script, os.X_OK), script
    assert not any("git-dev" in path for path in config["includes"])


def test_update_and_remove_vendored_are_included_from_git_vendored():
    """git-vendored ships the update and removal jobs; this repository takes
    them by an include line whose limit is the write token, and for
    update-vendored also the read token (private vendors, gcd-56ee.7)."""
    data = json.loads((REPO_ROOT / ".vendored/configs/git-cicd.json").read_text())
    assert data["include"][0] == {
        "path": GIT_VENDORED_JOBS,
        "jobs": {"update-vendored": {"secrets": ["CICD_WRITE_TOKEN",
                                                 "CICD_READ_TOKEN"]},
                 "remove-vendored": {"secrets": ["CICD_WRITE_TOKEN"]}}}
    assert "update-vendored" not in data["jobs"]
    assert "remove-vendored" not in data["jobs"]


def test_check_version_and_release_are_included_from_git_semver():
    """git-semver ships check-version and release (0.7.0); this repository
    takes them by an include line whose limit is what each declares:
    CICD_WRITE_TOKEN for check-version, nothing for release (it releases
    with the platform's token). The jobs loaded are the shipped ones, field
    by field, and the config writes neither by hand."""
    data = json.loads((REPO_ROOT / ".vendored/configs/git-cicd.json").read_text())
    assert data["include"][1] == {
        "path": GIT_SEMVER_JOBS,
        "jobs": {"check-version": {"secrets": ["CICD_WRITE_TOKEN"]},
                 "release": {}}}
    assert "check-version" not in data["jobs"]
    assert "release" not in data["jobs"]
    config = git_cicd.load_config(str(REPO_ROOT))
    assert GIT_SEMVER_JOBS in config["includes"]
    declared = shipped(GIT_SEMVER_JOBS)
    assert set(declared) >= {"check-version", "release"}
    for name in ("check-version", "release"):
        job, decl = config["jobs"][name], declared[name]
        assert job["title"] == decl["name"], name
        assert job["on"] == decl["on"], name
        assert job["branches"] == decl["branches"], name
        assert job["paths"] == decl.get("paths"), name
        assert job["steps"] == shipped_steps(decl), name
        assert job["secrets"] == decl.get("secrets", []), name
        assert job["permissions"] == decl.get("permissions", {}), name
        assert job["manual"] is decl.get("manual", True), name
        assert list(job["inputs"]) == list(decl.get("inputs") or {}), name
    # the steps are the ones this repository wrote by hand before
    assert config["jobs"]["check-version"]["steps"] == [CHECK_VERSION]
    assert config["jobs"]["release"]["steps"] in RELEASE_STEPS


def test_publish_docs_is_included_from_git_cicd():
    """This repository publishes its documentation site with the shipped job,
    which holds CICD_WRITE_TOKEN alone; the include line gives its paths."""
    data = json.loads((REPO_ROOT / ".vendored/configs/git-cicd.json").read_text())
    assert [line["path"] for line in data["include"]] == [
        GIT_VENDORED_JOBS, GIT_SEMVER_JOBS, GIT_CICD_JOBS]
    line = data["include"][2]
    assert set(line["jobs"]) == {"publish-docs"}
    limit = line["jobs"]["publish-docs"]
    assert set(limit) == {"secrets", "paths"}
    assert limit["secrets"] == ["CICD_WRITE_TOKEN"]
    assert "publish-docs" not in data["jobs"]
    job = git_cicd.load_config(str(REPO_ROOT))["jobs"]["publish-docs"]
    decl = shipped(GIT_CICD_JOBS)["publish-docs"]
    assert job["on"] == ["merge"] and job["branches"] == ["main"]
    assert job["steps"] == shipped_steps(decl)
    assert job["setup"] == decl["setup"]
    assert job["paths"] == limit["paths"]


def test_the_site_is_published_to_the_branch_docs():
    """This repository's site goes to the branch `docs`; the package's
    default, for a config that names no branch, stays gh-pages."""
    assert git_cicd.load_config(str(REPO_ROOT))["docs"]["branch"] == "docs"
    assert git_cicd.DEFAULT_DOCS_BRANCH == "gh-pages"


def needed_on_merge(*files):
    config = git_cicd.load_config(str(REPO_ROOT))
    decision = git_cicd.decide(config, str(REPO_ROOT), "merge", "main", "main",
                               None, None, files=list(files))
    return [j["name"] for j in decision["jobs"] if j["needed"]]


def site_sources():
    """What the site is built from: the config, the fonts, each contract its
    docs section names, that package's version and the files the contract
    points at."""
    config = json.loads(
        (REPO_ROOT / ".vendored/configs/git-cicd.json").read_text())
    sources = [".vendored/configs/git-cicd.json"]
    fonts = REPO_ROOT / ".vendored/pkg/git-cicd/templates/fonts"
    sources += [str(p.relative_to(REPO_ROOT)) for p in fonts.iterdir()]
    for contract in config["docs"]["contracts"]:
        package = os.path.dirname(contract)
        data = json.loads((REPO_ROOT / contract).read_text())
        named = ["VERSION", "CHANGELOG.md", data["jobs"], data["requires"],
                 *data["docs"], *(c["help"] for c in data["commands"]),
                 *(c["schema"] for c in data["config"] if "schema" in c)]
        sources += [contract, *(f"{package}/{rel}" for rel in named)]
    return sorted(set(sources))


@pytest.mark.parametrize("path", site_sources())
def test_a_merge_that_changes_the_site_publishes_it(path):
    assert (REPO_ROOT / path).is_file()
    assert "publish-docs" in needed_on_merge(path)


@pytest.mark.parametrize("path", [
    "git-cicd/tests/test_run.py", "git-vendored/templates/install",
    "git-semver/install.sh", "ci/test.sh", "README.md",
    ".vendored/manifests/git-cicd.version"])
def test_a_merge_that_leaves_the_site_alone_does_not_publish(path):
    assert "publish-docs" not in needed_on_merge(path)


def test_each_manual_job_has_its_own_workflow_and_form():
    """The committed manual workflows, as generate writes them from this
    repository's config: one per job that allows manual runs, named by its
    row; release's form (this repository's own job) has no field, and each
    included job's form carries every input of the installed jobs file it
    was generated from, input by input, with its description, default,
    required flag and choices as that file states them; no job dropdown."""
    from tests.test_workflow import form_fields
    config = git_cicd.load_config(str(REPO_ROOT))
    rendered = own_tool().render_workflows(config, own_tool_path())
    paths = {n: f".github/workflows/git-cicd-manual-{n}.yml"
             for n in ("check-vendor-contract", "check-upgrade",
                       "update-vendored", "remove-vendored", "release",
                       "publish-docs")}
    assert [p for p in rendered if "-manual" in p] == list(paths.values())
    assert not (REPO_ROOT / ".github/workflows/git-cicd-manual.yml").exists()
    assert config["manual_role"] == "admin"  # the default: admins only
    texts = {}
    for name, path in paths.items():
        texts[name] = (REPO_ROOT / path).read_text()
        assert texts[name] == rendered[path]
        assert ("          CICD_ACTOR_ROLE: ${{ steps.role.outputs.role }}\n"
                in texts[name])
        row = git_cicd.job_row(config, "git-cicd", name)
        assert f"\nname: {json.dumps(row)}\n" in texts[name]
    assert form_fields(texts["release"]) == {}
    assert form_fields(texts["publish-docs"]) == {}
    # check-vendor-contract is this repository's own job (git-vendored's):
    # its form is the config's inputs
    contract = own_job("git-vendored/ci/check-vendor-contract.sh")
    own_contract = json.loads(
        (REPO_ROOT / ".vendored/configs/git-cicd.json").read_text()
    )["jobs"][contract]
    assert form_fields(texts[contract]) == expected_form(own_contract)
    declared = included()
    assert set(declared) == {"update-vendored", "remove-vendored",
                             "check-version", "release", "publish-docs"}
    # check-upgrade is this repository's own job and takes no input
    assert form_fields(texts["check-upgrade"]) == {}
    # check-version is not run by hand: no manual workflow
    assert declared["check-version"]["manual"] is False
    assert "check-version" not in texts
    for name, decl in declared.items():
        if name not in texts:
            continue
        form = form_fields(texts[name])
        expected = expected_form(decl)
        # field by field, in the order the jobs file declares them
        assert list(form) == list(expected), name
        for key in expected:
            assert form[key] == expected[key], (name, key)
    # the included jobs this repository runs by hand take inputs, and
    # remove-vendored at least one it cannot run without
    assert form_fields(texts["update-vendored"])
    assert any(f["required"]
               for f in form_fields(texts["remove-vendored"]).values())


def test_semver_bumps_in_the_pull_request():
    config = json.loads((REPO_ROOT / ".vendored/configs/git-semver.json")
                        .read_text())
    assert config["bump_on"] == "pull_request"


def test_semver_files_list_every_template():
    """The package git-cicd is git-semver's component `git-cicd` (its own
    version file, changelog and tags git-cicd/vX.Y.Z); its files are what
    the package ships, every template among them. The root has no
    component: no version file, files or changelog of its own (gcd-478d.3:
    mangimangi/git-cicd is installed only by package), only the top-level
    bump_on, which git-semver reads for the whole config."""
    config = json.loads((REPO_ROOT / ".vendored/configs/git-semver.json")
                        .read_text())
    component = config["git-cicd"]
    assert component["version_file"] == "git-cicd/VERSION"
    assert component["changelog"] == {"enabled": True,
                                      "file": "git-cicd/CHANGELOG.md"}
    files = component["files"]
    for trigger in git_cicd.GENERATED_TRIGGERS:
        assert f"git-cicd/templates/workflows/{trigger}.yml" in files
    for rel in ("git-cicd", "install.sh", "templates/config.json",
                "templates/config.schema"):
        assert f"git-cicd/{rel}" in files
    for key in ("version_file", "files", "changelog"):
        assert key not in config, key
    assert [k for k in config if k != "bump_on"] == [
        "git-cicd", "git-vendored", "git-semver"]
    assert not (REPO_ROOT / "VERSION").exists()
    assert not (REPO_ROOT / "install.sh").exists()


def test_test_jobs_watch_no_root_installer():
    """The root install.sh is gone (gcd-478d.3) and no test job names it: one
    that came back is in no job's paths, so it runs every job, and
    test_package_versions.py refuses it."""
    config = json.loads((REPO_ROOT / ".vendored/configs/git-cicd.json")
                        .read_text())
    for name in TEST_JOBS:
        assert "install.sh" not in config["jobs"][name]["paths"], name
    assert needed_tests("install.sh") == list(TEST_JOBS)


def test_one_test_job_per_suite():
    """Each suite of ci/test.sh is the step of a job of its own, with the
    setup of that suite alone: open, every branch, never by hand, no
    secret."""
    config = git_cicd.load_config(str(REPO_ROOT))
    assert [n for n in config["jobs"] if n.startswith("test")] == \
        list(TEST_JOBS)
    for name, title in TEST_JOBS.items():
        job, suite = config["jobs"][name], name.removeprefix("test-")
        assert job["title"] == title
        assert job["on"] == ["open"] and job["branches"] == ["**"]
        assert job["setup"] == f"ci/setup-{suite}.sh"
        assert job["steps"] == [["ci/test.sh", suite]]
        assert job["manual"] is False
        assert job["secrets"] == [] and job["permissions"] == {}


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
    ".vendored/install", ".vendored/check", ".vendored/lib/vendor-helpers.sh",
    *(f".vendored/manifests/{name}.{kind}"
      for name in ("git-cicd", "git-semver", "git-vendored")
      for kind in ("commit", "files", "schema", "version")),
    ".vendored/pkg/git-cicd/git-cicd", GIT_CICD_JOBS,
    ".vendored/pkg/git-cicd/templates/workflows/open.yml",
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
    workflows) needs the vendor and version checks and no suite."""
    assert needed_jobs(*files) == ["check-vendored", "check-version"]


@pytest.mark.parametrize("path,expected", [
    # read by the package's own suite, and by test-ci, which reads all three
    ("git-cicd/install.sh", [CICD, CI]),
    ("git-cicd/tests/test_run.py", [CICD, CI]),
    ("git-cicd/README.md", [CICD, CI]),
    ("git-cicd/docs/cli.md", [CICD, CI]),
    ("git-vendored/tests/test_check.py", [VENDORED, CI]),
    # the script of check-install: no other job is forced by it
    ("git-vendored/ci/check-install.sh", [VENDORED, CI]),
    ("git-vendored/ci/test.sh", [VENDORED, CI]),
    ("git-semver/tests/test_labels.py", [SEMVER, CI]),
    # the tool and its workflow templates: the other packages' suites run
    # them on the jobs they ship (their test_shipped_jobs.py)
    ("git-cicd/git-cicd", list(TEST_JOBS)),
    ("git-cicd/templates/workflows/open.yml", list(TEST_JOBS)),
    # git-semver's test_package_install.py installs through this checkout's
    # git-vendored
    ("git-vendored/install.sh", [VENDORED, SEMVER, CI]),
    # the contracts, --help texts and shipped jobs of all three are tested by
    # git-cicd's test_contracts.py, test_docs_build.py, test_include_on.py
    ("git-vendored/contract.json", [CICD, VENDORED, CI]),
    ("git-vendored/check-vendor-contract", [CICD, VENDORED, CI]),
    ("git-vendored/templates/jobs.json", list(TEST_JOBS)),
    ("git-semver/git-semver", [CICD, SEMVER, CI]),
    ("git-semver/docs/config.md", [CICD, SEMVER, CI]),
    # ci/: only its own suite reads ci/tests/; the scripts are run by the
    # bats of git-cicd and git-vendored, and every suite loads this config
    ("ci/tests/test_cli.py", [CI]),
    ("ci/check-upgrade.baselines.json", [CI]),
    ("ci/setup.sh", list(TEST_JOBS)),
    ("ci/test.sh", list(TEST_JOBS)),
    # every suite's conftest.py loads the guard of the marker installed_tools
    ("ci/pytest-plugins/installed_tools.py", list(TEST_JOBS)),
    # the registry's repository-owned fields are edited here, by hand
    (".vendored/manifests/git-semver.registry", [CICD]),
    (".vendored/configs/git-semver.json", list(TEST_JOBS)),
    # installed by a release that its own package's suites passed: check-vendored
    # alone (test_an_install_pull_request_needs_only_cheap_jobs)
    (".vendored/install", []),
    (".vendored/pkg/git-cicd/git-cicd", []),
    (".github/workflows/git-cicd-open.yml", []),
    # test_documents.py follows the links of every document
    ("README.md", [CICD]),
    ("AGENTS.md", [CICD]),
    # read by no suite
    (".pearls/issues.jsonl", []),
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
    """A repository with this repository's ci/ scripts and config, the
    included jobs.json files, and fake vendored tools (git-vendored's
    shipped step scripts among them)."""
    for name in ("check-vendored.sh", "check-upgrade",
                 "check-installed-tools.sh", "setup-check-upgrade.sh",
                 "setup.sh", "test.sh",
                 *(f"setup-{job.removeprefix('test-')}.sh"
                   for job in TEST_JOBS)):
        dest = repo.path / "ci" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / "ci" / name, dest)
    for config in (".vendored/configs/git-cicd.json", GIT_VENDORED_JOBS,
                   GIT_SEMVER_JOBS, GIT_CICD_JOBS):
        repo.write(config, (REPO_ROOT / config).read_text())
    fakes = [".vendored/pkg/git-semver/git-semver", ".vendored/install",
             ".vendored/check", ".vendored/remove",
             # the package git-vendored's own job scripts
             "git-vendored/ci/check-install.sh",
             "git-vendored/ci/check-vendor-contract.sh"]
    # the included jobs' step files, as the installed jobs files name them
    fakes += [step[0] for decl in included().values()
              for step in shipped_steps(decl)]
    fakes += [decl["setup"] for decl in included().values()
              if "setup" in decl]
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
    shutil.copy2(REPO_ROOT / ".vendored/pkg/git-semver/git-semver", tool)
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
    ("release", "merge", set()),
    ("release", "manual", set()),
])
def test_own_jobs_get_only_what_they_declare(own, job, trigger, expected):
    """With both secrets in the caller's environment, update-vendored and
    remove-vendored see what the installed jobs file declares for them,
    check-version CICD_WRITE_TOKEN only, release neither of them."""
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


def test_own_declarations():
    config = git_cicd.load_config(str(REPO_ROOT))
    declared = {n: (j["secrets"], j["permissions"])
                for n, j in config["jobs"].items()}
    assert declared == {
        **{name: ([], {}) for name in TEST_JOBS}, "check-version": (["CICD_WRITE_TOKEN"], {}),
        "release": ([], {}), "check-vendored": ([], {}),
        "check-install": (["CICD_WRITE_TOKEN"], {}), "check-vendor-contract": ([], {}),
        "update-vendored": (included()["update-vendored"]["secrets"], {}),
        "remove-vendored": (["CICD_WRITE_TOKEN"], {}),
        "check-upgrade": ([], {}),
        "publish-docs": (["CICD_WRITE_TOKEN"], {}),
    }


@pytest.mark.parametrize("trigger,job", [("manual", "update-vendored"),
                                         ("merge", None),
                                         ("manual", "release")])
def test_generated_workflows_give_update_vendored_the_write_token(
        own, tmp_path, trigger, job):
    """The committed workflows give update-vendored a runner job of its own
    whose step reads the secrets it declares, publish-docs one with
    CICD_WRITE_TOKEN, and release one with no secret; decide's `own` (from
    this repository's config) names the jobs that run."""
    from tests.test_workflow import job_blocks, secret_lines
    path = (git_cicd.manual_workflow_path(job) if trigger == "manual"
            else git_cicd.WORKFLOWS[trigger][1])
    text = (REPO_ROOT / path).read_text()
    jobs = job_blocks(text)
    used = [line for line in text.splitlines() if "secrets." in line]
    if trigger == "merge":
        assert set(jobs) == {"decide", "run-release", "run-publish-docs",
                             "verdict"}
        assert used == secret_lines(["CICD_WRITE_TOKEN"])
        assert all(line in jobs["run-publish-docs"] for line in used)
        assert "secrets." not in jobs["run-release"]
    elif job == "release":
        assert set(jobs) == {"decide", "run-release", "verdict"}
        assert used == []
    else:
        assert set(jobs) == {"decide", "run-update-vendored", "verdict"}
        assert used == secret_lines(included()["update-vendored"]["secrets"])
        assert all(line in jobs["run-update-vendored"] for line in used)
    sha = own.commit("head")
    own.git("update-ref", "refs/remotes/origin/main", sha)
    out = tmp_path / "out"
    args = {"merge": ["--trigger=merge", "--target=main", "--source=main",
                      f"--base={sha}", f"--head={sha}"],
            "manual": ["--trigger=manual", f"--job={job}", "--target=main",
                       "--source=main", f"--base={sha}", f"--head={sha}"]}
    result = own.run("decide", *args[trigger],
                     env={"GITHUB_OUTPUT": str(out),
                          "CICD_ACTOR_ROLE": "admin"})
    assert result.returncode == 0, result.stderr
    values = dict(l.split("=", 1) for l in out.read_text().splitlines())
    # base and head are one commit: no changed files, so every merge job runs
    expected = ["release", "publish-docs"] if trigger == "merge" else [job]
    assert json.loads(values["own"]) == expected


def test_scripts_are_executable_and_named_by_the_config():
    """ci/check-vendored.sh and each step file of the included jobs, as the
    installed jobs files name them."""
    paths = [CHECK_VENDORED]
    paths += [step[0] for decl in included().values()
              for step in shipped_steps(decl)]
    for path in paths:
        assert os.access(REPO_ROOT / path, os.X_OK), path


def test_every_open_job_has_a_runner_job_of_its_own():
    """The config says `"runner_jobs": "per-job"`: the committed Open workflow
    decides, runs each open job in a runner job of its own on the decision
    alone and reports. check-install and
    check-version read CICD_WRITE_TOKEN, each in its own; no other job reads
    a secret."""
    from tests.test_workflow import job_blocks, secret_lines
    config = git_cicd.load_config(str(REPO_ROOT))
    assert config["runner_jobs"] == "per-job"
    text = (REPO_ROOT / git_cicd.WORKFLOWS["open"][1]).read_text()
    jobs = job_blocks(text)
    runs = {f"run-{name}" for name, job in config["jobs"].items()
            if "open" in job["on"]}
    assert set(jobs) == {"decide", *runs, "verdict"}
    holders = {f"run-{own_job(CHECK_INSTALL)}", f"run-{own_job(CHECK_VERSION)}"}
    for name in runs:
        assert "\n    needs: decide\n" in jobs[name], name
        used = [l for l in jobs[name].splitlines() if "secrets." in l]
        assert used == (secret_lines(["CICD_WRITE_TOKEN"])
                        if name in holders else []), name


def test_remove_vendored_workflow_gives_it_only_the_write_token():
    """The committed manual workflow of remove-vendored gives its runner job
    CICD_WRITE_TOKEN and no other secret."""
    from tests.test_workflow import job_blocks, secret_lines
    text = (REPO_ROOT / git_cicd.manual_workflow_path("remove-vendored")
            ).read_text()
    jobs = job_blocks(text)
    used = [line for line in text.splitlines() if "secrets." in line]
    assert set(jobs) == {"decide", "run-remove-vendored", "verdict"}
    assert used == secret_lines(["CICD_WRITE_TOKEN"])
    assert all(line in jobs["run-remove-vendored"] for line in used)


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
