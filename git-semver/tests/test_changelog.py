"""Tests for changelog update operations."""

import re
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import git_semver


class TestUpdateChangelog:
    def test_adds_entry_to_existing(self, tmp_repo):
        (tmp_repo / "CHANGELOG.md").write_text("# Changelog\n\n## [0.1.0] - 2025-01-01\n\n- Initial\n")
        with patch.object(git_semver, "get_commits_since_tag", return_value=["feat: new feature"]):
            git_semver.update_changelog("CHANGELOG.md", "0.2.0")
        content = (tmp_repo / "CHANGELOG.md").read_text()
        assert "## [0.2.0]" in content
        assert "- feat: new feature" in content
        # New entry should appear before old entry
        assert content.index("## [0.2.0]") < content.index("## [0.1.0]")

    def test_appends_when_no_existing_entries(self, tmp_repo):
        (tmp_repo / "CHANGELOG.md").write_text("# Changelog\n")
        with patch.object(git_semver, "get_commits_since_tag", return_value=["initial commit"]):
            git_semver.update_changelog("CHANGELOG.md", "0.1.0")
        content = (tmp_repo / "CHANGELOG.md").read_text()
        assert "## [0.1.0]" in content
        assert "- initial commit" in content

    def test_with_description_override(self, tmp_repo):
        (tmp_repo / "CHANGELOG.md").write_text("# Changelog\n")
        git_semver.update_changelog("CHANGELOG.md", "0.1.0", description="Custom entry")
        content = (tmp_repo / "CHANGELOG.md").read_text()
        assert "- Custom entry" in content

    def test_with_ignore_prefixes(self, tmp_repo):
        (tmp_repo / "CHANGELOG.md").write_text("# Changelog\n")
        commits = ["feat: new thing", "chore: bump deps", "docs: update readme"]
        with patch.object(git_semver, "get_commits_since_tag", return_value=commits):
            git_semver.update_changelog(
                "CHANGELOG.md", "0.1.0",
                ignore_prefixes=["chore:", "docs:"],
            )
        content = (tmp_repo / "CHANGELOG.md").read_text()
        assert "feat: new thing" in content
        assert "chore: bump deps" not in content
        assert "docs: update readme" not in content

    def test_all_commits_filtered(self, tmp_repo):
        (tmp_repo / "CHANGELOG.md").write_text("# Changelog\n")
        commits = ["chore: bump deps"]
        with patch.object(git_semver, "get_commits_since_tag", return_value=commits):
            git_semver.update_changelog(
                "CHANGELOG.md", "0.1.0",
                ignore_prefixes=["chore:"],
            )
        content = (tmp_repo / "CHANGELOG.md").read_text()
        assert "No notable changes" in content

    def test_missing_file_skipped(self, tmp_repo, capsys):
        git_semver.update_changelog("NONEXISTENT.md", "0.1.0")
        captured = capsys.readouterr()
        assert "not found, skipping changelog" in captured.err

    def test_subdir_changelog(self, tmp_repo):
        (tmp_repo / "frontend").mkdir()
        (tmp_repo / "frontend" / "CHANGELOG.md").write_text("# Changelog\n")
        with patch.object(git_semver, "get_commits_since_tag", return_value=["fix: bug"]):
            git_semver.update_changelog(
                "frontend/CHANGELOG.md", "1.0.1", subdir="frontend",
            )
        content = (tmp_repo / "frontend" / "CHANGELOG.md").read_text()
        assert "## [1.0.1]" in content

    def test_no_commits_shows_no_notable(self, tmp_repo):
        (tmp_repo / "CHANGELOG.md").write_text("# Changelog\n")
        with patch.object(git_semver, "get_commits_since_tag", return_value=[]):
            git_semver.update_changelog("CHANGELOG.md", "0.1.0")
        content = (tmp_repo / "CHANGELOG.md").read_text()
        assert "No notable changes" in content


RELEASED = "## [0.1.0] - 2025-01-01\n\n- Initial\n"


class TestUnreleasedSection:
    @pytest.fixture(autouse=True)
    def no_commit_subjects(self, monkeypatch):
        monkeypatch.setattr(git_semver, "get_commits_since_tag",
                            MagicMock(side_effect=AssertionError("commits read")))

    def bumped(self, text, description=None):
        """The changelog after a bump to 0.2.0, its date written DATE."""
        path = Path("CHANGELOG.md")
        path.write_text(text)
        git_semver.update_changelog("CHANGELOG.md", "0.2.0", description)
        return re.sub(r"(## \[0\.2\.0\] - )\d{4}-\d\d-\d\d\n", r"\1DATE\n",
                      path.read_text())

    @pytest.mark.parametrize("heading", [
        "## Unreleased", "## [Unreleased]", "## UNRELEASED", "## [unreleased]"])
    def test_content_moves_and_the_heading_stays(self, tmp_repo, heading):
        assert self.bumped(
            f"# Changelog\n\n{heading}\n\n- Written\n\n{RELEASED}"
        ) == (f"# Changelog\n\n{heading}\n\n## [0.2.0] - DATE\n\n- Written\n\n"
              f"{RELEASED}")

    @pytest.mark.parametrize("heading", ["## Unreleased", "## [Unreleased]"])
    def test_an_empty_section_gets_no_commit_subjects(self, tmp_repo, heading):
        once = self.bumped(f"# Changelog\n\n{heading}\n\n{RELEASED}")
        assert once == (f"# Changelog\n\n{heading}\n\n## [0.2.0] - DATE\n\n"
                        f"{RELEASED}")

    def test_subheadings_and_blank_lines_move_as_they_are(self, tmp_repo):
        written = "### Added\n\n- One\n\n\n- Two\n  more\n\n### Fixed\n- Three"
        assert self.bumped(
            f"# Changelog\n\n## Unreleased\n{written}\n\n{RELEASED}"
        ) == (f"# Changelog\n\n## Unreleased\n\n## [0.2.0] - DATE\n\n{written}\n\n"
              f"{RELEASED}")

    def test_a_section_below_released_versions_comes_on_top(self, tmp_repo):
        older = "## [0.0.1] - 2024-01-01\n\n- First\n"
        assert self.bumped(
            f"# Changelog\n\n{RELEASED}\n## [Unreleased]\n\n- Written\n\n{older}"
        ) == ("# Changelog\n\n## [Unreleased]\n\n## [0.2.0] - DATE\n\n- Written\n\n"
              f"{RELEASED}\n{older}")

    def test_a_section_after_another_heading_stays_in_its_place(self, tmp_repo):
        assert self.bumped(
            "# Changelog\n\n## About\n\nText\n\n## Unreleased\n\n- Written\n\n"
            "## 0.1.0\n\n- Initial\n"
        ) == ("# Changelog\n\n## About\n\nText\n\n## Unreleased\n\n"
              "## [0.2.0] - DATE\n\n- Written\n\n## 0.1.0\n\n- Initial\n")

    def test_the_only_section_of_the_file(self, tmp_repo):
        assert self.bumped("# Changelog\n\n## Unreleased\n\n- Written\n") == (
            "# Changelog\n\n## Unreleased\n\n## [0.2.0] - DATE\n\n- Written\n\n")

    @pytest.mark.parametrize("written, moved", [
        ("", ""), ("### Added\n- Written\n\n", "### Added\n- Written\n\n")])
    def test_a_description_is_one_more_entry(self, tmp_repo, written, moved):
        assert self.bumped(
            f"# Changelog\n\n## Unreleased\n\n{written}{RELEASED}", "Given"
        ) == ("# Changelog\n\n## Unreleased\n\n## [0.2.0] - DATE\n\n- Given\n\n"
              f"{moved}{RELEASED}")

    def test_a_component_s_changelog(self, tmp_repo):
        (tmp_repo / "frontend").mkdir()
        (tmp_repo / "frontend" / "VERSION").write_text("0.1.0\n")
        changelog = tmp_repo / "frontend" / "CHANGELOG.md"
        changelog.write_text(f"# Changelog\n\n## Unreleased\n\n- Written\n\n{RELEASED}")
        git_semver.bump_component(
            {"frontend": {"version_file": "frontend/VERSION"}}, "frontend", "minor")
        content = changelog.read_text()
        assert content.startswith("# Changelog\n\n## Unreleased\n\n## [0.2.0] - ")
        assert content.endswith(f"\n\n- Written\n\n{RELEASED}")

    def test_a_heading_that_only_starts_so_is_no_section(self, tmp_repo):
        git_semver.get_commits_since_tag.side_effect = None
        git_semver.get_commits_since_tag.return_value = ["feat: new"]
        text = "# Changelog\n\n## Unreleased ideas\n\n- Idea\n\n### Unreleased\n\n"
        assert self.bumped(text + RELEASED) == (
            f"{text}## [0.2.0] - DATE\n\n### Changed\n- feat: new\n\n{RELEASED}")
