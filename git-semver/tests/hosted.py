"""A repository on the host, with no network: its `origin` has the host's
address, which git's own config sends to a local bare repository, and the
host's command line is a stand-in that keeps release pages in a directory."""

import os
import subprocess
from pathlib import Path

ADDRESS = "https://github.com/owner/repo.git"

GH = """#!/bin/sh
# gh release view|create <tag> ...: a page is a file named by the tag
echo "gh $*" >> "$GH_DIR/log"
page="$GH_DIR/pages/$3"
if [ -e "$GH_DIR/$2-fails" ]; then cat "$GH_DIR/$2-fails" >&2; exit 1; fi
case "$2" in
    view) [ -e "$page" ] || { echo "release not found" >&2; exit 1; } ;;
    create) mkdir -p "$(dirname "$page")"; : > "$page" ;;
esac
"""


def on_the_host(repo, origin):
    """Give `repo` the host's address for its origin, which stays the local
    repository `origin`."""
    for args in (["remote", "set-url", "origin", ADDRESS],
                 ["config", f"url.{origin}.insteadOf", ADDRESS]):
        subprocess.run(["git", *args], cwd=repo, check=True)


class Pages:
    """The stand-in: `env` puts it on a command's PATH."""

    def __init__(self, tmp):
        self.dir = Path(tmp) / "gh"
        (self.dir / "bin").mkdir(parents=True, exist_ok=True)
        gh = self.dir / "bin" / "gh"
        gh.write_text(GH)
        gh.chmod(0o755)
        self.env = {"GH_DIR": str(self.dir),
                    "PATH": f"{gh.parent}{os.pathsep}{os.environ['PATH']}"}

    def add(self, tag):
        page = self.dir / "pages" / tag
        page.parent.mkdir(parents=True, exist_ok=True)
        page.touch()

    def fail(self, action, message):
        (self.dir / f"{action}-fails").write_text(message)

    def heal(self, action):
        (self.dir / f"{action}-fails").unlink()

    def there(self):
        """The tags that have a page."""
        pages = self.dir / "pages"
        return sorted(str(p.relative_to(pages)) for p in pages.rglob("*")
                      if p.is_file())

    def calls(self):
        log = self.dir / "log"
        return log.read_text().splitlines() if log.exists() else []
