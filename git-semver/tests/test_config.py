"""Tests for config loading, subdirectory detection, and changelog config."""

import json

import pytest

import git_semver


class TestLoadConfig:
    def test_missing_config_file(self, tmp_repo):
        with pytest.raises(git_semver.SemverError, match="cannot read .*nonexistent.json: No such file"):
            git_semver.load_config(str(tmp_repo / "nonexistent.json"))

    def test_valid_root_config(self, make_config):
        path = make_config({"files": ["*.py"], "updates": {"VERSION": "file"}})
        config = git_semver.load_config(path)
        assert config["files"] == ["*.py"]
        assert config["updates"] == {"VERSION": "file"}

    def test_missing_files_key(self, make_config):
        """files key is optional — config loads fine without it."""
        path = make_config({"updates": {"VERSION": "file"}})
        config = git_semver.load_config(path)
        assert config["updates"] == {"VERSION": "file"}

    def test_missing_updates_key(self, make_config):
        """updates key is optional — config loads fine without it."""
        path = make_config({"files": ["*.py"]})
        config = git_semver.load_config(path)
        assert config["files"] == ["*.py"]

    def test_minimal_config(self, make_config):
        """Minimal config with only version_file is valid."""
        path = make_config({"version_file": "VERSION"})
        config = git_semver.load_config(path)
        assert config["version_file"] == "VERSION"

    def test_config_with_subdirectories(self, make_config):
        path = make_config({
            "files": ["*.py"],
            "updates": {"VERSION": "file"},
            "frontend": {
                "version_file": "frontend/VERSION",
                "files": ["frontend/**/*.js"],
                "updates": {"frontend/VERSION": "file"},
            },
        })
        config = git_semver.load_config(path)
        assert "frontend" in config

    def test_subdirectory_only_config(self, make_config):
        """Root files/updates optional when subdirectories are present."""
        path = make_config({
            "frontend": {
                "version_file": "frontend/VERSION",
                "files": ["frontend/**/*.js"],
                "updates": {"frontend/VERSION": "file"},
            },
        })
        config = git_semver.load_config(path)
        assert "frontend" in config

    def test_subdirectory_missing_files(self, make_config):
        """files key is optional in subdirectory configs."""
        path = make_config({
            "frontend": {
                "version_file": "frontend/VERSION",
                "updates": {"frontend/VERSION": "file"},
            },
        })
        config = git_semver.load_config(path)
        assert "frontend" in config

    def test_subdirectory_missing_updates(self, make_config):
        """updates key is optional in subdirectory configs."""
        path = make_config({
            "frontend": {
                "version_file": "frontend/VERSION",
                "files": ["frontend/**/*.js"],
            },
        })
        config = git_semver.load_config(path)
        assert "frontend" in config

    def test_multiple_subdirectories(self, make_config):
        path = make_config({
            "frontend": {
                "version_file": "frontend/VERSION",
                "files": ["frontend/**/*.js"],
                "updates": {"frontend/VERSION": "file"},
            },
            "backend": {
                "version_file": "backend/VERSION",
                "files": ["backend/**/*.py"],
                "updates": {"backend/VERSION": "file"},
            },
        })
        config = git_semver.load_config(path)
        subdirs = git_semver.get_subdirectories(config)
        assert set(subdirs.keys()) == {"frontend", "backend"}

    def test_root_and_subdirectories(self, make_config):
        path = make_config({
            "version_file": "VERSION",
            "files": ["core/**/*.py"],
            "updates": {"VERSION": "file"},
            "frontend": {
                "version_file": "frontend/VERSION",
                "files": ["frontend/**/*.js"],
                "updates": {"frontend/VERSION": "file"},
            },
        })
        config = git_semver.load_config(path)
        assert config["files"] == ["core/**/*.py"]
        subdirs = git_semver.get_subdirectories(config)
        assert "frontend" in subdirs


class TestGetSubdirectories:
    def test_empty_config(self):
        config = {"files": [], "updates": {}}
        assert git_semver.get_subdirectories(config) == {}

    def test_only_reserved_keys(self):
        config = {
            "version_file": "VERSION",
            "files": [],
            "updates": {},
            "changelog": {},
            "push_bump": True,
            "default_branch": "main",
            "release_page": False,
        }
        assert git_semver.get_subdirectories(config) == {}

    def test_detects_subdirectories(self):
        config = {
            "files": [],
            "updates": {},
            "frontend": {"files": [], "updates": {}},
            "backend": {"files": [], "updates": {}},
        }
        subdirs = git_semver.get_subdirectories(config)
        assert set(subdirs.keys()) == {"frontend", "backend"}

    def test_components_are_the_root_and_the_subdirectories(self):
        config = {"files": [], "frontend": {"files": ["f"]}}
        assert git_semver.get_components(config) == [
            (None, config), ("frontend", {"files": ["f"]})]

    def test_a_config_that_is_no_object_is_refused(self, tmp_path):
        path = tmp_path / "c.json"
        path.write_text("[]")
        with pytest.raises(git_semver.SemverError,
                           match=r"c.json: expected object, got \[\]"):
            git_semver.load_config(path)


class TestGetSubdirConfig:
    def test_existing_subdir(self):
        config = {
            "frontend": {"files": ["*.js"], "updates": {}},
        }
        sub = git_semver.get_subdir_config(config, "frontend")
        assert sub["files"] == ["*.js"]

    def test_nonexistent_subdir(self):
        config = {
            "frontend": {"files": ["*.js"], "updates": {}},
        }
        with pytest.raises(
            git_semver.SemverError,
            match="Subdirectory 'backend' not found",
        ):
            git_semver.get_subdir_config(config, "backend")


class TestGetVersionFile:
    def test_default(self):
        assert git_semver.get_version_file({}) == "VERSION"

    def test_custom(self):
        assert git_semver.get_version_file({"version_file": "ver.txt"}) == "ver.txt"


class TestParseChangelogConfig:
    def test_default_enabled(self):
        config = {"files": [], "updates": {}}
        enabled, f, prefixes = git_semver.parse_changelog_config(config)
        assert enabled is True
        assert f == "CHANGELOG.md"
        assert prefixes == []

    def test_disabled(self):
        config = {"files": [], "updates": {}, "changelog": {"enabled": False}}
        enabled, f, _ = git_semver.parse_changelog_config(config)
        assert enabled is False
        assert f is None

    def test_object_form(self):
        config = {
            "files": [], "updates": {},
            "changelog": {
                "file": "CHANGES.md",
                "ignore_prefixes": ["chore:", "docs:"],
            },
        }
        enabled, f, prefixes = git_semver.parse_changelog_config(config)
        assert enabled is True
        assert f == "CHANGES.md"
        assert prefixes == ["chore:", "docs:"]

    def test_object_form_defaults(self):
        config = {"files": [], "updates": {}, "changelog": {}}
        enabled, f, prefixes = git_semver.parse_changelog_config(config)
        assert enabled is True
        assert f == "CHANGELOG.md"
        assert prefixes == []

    def test_object_form_enabled_true(self):
        config = {
            "files": [], "updates": {},
            "changelog": {"enabled": True},
        }
        enabled, f, prefixes = git_semver.parse_changelog_config(config)
        assert enabled is True
        assert f == "CHANGELOG.md"
        assert prefixes == []

    def test_object_form_enabled_false(self):
        config = {
            "files": [], "updates": {},
            "changelog": {"enabled": False},
        }
        enabled, f, _ = git_semver.parse_changelog_config(config)
        assert enabled is False
        assert f is None

    def test_object_form_all_keys(self):
        config = {
            "files": [], "updates": {},
            "changelog": {
                "enabled": True,
                "file": "CHANGES.md",
                "ignore_prefixes": ["chore:", "docs:"],
            },
        }
        enabled, f, prefixes = git_semver.parse_changelog_config(config)
        assert enabled is True
        assert f == "CHANGES.md"
        assert prefixes == ["chore:", "docs:"]

    def test_subdir_inherits_root_enabled(self):
        config = {
            "changelog": {},
            "frontend": {"files": [], "updates": {}},
        }
        enabled, f, _ = git_semver.parse_changelog_config(config, subdir="frontend")
        assert enabled is True
        assert f == "frontend/CHANGELOG.md"

    def test_subdir_inherits_root_disabled(self):
        config = {
            "changelog": {"enabled": False},
            "frontend": {"files": [], "updates": {}},
        }
        enabled, _, _ = git_semver.parse_changelog_config(config, subdir="frontend")
        assert enabled is False

    def test_subdir_inherits_root_object(self):
        config = {
            "changelog": {
                "file": "CHANGES.md",
                "ignore_prefixes": ["chore:"],
            },
            "frontend": {"files": [], "updates": {}},
        }
        enabled, f, prefixes = git_semver.parse_changelog_config(config, subdir="frontend")
        assert enabled is True
        # Subdir gets its own default path, not root's custom path
        assert f == "frontend/CHANGELOG.md"
        assert prefixes == ["chore:"]

    def test_subdir_inherits_root_object_disabled(self):
        config = {
            "changelog": {"enabled": False},
            "frontend": {"files": [], "updates": {}},
        }
        enabled, _, _ = git_semver.parse_changelog_config(config, subdir="frontend")
        assert enabled is False

    def test_subdir_own_changelog_config(self):
        config = {
            "changelog": {},
            "frontend": {
                "files": [], "updates": {},
                "changelog": {"file": "frontend/CHANGES.md"},
            },
        }
        enabled, f, _ = git_semver.parse_changelog_config(config, subdir="frontend")
        assert enabled is True
        assert f == "frontend/CHANGES.md"

    def test_subdir_disables_changelog(self):
        config = {
            "changelog": {},
            "frontend": {
                "files": [], "updates": {},
                "changelog": {"enabled": False},
            },
        }
        enabled, _, _ = git_semver.parse_changelog_config(config, subdir="frontend")
        assert enabled is False

    def test_subdir_inherits_default_when_root_unset(self):
        config = {
            "frontend": {"files": [], "updates": {}},
        }
        enabled, f, _ = git_semver.parse_changelog_config(config, subdir="frontend")
        assert enabled is True
        assert f == "frontend/CHANGELOG.md"


class TestVendoredConfigLoading:
    """Tests for v2 vendored config path resolution."""

    def test_loads_vendored_config(self, tmp_repo):
        """Loads config from .vendored/configs/git-semver.json."""
        vendored_config = {"files": ["vendored/**"]}

        vendored_dir = tmp_repo / ".vendored" / "configs"
        vendored_dir.mkdir(parents=True)
        (vendored_dir / "git-semver.json").write_text(json.dumps(vendored_config))

        config = git_semver.load_config()
        assert config["files"] == ["vendored/**"]

    def test_error_when_config_missing(self, tmp_repo):
        """Raises SemverError when vendored config doesn't exist."""
        import pytest
        with pytest.raises(git_semver.SemverError):
            git_semver.load_config()

    def test_explicit_config_flag_overrides_vendored(self, tmp_repo):
        """--config flag skips vendored lookup."""
        vendored_config = {"files": ["vendored/**"]}
        explicit_config = {"files": ["explicit/**"]}

        vendored_dir = tmp_repo / ".vendored" / "configs"
        vendored_dir.mkdir(parents=True)
        (vendored_dir / "git-semver.json").write_text(json.dumps(vendored_config))

        explicit_path = tmp_repo / "custom-config.json"
        explicit_path.write_text(json.dumps(explicit_config))

        config = git_semver.load_config(str(explicit_path))
        assert config["files"] == ["explicit/**"]

    def test_config_path_constant(self):
        """CONFIG_PATH constant points to expected path."""
        assert git_semver.CONFIG_PATH == ".vendored/configs/git-semver.json"


# ── The types of the values (gcd-7d3e) ──────────────────────────────────────

@pytest.mark.parametrize("config,said", [
    ({"push_bump": "false"}, 'push_bump: expected boolean or null, got '
     '"false"'),
    ({"changelog": False}, "changelog: expected object, got false"),
    ({"web": {"version_file": "v", "changelog": None}},
     "web.changelog: expected object, got null"),
    ({"web": {}}, "web: version_file is missing"),
    ({"version_file": None}, "version_file: expected string, got null"),
    ({"files": [1]}, "files[0]: expected string, got 1"),
    ({"updates": []}, "updates: expected object, got []"),
    ({"updates": {"a.py": "files"}}, 'updates.a.py: expected "file" or array '
     "(The version after each of these texts is replaced), got "
     '"files"'),
    ({"updates": {"f": ["v", 1]}}, "updates.f[1]: expected string, got 1"),
    ({"changelog": {"enable": False}}, "changelog: unknown field enable "
     "(allowed: enabled, file, ignore_prefixes)"),
    ({"bump_on": "merge"}, "unknown field bump_on (allowed: version_file, "
     "files, updates, changelog, push_bump, release_page, default_branch, "
     "host, any other that holds object)"),
    ({"_web": {"version_file": "v"}}, "a key: expected text that matches "
     '^[^_] (A component\'s name does not start with _), got "_web"'),
    ({"push_bump": 1, "web": {"version_file": "v", "files": {}}},
     "push_bump: expected boolean or null, got 1; {path}: web.files: "
     "expected array or null, got {}")])
def test_a_value_of_a_wrong_type_is_a_config_error(tmp_path, config, said):
    path = tmp_path / "c.json"
    path.write_text(json.dumps(config))
    with pytest.raises(git_semver.SemverError) as error:
        git_semver.load_config(path)
    assert str(error.value) == f"{path}: " + said.replace(
        "{path}", str(path))


@pytest.mark.parametrize("config", [
    {"changelog": {}}, {"files": None, "push_bump": None,
                        "default_branch": None},
    {"changelog": {"enabled": None, "ignore_prefixes": None}},
    {"web": {"version_file": "web/VERSION", "files": None}},
    {"updates": {"a": "file", "b": []}}])
def test_what_had_a_meaning_keeps_it(tmp_path, config):
    path = tmp_path / "c.json"
    path.write_text(json.dumps(config))
    assert git_semver.load_config(path) == config


def test_null_means_what_it_did():
    assert git_semver.resolve_fix_mode(None, {"push_bump": None}) is False
    assert git_semver.parse_changelog_config(
        {"changelog": {"enabled": None}}) == (False, None, [])
    assert git_semver.parse_changelog_config(
        {"changelog": {"ignore_prefixes": None}}) == (
            True, "CHANGELOG.md", [])
    assert git_semver.check_bump_component(
        ["a"], "b", "h", {"files": None})[0] is True


def test_the_config_of_no_subdirectory_is_the_roots():
    config = {"web": {"files": []}}
    assert git_semver.get_subdir_config(config, None) is config
    assert git_semver.get_subdir_config(config, "web") is config["web"]
