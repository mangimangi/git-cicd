"""git-cicd's own jobs: the config declares test, version-check, release,
vendor-check, update-vendored and remove-vendored, takes upgrade-check from git-dev's
jobs.json with an include line, and their steps call the vendored tools the
way the workflows they replace did. The tools are replaced by fakes that log
their argv and environment: no test runs .vendored/install or the git-semver
release. The version check also runs the real `git-semver check-bump`, which
is read-only and local."""

import json
import os
import shutil

import pytest

from tests.conftest import ROOT, git_cicd


def test_this_repository_declares_its_own_jobs():
    config = git_cicd.load_config(str(ROOT))
    jobs = config["jobs"]
    assert list(jobs) == ["test", "version-check", "release", "vendor-check",
                          "update-vendored", "remove-vendored",
                          "upgrade-check"]

    version = jobs["version-check"]
    assert version["title"] == "Version Check"
    assert version["on"] == ["open"] and version["branches"] == ["main"]
    assert version["paths"] is None and version["manual"] is False
    assert version["steps"] == [[".vendored/pkg/git-semver/git-semver",
                                 "check-bump"]]

    # release tags the landed commit with the version it carries: no
    # subcommand, no ci/ script and no inputs (git-semver refuses them when
    # bump_on is pull_request)
    release = jobs["release"]
    assert release["title"] == "Release"
    assert release["on"] == ["merge"] and release["branches"] == ["main"]
    assert release["paths"] is None and release["manual"] is True
    assert release["steps"] == [[".vendored/pkg/git-semver/release"]]
    assert release["inputs"] == {}
    assert not (ROOT / "ci" / "release.sh").exists()

    check = jobs["vendor-check"]
    assert check["title"] == "Check Vendor Files"
    assert check["on"] == ["open"] and check["branches"] == ["**"]
    assert check["paths"] is None
    assert check["steps"] == [["ci/vendor-check.sh"]]
    # the open jobs run on pull requests, never by hand
    assert check["manual"] is False and jobs["test"]["manual"] is False
    assert version["manual"] is False

    update = jobs["update-vendored"]
    assert update["title"] == "Install Vendored"
    # started (by hand, or by the workspace's roll-out), never scheduled
    assert update["on"] == [] and update["cron"] is None
    assert update["manual"] is True
    assert update["branches"] == ["main"]
    assert update["steps"] == [["ci/update-vendored.sh"]]
    assert {k: (v["choices"], v["default"])
            for k, v in update["inputs"].items()} == {
        "vendor": (None, "all"), "version": (None, "latest"),
        "private": (["true", "false"], "false")}

    remove = jobs["remove-vendored"]
    assert remove["title"] == "Remove Vendored"
    assert remove["on"] == [] and remove["cron"] is None
    assert remove["manual"] is True and remove["branches"] == ["main"]
    assert remove["steps"] == [["ci/remove-vendored.sh"]]
    assert {k: (v["description"], v["required"])
            for k, v in remove["inputs"].items()} == {
        "vendor": ("Vendor to remove", True)}
    # no job is scheduled: the workspace's roll-out starts the update
    assert not any("cron" in j["on"] for j in jobs.values())
    assert not (ROOT / ".github/workflows/git-cicd-cron.yml").exists()


def test_upgrade_check_is_included_from_git_dev_with_an_empty_limit():
    """Every pull request runs git-dev's upgrade check: the job is taken from
    the vendored jobs.json by an include line that grants nothing."""
    data = json.loads((ROOT / ".vendored/configs/git-cicd.json").read_text())
    assert data["include"] == [{"path": ".vendored/pkg/git-dev/jobs.json",
                                "jobs": {"upgrade-check": {}}}]
    config = git_cicd.load_config(str(ROOT))
    upgrade = config["jobs"]["upgrade-check"]
    assert upgrade["title"] == "Upgrade Check"
    assert upgrade["on"] == ["open"] and upgrade["branches"] == ["**"]
    assert upgrade["steps"] == [[".vendored/pkg/git-dev/upgrade-check"]]
    assert upgrade["secrets"] == [] and upgrade["permissions"] == {}
    assert ".vendored/pkg/git-dev/jobs.json" in config["includes"]


def test_each_manual_job_has_its_own_workflow_and_form():
    """The committed manual workflows, as generate writes them from this
    repository's config: one per job that allows manual runs, named by its
    row, update-vendored's form its three named fields, remove-vendored's its
    one required vendor, release's and upgrade-check's none; no job
    dropdown."""
    from tests.test_workflow import form_fields
    config = git_cicd.load_config(str(ROOT))
    rendered = git_cicd.render_workflows(config, "git-cicd")
    paths = {n: f".github/workflows/git-cicd-manual-{n}.yml"
             for n in ("release", "update-vendored", "remove-vendored",
                       "upgrade-check")}
    assert [p for p in rendered if "-manual" in p] == list(paths.values())
    assert not (ROOT / ".github/workflows/git-cicd-manual.yml").exists()
    assert config["manual_role"] == "admin"  # the default: admins only
    texts = {}
    for name, path in paths.items():
        texts[name] = (ROOT / path).read_text()
        assert texts[name] == rendered[path]
        assert ("          CICD_ACTOR_ROLE: ${{ steps.role.outputs.role }}\n"
                in texts[name])
        row = git_cicd.job_row(config, "git-cicd", name)
        assert f"\nname: {json.dumps(row)}\n" in texts[name]
    assert form_fields(texts["release"]) == {}
    assert form_fields(texts["upgrade-check"]) == {}
    assert form_fields(texts["remove-vendored"]) == {
        "vendor": {"description": "Vendor to remove", "required": True,
                   "type": "string"},
    }
    assert form_fields(texts["update-vendored"]) == {
        "vendor": {"description": "Vendor to update (or all)",
                   "required": False, "default": "all", "type": "string"},
        "version": {"description": "Version to install (default: latest)",
                    "required": False, "default": "latest",
                    "type": "string"},
        "private": {"description": "Vendor repo is private (only needed when "
                                   "adding a new vendor)",
                    "required": False, "default": "false", "type": "choice",
                    "options": ["true", "false"]},
    }


def test_semver_bumps_in_the_pull_request():
    config = json.loads((ROOT / ".vendored/configs/git-semver.json")
                        .read_text())
    assert config["bump_on"] == "pull_request"


def test_semver_files_list_every_template():
    files = json.loads((ROOT / ".vendored/configs/git-semver.json")
                       .read_text())["files"]
    for trigger in git_cicd.GENERATED_TRIGGERS:
        assert f"templates/workflows/{trigger}.yml" in files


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
    """A repository with this repository's ci/ scripts and config, and fake
    vendored tools."""
    for name in ("vendor-check.sh", "update-vendored.sh",
                 "remove-vendored.sh", "setup.sh", "test.sh"):
        dest = repo.path / "ci" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / "ci" / name, dest)
    for config in (".vendored/configs/git-cicd.json",
                   ".vendored/pkg/git-dev/jobs.json"):
        repo.write(config, (ROOT / config).read_text())
    for fake in (".vendored/pkg/git-semver/release",
                 ".vendored/pkg/git-semver/git-semver", ".vendored/install",
                 ".vendored/check", ".vendored/remove",
                 ".vendored/pkg/git-dev/upgrade-check"):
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


def test_release_tags_the_landed_commit_on_a_merge(own):
    before = own.commit("before")
    landed = own.commit("feat: something")
    result = run_job(own, "release", "merge", landed, base=before)
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    assert call["tool"].endswith(".vendored/pkg/git-semver/release")
    # no subcommand: release reads bump_on and tags what landed
    assert call["argv"] == []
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
    assert call["argv"] == []
    assert call["env"]["CICD_TRIGGER"] == "manual"


def test_version_check_runs_check_bump_on_a_pull_request(own):
    base = own.commit("base")
    own.git("checkout", "-q", "-b", "feature")
    head = own.commit("change")
    result = own.run("run-job", "version-check", "--trigger=open",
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
               (ROOT / ".vendored/configs/git-semver.json").read_text())
    tool = repo.path / ".vendored/pkg/git-semver/git-semver"
    shutil.copy2(ROOT / ".vendored/pkg/git-semver/git-semver", tool)
    repo.write("VERSION", "1.0.0\n")
    repo.write("git-cicd", "old\n")
    repo.base = repo.commit("base")
    repo.git("checkout", "-q", "-b", "feature")
    return repo


def version_check(repo):
    head = repo.commit("change")
    return repo.run("run-job", "version-check", "--trigger=open",
                    "--target=main", "--source=feature",
                    f"--base={repo.base}", f"--head={head}")


def test_version_check_fails_a_change_that_keeps_the_version(semver):
    semver.write("git-cicd", "new\n")
    result = version_check(semver)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "the version was not raised: VERSION is still 1.0.0" in \
        result.stdout


def test_version_check_passes_a_change_that_raises_the_version(semver):
    semver.write("git-cicd", "new\n")
    semver.write("VERSION", "1.0.1\n")
    result = version_check(semver)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "FAIL" not in result.stdout


def test_vendor_check_uses_the_base_and_the_source_branch(own):
    base = own.commit("base")
    own.git("checkout", "-q", "-b", "chore/install-git-semver")
    head = own.commit("install")
    result = own.run("run-job", "vendor-check", "--trigger=open",
                     "--target=main", "--source=chore/install-git-semver",
                     f"--base={base}", f"--head={head}",
                     env={"LOG": str(own.log)})
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    assert call["tool"].endswith(".vendored/check")
    assert call["argv"] == ["--base", base]
    assert call["env"]["GITHUB_HEAD_REF"] == "chore/install-git-semver"


def test_vendor_check_keeps_the_platform_head_ref(own):
    base = own.commit("base")
    result = own.run("run-job", "vendor-check", "--trigger=open",
                     "--target=main", "--source=feature", f"--base={base}",
                     f"--head={base}",
                     env={"LOG": str(own.log), "GITHUB_HEAD_REF": "from-pr"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert calls(own)[0]["env"]["GITHUB_HEAD_REF"] == "from-pr"


def test_update_vendored_started_with_the_defaults(own):
    sha = own.commit("head")
    result = run_job(own, "update-vendored", "manual", sha, inputs={},
                     VENDOR_PAT="")
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    assert call["tool"].endswith(".vendored/install")
    assert call["argv"] == ["all", "--version", "latest", "--pr",
                            "--deps=install"]
    assert call["env"]["GH_TOKEN"] == "ghs_token"


def test_update_vendored_by_hand_private(own):
    sha = own.commit("head")
    result = run_job(own, "update-vendored", "manual", sha,
                     inputs={"vendor": "mangimangi/git-semver",
                             "version": "1.2.0", "private": "true"},
                     VENDOR_PAT="pat_token")
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    assert call["argv"] == ["mangimangi/git-semver", "--version", "1.2.0",
                            "--pr", "--deps=install", "--private"]
    assert call["env"]["GH_TOKEN"] == "pat_token"


def test_update_vendored_prefers_cicd_write_token(own):
    sha = own.commit("head")
    result = run_job(own, "update-vendored", "manual", sha,
                     inputs={"private": "true"},
                     CICD_WRITE_TOKEN="write_token", VENDOR_PAT="pat_token")
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    assert call["env"]["GH_TOKEN"] == "write_token"


def test_remove_vendored_by_hand_proposes_the_removal(own):
    sha = own.commit("head")
    result = run_job(own, "remove-vendored", "manual", sha,
                     inputs={"vendor": "git-deps"},
                     CICD_WRITE_TOKEN="write_token")
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    assert call["tool"].endswith(".vendored/remove")
    assert call["argv"] == ["git-deps", "--pr"]
    assert call["env"]["CICD_WRITE_TOKEN"] == "write_token"
    assert call["env"]["GH_TOKEN"] == "write_token"
    assert "write_token" not in result.stdout + result.stderr


def test_remove_vendored_needs_the_vendor(own):
    sha = own.commit("head")
    result = run_job(own, "remove-vendored", "manual", sha, inputs={})
    assert result.returncode != 0
    assert "input vendor is required" in result.stdout + result.stderr
    assert calls(own) == []


ALL_TOKENS = {"CICD_WRITE_TOKEN": "write_token",
              "CICD_READ_TOKEN": "read_token", "VENDOR_PAT": "pat_token"}


@pytest.mark.parametrize("job,trigger,expected", [
    ("update-vendored", "manual", {"CICD_WRITE_TOKEN", "VENDOR_PAT"}),
    ("remove-vendored", "manual", {"CICD_WRITE_TOKEN"}),
    ("release", "merge", set()),
    ("release", "manual", set()),
])
def test_own_jobs_get_only_what_they_declare(own, job, trigger, expected):
    """With all three secrets in the caller's environment, update-vendored
    sees CICD_WRITE_TOKEN and VENDOR_PAT, remove-vendored CICD_WRITE_TOKEN
    only, release none of them."""
    before = own.commit("before")
    sha = own.commit("head")
    result = run_job(own, job, trigger, sha, base=before,
                     inputs=({"vendor": "git-deps"} if job == "remove-vendored"
                             else {} if trigger == "manual" else None),
                     **ALL_TOKENS)
    assert result.returncode == 0, result.stdout + result.stderr
    (call,) = calls(own)
    seen = {k for k in ALL_TOKENS if k in call["env"]}
    assert seen == expected
    assert call["env"]["GITHUB_TOKEN"] == "ghs_token"


def test_own_declarations():
    config = git_cicd.load_config(str(ROOT))
    declared = {n: (j["secrets"], j["permissions"])
                for n, j in config["jobs"].items()}
    assert declared == {
        "test": ([], {}), "version-check": ([], {}), "release": ([], {}),
        "vendor-check": ([], {}),
        "update-vendored": (["CICD_WRITE_TOKEN", "VENDOR_PAT"], {}),
        "remove-vendored": (["CICD_WRITE_TOKEN"], {}),
        "upgrade-check": ([], {}),
    }


@pytest.mark.parametrize("trigger,job", [("manual", "update-vendored"),
                                         ("merge", None),
                                         ("manual", "release")])
def test_generated_workflows_give_update_vendored_its_two_secrets(
        own, tmp_path, trigger, job):
    """The committed workflows give update-vendored a runner job of its own
    whose step reads CICD_WRITE_TOKEN and VENDOR_PAT, and no other job a
    secret; decide's `own` (from this repository's config) names
    update-vendored when it runs and nothing for release, which runs in
    decide's runner job."""
    from tests.test_workflow import job_blocks, secret_lines
    path = (git_cicd.manual_workflow_path(job) if trigger == "manual"
            else git_cicd.WORKFLOWS[trigger][1])
    text = (ROOT / path).read_text()
    jobs = job_blocks(text)
    used = [line for line in text.splitlines() if "secrets." in line]
    if trigger == "merge" or job == "release":
        assert set(jobs) == {"decide"} and used == []
    else:
        assert set(jobs) == {"decide", "run-update-vendored", "verdict"}
        assert used == secret_lines(["CICD_WRITE_TOKEN", "VENDOR_PAT"])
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
    expected = [] if trigger == "merge" or job == "release" else \
        ["update-vendored"]
    assert json.loads(values["own"]) == expected
def test_scripts_are_executable_and_named_by_the_config():
    for name in ("vendor-check.sh", "update-vendored.sh",
                 "remove-vendored.sh"):
        assert os.access(ROOT / "ci" / name, os.X_OK), name


def test_remove_vendored_workflow_gives_it_only_the_write_token():
    """The committed manual workflow of remove-vendored gives its runner job
    CICD_WRITE_TOKEN and no other secret."""
    from tests.test_workflow import job_blocks, secret_lines
    text = (ROOT / git_cicd.manual_workflow_path("remove-vendored")
            ).read_text()
    jobs = job_blocks(text)
    used = [line for line in text.splitlines() if "secrets." in line]
    assert set(jobs) == {"decide", "run-remove-vendored", "verdict"}
    assert used == secret_lines(["CICD_WRITE_TOKEN"])
    assert all(line in jobs["run-remove-vendored"] for line in used)


OWNERS_TOOLS = ("git-vendored", "git-semver", "git-dev")


def _installed_install():
    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader(
        "vendored_install", str(ROOT / ".vendored/install"))
    spec = importlib.util.spec_from_loader("vendored_install", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_updates_of_the_owners_tools_merge_on_green(monkeypatch):
    """The installed .vendored/install reads `automerge` as true for each of
    the owner's tools installed here, keeps it as the repository's own field
    on an update, and so requests auto-merge for an update of any of them.
    An update that also changes a vendor that does not allow auto-merge (a
    made-up entry in this test's own data, not an installed vendor, so the
    test holds whichever other vendors are installed) does not request it."""
    install = _installed_install()
    monkeypatch.chdir(ROOT)
    vendors = install.load_config()["vendors"]
    for name in OWNERS_TOOLS:
        assert vendors[name]["automerge"] is True, name
    assert "automerge" in install.REPO_OWNED_FIELDS
    changed = [{"vendor": n} for n in OWNERS_TOOLS]
    assert install._automerge_decision(changed, vendors)[0] is True
    with_other = dict(vendors, **{"made-up-vendor": {}})
    assert install._automerge_decision(
        changed + [{"vendor": "made-up-vendor"}], with_other)[0] is False


def test_the_vendor_check_does_not_protect_a_registry(monkeypatch):
    """A registry is the repository's file: the installed `.vendored/check`
    protects what each manifest lists and its .files, .version, .commit and
    .schema, never a .registry."""
    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader(
        "vendored_check", str(ROOT / ".vendored/check"))
    spec = importlib.util.spec_from_loader("vendored_check", loader)
    check = importlib.util.module_from_spec(spec)
    loader.exec_module(check)
    monkeypatch.chdir(ROOT)
    vendors = check.load_config()["vendors"]
    registries = [f".vendored/manifests/{n}.registry" for n in vendors]
    for name, registry in vendors.items():
        protected = check.get_protected_files(name, registry)
        for path in registries:
            assert not check.matches_any_pattern(path, protected), \
                (name, path)
