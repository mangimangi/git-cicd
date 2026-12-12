"""git-vendored's registry `protected` is the vendor's after an install or
update (gcd-2354.5).

medici's registry protected all of .github/** for git-vendored, carried
from its registration before the packages:
`"protected": [".github/**", ".vendored/**"]`, no `allowed`. `protected` is
vendor-owned, but git-vendored's install.sh wrote a registry only when none
was installed, and the installer keeps a registry the vendor does not ship
as it is (refresh_registry), so the old value survived the move and every
update; a change to a generated .github/workflows/git-cicd-*.yml from an
ordinary branch would be a violation of git-vendored's rule wherever the
check reads `protected` (templates/check reads it for a vendor with no
manifest; with one, the manifest's paths are what it protects).

The repository holding the package is the local suite of
test_package_self_update.py (this checkout's package tagged
git-vendored/v0.5.0 and v0.5.1); nothing reaches the network.
"""

import json
import sys

import pytest

from test_package_self_update import (PACKAGE, _clone, _commit, _env, _run,
                                      _scratch, suite)  # noqa: F401

REGISTRY = ".vendored/manifests/git-vendored.registry"
WORKFLOWS = [".github/workflows/install-vendored.yml",
             ".github/workflows/check-vendor.yml"]
DECLARED = [".vendored/**"] + WORKFLOWS
# medici's registration of git-vendored, verbatim but for the repository
# (here the local suite): .github/** and no `allowed`.
MEDICI = {"repo": None, "package": "git-vendored",
          "install_branch": "chore/install-git-vendored",
          "protected": [".github/**", ".vendored/**"]}
GENERATED = ".github/workflows/git-cicd-pull-request.yml"


def _bootstrap(suite, tmp_path, version, name="adopter"):  # noqa: F811
    checkout = _clone(suite, f"{PACKAGE}/v{version}",
                      tmp_path / f"checkout-{name}")
    path = _scratch(tmp_path / name)
    result = _run(path, "bash", checkout / PACKAGE / "install.sh", version,
                  suite.url, env=_env(VENDOR_CHECKOUT=str(checkout)))
    return path, checkout, result


def _registry(path):
    return json.loads((path / REGISTRY).read_text())


def _lines(text):
    return [line for line in text.splitlines()
            if line.startswith("git-vendored's registry: protected was")]


def _generated_change_is_checked(path):
    """A generated workflow changed on an ordinary branch: the check's
    result (exit code, output)."""
    base = _run(path, "git", "rev-parse", "HEAD").stdout.strip()
    _run(path, "git", "checkout", "-q", "-b", "feature/workflows")
    (path / GENERATED).parent.mkdir(parents=True, exist_ok=True)
    (path / GENERATED).write_text("# generated, changed\n")
    _commit(path, "a generated workflow changes")
    result = _run(path, sys.executable, ".vendored/check", "--base", base,
                  env=_env(CICD_SOURCE_BRANCH="feature/workflows",
                           GITHUB_HEAD_REF="feature/workflows"), check=False)
    _run(path, "git", "checkout", "-q", "main")
    return result.returncode, result.stdout + result.stderr


@pytest.fixture
def medici(suite, tmp_path):  # noqa: F811
    """git-vendored 0.5.0 installed, its registry medici's, committed, with
    a generated workflow beside it."""
    path, _, _ = _bootstrap(suite, tmp_path, "0.5.0")
    (path / REGISTRY).write_text(
        json.dumps(dict(MEDICI, repo=suite.url), indent=2) + "\n")
    (path / GENERATED).write_text("# generated\n")
    _commit(path, "git-vendored 0.5.0, registered as medici is")
    return path


def test_an_update_replaces_medicis_protected_and_says_so(medici, suite):  # noqa: F811
    result = _run(medici, sys.executable, ".vendored/install", PACKAGE)
    out = result.stdout + result.stderr
    assert "git-vendored 0.5.0 -> 0.5.1" in out
    registry = _registry(medici)
    assert registry["protected"] == DECLARED
    # its other fields kept: the package, the install branch; no allowed
    # added (only protected is replaced)
    assert registry == dict(MEDICI, repo=suite.url, protected=DECLARED)
    assert _lines(out) == [
        "git-vendored's registry: protected was "
        '[".github/**", ".vendored/**"], is '
        '[".vendored/**", ".github/workflows/install-vendored.yml", '
        '".github/workflows/check-vendor.yml"] (what git-vendored declares '
        "for this repository; .vendored/manifests/git-vendored.registry)"]
    _commit(medici, "git-vendored 0.5.1")
    code, out = _generated_change_is_checked(medici)
    assert code == 0, out
    assert "No vendor file violations detected." in out


def test_the_bootstrap_replaces_it_too(medici, suite, tmp_path):  # noqa: F811
    """The move's command, the bootstrap, run over medici's registration."""
    checkout = _clone(suite, f"{PACKAGE}/v0.5.1", tmp_path / "co-051")
    result = _run(medici, "bash", checkout / PACKAGE / "install.sh", "0.5.1",
                  suite.url, env=_env(VENDOR_CHECKOUT=str(checkout)))
    assert _registry(medici)["protected"] == DECLARED
    assert len(_lines(result.stdout)) == 1


def test_only_the_workflows_installed_are_declared(medici, suite):  # noqa: F811
    """A repository without git-vendored's two workflows: .vendored/**."""
    for workflow in WORKFLOWS:
        (medici / workflow).unlink()
    _commit(medici, "no git-vendored workflows")
    result = _run(medici, sys.executable, ".vendored/install", PACKAGE)
    assert _registry(medici)["protected"] == [".vendored/**"]
    assert _lines(result.stdout + result.stderr) == [
        "git-vendored's registry: protected was "
        '[".github/**", ".vendored/**"], is [".vendored/**"] (what '
        "git-vendored declares for this repository; "
        ".vendored/manifests/git-vendored.registry)"]
    for workflow in WORKFLOWS:
        assert not (medici / workflow).exists()


def test_a_registry_equal_to_the_declared_value_prints_nothing(
        suite, tmp_path):  # noqa: F811
    path, _, bootstrapped = _bootstrap(suite, tmp_path, "0.5.0")
    assert _registry(path)["protected"] == DECLARED
    assert _lines(bootstrapped.stdout) == []
    before = (path / REGISTRY).read_bytes()
    _commit(path, "git-vendored 0.5.0")
    result = _run(path, sys.executable, ".vendored/install", PACKAGE)
    assert _lines(result.stdout + result.stderr) == []
    assert (path / REGISTRY).read_bytes() == before


def test_a_first_registration_names_only_the_workflows_installed(
        suite, tmp_path):  # noqa: F811
    """With git-cicd jobs running .vendored/install and .vendored/check,
    neither workflow is installed, and the registration names neither."""
    checkout = _clone(suite, f"{PACKAGE}/v0.5.0", tmp_path / "co")
    path = _scratch(tmp_path / "with-cicd")
    (path / ".vendored" / "configs").mkdir(parents=True)
    (path / ".vendored/configs/git-cicd.json").write_text(json.dumps({
        "jobs": {"install": {"steps": ["python3 .vendored/install all"]},
                 "check": {"steps": ["python3 .vendored/check"]}}}))
    result = _run(path, "bash", checkout / PACKAGE / "install.sh", "0.5.0",
                  suite.url, env=_env(VENDOR_CHECKOUT=str(checkout)))
    assert _registry(path)["protected"] == [".vendored/**"]
    assert _lines(result.stdout) == []


@pytest.mark.parametrize("text", ["not json\n", '["a list"]\n',
                                  '{"repo": "x", "package": "other"}\n'])
def test_a_registry_that_is_not_git_vendoreds_is_left_as_it_is(
        suite, tmp_path, text):  # noqa: F811
    checkout = _clone(suite, f"{PACKAGE}/v0.5.0", tmp_path / "co")
    path = _scratch(tmp_path / "odd")
    (path / ".vendored" / "manifests").mkdir(parents=True)
    (path / REGISTRY).write_text(text)
    result = _run(path, "bash", checkout / PACKAGE / "install.sh", "0.5.0",
                  suite.url, env=_env(VENDOR_CHECKOUT=str(checkout)))
    assert (path / REGISTRY).read_text() == text
    assert _lines(result.stdout) == []
