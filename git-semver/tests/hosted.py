"""A repository on the host, with no network: its `origin` has the host's
address, which git's own config sends to a local bare repository, and the
host's API is a stand-in that keeps the release pages."""

import contextlib
import io
import subprocess

import pytest

import adapter_cases
import git_semver as gs

ADDRESS = "https://github.com/owner/repo.git"
TOKEN = "a-made-up-token"


def on_the_host(repo, origin):
    """Give `repo` the host's address for its origin, which stays the local
    repository `origin`."""
    for args in (["remote", "set-url", "origin", ADDRESS],
                 ["config", f"url.{origin}.insteadOf", ADDRESS]):
        subprocess.run(["git", *args], cwd=repo, check=True)


def run_release(cwd, *args, **env):
    """`git-semver release` in this process, with a token and the stand-in:
    what subprocess.run would return, `.api` being the stand-in."""
    out, err, code = io.StringIO(), io.StringIO(), 0
    with pytest.MonkeyPatch.context() as patch, \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        api = adapter_cases.GitHubApi(patch, gs.HOSTS)
        for name, value in {"CICD_WRITE_TOKEN": TOKEN, **env}.items():
            patch.setenv(name, value)
        patch.chdir(cwd)
        patch.setattr("sys.argv", ["git-semver", *args, "release"])
        try:
            gs.main()
        except SystemExit as e:
            code = e.code
    result = subprocess.CompletedProcess(args, code, out.getvalue(),
                                         err.getvalue())
    result.api = api
    return result
