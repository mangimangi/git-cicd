"""No test reads a real token: ci/test.sh sets each to a sentinel, and the
fixture no_tokens (conftest.py) removes them before every test."""

import os

from tests.conftest import TOKEN_NAMES


def test_no_token_is_set():
    assert [name for name in TOKEN_NAMES if name in os.environ] == []
