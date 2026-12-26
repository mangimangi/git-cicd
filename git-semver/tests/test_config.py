"""Tests for config loading, subdirectory detection, and changelog config."""

import json

import pytest

import git_semver


class TestLoadConfig:
    def test_missing_config_file(self, tmp_repo):
        with pytest.raises(git_semver.SemverError, match="Config not found"):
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
                "updates": {"frontend/VERSION": "file"},
            },
        })
        config = git_semver.load_config(path)
        assert "frontend" in config

    def test_subdirectory_missing_updates(self, make_config):
        """updates key is optional in subdirectory configs."""
        path = make_config({
            "frontend": {
                "files": ["frontend/**/*.js"],
            },
        })
        config = git_semver.load_config(path)
        assert "frontend" in config

    def test_multiple_subdirectories(self, make_config):
        path = make_config({
            "frontend": {
                "files": ["frontend/**/*.js"],
                "updates": {"frontend/VERSION": "file"},
            },
            "backend": {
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
            "changelog": True,
            "push_bump": True,
            "default_branch": "main",
            "release_page": False,
        }
        assert git_semver.get_subdirectories(config) == {}

    def test_underscore_keys_skipped(self):
        config = {
            "files": [],
            "updates": {},
            "_comment": {"this": "is no component"},
        }
        assert git_semver.get_subdirectories(config) == {}

    def test_non_dict_values_skipped(self):
        config = {
            "files": [],
            "updates": {},
            "some_string": "not a dict",
            "some_list": [1, 2, 3],
            "some_bool": True,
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
                           match="the top level must be an object"):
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

    def test_explicit_true(self):
        config = {"files": [], "updates": {}, "changelog": True}
        enabled, f, _ = git_semver.parse_changelog_config(config)
        assert enabled is True
        assert f == "CHANGELOG.md"

    def test_disabled(self):
        config = {"files": [], "updates": {}, "changelog": False}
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
            "changelog": True,
            "frontend": {"files": [], "updates": {}},
        }
        enabled, f, _ = git_semver.parse_changelog_config(config, subdir="frontend")
        assert enabled is True
        assert f == "frontend/CHANGELOG.md"

    def test_subdir_inherits_root_disabled(self):
        config = {
            "changelog": False,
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
            "changelog": True,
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
            "changelog": True,
            "frontend": {
                "files": [], "updates": {},
                "changelog": False,
            },
        }
        enabled, _, _ = git_semver.parse_changelog_config(config, subdir="frontend")
        assert enabled is False

    def test_subdir_disables_via_object(self):
        config = {
            "changelog": True,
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


class TestParseChangelogValue:
    def test_none(self):
        assert git_semver._parse_changelog_value(None) == (True, "CHANGELOG.md", [])

    def test_custom_default_file(self):
        enabled, f, _ = git_semver._parse_changelog_value(True, "custom.md")
        assert f == "custom.md"

    def test_object_enabled_true(self):
        assert git_semver._parse_changelog_value({"enabled": True}) == (True, "CHANGELOG.md", [])

    def test_object_enabled_false(self):
        assert git_semver._parse_changelog_value({"enabled": False}) == (False, None, [])

    def test_object_with_all_keys(self):
        cl = {"enabled": True, "file": "CHANGES.md", "ignore_prefixes": ["chore:"]}
        assert git_semver._parse_changelog_value(cl) == (True, "CHANGES.md", ["chore:"])

    def test_object_enabled_false_ignores_other_keys(self):
        cl = {"enabled": False, "file": "CHANGES.md", "ignore_prefixes": ["chore:"]}
        assert git_semver._parse_changelog_value(cl) == (False, None, [])


# ── The types of the values (gcd-7d3e) ──────────────────────────────────────

@pytest.mark.parametrize("config,said", [
    ({"push_bump": "false"}, 'push_bump is "false"; it must be true or false'),
    ({"changelog": "x"}, 'changelog is "x"; it must be an object'),
    ({"version_file": 5}, "version_file is 5; it must be a path"),
    ({"version_file": None}, "version_file is null; it must be a path"),
    ({"files": "src/**"}, 'files is "src/**"; it must be an array of patterns'),
    ({"files": [1]}, "files is [1]; it must be an array of patterns"),
    ({"updates": []}, "updates is []; it must be an object, from a file's "
     "path to how it is updated"),
    ({"updates": {"f": "files"}}, 'updates.f is "files"; it must be "file" '
     "or an array of the texts before the version"),
    ({"web": {"updates": {"f": ["v", 1]}}}, 'web.updates.f is ["v", 1]; it '
     'must be "file" or an array of the texts before the version'),
    ({"release_page": None}, "release_page is null; it must be true or false"),
    ({"default_branch": 3}, "default_branch is 3; it must be a branch name "
     'such as "main"'),
    ({"changelog": {"enabled": "no"}}, 'changelog.enabled is "no"; it must '
     "be true or false"),
    ({"web": {"changelog": {"file": 1}}}, "web.changelog.file is 1; it must "
     "be a path"),
    ({"changelog": {"ignore_prefixes": "chore"}}, "changelog.ignore_prefixes "
     'is "chore"; it must be an array of strings'),
    ({"push_bump": 1, "web": {"files": {}}}, "push_bump is 1; it must be "
     "true or false; web.files is {}; it must be an array of patterns")])
def test_a_value_of_a_wrong_type_is_a_config_error(tmp_path, config, said):
    path = tmp_path / "c.json"
    path.write_text(json.dumps(config))
    with pytest.raises(git_semver.SemverError) as error:
        git_semver.load_config(path)
    assert str(error.value) == f"{path}: {said}"


@pytest.mark.parametrize("config", [
    {"changelog": True}, {"changelog": False}, {"changelog": None},
    {"files": None, "push_bump": None, "default_branch": None},
    {"changelog": {"enabled": None, "ignore_prefixes": None}},
    {"web": {"changelog": False, "files": None}},
    {"updates": {"a": "file", "b": []}}])
def test_what_had_a_meaning_keeps_it(tmp_path, config):
    path = tmp_path / "c.json"
    path.write_text(json.dumps(config))
    assert git_semver.load_config(path) == config


def test_null_means_what_it_did():
    assert git_semver.resolve_fix_mode(None, {"push_bump": None}) is False
    assert git_semver.stated_default_branch({"default_branch": None}) is None
    assert git_semver.parse_changelog_config({"changelog": None}) == (
        True, "CHANGELOG.md", [])
    assert git_semver.check_bump_component(
        ["a"], "b", "h", {"files": None})[0] is True


def test_the_config_of_no_subdirectory_is_the_roots():
    config = {"web": {"files": []}}
    assert git_semver.get_subdir_config(config, None) is config
    assert git_semver.get_subdir_config(config, "web") is config["web"]
