"""Three install.sh share one part, word for word: what is given, the
checkout, the copy, the manifest. What differs is what each installs. git-docs's
copies with the helper library alone, so it has no such part."""

import re

import pytest

from tests.conftest import CI

REPO_ROOT = CI.parent
PACKAGES = ["git-cicd", "git-semver", "git-vendored"]
SHARED = re.compile(r"^# ── The same in every install\.sh .*?"
                    r"(?=^# ── What this one installs)", re.M | re.S)


def test_the_shared_part_is_the_same_in_all_three():
    parts = {p: SHARED.findall((REPO_ROOT / p / "install.sh").read_text())
             for p in PACKAGES}
    assert all(len(found) == 1 for found in parts.values()), parts
    assert "fetch_file() {" in parts["git-cicd"][0]
    assert len({found[0] for found in parts.values()}) == 1


@pytest.mark.parametrize("path", [
    *(f"{p}/install.sh" for p in PACKAGES),
    "git-docs/install.sh", "git-vendored/templates/lib/vendor-helpers.sh"])
def test_no_download_is_left(path):
    """No gh, no curl, no host's address, no token."""
    text = (REPO_ROOT / path).read_text()
    assert not re.search(
        r"\bgh\b|curl|https?://|github\.com|githubusercontent|ls-remote"
        r"|[A-Z]+_TOKEN", text)
