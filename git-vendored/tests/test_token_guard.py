"""What the installer keeps for one run is new for each test, and the old name
of a token is read nowhere. That no test sees a real token is
ci/tests/test_clean_environment.py's."""

import importlib.machinery
import importlib.util
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent


def _load_install():
    path = str(TESTS_DIR.parent / "templates" / "install")
    loader = importlib.machinery.SourceFileLoader("vendored_install_tg", path)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


inst = _load_install()


def test_header_refused_reset_for_each_test_one():
    inst._HEADER_REFUSED.add("https://example.invalid/x.git")
    assert inst._HEADER_REFUSED


def test_header_refused_reset_for_each_test_two():
    assert inst._HEADER_REFUSED == set()


class TestOldTokenName:
    """VENDOR_PAT, retired (gcd-56ee.3): never read, and nothing is said about
    it. Every value here is a fake one."""

    def test_only_new(self, monkeypatch, capsys):
        monkeypatch.setenv("CICD_READ_TOKEN", "fake-r")
        assert inst.get_auth_token(private=True) == "fake-r"
        assert capsys.readouterr().err == ""

    def test_only_old_is_ignored(self, monkeypatch, capsys):
        monkeypatch.setenv("VENDOR_PAT", "fake-o")
        assert inst.read_token() == ""
        assert inst.write_token() == ""
        with pytest.raises(inst.VendorUnreadable):
            inst.get_auth_token(private=True)
        out = capsys.readouterr()
        assert "VENDOR_PAT" not in out.out + out.err
        assert "fake-o" not in out.out + out.err

    @pytest.mark.parametrize("new", ["CICD_READ_TOKEN", "CICD_WRITE_TOKEN"])
    def test_both_new_wins(self, monkeypatch, capsys, new):
        monkeypatch.setenv("VENDOR_PAT", "fake-o")
        monkeypatch.setenv(new, "fake-n")
        assert inst.get_auth_token(private=True) == "fake-n"
        assert capsys.readouterr().err == ""

    def test_neither(self, capsys):
        with pytest.raises(inst.VendorUnreadable):
            inst.get_auth_token(private=True)
        assert inst.write_token() == ""
        assert "VENDOR_PAT" not in capsys.readouterr().err

    def test_public_vendor_never_reads_it(self, monkeypatch, capsys):
        monkeypatch.setenv("VENDOR_PAT", "fake-o")
        assert inst.get_auth_token() == ""
        monkeypatch.setenv("GH_TOKEN", "fake-gh")
        assert inst.get_auth_token() == "fake-gh"
        monkeypatch.setenv("GITHUB_TOKEN", "fake-gt")
        assert inst.get_auth_token() == "fake-gt"
        assert capsys.readouterr().err == ""
