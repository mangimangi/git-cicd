"""One order for the public read token in every git-vendored reader
(gcd-56ee.9): GITHUB_TOKEN, then GH_TOKEN, as the installer's
get_auth_token reads a public vendor. The Python readers are checked here:
the installer (get_auth_token, which the handover reads with too) and
its command check-vendor-contract (which tries the private order first, then
the public one). Every token value is a fake one the test sets.
"""

import importlib.machinery
import importlib.util
from pathlib import Path
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load(name, rel):
    path = str(ROOT / rel)
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


install = _load("vendored_install_token_order", "templates/install")


def contract_token():
    """The token the contract check reads the vendor with."""
    used = []

    def ls_remote(repo, token):
        used.append(token)
        return None, "no such repository"
    with patch.object(install, "ls_remote", ls_remote):
        assert install.check_vendor_contract("owner/tool") == 1
    return used[0]


READERS = {
    "install get_auth_token": lambda: install.get_auth_token(),
    "install check-vendor-contract": contract_token,
}


@pytest.mark.parametrize("reader", READERS)
def test_github_token_before_gh_token(reader, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "fake-github-token")
    monkeypatch.setenv("GH_TOKEN", "fake-gh-token")
    assert READERS[reader]() == "fake-github-token"


@pytest.mark.parametrize("reader", READERS)
def test_gh_token_alone(reader, monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "fake-gh-token")
    assert READERS[reader]() == "fake-gh-token"


@pytest.mark.parametrize("reader", READERS)
def test_empty_github_token_is_no_token(reader, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "")
    monkeypatch.setenv("GH_TOKEN", "fake-gh-token")
    assert READERS[reader]() == "fake-gh-token"

