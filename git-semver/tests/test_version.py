"""Tests for version parsing, computation, and formatting."""

import subprocess

import pytest

import git_semver


@pytest.mark.parametrize("content", ["1.2", "01.2.3", "1.2.beta", ""])
def test_a_bump_of_what_is_no_version_is_an_error(tmp_repo, content):
    (tmp_repo / "VERSION").write_text(content)
    with pytest.raises(git_semver.SemverError,
                       match=f"^Invalid version format: {content}$"):
        git_semver.bump_component({})
    assert (tmp_repo / "VERSION").read_text() == content


@pytest.mark.parametrize("tag,found", [
    ("v1.2.3", (None, (1, 2, 3))), ("a/b/v1.2.3", ("a/b", (1, 2, 3))),
    ("1.2.3", None), ("v1.2", None), ("v01.2.3", None), ("/v1.2.3", None),
    ("v1.\u0662.3", None), ("a\nb/v1.2.3", None), ("latest", None)])
def test_a_version_tag(tag, found):
    assert git_semver.read_version_tag(tag) == found


def test_the_highest_tag_is_among_versions_only(tmp_repo):
    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@e",
                        *args], check=True)
    git("commit", "-q", "--allow-empty", "-m", "x")
    assert git_semver.get_latest_tag_version() is None
    git("tag", "v09.0.0")
    git("tag", "v1.2.3.4")
    assert git_semver.get_latest_tag_version() is None
    git("tag", "v1.10.0")
    git("tag", "v1.9.0")
    assert git_semver.get_latest_tag_version() == (1, 10, 0)


class TestComputeNewVersion:
    def test_patch_bump(self):
        assert git_semver.compute_new_version(1, 2, 3, "patch") == (1, 2, 4)

    def test_minor_bump(self):
        assert git_semver.compute_new_version(1, 2, 3, "minor") == (1, 3, 0)

    def test_major_bump(self):
        assert git_semver.compute_new_version(1, 2, 3, "major") == (2, 0, 0)

    def test_patch_from_zero(self):
        assert git_semver.compute_new_version(0, 0, 0, "patch") == (0, 0, 1)

    def test_minor_resets_patch(self):
        assert git_semver.compute_new_version(1, 2, 5, "minor") == (1, 3, 0)

    def test_major_resets_minor_and_patch(self):
        assert git_semver.compute_new_version(1, 5, 9, "major") == (2, 0, 0)


class TestFormatVersion:
    def test_basic(self):
        assert git_semver.format_version((1, 2, 3)) == "1.2.3"

    def test_zeros(self):
        assert git_semver.format_version((0, 0, 0)) == "0.0.0"

    def test_large(self):
        assert git_semver.format_version((10, 20, 30)) == "10.20.30"


class TestReadVersion:
    def test_reads_from_file(self, make_version_file):
        make_version_file("1.2.3")
        assert git_semver.read_version("VERSION") == "1.2.3"

    def test_strips_trailing_newline(self, make_version_file):
        make_version_file("1.2.3")
        assert git_semver.read_version("VERSION") == "1.2.3"

    def test_strips_whitespace(self, tmp_repo):
        (tmp_repo / "VERSION").write_text("  1.2.3  \n")
        assert git_semver.read_version("VERSION") == "1.2.3"

    def test_missing_file(self, tmp_repo):
        with pytest.raises(git_semver.SemverError, match="Version file not found"):
            git_semver.read_version("NONEXISTENT")


@pytest.mark.parametrize("content", ["1.2.3\n\n", "\n1.2.3", " 1.2.3 "])
def test_white_space_around_a_version_is_not_its(tmp_path, content):
    path = tmp_path / "VERSION"
    path.write_text(content)
    assert git_semver.read_version(path) == "1.2.3"
