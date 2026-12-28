"""What the installer keeps for one run is new for each test. That no test sees a real token is
ci/tests/test_clean_environment.py's."""

import importlib.machinery
import importlib.util
from pathlib import Path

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
