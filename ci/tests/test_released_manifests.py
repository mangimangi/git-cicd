"""The installer under test follows the install.json of every release: that file
is what released versions exchange, so an installer reads the ones written
before it. This asks what an install asks before it writes anything."""

import subprocess

import pytest

from tests.conftest import CI, _import_extensionless, git

ROOT = CI.parent
PACKAGES = sorted(path.parent.name for path in ROOT.glob("*/install.json"))
install = _import_extensionless(
    "installer_under_test", ROOT / "git-vendored/templates/install")

# The last release that is refused: older ones are not asked.
REFUSED_UP_TO = {
    "git-vendored": (0, 19, 0),     # ships .vendored/audit, gone in 0.20.0
}


def released(repository, package):
    """The versions of a package's tags in a checkout, oldest first. A checkout
    without one proves nothing, so it is an error."""
    versions = sorted(filter(None, (
        install.parse_version(tag.rpartition("/v")[2])
        for tag in git(repository, "tag", "-l", f"{package}/v*").split())))
    assert versions, (f"{repository} has no tag {package}/vX.Y.Z, so nothing "
                      "was checked: git fetch --tags")
    return versions


def refusal(package, version, directory):
    """Why the installer refuses a release, None when it follows it, and ""
    for one without an install.json."""
    tag = install.common.format_tag(install.common.format_version(version),
                                    package)
    if not git(ROOT, "ls-tree", "--name-only", tag, f"{package}/install.json"):
        return ""
    directory.mkdir()
    archive = subprocess.run(["git", "archive", tag, "--", package, *git(
        ROOT, "ls-tree", "--name-only", tag, "shared").split()], cwd=ROOT,
        capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(directory)], input=archive.stdout,
                   check=True)
    shipped, errors = install.read_install_json(directory, package, package)
    if not errors:
        errors = [f"{about}: {text}" for about, text in install.vendor_files(
            directory, package, package, shipped)[1]]
    return f"{tag}: {'; '.join(errors)}" if errors else None


@pytest.mark.parametrize("package", PACKAGES)
def test_every_released_manifest_is_followed(package, tmp_path):
    found = {version: refusal(package, version, tmp_path / str(i))
             for i, version in enumerate(released(ROOT, package))}
    checked = {v: why for v, why in found.items() if why != ""}
    last = REFUSED_UP_TO.get(package, (0, 0, 0))
    asked = [v for v in checked if v > last]
    print(f"{package}: {len(asked)} of {len(checked)} manifests, "
          f"{len(found)} releases")
    assert asked, f"no release of {package} was checked"
    assert [checked[v] for v in asked if checked[v]] == []
    assert last not in found or checked[last], f"{last} is followed: lower it"


def test_a_clone_without_tags_is_no_pass(tmp_path):
    git(tmp_path, "init", "-q")
    with pytest.raises(AssertionError, match="nothing was checked"):
        released(tmp_path, "git-cicd")
